#!/usr/bin/env python3
"""Cut a General MIDI soundfont (.sf2) down to the instruments the player uses.

GeneralUser GS is 32 MB, nearly all of it instruments no choir score plays. This
script writes a new .sf2 that holds only the chosen programs, the samples they
use, and the metronome click, which is a note (key 33) in the drum kit. The rest
of the drum kit is left out, so a percussion staff would be silent.

Every other General MIDI program is kept as a name that plays the fallback
instrument (piano). alphaTab is silent for a program the soundfont lacks, so
without this a score with, say, a flute part would lose that part.

If OUT ends in .sf3 the samples are also compressed with Ogg Vorbis (the format
of MuseScore's and alphaTab's own soundfonts), which needs ffmpeg with libvorbis.
That is lossy: about a fifth of the size, not bit for bit the same sound.

Usage:
    py trim_soundfont.py --list SRC.sf2             # programs and their sample size
    py trim_soundfont.py SRC.sf2 OUT.sf3            # the default selection, see KEEP
    py trim_soundfont.py SRC.sf2 OUT.sf2 --keep 0,53,68,70,71

Programs are General MIDI numbers counted from 0, as in alphaTab and MuseScore's
.mscx (MusicXML counts from 1).
"""
import argparse, struct, subprocess, sys

# The instrument choices in the player (piano, voice oohs, oboe, clarinet, bassoon)
# and what the MuseScore files use themselves (choir aahs, church organ, English
# horn, violin, flute).
KEEP = [0, 19, 40, 52, 53, 68, 69, 70, 71, 73]
FALLBACK = 0
DRUM_BANK = 128
DRUM_KEYS = [33]   # alphaTab's metronome click (SynthConstants.MetronomeKey)
GEN_KEYRANGE, GEN_INSTRUMENT, GEN_SAMPLEID = 43, 41, 53
GEN_START, GEN_START_COARSE = 0, 4            # sample start offset, fine and x32768
GEN_OTHER_OFFSETS = (1, 2, 3, 12, 45, 50)     # end and loop offsets
VORBIS = 16       # sample type flag of a compressed sample (sf3)
PAD = 46          # zero samples after each sample, required by the SF2 spec

REC = {'phdr': '<20sHHHIII', 'pbag': '<HH', 'pmod': '<HHhHH', 'pgen': '<HH',
       'inst': '<20sH', 'ibag': '<HH', 'imod': '<HHhHH', 'igen': '<HH',
       'shdr': '<20sIIIIIBbHH'}


def chunks(buf, pos, end):
    while pos < end:
        cid, size = struct.unpack_from('<4sI', buf, pos)
        yield cid.decode('latin1'), pos + 8, size
        pos += 8 + size + (size & 1)


def read(path):
    buf = open(path, 'rb').read()
    if buf[:4] != b'RIFF' or buf[8:12] != b'sfbk':
        sys.exit(f'{path}: not an SF2 file')
    sf = {'info': None, 'smpl': None}
    for cid, pos, size in chunks(buf, 12, len(buf)):
        kind = buf[pos:pos + 4].decode('latin1')
        if kind == 'INFO':
            sf['info'] = buf[pos + 4:pos + size]
        for sid, spos, ssize in chunks(buf, pos + 4, pos + size):
            if kind == 'sdta' and sid == 'smpl':
                sf['smpl'] = buf[spos:spos + ssize]
            elif kind == 'pdta':
                fmt = REC[sid]
                sf[sid] = [list(r) for r in struct.iter_unpack(fmt, buf[spos:spos + ssize])]
    sf['sf3'] = any(r[9] & VORBIS for r in sf['shdr'])
    return sf


def zones(bags, gens, mods, first, last):
    """The zones bags[first:last] as (generators, modulators) lists."""
    return [(gens[bags[i][0]:bags[i + 1][0]], mods[bags[i][1]:bags[i + 1][1]]) for i in range(first, last)]


def name(raw):
    return raw.split(b'\0')[0].decode('latin1')


def presets(sf):
    """{(bank, program): (name, zones)} without the terminal record."""
    ph = sf['phdr']
    return {(p[2], p[1]): (p[0], zones(sf['pbag'], sf['pgen'], sf['pmod'], p[3], ph[i + 1][3]))
            for i, p in enumerate(ph[:-1])}


def instrument_zones(sf, i):
    return zones(sf['ibag'], sf['igen'], sf['imod'], sf['inst'][i][1], sf['inst'][i + 1][1])


def covers(gens, keys):
    """Whether a zone plays any of the keys. A zone without a key range plays all."""
    for o, a in gens:
        if o == GEN_KEYRANGE:
            return any(a & 255 <= k <= a >> 8 for k in keys)
    return True


def only_keys(zs, keys, link_oper):
    """Drop the zones that play none of the keys; a global zone (no link) stays."""
    return [z for z in zs if covers(z[0], keys) or not any(o == link_oper for o, _ in z[0])]


def uses(zs, oper):
    return [g[1] for gens, _ in zs for g in gens if g[0] == oper]


