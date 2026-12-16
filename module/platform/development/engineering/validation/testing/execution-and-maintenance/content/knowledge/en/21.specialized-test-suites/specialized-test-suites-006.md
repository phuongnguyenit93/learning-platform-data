# Recording Device and Assistive Technology Configurations in Usability Testing

Usability testing results depend heavily on the context in which participants use the product. The same screen may be easy to operate on a laptop with a mouse yet hard to use one-handed on a phone; a form may render properly at 100% zoom yet clip at 200% zoom; a button may be visible yet fail to be announced with the right name or state by a screen reader. If a report merely states "tested on Chrome" or "tried with a screen reader," the development team struggles to reproduce issues and cannot tell which devices, browsers, or assistive technologies the results apply to.

**Recording device and assistive technology configurations** means structurally saving the environmental details that genuinely affect a test session: device type, operating system, browser, display dimensions, input methods, accessibility settings, assistive technologies, application version, data, and network conditions. The record must be detailed enough to reproduce issues while collecting only necessary information and protecting participant privacy.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, the test session configuration is part of test evidence. It helps distinguish product defects from environmental differences, compare results across sessions, select a sensible device matrix, and hand off reproducible defects. Recording must reflect the actual configuration used—including mid-session changes—rather than merely copying the planned configuration from the test plan.

## 1. Why record configuration?

Usability outcomes do not depend solely on code. They also depend on how content is rendered, how users interact, and how assistive tools interpret the interface.

Examples:

- A button sits outside the viewport on a small screen yet appears in full on a large screen.
- An on-screen keyboard covers input fields on a phone in portrait mode.
- A user zooming text to 200% causes a sticky toolbar to obscure content.
- A screen reader announces a button as "button" because its accessible name is missing, while sighted testers see a clear icon.
- Voice control cannot select a control because the visible label and accessible name do not match.
- Switch access requires too many focus steps to reach the primary action.
- The operating system's reduced-motion preference is ignored by the application.
- An embedded WebView in a mobile app handles focus or keyboards differently from a standalone browser.
- Slow networking leaves users unsure whether their action was submitted.

When configurations go unrecorded, investigation questions often remain unanswered: real device or emulator, which resolution, how much zoom, which screen reader version, which reading mode, physical keyboard or touch, which language and timezone, and which application build?

Recording configurations helps:

1. Reproduce observed conditions.
2. Compare two test sessions without confusing environmental differences with product changes.
3. Choose the right devices and assistive technologies to verify defects.
4. Define impact scope and conclusion boundaries.
5. Track changes in operating systems, browsers, and assistive technologies.
6. Create traceable evidence in reports and CI/CD.

There is no need to collect every property of a device. Record only information relevant to the behavior under test or important enough to reproduce the session.

## 2. Distinguishing planned configuration and observed configuration

Test plans usually describe target environments, such as "Android, Chrome, TalkBack." Yet the actual session may differ: the device runs a different Android version, Chrome updated, TalkBack has a newer version, or a verbosity setting changed.

Record two layers of information:

- **Planned configuration:** intended combination of device, browser, assistive technology, and settings.
- **Observed configuration:** what was actually used in the session, including versions, settings, and mid-session changes.

If a value cannot be determined, record `unknown` or `not_recorded` with a reason. Do not guess versions from device names or assume default settings. If a setting changes during the session, record the timestamp and reason so pre/post results are not conflated.

## 3. Information layers to record

A test session record can be organized into layers:

| Layer | Key information | Impact on results |
|---|---|---|
| Test session | Test ID, run ID, date/time, build, moderator | Links results to the exact run |
| Device | Device type, model or test device code, real/emulated | Performance, touch, hardware, and screen size |
| Operating system | Name, version, build, patch level if relevant | APIs, accessibility services, and system behavior |
| Display | Resolution, viewport, scale, orientation, zoom, text size | Layout, readability, and hit targets |
| Browser/runtime | Name, version, engine, WebView, or app version | Rendering, DOM, focus, and compatibility |
| Input | Touch, mouse, keyboard, switch, voice | How controls are navigated and activated |
| Assistive technology | Name, version, mode, language, and relevant settings | Speech output, focus, navigation, and semantics |
| System accessibility | Contrast, reduced motion, captions, magnification | How content and motion are presented |
| Locale/time | Language, region, timezone, format | Labels, dates/times, numbers, and localized content |
| Network | Connection type, latency/throttling, offline state | Response times and offline behavior |
| Data/role | Test persona, role, dataset, or fixture ID | Content, permissions, and initial state |
| Evidence | Screenshots, traces, notes, logs, and consent | Supports reproduction and analysis |

