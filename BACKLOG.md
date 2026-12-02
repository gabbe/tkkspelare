# Backlog

Tester feedback and planned work, with a note on how each item can be done in
alphaTab 1.9.0. Items are recorded when they arrive; nothing here is started
until it is picked.

## From the first testers (2026-09-09)

### 1. Always show the short part name (done 2026-09-09)

In a score with many parts it is hard to tell which staff is which after the
first system, where alphaTab prints names only once.

Done via the score stylesheet (`multiTrackTrackNamePolicy = AllSystems`,
`firstSystemTrackNameMode = FullName`, `otherSystemsTrackNameMode = ShortName`;
these are stylesheet properties, not settings). The short
names come from MusicXML `part-abbreviation`, which prepare.py currently
fills with the first three letters of the part name, so Bas 1 and Bas 2 both
become "Bas". Give prepare.py real abbreviations instead: S, A, T, B, S1, S2,
A1, A2, T1, T2, B1, B2, and keep whatever MuseScore provided for anything else.

### 2. Hide muted or damped parts

Plan: a checkbox "Visa bara stämmor som hörs". `api.renderTracks(subset)`
re-renders with only the chosen parts while playback still uses the whole
score, so the cursor and the mixer keep working. Re-rendering takes a moment
on long scores; the checkbox should not re-render on every slider move, only
when mute/solo/damping state changes. Interacts with item 5.

### 3. Spacebar always toggles play/pause (done 2026-09-09)

Today space only works when nothing else has focus; after clicking a button or
a slider the browser gives space to that control.

Plan: one `keydown` listener on `document` that handles space when the target
is not a text field, calls `api.playPause()` and prevents the default. Also
worth adding: Home for "back to start", left/right for bar steps.

### 4. Jump to rehearsal marks (done 2026-09-09)

Plan: alphaTab imports MusicXML `<rehearsal>` into `masterBar.section.marker`,
so the marks are already in the model. List them in the bookmark panel as a
fixed group above the user's own bookmarks ("A", "B", "Vers 2" ...), same jump
mechanism. Also render them, if alphaTab does not already: check
`notation.elements` for section markers.

### 5. Follow one part on a small screen

On a phone the system is taller than the screen. alphaTab scrolls so that the
current bar's system starts at the top, so a lower part is off screen at every
line break, and scrolling down by hand is undone at the next system.

Plan: a "Följ stämma" selector (default: none). When set, turn alphaTab's own
scrolling off (`player.scrollMode = Off`) and on `playerPositionChanged` scroll
the container to the chosen part's staff in the current system, using the
staff bounds from `api.renderer.boundsLookup`. Combined with item 2 (hide the
other parts) this also gives a one-staff "my part" view that fits any screen,
which may be the simpler answer for phones.

### 6. Respect the phone's status bar and notch (iPhone report, 2026-09-09) (done 2026-10-12, confirmed on iPhone)

On an iPhone the top of the sidebar is hidden behind the clock, Wi-Fi and
battery icons and the camera cut-out. Works otherwise.

Plan: add `viewport-fit=cover` to the viewport meta and pad the top of the
sidebar and the score container with `env(safe-area-inset-top)` (and the other
three insets for landscape and the home indicator). While at it, the page has
no viewport meta at all yet, which is probably why it renders at desktop scale
on phones; adding `width=device-width, initial-scale=1` is part of the same
change and should be checked together with item 5, since both are about the
phone layout.

Done: viewport meta with `viewport-fit=cover`, safe-area padding on the body,
and below 700px the sidebar stacks above the score (scrolls on its own, at most
40% of the height). Checked in a 390px frame in the browser; the notch padding
only shows on a real iPhone; confirmed there.

### 7. iPhone: no sound while the ring/silent switch is on silent (2026-09-12) (done 2026-10-12, confirmed on iPhone)