def sample_bytes(sf, zs):
    """Bytes of sample data used by preset zones (each sample counted once)."""
    ids = {s for i in set(uses(zs, GEN_INSTRUMENT)) for s in uses(instrument_zones(sf, i), GEN_SAMPLEID)}
    return sum(sf['shdr'][s][2] - sf['shdr'][s][1] for s in ids) * (1 if sf['sf3'] else 2)


def pack_zones(owner_zones, remap_oper, remap):
    """Bag, generator and modulator records for a list of zone lists, with their terminals."""
    bags, gens, mods, starts = [], [], [], []
    for zs in owner_zones:
        starts.append(len(bags))
        for zg, zm in zs:
            bags.append([len(gens), len(mods)])
            gens += [[o, remap[a] if remap is not None and o == remap_oper else a] for o, a in zg]
            mods += zm
    starts.append(len(bags))
    bags.append([len(gens), len(mods)])
    gens.append([0, 0]); mods.append([0, 0, 0, 0, 0])
    return bags, gens, mods, starts


def trim(sf, keep, fallback, drum_keys=DRUM_KEYS):
    all_presets = presets(sf)
    missing = [p for p in keep + [fallback] if (0, p) not in all_presets]
    if missing:
        sys.exit(f'programs not in the soundfont: {missing}')
    chosen = [(0, p) for p in sorted(set(keep + [fallback]))]
    drums = (DRUM_BANK, 0)
    if drums in all_presets:
        chosen.append(drums)
        nm, zs = all_presets[drums]
        all_presets[drums] = (nm, only_keys(zs, drum_keys, GEN_INSTRUMENT))

    inst_map, samp_map, inst_zones = {}, {}, {}   # old index -> new index, in order of first use
    for key in chosen:
        for i in uses(all_presets[key][1], GEN_INSTRUMENT):
            if i not in inst_map:
                inst_map[i] = len(inst_map)
                zs = instrument_zones(sf, i)
                inst_zones[i] = only_keys(zs, drum_keys, GEN_SAMPLEID) if key == drums else zs
                for s in uses(inst_zones[i], GEN_SAMPLEID):
                    samp_map.setdefault(s, len(samp_map))

    # Samples: copy the data, move the offsets.
    smpl, shdr = bytearray(), []
    for old in samp_map:
        nm, start, end, ls, le, rate, pitch, corr, link, typ = sf['shdr'][old]
        at = len(smpl) // 2
        smpl += sf['smpl'][start * 2:end * 2] + bytes(PAD * 2)
        if link in samp_map and typ in (2, 4):
            link = samp_map[link]
        else:                         # the other half of a stereo pair is not used
            link, typ = 0, 1
        shdr.append([nm, at, at + end - start, at + ls - start, at + le - start, rate, pitch, corr, link, typ])
    shdr.append([b'EOS', 0, 0, 0, 0, 0, 0, 0, 0, 0])

    ibag, igen, imod, istart = pack_zones([inst_zones[i] for i in inst_map], GEN_SAMPLEID, samp_map)
    inst = [[sf['inst'][old][0], istart[new]] for old, new in inst_map.items()] + [[b'EOI', istart[-1]]]

    # Presets: the chosen ones, then every other GM program as a copy of the fallback's zones.
    entries = [(bank, prog, all_presets[(bank, prog)][0], all_presets[(bank, prog)][1]) for bank, prog in chosen]
    fb_name, fb_zones = all_presets[(0, fallback)]
    for prog in range(128):
        if (0, prog) not in chosen:
            label = ('%s (for %d)' % (name(fb_name)[:11], prog)).encode('latin1')
            entries.append((0, prog, label, fb_zones))
    pbag, pgen, pmod, pstart = pack_zones([e[3] for e in entries], GEN_INSTRUMENT, inst_map)
    phdr = [[nm, prog, bank, pstart[i], 0, 0, 0] for i, (bank, prog, nm, _) in enumerate(entries)]
    phdr.append([b'EOP', 0, 0, pstart[-1], 0, 0, 0])

    out = dict(sf, smpl=bytes(smpl), phdr=phdr, pbag=pbag, pgen=pgen, pmod=pmod,
               inst=inst, ibag=ibag, igen=igen, imod=imod, shdr=shdr)
    return out, chosen