The level of detail depends on the objective. A text reflow test needs viewport, zoom, and text scaling; a screen reader test needs browser/OS/screen reader versions and modes; a voice control test needs recognition language, microphone permissions, and commands spoken.

## 4. Recording device information

For physical devices, record attributes that can affect interaction:

- Category: desktop, laptop, tablet, phone, kiosk, or specialized hardware.
- Manufacturer and model or internal test-device inventory code.
- Physical device, emulator, or simulator.
- Screen size and resolution as reported by the system.
- Orientation during testing: portrait, landscape, or auto-rotate state.
- Available input methods: touch, stylus, mouse, trackpad, keyboard, switch.
- Related hardware: external keyboard, braille display, headphones, or microphone.
- Battery/power state if performance or power-saving behavior is in scope.

Do not record serial numbers, IMEIs, MAC addresses, or personal hardware identifiers unless there is an approved operational reason. Use test device codes or aliases to link sessions to internal inventory.

### Physical devices, emulators, and simulators

Emulators/simulators are useful for quickly checking multiple screen sizes and versions, but they do not fully replicate real hardware, touch latency, keyboards, cameras, microphones, switches, or assistive technology behavior. When conclusions depend on hardware or real-world experience, verify on suitable physical devices.

Explicitly record the environment kind:

- physical: physical device.
- emulator: platform-level hardware/OS emulation.
- simulator: software-level OS or device behavior simulation.
- virtual_desktop: virtual machine or remote desktop.

Never report a simulator session as if verified on a physical device. In reports, state the limitations of simulated environments.

## 5. Recording operating system and version

Record the OS name, version, and build number when they affect behavior. For mobile, record Android/iOS version and relevant updates; for desktop, record Windows/macOS/Linux distribution and version. If using a virtual desktop or remote session, record that environment type too.

Differences that can affect usability:

- How the OS draws focus indicators and system dialogs.
- Accessibility APIs and accessibility services.
- How the on-screen keyboard appears, resizes viewports, or shifts content.
- Text scaling, display scaling, and high contrast.
- System gestures, back navigation, and switch access.
- Permission dialogs, notifications, and keyboard layouts.
- Focus management rules when switching apps or changing windows.

Record patch levels when defects show signs of depending on OS updates. There is no need to store exhaustive kernel or driver details if irrelevant to scope.

## 6. Recording display, viewport, and display scaling

Physical resolution is not the same as CSS viewport or usable app content area. Distinguish:

- **Physical resolution:** screen pixel dimensions per the OS.
- **Viewport size:** browser content area currently displayed, typically measured in CSS pixels.
- **Device pixel ratio (DPR):** ratio between CSS pixels and device pixels in the browser.
- **Display scaling:** UI magnification factor at the OS level.
- **Browser zoom:** browser zoom percentage.
- **Text scaling/font size:** font size or text scaling at OS/application level.
- **Orientation:** portrait or landscape.
- **Safe area/insets:** space occupied by notches, status bars, navigation bars, or system UI.

For example, two laptops with the same physical resolution can have different viewports due to display scaling, browser toolbars, or window dimensions. Writing "1920 x 1080" alone is insufficient to reproduce layout.

For responsive web, record viewport in CSS pixels and browser zoom. For mobile native, record logical points/dp if provided by tools, orientation, and text/display scaling. If exact measurements cannot be obtained, record observations or approximate values rather than presenting them as exact measurements.

## 7. Recording zoom, text size, and reflow

When testing readability and reflow, record these settings separately:

- Browser zoom, e.g., 100%, 200%, or 400%.
- OS text scaling.
- In-app font size if applicable.
- Device display size/display zoom.
- Viewport after zooming or after opening the on-screen keyboard.
- Content clipped, obscured, horizontally overflowing, or reordered.

Do not merge browser zoom and text scaling into one value. They affect layouts differently. A session at 200% browser zoom is not equivalent to 200% OS text size.

If testing reflow capability, record the specific route/content, viewport, zoom, orientation, and affected sticky/fixed elements. Save screenshots of the initial and failing states if recording is permitted.

## 8. Recording browser and runtime

For web apps, record:

- Full browser name and version.
- Rendering engine if needed to investigate compatibility.
- Operating system and version.
- Browser channel such as stable, beta, dev, or nightly.
- Viewport, zoom, and DPR.
- Clean profile versus a profile with extensions/cookies/cache.
- Extensions that may affect accessibility or content.
- Private/incognito mode if used.
- Embedded WebView or in-app browser if not a standalone browser.

For mobile apps, record app version/build, OS version, and runtime type. If content renders inside a WebView, record the WebView/provider version when possible. A focus bug in a WebView can differ from the full browser even with the same Chromium-family engine.

Avoid recording only the user-agent string. User-agent strings can be reduced or spoofed; record the name/version observed in browser settings or automation capabilities, alongside the actual environment.

## 9. Recording input methods and navigation

Usability depends on how participants interact. Record the actual inputs used:

- Single-finger or multi-finger touch.
- Mouse, trackpad, or stylus.
- Physical keyboard, keyboard layout, and navigation keys.
- Switch devices or switch access.
- Voice control/speech recognition.
- Screen reader gestures or shortcuts.
- Braille display and input/reading method.
- Remote control or specialized assistive hardware.

For keyboard-only tests, record focus order, how controls are entered/exited, visible focus state, keys used, and whether focus traps occur. For touch, record gestures, finger count, orientation, and touch targets. For switch access, record scan mode, number of focus steps, and confirmation actions if relevant.

Do not conclude "keyboard supported" merely because Tab works. Record reachability of controls, navigation order, activation keys, focus indicators, and how to exit components.

## 10. Recording screen readers

When testing with a screen reader, recording just the tool name is insufficient. Outcomes depend on the combination of screen reader, OS, browser/app, and user settings.

Information to record:

- Screen reader name and version.
- OS version/build.
- Browser/app and version.
- Speech synthesizer/language if relevant.
- Speech rate, verbosity, or punctuation level when they affect observations.
- Browse/virtual cursor mode, focus/forms mode, or equivalent navigation modes.
- Navigation method: Tab, headings, landmarks, rotor, touch exploration, or shortcuts.
- Braille display model/driver if used in the session.
- Add-ons or extensions that may alter output.

Examples of combinations encountered:

| Platform | Screen reader | Configuration to record |
|---|---|---|
| Windows desktop | NVDA or JAWS | Version, browser/version, speech/verbosity, browse/focus mode, relevant add-ons |
| macOS/iOS | VoiceOver | OS version, Safari/app, OS-tied VoiceOver version, relevant rotor and verbosity |
| Android | TalkBack | Android version, TalkBack version, browser/app, speech language, and touch exploration |
| Linux desktop | Orca | Distribution/version, desktop environment, browser, and speech backend |

Product names do not replace versions. Recording NVDA without its version makes comparing behavior across releases difficult. If screen reader versions are tightly tied to the OS and cannot be read separately, record the OS version and identification source.

### Recording output without losing context

When logging screen reader behavior, describe:

- Focused element and announced accessible role/name/state.
- Reading and navigation order.
- Content skipped, announced twice, or misread.
- Whether dynamic announcements fire and at the right time.
- Whether users can navigate back or switch regions.
- Reproduction steps: exact keys, gestures, or commands.

If using a speech viewer or output logger, record the name and version of that tool. A spoken transcript is helpful but does not replace observing live interaction, because focus, timing, and user actions also matter.

## 11. Recording magnifiers and accessibility display settings

For screen magnification, record:

- Magnification tool: OS built-in, app, or browser extension.
- Version if standalone software.
- Magnification level.
- Follow-focus, follow-pointer, or lens/full-screen mode.
- Magnified viewport position and movement method.
- Single or multi-monitor setup.
- Contrast, color inversion, or filter settings if active.

Some bugs occur only when focus moves outside the magnified area or when tooltips/overlays sit beneath a lens. Record the navigation steps that shift the magnified region, not just the zoom level.

For high contrast/forced colors, record OS and browser settings, active theme, and whether the app overrides colors. Do not infer from a default screenshot that the participant enabled high contrast; record from actual configuration.

## 12. Recording voice control and speech recognition

When testing voice control, record:

- Tool name and version.
- OS/browser/app version.
- Recognition language, dialect, or locale.
- Microphone and input device type if relevant.
- Microphone permission and privacy state.
- Command/control mode versus dictation mode.
- Actual spoken commands or safely coded notes in test logs.
- Recognition outcome, selected control, and UI response.

Do not record participant voices without explicit consent and proper storage procedures. Tester-spoken commands in a test environment can be logged, but never log personal details or private out-of-scope content.