Reported by an iPhone user: with the side switch on silent the player is mute,
although media apps still play in that state. iOS treats Web Audio as
"ambient" sound, which the silent switch cuts, unless the page also plays
through an HTML media element, which puts the tab in "playback" mode.

Plan: on the first user gesture (the play button), start a looping, silent
`<audio>` element with `playsinline`, the technique the "unmute" library uses,
and keep it running while the page is open. Alternative if that is not enough:
route alphaTab's output through `MediaStreamAudioDestinationNode` into an
`<audio>` element. Needs testing on a real iPhone; the desktop cannot reproduce
it.

Done, iOS only: `navigator.audioSession.type = 'playback'` where Safari has the
Audio Session API (16.4+), and a silent looping `<audio>` (a half-second WAV
built in the page) started on the first tap or key press and restarted on any
later one if iOS paused it in the background. Checked in a desktop browser that
the clip decodes, starts from a click and loops; whether it beats the silent
switch could only be checked on an iPhone; confirmed there.

### 8. Patch alphaTab's note spelling locally (issue #2861) (2026-09-12) (superseded 2026-10-12)

Not needed any more: #2861 is fixed on alphaTab `develop` (PR #2931), so the
spelling comes with the next alpha, see "Remove the alphaTab workarounds" below.

Several users are distracted by the wrong enharmonic spelling: a repeated F#
in a flat key drawn as Gb with a flat, and the extra natural on the following
G. The tie case is already handled by prepare.py; the same-bar case cannot be
fixed from outside because the source deliberately omits the accidental.
Second report of item 6 (status bar / notch) came in the same round.