def compress(sf, quality):
    """Turn a trimmed soundfont into sf3: every sample becomes an Ogg Vorbis stream.

    alphaTab ignores a zone's sample start offset for compressed samples, so zones that
    have one get their own copy of the sample, cut at the offset, and lose the generator.
    """
    shdr = [list(r) for r in sf['shdr'][:-1]]
    cut = {}                                    # (sample, offset) -> index of the cut copy
    all_zones = [instrument_zones(sf, i) for i in range(len(sf['inst']) - 1)]
    for zs in all_zones:
        if any(o in GEN_OTHER_OFFSETS for gens, _ in zs for o, _ in gens):
            sys.exit('end or loop offset generators are not handled for sf3')
        glob = dict(zs[0][0]) if zs and GEN_SAMPLEID not in dict(zs[0][0]) else {}
        for gens, _ in zs:
            g = dict(gens)
            if GEN_SAMPLEID not in g:
                continue
            signed = lambda v: v - 65536 if v >= 32768 else v
            off = signed(g.get(GEN_START, glob.get(GEN_START, 0))) + 32768 * signed(g.get(GEN_START_COARSE, glob.get(GEN_START_COARSE, 0)))
            if off:
                key = (g[GEN_SAMPLEID], off)
                if key not in cut:
                    r = list(shdr[key[0]]); r[1] += off; r[8] = 0; r[9] = 1
                    if not r[1] < r[2]:
                        sys.exit('sample start offset beyond the end of the sample')
                    cut[key] = len(shdr); shdr.append(r)
                gens[:] = [[o, cut[key] if o == GEN_SAMPLEID else a] for o, a in gens]
        for gens, _ in zs:
            gens[:] = [x for x in gens if x[0] not in (GEN_START, GEN_START_COARSE)]
    ibag, igen, imod, istart = pack_zones(all_zones, None, None)
    inst = [[r[0], istart[i]] for i, r in enumerate(sf['inst'][:-1])] + [[b'EOI', istart[-1]]]

    smpl = bytearray()
    for r in shdr:
        nm, start, end, ls, le, rate = r[:6]
        ogg = subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', str(rate), '-ac', '1', '-i', 'pipe:0',
                              '-c:a', 'libvorbis', '-q:a', str(quality), '-map_metadata', '-1', '-fflags', '+bitexact',
                              '-f', 'ogg', 'pipe:1'], input=sf['smpl'][start * 2:end * 2], capture_output=True)
        if ogg.returncode or not ogg.stdout.startswith(b'OggS'):
            sys.exit(f'ffmpeg failed on sample {name(nm)}: {ogg.stderr.decode(errors="replace")}')
        r[1], r[2], r[3], r[4] = len(smpl), len(smpl) + len(ogg.stdout), ls - start, le - start   # bytes; loop in frames
        r[9] |= VORBIS
        smpl += ogg.stdout
    shdr.append([b'EOS', 0, 0, 0, 0, 0, 0, 0, 0, 0])
    at = sf['info'].index(b'ifil') + 8
    info = sf['info'][:at] + struct.pack('<HH', 3, 0) + sf['info'][at + 4:]
    return dict(sf, info=info, smpl=bytes(smpl), shdr=shdr, inst=inst, ibag=ibag, igen=igen, imod=imod)


def write(sf, path):
    def chunk(cid, data):
        return cid.encode('latin1') + struct.pack('<I', len(data)) + data + (b'\0' if len(data) & 1 else b'')
    def lst(kind, data):
        return chunk('LIST', kind.encode('latin1') + data)
    pdta = b''.join(chunk(sid, b''.join(struct.pack(REC[sid], *r) for r in sf[sid]))
                    for sid in ('phdr', 'pbag', 'pmod', 'pgen', 'inst', 'ibag', 'imod', 'igen', 'shdr'))
    body = b'sfbk' + lst('INFO', sf['info']) + lst('sdta', chunk('smpl', sf['smpl'])) + lst('pdta', pdta)
    with open(path, 'wb') as f:
        f.write(b'RIFF' + struct.pack('<I', len(body)) + body)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('src'); ap.add_argument('out', nargs='?')
    ap.add_argument('--list', action='store_true', help='list the programs in SRC and stop')
    ap.add_argument('--keep', default=','.join(map(str, KEEP)), help='programs to keep, counted from 0')
    ap.add_argument('--fallback', type=int, default=FALLBACK, help='program that stands in for all others')
    ap.add_argument('--quality', type=float, default=5, help='Vorbis quality for .sf3, 0-10 (default 5)')
    a = ap.parse_args()
    sf = read(a.src)
    if a.list or not a.out:
        for (bank, prog), (nm, zs) in sorted(presets(sf).items()):
            print(f'{bank:3d}:{prog:3d}  {name(nm):20s} {sample_bytes(sf, zs) / 1e6:6.2f} MB')
        return
    keep = [int(x) for x in a.keep.split(',') if x.strip()]
    if sf['sf3']:
        sys.exit(f'{a.src}: already compressed (sf3), trim the .sf2 instead')
    out, chosen = trim(sf, keep, a.fallback)
    pcm = len(out['smpl'])
    if a.out.lower().endswith('.sf3'):
        out = compress(out, a.quality)
    write(out, a.out)
    all_presets = presets(sf)
    for bank, prog in chosen:
        print(f'  kept {bank:3d}:{prog:3d}  {name(all_presets[(bank, prog)][0])}')
    packed = f', {len(out["smpl"]) / 1e6:.1f} MB compressed' if len(out['smpl']) != pcm else ''
    print(f'{a.out}: {pcm / 1e6:.1f} MB of samples{packed} (was {len(sf["smpl"]) / 1e6:.1f}), '
          f'{len(out["shdr"]) - 1} samples, {len(out["inst"]) - 1} instruments; '
          f'other programs play as {name(all_presets[(0, a.fallback)][0])}')


if __name__ == '__main__':
    main()