Voice control can target elements via accessible name, visible text, or system-recognized labels. On failure, record the visible label, accessible name if inspectable, spoken command, and disambiguation choices displayed by the tool.

## 13. Recording switch access and alternative input devices

Switch access can use one or more switches to scan controls and trigger selections. Experience depends on scan mode, scan speed, focus grouping, navigation order, and switch configuration.

Record:

- Switch access tool or OS accessibility feature.
- OS version and tool version.
- Switch type, switch count, and connection method if relevant.
- Automatic/manual scanning, scan interval, and navigation groups.
- How select, hold, back, or exit actions work.
- Number of steps/scans to reach target controls.
- Focus order and visibility of the highlighted item.

Do not count presses alone. Record dwell times, order predictability, and whether users can backtrack after missing a control. If participants use personal equipment, collect only necessary technical details; do not ask for serial numbers or unrelated identifiers.

## 14. Recording captions, transcripts, and media controls

For audio/video content, record:

- Player and version or runtime.
- Captions/subtitles enabled or disabled.
- Caption language and source: authored, auto-generated, or live.
- Caption size, color, background, and position if user-configurable.
- Whether a transcript is available.
- Keyboard access and screen reader labels for media controls.
- Playback speed, audio descriptions, or language tracks if present.
- Mute/volume state and audio device when relevant.

Having captions does not guarantee they are synchronized or complete. Record timestamps, missing words/sentences, speaker identification, and meaningful non-speech sounds. If testing live captions, record language, network conditions, and observed latency.

## 15. Recording operating system accessibility settings

Certain OS settings alter application behavior. Select settings relevant to the test objective:

| Setting | What to record |
|---|---|
| Reduced motion | On/off; whether the app reduces animations |
| High contrast/forced colors | Theme, mode, and color override status |
| Text size/display scaling | System-reported value or level |
| Color filters/inversion | Filter type and active state |
| Captions/live captions | Language, display style, and active state |
| Sticky/Filter/Toggle Keys | Active features and relevant settings during keyboard tests |
| On-screen keyboard | Keyboard, layout, floating/docked, and viewport resizing |
| Touch accommodations | Hold duration, ignore repeat, or touch adjustments if relevant |
| Focus/keyboard navigation | Navigation settings and focus indicator options |
| Magnification | Tool, zoom level, and tracking mode |

There is no need to turn on every accessibility setting in every session. Select based on test objectives, record actual state, and do not alter participants' personal settings without consent.

## 16. Locale, language, and timezone

Locale changes text, dates, decimals, currency, keyboard order, and speech synthesis. Record:

- Application interface language.
- Browser or OS language if different.
- Region/locale.
- Device timezone and app-configured timezone.
- Date, time, number, and currency formats if relevant.
- Screen reader or voice recognition language/dialect.
- Keyboard layout and input method.

For example, the same timestamp can display as day-month-year or month-day-year; screen readers pronounce numbers or symbols differently across languages. Do not infer timezone from a participant's geographic location. Record the configured timezone in the session, such as `Asia/Ho_Chi_Minh`, if needed for reproduction.

## 17. Recording network and environmental conditions

Usability can degrade when applications respond slowly or lose connectivity. Record impactful conditions:

- Wi-Fi, Ethernet, cellular, or simulated environment.
- Latency/throttling profile if using network emulation tools.
- Online, offline, intermittent connection, or packet loss if in scope.
- Proxy/VPN or remote desktop if altering network paths.
- Backend/API environment and region if needed to reproduce.
- Test timestamp and app build/version.

If using DevTools or harness network throttling, record the profile name and configured parameters. Never put Wi-Fi passwords, VPN credentials, or sensitive internal addresses into general reports.

## 18. Recording application version, build, and feature flags

A device configuration is meaningful only when tied to the exact product version:

- Application version/build number.
- Commit SHA or release identifier if testing internal builds.
- API/backend version if changes can affect the UI.
- Relevant feature flags and experiment variants.
- Environment: local, test, staging, or production-like.
- Dataset/fixture version and initial state.
- User role/permissions of the test account.

Never record secrets or tokens to identify environments. Use aliases, resource IDs, or environment names. If a feature flag changes mid-session, record the timestamp and before/after values.

## 19. Structure of a test session configuration record

A record should have a stable schema for searching and comparison. The YAML example below illustrates metadata for a web usability session using keyboard and screen reader:

~~~yaml
session:
  run_id: usability-2026-042
  test_case_id: UI-A11Y-014
  started_at: "2026-12-11T09:00:00+07:00"
  environment: staging
  app_version: "4.8.2-test.17"
  commit: "a1b2c3d4"

device:
  kind: physical
  category: laptop
  model_alias: qa-laptop-07
  os: Windows
  os_version: "11"
  os_build: "recorded-build"

display:
  resolution_px: "1920x1080"
  viewport_css_px: "1280x720"
  device_pixel_ratio: 1.5
  browser_zoom_percent: 100
  text_scale: "default"
  orientation: landscape

browser:
  name: Firefox
  version: "recorded-version"
  channel: stable
  profile: clean-test-profile

input:
  primary: keyboard
  additional: [mouse]
  keyboard_layout: en-US

assistive_technology:
  type: screen_reader
  name: NVDA
  version: "recorded-version"
  language: en
  navigation_mode: browse
  speech_rate: "participant-preference"

accessibility_settings:
  reduced_motion: false
  high_contrast: false
  magnification: "off"

locale:
  app_language: en
  region: US
  timezone: America/New_York

network:
  profile: standard-test-network
  throttling: none

evidence:
  notes_id: notes-014
  screenshot_ids: [shot-01, shot-02]
  trace_id: trace-014
  consent_recorded: true
~~~

Values in the example illustrate structure, not mandatory settings. Replace them with values observed during the session. Never use real participant data in examples or commit records with personal data to public repositories.

### Required and optional fields

A practical schema should distinguish:

- **Required:** session/run ID, test case, app build, device or environment, OS, browser/app runtime, primary input, assistive technology if any, date/time, and result.
- **Conditional:** screen reader settings when testing screen readers; zoom/viewport when testing reflow; microphone when testing voice control; network profile when testing latency.
- **Optional:** hardware model, DPR, patch level, or add-ons when they do not affect the objective.
- **Unknown/not recorded:** values that cannot be determined; include a reason if they impact reproducibility.

Do not mark a field as `false` when its state is unknown. `false`, `unknown`, and `not_applicable` are distinct values.

## 20. Logging configuration changes during the session

Participants may change zoom, orientation, text size, screen reader mode, or input device while performing tasks. Such changes can be part of realistic behavior and should not be treated as deviations to discard.

Keep a short event log:

| Timestamp | Change | Reason | Impact/observation |
|---|---|---|---|
| 09:12 | Zoom 100% → 200% | Participant needed larger text to read | Menu began covering heading |
| 09:18 | Switched portrait → landscape | Data table was hard to read | Last column appeared |
| 09:24 | Enabled screen reader browse mode | Navigating by headings | Heading level 2 was skipped |

The example illustrates how to log events. In actual sessions, record relative timestamps or timestamps per study protocol. Never alter configurations mid-session to "make the test pass" without logging the change; if testing an alternative variant, create a separate segment or test condition.

## 21. Selecting a device and assistive technology matrix

You cannot test every combination of device, OS, browser, and assistive technology. Select based on risk, usage frequency, support data, and target user groups.

Steps:

1. List platforms and assistive technologies the product claims to support.
2. Gather aggregated usage data if available and permitted.
3. Identify critical flows: login, search, checkout, content creation, account management.
4. Identify accessibility and usability risks for each flow.
5. Select combinations with high usage, high risk, or significant technical differences.
6. Add physical devices for behaviors that cannot be reliably simulated.
7. Document untested gaps and coverage limitations.

Pairwise testing can reduce combination counts, but do not apply it mechanically to high-interaction-risk screen reader/browser/OS triples. Specific technology pairings exhibit unique behaviors requiring direct testing.

### Sample selection matrix example

| Test group | Device/runtime | Assistive technology or config | Objective |
|---|---|---|---|
| Desktop keyboard | Windows + stable browser | Keyboard-only, 200% zoom | Focus order, visible focus, reflow |
| Desktop screen reader | Windows + supported browser | NVDA or JAWS | Name/role/state, headings, landmarks, forms |
| Apple platform | macOS/iOS + Safari | VoiceOver | Rotor, touch/keyboard navigation, announcements |
| Android mobile | Physical Android device | TalkBack, text scaling | Touch exploration, focus, keyboard, responsive layout |
| Magnification | Desktop or physical mobile | OS magnifier, high contrast | Reflow, focus tracking, content visibility |
| Voice/switch | Suitable device | Voice control or switch access | Control names, scan order, alternative actions |