Plan: extend `patch_alphatab.py` with a second marked patch in the MusicXML
importer: when a `<note>` has no `<accidental>` element, derive the spelling
from `<alter>` (1 → ForceSharp, −1 → ForceFlat, 2/−2 → double, 0 → Default,
or ForceNatural when the key signature alters that letter). Whether a sign is
drawn is still decided by alphaTab's accidental helper, so no extra signs
should appear. First check whether the 1.9 alpha already fixed #2861; if it
did, backport that change instead of inventing one. Same anchor-once-or-abort
rule as the existing patch, and a fixture case in `test/make_fixture.py`
(F# quarter, F# quarter, G half in F major) to verify the rendering.

### 9. Keep the selected song across a refresh, and remember it between visits (2026-09-12) (done 2026-10-12)

A page refresh currently loads the first song in the library instead of the
one that was open. Users also want the player to open on the song they had
last time.

Plan: put the song in the URL hash (`#noter/Aktuellt/....mxl`) whenever a song
is selected, and read it at startup; that survives refresh and makes a song
linkable, so a link to a specific song can be shared in the choir's chat. For
"last time" store the same key in `localStorage` (the bookmarks already live
there; cookies are not needed since nothing is sent to the server) and use it
when the URL has no hash. If the stored song is no longer in the library, fall
back to the first current song. Order of precedence: URL hash, then stored
song, then first entry.

Done as planned. Changing songs uses `history.replaceState`, so the back button
does not step through songs; pasting a song link into an open tab switches to it.

## From the testers, second round (2026-11-05)

### 10. Collapse the controls to give the score more room (done 2026-11-05, confirmed on desktop, Android and iPhone)

Users want to fold the control panel away while reading or playing. On a phone
the sidebar takes up to 40% of the height above the score (item 6); on a desktop
it is a fixed 320px column.

Plan: a small toggle button that stays visible when the panel is collapsed
(top corner of the score area, inside the safe-area padding). It sets a class
on `body` that hides `#side`: on the desktop the grid becomes a single column,
on phones the row disappears. Play/pause and stop should still be reachable
when the panel is collapsed, so the button bar shows ▶/❚❚ next to the toggle
(space already works on keyboards, item 3). Remember the state in
`localStorage`, like the song (item 9). The score's width changes, so alphaTab
has to lay out again: call `api.render()` after the toggle (alphaTab may pick
up the resize on its own; check before adding the call).

Phone in landscape (tester comment, 2026-11-05): a phone held sideways is wider than
700px (about 844px on a recent iPhone), so it gets the desktop layout. The
320px sidebar then takes over a third of the width, and the screen is only about 390px high. Collapsing
has to work the same way there, and is most useful there. Consider making
"collapsed" the default when the screen is short (`max-height: 500px`) and the
user has not chosen a state, so that turning the phone gives the full width
to the score.

Built: a toolbar above the score (☰ panel toggle, ▶/❚❚, ■, zoom). Collapsed by
default on screens at most 500px high, unless the user has chosen. alphaTab
re-lays out by itself on the width change (ResizeObserver), so no render call.

### 11. Zoom out and in to see more bars at once, especially on phones (done 2026-11-05, confirmed on desktop, Android and iPhone)

The score is rendered at a fixed `display.scale` of 0.9 in `index.html`. On a
phone that gives one or two bars per system.

Plan: − / + buttons (and a reset to 100%) that change `api.settings.display.scale`
in steps, for example 0.5 to 1.5, then `api.updateSettings(); api.render()`.
Keep the value in `localStorage`. Use a lower default below 700px, for example
0.6, until the user picks a value. Re-rendering a long score takes a moment, so
apply the change a short time after the last click, not on every click. Pinch
zoom is the gesture phones expect; it can be added later by mapping a pinch on
`#main` to the same scale setting, but the buttons come first. The zoom
buttons belong in the button bar of item 10, so that they are still visible when the
panel is collapsed. Related to item 5: smaller notes also reduce the
need to follow a single part.

Built: − / % / + in the toolbar, steps 40–150%, also the + and - keys; clicking the
percentage returns to the default (90%, or 60% on screens at most 700px wide or 500px high)
and forgets the choice. Re-render 350 ms after the last click, then back to the
cursor. Pinch zoom not done.

### 12. Pinch zoom on the score (2026-11-05, waiting for tester input)

Follow-up to item 11. Today a pinch zooms the whole page (the browser's own zoom):
the toolbar grows too, the score does not reflow, and the user has to scroll
sideways. Users probably try this already, by habit, so a real pinch zoom would
replace something that behaves badly. First ask the testers whether they pinch;
if not, the buttons are enough and this item can wait.

Leaning (2026-11-05): leave it as it is. The browser's pinch zoom is
also useful as a magnifier: zoom in on one bar to read the text or the notes
closely, then zoom out again. The pinch zoom planned here would remove that. Decide when the
testers have answered.

Plan: `touch-action: pan-x pan-y` on `#main` only, so the browser no longer zooms
the score but the toolbar and the panel can still be zoomed. Two-finger
`touchstart`/`touchmove` on `#main` measures the finger distance and shows a live
CSS `transform: scale()` of the rendered score (origin at the pinch centre). On
`touchend` the factor is applied to the current zoom, snapped to the nearest step
in `zoomSteps`, and passed to `setZoom(v, true)`, so pinch and buttons share one
remembered value and one debounced re-render. Remember the bar under the pinch centre
before the re-render and scroll back to it afterwards: the systems reflow (bars move
between lines), so without this the user loses their place. Keep the scaled image
until `renderFinished` so the screen is never blank.

Risks: iOS Safari has its own pinch gestures (`gesturestart`/`gesturechange`); check
whether `touch-action` alone stops the page zoom there, otherwise also call
`preventDefault` on the gesture events. Test on a real iPhone and an older Android. Accessibility:
the score can then not be pinched past the largest step, so raise the top
step to 2.0 (and add it to the buttons) for users who need large notes.

## From Gabriel (2026-12-02)

### 13. Mark bars to loop on a phone (done 2026-12-02, confirmed on desktop and phone)

Marking a range of bars and looping it works with a mouse, but not on a phone:
alphaTab selects by dragging with the mouse, and on a touch screen a drag
scrolls the page while a tap only moves the cursor.

Built: a "Markera" button in the toolbar. Tap it ("Första takt?"), then the
first and the last bar ("Sista takt?"); whole bars are marked, and the same bar
twice loops one bar. Tapping the button again cancels. Works the same with a
mouse. The loop follows the marked range however it was made: marking, with
the button or by dragging, ticks "Loopa" (which also ticks "Spela utan repriser
och hopp"); clearing it with a click or tap on the notes unticks it. A loop of
the whole song, ticked by hand with nothing marked, survives a click that only
moves the cursor.

Two alphaTab 1.9 details found on the way:
- The playback range is kept in ticks when the next song loads, so the marking
  turned up somewhere odd in the next song. Changing song now clears it, and the
  loop with it.
- Besides the playback range, alphaTab remembers the last highlighted beats and
  draws them again after every render (zoom, next song). Setting
  `api.playbackRange` does not update that, so bars marked with the button are
  also passed to `api.highlightPlaybackRange`, and clearing passes one beat to
  itself, which draws nothing.

Known gap: one bar marked with the button that holds a single beat (a whole
note or a bar rest) loops but is not highlighted; alphaTab draws nothing for a
range from a beat to itself.

## Device reports

- Android phones: works (several testers).
- iPhone: works, including audio (first report 2026-09-09). Layout issue with
  the status bar and notch, see item 6 (reported twice). Silent switch muted
  the player, see item 7. Both fixed and confirmed on an iPhone.
- One Android tablet: playback "extremely choppy" while the same site is fine
  on a phone. Most likely the synthesizer starving in the audio thread on a
  slow device. Things to try, in order: raise `player.bufferTimeInMilliseconds`
  (default 500) and expose it as a setting; check whether that browser gets
  the AudioWorklet output or the ScriptProcessor fallback (alphaTab logs it at
  debug level); try the `.sf2` soundfont instead of `.sf3` in case ogg decoding
  competes for CPU at load; ask the tester for device model, Android version
  and browser, and whether other web audio sites stutter as well.

  2026-11-26, more reports of stutter on slow tablets and computers. Looked into
  it and added the opt-in lo-spec mode (checkbox "Enkelt läge", or `?lospec=1`
  in a link). Findings:
  - The synthesizer is not the problem. Rendering Biebl's Ave Maria (8 parts)
    offline takes about 2% of real time on a desktop, and the instruments differ
    by less than a factor of two, with choir and flute the cheapest and piano and
    strings the dearest. A simpler soundfont would gain very little. The sf3 is
    decoded when it is loaded, not while playing.
  - The weak point is the route the sound takes: synth worker -> page -> audio
    thread, one message per buffer in each direction. With the default
    `bufferTimeInMilliseconds: 500` the queue holds only 93-186 ms of sound (the
    setting counts interleaved stereo samples, and a refill is asked for at half).
    Any pause of the page longer than that is a dropout. Measured in headless
    Firefox with the page blocked on purpose: 200 ms every 500 ms loses 13% of
    the sound, 500 ms every 1.5 s loses 21%; in lo-spec mode neither loses any,
    nor do 800 ms pauses.
  - Lo-spec mode: buffer setting 3000 (0.75-1.5 s queued), no animated beat
    cursor, no note highlighting, page-turn scrolling, position reports 10 a
    second instead of 100.
  - The first version also ran the AudioContext at 22050 Hz to halve the
    synthesizer's work. That gave almost no sound at all (Gabriel, Brave): the
    synth's low-pass filter is unstable below 44.1 kHz, and nearly every buffer
    came out as NaN, at 32000 Hz as well. Removed the same day. The earlier
    tests had counted played frames without looking at what was in them.
  - Confirmed 2026-11-29: one of the users who reported the stutter, on an
    older tablet, says the problems are gone in lo-spec mode (link with
    `?lospec=1`). Device model and browser not recorded. Should it turn out not
    to be enough on some other device, the remaining suspects are the
    AudioWorklet itself (try `player.outputMode: 1`, the ScriptProcessor) and
    the drawing of the score (try `core.engine: 'html5'`).
  - Stutter on Gabriel's own laptop (Brave, Bluetooth earbuds) was mostly not
    the player: the GNOME Bluetooth settings window was open, which keeps the
    adapter scanning. Much better once it was closed. Worth asking about
    Bluetooth when someone reports choppy sound.

## To look at after the alphaTab 1.9.0 upgrade (2026-11-24)

Found while comparing all 276 scores (main library and thornblad) between
1.8.4 and 1.9.0. Nothing here blocks the upgrade.

Decided 2026-11-24: the score-specific items below are dealt with when the score
comes into "Aktuellt", not before.

- Sound and layout on a real phone: checked by Gabriel 2026-11-24, fine.
- Two scores fail in MuseScore's command-line export (exit 1320, both attempts)
  and are missing from the library: `Det är en ros utsprungen - Sköld.mscz` and
  `Tomorrow_shall_be_my_dancing_day v3.mscz`. Open them in MuseScore and re-save,
  or mark them `skip` in songs.json. Not known whether they were on the site before.
- Nu är det gott att leva: D.S. in bar 32, segno in bar 65 (after it). 1.9.0 plays
  1–100, then 1–32, jumps to 65–96 and 101–113; 1.8.4 jumped the first time
  (1–32, 65–113). Check that the new order is what the score means.
- Walk: "D.S. al Coda" in bar 33 but no To Coda mark (two coda signs, bars 24 and
  34), so after the jump it plays straight through, as before. Add the To Coda in
  MuseScore.
- Printed tempo differs from MuseScore's playback tempo, and the player now
  follows the playback tempo: Missa Papae Marcelli, Kyrie (♩ = 160 printed, plays
  180) and Önska dig en stilla natt v10 (60 printed, plays 70). Decide which is
  right and fix the tempo mark in MuseScore.
- O Magnum Mysterium (Lauridsen): a tempo of 76 in bar 19 was read by 1.8.4 and is
  not by 1.9.0 (start tempo 72 unchanged). Not checked against the score.
- Carol of the Bells: two tempo marks on top of each other in bar 1 (a hidden 144
  and the printed 160). Same as with 1.8.4 (Gabriel, 2026-11-24), so not caused by
  the upgrade; left as it is.
- Tell the testers: six scores with a dotted-quarter tempo played at two thirds
  of the speed until now (A babe is born, Of a Rose, Cry Out and Shout, Over Hill,
  Walk, Walk-Tenor flat), and 31 scores repeated their first ending.
- Report upstream if wanted: three voltas without play counts, measure-level
  `<sound tempo>`, short measures (see README, "Known alphaTab quirks").

## Older items, still open

- Instrument presets per part and soundfont selection (a better piano and
  choir sound than SONiVOX).
  Started 2026-11-29 on branch `generaluser-soundfont`, merged into main
  2026-12-01.
  - Soundfont: GeneralUser GS v2.0.3 (free licence, 32 MB), first as a trial
    behind `?sf=generaluser`, the default since 2026-12-01 (see below).
    Gabriel: "much nicer sound" (desktop). `trim_soundfont.py` cuts it down to
    ten instruments (piano, church organ, violin, choir aahs, voice oohs, oboe,
    English horn, bassoon, clarinet, flute) and the metronome click, and
    compresses it with Ogg Vorbis to 1.8 MB (`GeneralUser-GS-kor.sf3`).
    `vendor_alphatab.py` downloads the source to `vendor-src/` and builds it;
    that needs ffmpeg, which RADISH may not have.
  - Checked in headless Firefox through alphaTab's audio export: the trimmed
    sf2 gives the same samples as the full file for every kept instrument; the
    sf3 follows it closely (correlation 0.999 or better, oboe and bassoon the
    furthest off with the difference 29-30 dB down). Listen to the woodwinds
    before deciding; `--quality 7` gives a larger, closer file.
  - Every other General MIDI program plays as piano in the trimmed file,
    because alphaTab is silent for a program the soundfont lacks. The 321
    MuseScore files (Drive and urval-thornblad) use 17 more programs, most in
    one or a few scores (saxophones, strings, guitar, horn, ...). Add them with
    `--keep` when such a score comes into "Aktuellt". A percussion staff is
    silent: only the metronome key is left of the drum kit.
  - Level: GeneralUser GS plays 6-16 dB quieter than SONiVOX (median 10 dB over
    the 22 current scores), so the master volume is 2.5 (+8 dB) for it. That is
    as far as it goes before the loudest score (Jingle bells) clips; the
    quietest (Biebl, Gläns över sjö och strand, O radiant dawn) stay about 8 dB
    below SONiVOX. SONiVOX itself already clips in the loudest scores (peaks up
    to 1.1, 1.5 with piano). The raised volume was not measured, only derived
    from the levels; check by ear.
  - Instrument list is now "(som i filen)", Piano, Röst (oohs) and Träblås:
    woodwinds by register as in A babe is born (soprano oboe, alto and tenor
    clarinet, bass bassoon), read from the part name. Oohs and Träblås leave
    the accompaniment alone, Piano changes every part. "(som i filen)" restores
    the file's instruments, and the choice is reset when another score is
    loaded. Kör (aahs), Kyrkorgel, Flöjt and Stråkar are gone from the list.
    A choice per part is not done.
  - Still to do: listen on a phone and on one of the slow tablets (load time
    over the network and memory were only measured on a desktop, with the full
    file), try it together with lo-spec mode.
  - 2026-12-01: deployed, Gabriel listened ("works fine") and made GeneralUser
    GS the default. `?sf=sonivox` loads the old soundfont, as a way back if a
    tester's device struggles; deploy.py requires both files.
- Braille: page/line references, the page-turn mark, the syllable marking
  seen in Herr, wenn ich nur dich habe; waiting for Niklas's answers. See
  the BRF workflow notes.
- Remove the alphaTab workarounds as upstream issues #2858–#2862 get fixed.
  Done 2026-11-24 on branch `alphatab-1.9.0`: alphaTab 1.9.0 (released 31 Oct),
  unpatched; prepare.py's tie-accidental, jump and metronome steps removed;
  `fixJumps` kept (#2860), `fixEndingRepeats` added for three voltas (Biebl).
  All 22 Aktuellt scores compared against 1.8.4 for playback order, bar
  lengths and tempo. Still to do before deploy: look at the layout on a
  phone and listen. What follows is the earlier status.
  Status 2026-10-12: #2858, #2859, #2861, #2862 fixed on alphaTab `develop`
  (6–7 Oct); #2860 closed as won't fix, so `fixJumps` stays. No npm build has
  the fixes yet (newest is 1.9.0-alpha.1891 from 10 Aug; their nightly web
  publish is failing). Agreed: wait for the next alpha, then bump
  `patch_alphatab.py`, drop the patch, prepare.py steps 4–5 and the
  register-before-load ordering, and test D.C./D.S. songs.
- Ave Maria (Biebl), 2026-10-12: the trio's Bas (P3) has text only on its
  "Amen, Amen"; if the trio sings the words, they are missing in the MuseScore
  file. The choir's Bas 2 divides into chords in bars 11, 23 and 31; left as
  chords on purpose (playback is right, and an explode would add a third bass
  part that is identical for 45 of 48 bars). Parts are named by part id in
  songs.json, so the entry needs updating if staves are added or reordered.
- Snabbt jagar stormen våra år crashes SMB 25.5.5.1 (39 meter changes); find
  out which SMB version produced the May transcription.
- Deploy with a key as user gabriel instead of root on voldemort (authorized_keys,
  `deploy_dir` owned by gabriel, `deploy_host: voldemort`), so `deploy.py` never
  waits for a password. Agreed 2026-09-12, deferred.
- Scheduled sync: run `sync.py --only-current` (+ braille) and publish on a timer from an
  always-on host, voldemort or a VM next to it, not the laptop. On voldemort the deploy step
  becomes a local copy into /var/www/tkkspelare. Prerequisites: rclone with Drive access,
  MuseScore 4 AppImage headless, Python 3. Agreed 2026-09-14, deferred.
- sync.py leaves stale exports behind (2026-11-05). When a score leaves Aktuellt on
  Drive (moved or deleted), its `.mxl` and `.json` stay in `noter/`. library.json drops the
  entry, so the player does not list it, but deploy.py still uploads the file. Seen with
  Gläns över sjö och strand (Widén), removed by hand. Plan: at the end of a sync, delete
  files in the synced `noter/` folders that no entry in library.json produced (`.mxl` and
  its `.json` sidecar). With `--only-current`, touch only `noter/Aktuellt/`. Print each
  deleted file, as for exports.
- Drive sync stops without anyone noticing (2026-11-05). The rclone bisync on fritz
  (`sync-digitala-noter.timer`, `~/bin/sync-drive`) failed on every run from 4 Nov 20:07
  until 5 Nov 21:23 ("Bisync aborted. Must run --resync"). Cause: midi files in
  `4. Punktnoter` moved locally could not be deleted on Drive (owned by another
  account, 403). The local copy went stale and a deploy published the wrong songs. Fixed by
  pulling Drive one-way and running `--resync`. Plan, two parts: (1) `OnFailure=` on
  the service, running a small unit that shows a desktop notification (`notify-send`)
  and/or sends a mail, so the first failure is seen. (2) deploy.py refuses to
  sync/upload when the last successful bisync is older than about an hour (read the time
  of the last "Bisync successful" in `~/.local/state/rclone/sync-digitala-noter.log`),
  with `--stale-ok` to override. Only where that log exists (fritz); on RADISH the
  source is the Google Drive client and there is no bisync to check.
- Report two more alphaTab MusicXML bugs upstream (2026-11-24), as drafts 07 and 08 in
  `upstream-issues/` with four-bar repros, then file them. (1) `<sound tempo>` without
  a `<metronome>` is ignored: it becomes a beat automation (value run through
  `_interpolatePercent`) that is dropped, so a score with an invisible or text-only
  tempo mark plays at 120. Seen with Jul, jul, strålande jul, Marias vaggvisa and Biebl's
  Ave Maria. Workaround: `add_missing_metronome` in prepare.py. (2) A measure shorter
  than its time signature that is not the first bar (pickup after a repeat sign, split
  bar, short final bar) plays at full length with silence at the end unless it has
  `implicit="yes"`, which MuseScore does not write there. Seen with Biebl's Ave Maria
  bar 3 and Deck the hall 49–50. Workaround: `mark_short_measures` in prepare.py, which
  also makes alphaTab hide that bar's number. Check both against alphaTab `develop`
  first, and add the workarounds to the removal list above once fixed.

## Screen reader support (2026-12-02)

Planned, in three phases: make the controls usable with a screen reader, navigate
by bar without the score, and a text view with lyrics per bar.

Phase 1 done 2026-12-02 (not yet tested with a real screen reader, not deployed):
names for the symbol buttons, `aria-pressed` on the on/off buttons, mixer controls
named with their part, headings, status and mixer summary as live regions, the score
hidden from screen readers. Focus is no longer taken away after a click. This changes
item 3: space still plays after a mouse click or tap, but on a control reached with
the keyboard it does what it normally does there. The song list no longer loads a
score for every arrow key; with the keyboard it opens on Enter or when the list is
left.