The matrix must reflect what the product actually supports. Never mark an untested combination as passed just because a similar combination worked well.

## 22. Establishing baselines and controlling changes

For regression, a managed baseline is needed:

- Standard device and configuration for each test case.
- Verified OS/browser/assistive technology versions.
- Tested app build or commit.
- Dataset/role/feature flags.
- Setup and reset steps.
- Expected behaviors and observation criteria.

When upgrading browsers, OS, or screen readers, establish a new baseline after evaluation. Never silently change versions within a test run and compare results as if the environment stayed unchanged.

For shared test devices, record inventory aliases and before/after states. Reset profiles and test data per procedure; do not reset participants' personal settings. If settings cannot be accurately restored, flag the device for inspection before reuse.

## 23. Procedure for running a usability session with configuration logging

### Before the session

1. Define test objectives, tasks, and observation criteria.
2. Select the device/runtime/assistive technology combination.
3. Confirm physical device versus simulated environment.
4. Record versions, viewport, zoom, input, and accessibility settings.
5. Verify app build, backend environment, role, and test data.
6. Check audio/video recording tools and consent.
7. Assign session ID and prepare evidence storage with proper access controls.

### During the session

1. Record the actual configuration before starting tasks.
2. Log actions, timestamps, and observed outcomes.
3. Log device/setting changes immediately as they happen.
4. Separate participant quotes, moderator observations, and tester inferences.
5. Collect evidence per consent and data protection rules.
6. Do not silently change settings to bypass issues.

### After the session

1. Check metadata completeness and alignment with artifacts.
2. Mark fields `unknown`/`not applicable` if needed.
3. Link findings to session ID and actual configuration.
4. Redact sensitive data before sharing.
5. Store artifacts per retention policy.
6. Reset the test environment and verify device readiness for the next session.

## 24. Recording observations and evidence

A good finding links behavior to configuration:

~~~text
Finding ID: UX-214
Session: usability-2026-042
Task: Submit the profile form
Observed configuration:
  Device: qa-laptop-07 (physical)
  OS: Windows 11, recorded build
  Browser: Firefox, recorded version
  Assistive technology: NVDA, recorded version
  Navigation: keyboard + browse mode
Observed behavior:
  After submit, focus remains on the submit button.
  The success message is visible but is not announced.
Expected behavior:
  Completion status is programmatically exposed and announced.
Evidence:
  trace-014, screenshot-02, notes-014
~~~

This is a structural example. Describe actual and expected separately; avoid concluding "screen reader bug" before retesting on a supported combination and inspecting the accessible tree/announcements. Clearly document reproduction steps and starting point.

Screenshots help with layouts, focus indicators, and clipping, yet cannot capture speech output or switch behavior on their own. For those tests, add notes, authorized speech transcripts, event logs, or video/audio when valid consent exists.

## 25. Distinguishing usability observation and accessibility conformance

Usability testing observes whether users can complete tasks, understand content, and navigate effectively in real contexts. Accessibility testing verifies accessibility support, semantics, and conformance criteria against standards or product requirements.

These two test types complement rather than replace each other:

- A participant completing a task does not prove the product meets all accessibility criteria.
- An automated accessibility scan does not prove the experience with a screen reader or switch access is usable.
- A single screen reader session does not represent every screen reader/browser/OS.
- A defect can be both an accessibility failure and a usability problem; reports should clarify impact and evidence.

When reporting, state the criteria or requirements under test, the technology combination, actual observations, and conclusion scope. Do not generalize results from one device to all platforms.

## 26. Recording configuration for automated and manual tests

### Automated tests

Automation can capture some metadata directly:

- Browser name/version and capabilities.
- Viewport, DPR, and device emulation profile.
- OS/runner image.
- App build, test ID, and run ID.
- Network throttling or locale configured in the harness.

However, automation does not necessarily reflect real devices or actual assistive technologies. For example, browser automation can emulate a mobile viewport without replacing TalkBack on a physical Android device.

Record metadata provenance:

- observed: read from the running device or runtime.
- configured: set in the test harness.
- reported: provided by the moderator or participant.
- unknown: could not be determined.

This avoids confusing emulated settings with values observed from the system.

### Manual tests

For manual tests, use a consistent form/worksheet for moderators to record versions and settings before tasks. If participants use personal devices, you may ask them to read version info or select setting levels from UI menus, without asking for unnecessary device identifiers.

Do not rely solely on memory after the session. Record immediately at the start and whenever configurations change.

## 27. Controlled automatic metadata collection

Automation can collect metadata to aid reproduction while avoiding excessive fingerprinting. Capture only information needed for testing:

- Browser automation capabilities.
- Viewport and DPR.
- Configured locale/timezone.
- OS/runner image and app build.
- Feature flags and test data identifiers.

Do not collect full font lists, device inventories, personal IPs, serials, MACs, browser histories, or participants' extension lists without clear justification and basis. Metadata must be scoped, purposeful, and governed by defined retention and access controls.

If using metadata collection scripts, record the source and capture time. Do not let scripts alter device settings before capturing snapshots.

## 28. Privacy and consent when recording sessions

Usability sessions can capture voices, faces, account details, typed inputs, private content, or indicators of a participant's accessibility needs. Such data must be handled carefully.

Principles:

- Explain beforehand the recording purpose, data types, and who has access.
- Obtain proper consent before recording audio, video, or saving identifiable outputs.
- Let participants know how to stop recording or decline recorded segments.
- Use participant IDs instead of real names in test notes.
- Redact emails, phone numbers, addresses, tokens, and private content in screenshots.
- Collect only device metadata relevant to testing.
- Store artifacts in access-controlled locations with defined retention limits.
- Delete or anonymize data once retention purposes expire per policy.

Never commit raw audio, video, transcripts, or screenshots with personal info into source repositories. Do not record health details or inferences about participants unless necessary and authorized.

## 29. Managing artifacts and traceability

Each artifact should link to session/test/run IDs with minimum metadata:

- Artifact ID and file type.
- Session ID, test ID, run ID, attempt ID.
- Creation timestamp and timezone.
- Relevant device/tool configuration.
- Build/commit and environment.
- Creator user or service.
- Consent/retention classification if participant data is present.
- Hash/digest if integrity verification is needed.

Name artifacts structurally without PII:

~~~text
<run-id>/<session-id>/<artifact-type>/<artifact-id>

Example:
usability-2026-042/session-014/trace/trace-014.zip
usability-2026-042/session-014/screenshot/shot-02.png
~~~

Do not store artifacts in public folders or shared caches if they may hold sensitive data. When sharing defects with developers, create redacted copies while retaining originals in controlled storage per retention policy.

## 30. Reproducing defects from configuration records

When receiving a usability/accessibility defect, investigators should reproduce in order:

1. Retrieve session ID, test ID, build, and finding.
2. Verify app build/commit and test data.
3. Prepare the recorded device type or simulated environment.
4. Install matching OS/browser/runtime versions if still supported.
5. Configure viewport, zoom, orientation, locale, and input.
6. Install and configure assistive technology at the exact version/mode if needed.
7. Use the same role, data, and feature flags.
8. Repeat reproduction steps and collect fresh evidence.
9. If unable to reproduce, vary one factor at a time to isolate differences.

Do not update browser, OS, screen reader, and build simultaneously and conclude the defect is gone. Changing variables one at a time in a controlled way pinpoints the condition causing the difference.

If an older device or version is no longer available, document the substitute environment and limitations. "Not reproducible on new configuration" does not automatically invalidate a finding on the older configuration.

## 31. Analyzing discrepancies between two sessions

When two sessions yield different outcomes, compare configurations by group:

| Group | Comparison questions |
|---|---|
| Build/data | Same commit, feature flags, role, and dataset? |
| Device/OS | Physical device or emulator? Did OS/build differ? |
| Display | Same viewport, zoom, DPR, orientation, and text scale? |
| Browser/runtime | Different browser/WebView version, profile, or extensions? |
| Assistive technology | Same tool, version, language, mode, and verbosity? |
| Input | Did keyboard, touch, mouse, switch, or voice change? |
| Locale/time | Different language, region, timezone, or keyboard layout? |
| Network | Different latency, offline state, proxy, or backend region? |
| Procedure | Same test steps, action sequence, and initial state? |

Tag each difference as likely impactful, unlikely impactful, or unclear. If multiple factors changed together, run a controlled comparison session rather than guessing root cause immediately.

## 32. Version drift and update schedules

OS, browsers, and assistive technologies update independently. A once-stable combination can change after an update; an older combination may lose vendor support.

Managing drift:

- Record actual versions in every session.
- Maintain a list of supported combinations and last verified dates.
- Track OS/browser/assistive technology update schedules.
- Run smoke tests on standard combinations after version bumps.
- Establish a new baseline after evaluating results.
- Do not auto-update browsers/drivers mid-run when reproducibility is required.
- Store commit/build and version metadata alongside results.
- Explicitly note combinations that are end-of-support or no longer reproducible.

For shared physical devices, prevent auto-updates mid-session or between steps within the same test campaign. If an update is mandatory, create a change record and mark before/after versions.

## 33. Troubleshooting missing or inaccurate metadata

| Symptom | Metadata to inspect | Action |
|---|---|---|
| Layout not reproducible | Viewport, zoom, DPR, display scale, orientation | Re-measure viewport and display settings |
| Screen reader announces differently | OS, browser, screen reader version, mode, language | Verify exact combination and settings |
| Focus differs across devices | Browser/runtime, keyboard mode, app build | Inspect DOM/accessibility tree and focus order |
| Voice command unrecognized | Language/dialect, microphone permission, input device | Log command, permission, and input hardware |
| Captions mismatch content | Player, track, language, source/version | Verify exact media asset and caption track |
| Automated test passes, manual fails | Emulation vs physical device, assistive technology | Test on physical device with real assistive tool |
| Defect appears only when zoomed | Zoom level, text scale, viewport | Isolate each setting and reproduce |
| Results differ after update | Version drift, patch/build | Restore old baseline or record new baseline |
| Session configuration unknown | Metadata source and worksheet | Mark unknown; never guess; add capture step next time |

Do not fill blanks with assumed default values. A record honestly marked `unknown` is more useful than a seemingly complete yet wrong configuration.

## 34. Anti-patterns to avoid

- **Recording only browser name:** missing version, OS, viewport, and runtime.
- **Recording planned instead of observed configuration:** misses version drift and mid-session changes.
- **Conflating resolution, viewport, and zoom:** breaks layout reproduction conditions.
- **Writing generic "screen reader":** fails to identify tool, version, and mode.
- **Treating emulators as real devices:** misses real hardware and input behaviors.
- **Omitting language/locale:** complicates reproducing speech, dates/times, and localized text.
- **Changing settings mid-session unlogged:** mixes multiple conditions inside one finding.
- **Collecting unnecessary fingerprints:** increases privacy risk without improving results.
- **Recording audio/video without proper consent:** creates participant data risks.
- **Using screenshots as sole evidence:** misses speech, focus sequence, timing, and switch scans.
- **Generalizing from one combination:** overstates conclusions beyond actual coverage.
- **Auto-updating during campaigns:** makes sessions non-comparable.
- **Failing to link artifacts to session/build:** loses traceability.
- **Omitting unknown markers:** leads to wrong guesses when investigating defects.

## 35. Configuration recording checklist

**Session and product**

- [ ] Session ID, run/test ID, timestamp, and moderator or generating service recorded.
- [ ] App version/build, commit, environment, role, and test data recorded.
- [ ] Planned configuration distinguished from observed configuration.

**Device and runtime**

- [ ] Device category, alias, and physical/emulator/simulator recorded.
- [ ] OS version/build recorded when relevant.
- [ ] Browser/app/WebView version recorded.
- [ ] Viewport, resolution, DPR, zoom, text scale, and orientation recorded as needed.
- [ ] Input methods and related assistive hardware recorded.

**Assistive technology and settings**

- [ ] Name/version of screen reader, magnifier, voice control, or switch access recorded.
- [ ] Language, mode, verbosity, speech rate, or scan settings recorded when affecting results.
- [ ] High contrast, reduced motion, captions, text scaling, and relevant accessibility settings recorded.
- [ ] Locale, region, timezone, and keyboard layout recorded when needed.
- [ ] Network profile and offline/throttling conditions recorded if in scope.

**Evidence and privacy**

- [ ] Findings linked to session, build, and actual configuration.
- [ ] Configuration changes logged with timestamps.
- [ ] Screenshots/traces/notes saved matching the test method.
- [ ] Consent obtained before recording audio/video or storing identifiable data.
- [ ] Secrets and personal data redacted; access controls and retention applied.
- [ ] Unknown/not applicable marked explicitly instead of guessing.

Recording device and assistive technology configurations gives usability testing clear context, reproducibility, and comparability. Save attributes that genuinely affect tasks, separate planned from observed configurations, log versions and mid-session changes, and link findings to builds and artifacts. Combining a purposeful device matrix with consent, redaction, and retention rules lets teams investigate defects accurately while respecting participant privacy.
