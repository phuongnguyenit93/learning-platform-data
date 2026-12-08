# Selecting a Matrix for Web or Mobile Products Across Diverse Usage Environments

## 1. Why do web and mobile products need a test matrix?

A web or mobile product may be used across many devices, operating systems, browsers, screen sizes, app versions, network types, languages, timezones, user roles, and service configurations. Each combination produces distinct operating conditions. A flow that works smoothly on a desktop Chrome browser over stable Wi-Fi can fail on Safari, small screens, older hardware, flaky networks, or when an app resumes from background.

Testing every permutation is infeasible. With 5 browsers, 6 OS/versions, 8 device sizes, 3 network profiles, 4 languages, and 3 user roles, theoretical combinations already reach 8,640 before accounting for other factors. Exhaustive matrices routinely exceed available time, device inventory, environments, and budget.

A **test matrix** is a structured way to describe usage environment dimensions, values within each dimension, selected combinations, rationale for selection, and required evidence. A matrix clarifies:

- Under which conditions real users run the product.
- Which combinations require mandatory testing versus sampling.
- Which risks each combination covers.
- Whether tests run on real devices, simulators, emulators, or virtualized environments.
- When platform changes or usage shifts require re-running the matrix.
- What remains untested and what residual risks exist.

Within **VALIDATION_TESTING_STRATEGY**, a matrix for web or mobile products must reflect both product architecture and real-world usage conditions. The aim is selecting a high-value defect-finding combination set that stays maintainable and traceable, rather than compiling an aimless list of devices.

## 2. Distinguishing environment types and matrix dimensions

The word “environment” can refer to multiple distinct concepts. Before building a matrix, separate them:

| Concept | Meaning | Examples |
|---|---|---|
| Deployment environment | Where service versions are deployed | Development, staging, production |
| Client platform | Platform running the UI or client app | Web browser, Android, iOS |
| Device profile | Hardware/device characteristics | Small-screen phone, tablet, laptop |
| Runtime version | Platform or runtime release | Android 15, iOS 18, browser version |
| Network profile | Connectivity conditions | Stable Wi-Fi, weak 4G, high latency, offline |
| User context | Roles, permissions, and user states | Guest, member, admin, locked account |
| Data/locale context | Language, timezone, formats, and data | Vietnamese, UTC+7 timezone, decimals |
| Service/dependency version | Backend or integrated service version | API v2, payment sandbox, identity provider |

A test can run against staging while needing multiple client platforms and network profiles. Conversely, the same device can point at multiple deployment environments. Never collapse these dimensions into one generic “environment” field, or isolating defect scope and root causes becomes difficult.

### 2.1. Common dimensions for web products

- Browsers and versions: Chrome, Edge, Firefox, Safari.
- Browser engines: Chromium/Blink, WebKit, Gecko.
- Operating systems: Windows, macOS, Linux, ChromeOS.
- Form factors/devices: desktop, laptop, tablet, phone.
- Viewports: width/height, pixel density, and zoom.
- Input methods: mouse, keyboard, touch, stylus.
- Accessibility: screen readers, keyboard-only, high contrast, reduced motion.
- Languages, locales, timezones, and regional formats.
- Networks: latency, bandwidth, packet loss, offline.
- User states: guest, logged in, varied roles, expired session.
- Backend/API versions, feature flags, and tenant configs.

### 2.2. Common dimensions for mobile products

- Platforms and versions: Android/iOS and supported OS versions.
- Devices and OEMs: model, chipset, memory, screen size.
- Form factors: phone, tablet, foldable, dual-screen devices.
- CPU architectures and hardware capabilities: camera, GPS, biometrics, NFC.
- App versions, build variants, and install/upgrade state.
- Permissions: granted, denied, permanently denied, limited access.
- Lifecycle: foreground, background, process killed, resume.
- Networks: Wi-Fi, cellular, roaming, network switching, offline.
- Battery saver, low memory, storage pressure, and thermal state.
- Locales, timezones, font scale, orientation, and accessibility settings.
- Push notifications, deep links, app links, and OS integrations.

### 2.3. Shared dimensions

Several dimensions affect both web and mobile:

- User roles and permissions.
- Tenants, subscriptions, account states, and feature flags.
- Backend/API versions and dependency states.
- Datasets, boundary data, and historical data.
- Languages, timezones, date/currency formatting.
- Network latency, timeouts, retries, and disconnects.
- Payment, identity, analytics, or notification integrations.
- Security posture, sessions, tokens, and trusted devices.

Not every dimension must multiply against every other. Include a dimension in the matrix only if it can alter behavior, compatibility, or risk requiring confirmation.

## 3. Defining objectives and support scope

### 3.1. Starting from the product support policy

The matrix must rest on the platform scope the product commits to support. Gather:

- List of supported browser/OS/device versions.
- Minimum and recommended versions.
- Support window following new platform releases.
- Deprecated or unsupported devices/browsers.
- Contractual, legal, accessibility, and security requirements.
- Critical journeys and target user segments.

Never infer support scope solely from whatever hardware sits in the lab. An unpurchased device may hold large user share, while a lab device might already be outside support policy.

### 3.2. Distinguishing supported, compatible, and best-effort

Classify platforms as:

- **Supported:** officially backed platforms requiring test evidence per policy.
- **Compatible:** expected to work, potentially verified with a narrower suite or lower priority.
- **Best-effort:** not fully guaranteed; issues addressed by capacity and impact.
- **Unsupported:** outside support scope; communicate clearly and never extrapolate test results from other platforms to claim compatibility.

Publish these labels consistently across product docs and support policies. Never use “best-effort” to bypass security, safety, or contractual obligations.

### 3.3. Identifying critical journeys and risks

Select journeys to protect, such as:

- Registration, login, multi-factor auth, and account recovery.
- Search, content viewing, and data filtering.
- Order placement, payment, refunds, or scheduling.
- File upload/download and data sync.
- Receiving push notifications, emails, or deep links.
- Privileged actions or accessing sensitive data.
- Recovery from network loss, app kill, or session expiration.

A matrix listing devices without linking to journeys and risks is hard to prioritize. For example, biometrics need testing on capable hardware; camera uploads need testing across permissions, formats, and lifecycles; payments need testing across both client UI and backend state.

## 4. Defining matrix dimensions and values

### 4.1. Creating a controlled dimension list

For each dimension, document:

- Name and definition.
- Supported values.
- Data source or policy governing values.
- Mandatory, common, boundary, and rare values.
- Relationships or constraints with other dimensions.
- Owner responsible for updates as platforms evolve.

For instance, the “browser” dimension should capture major version, engine, and host OS rather than just “Chrome.” The “screen” dimension should use viewport dimensions and pixel density where layout is impacted, rather than device marketing names alone.

### 4.2. Avoiding overlapping or ambiguous values

Do not mix items like “mobile,” “phone,” and “small screen” inside one dimension when they describe separate concepts. Separate form factor, viewport, and device. Standardize version notation so entries can be filtered and compared.

### 4.3. Recording real-world constraints

Not every combination is valid:

- Safari runs only on corresponding Apple platforms.
- Certain hardware APIs exist only on specific devices.
- Permission states differ between Android and iOS.
- An app build may enforce a minimum OS version.
- Older browsers may lack support for newer web APIs.
- Certain features activate only for specific tenants or subscriptions.

Document constraints to avoid wasting runs on impossible pairs, and re-verify constraints whenever platforms or policies change.

## 5. Selecting combinations by risk

### 5.1. Avoid mechanical Cartesian products

Multiplying every value across every dimension explodes combination counts. Many pairs are invalid or yield redundant evidence. Select combinations using:

- Real user share or traffic distribution.
- Critical journeys and functions.
- Failure severity.
- Code and dependency churn.
- Defect history by browser/device/version.
- Technical divergence across platforms.
- Security, accessibility, and compliance needs.
- Execution cost and feasibility.

### 5.2. Priority tiers

A practical model divides combinations into:

| Tier | Selection criteria | Testing approach |
|---|---|---|
| P0 – Mandatory | Dominant user platforms, core journeys, contractual mandates, or high risk | Run full smoke and critical regression per needed release |
| P1 – Important | Supported platforms, sizable user cohorts, or notable runtime differences | Run targeted regression and related journeys |
| P2 – Extended | Less common yet supported platforms or specialized risks | Run on schedule, before major releases, or on related changes |
| P3 – Exploratory | Emerging platforms, preview releases, or low-data configs | Exploratory/compatibility checks with explicit support status |

P0–P3 are illustrative. Organizations should establish concrete criteria grounded in usage data and policy. A low-volume platform can still be P0 if serving users with legal or mission-critical needs.

### 5.3. Covering boundary values

Beyond common combinations, include boundary conditions:

- Minimum supported OS/browser versions.
- Smallest and largest supported screen sizes.
- Large font scales, high zoom, and orientation switches.
- Slow networks, packet loss, timeouts, and offline mode.
- Low-memory devices or near-full storage.
- Denied or partially granted permissions.
- Expired sessions, token refreshes, and clock skew.
- Locales with distinct date, number, and currency formats.

Defects cluster around version boundaries and resource pressure, so do not test solely on the latest flagship hardware.

## 6. Techniques for reducing combinations

### 6.1. Pairwise testing

Pairwise testing chooses combinations so every pair of values between any two dimensions appears at least once within declared constraints. This works because many bugs arise from two-way interactions—such as browser × OS, permission × lifecycle, or network × app version.

Pairwise does not guarantee finding all bugs. Defects triggered by three-way interactions, hardware quirks, or mandatory compliance combinations still need explicit tests.

### 6.2. T-way testing

For high-risk areas, apply 3-way or higher interaction coverage across targeted dimensions. For instance, a bug might occur only when a new iOS version, background resume, and Wi-Fi-to-cellular switch coincide—a triple pairwise might skip.

Higher t-way coverage is unnecessary across the whole matrix; apply it selectively where risk justifies it.

### 6.3. Equivalence partitioning and representative selection

Group values with equivalent behavior and pick representatives. For example, viewports falling within the same layout breakpoint, or browser versions sharing an engine and API baseline. Pick representatives based on technical divergence and usage data.

Do not lump versions together simply by adjacent numbers. If an engine, permission model, or rendering behavior changed, split the group.

### 6.4. Risk-based combinations

Prioritize combinations exhibiting:

- Critical journeys and high user exposure.
- Major technical differences.
- History of defects or incidents.
- Multi-dimensional interactions.
- Low detectability in production.
- Severe impact if bugs escape.

### 6.5. Preserving mandatory combinations

Matrix-generation algorithms like pairwise must never drop combinations required by policy, contracts, security, or support commitments. Seed these mandatory entries as fixed rows, then generate remaining pairs around them.

## 7. Example matrix for a web product

Suppose a web product serves desktop and mobile browser users. Selected dimensions:

| Dimension | Example values | Rationale |
|---|---|---|
| Browser | Chrome, Edge, Firefox, Safari | Engine and behavior differences |
| OS | Windows, macOS, Android, iOS | Runtime and host API differences |
| Viewport | Desktop wide, laptop, tablet, phone narrow | Responsive layout |
| Input | Mouse/keyboard, touch, keyboard-only | Interaction and accessibility |
| Locale | vi-VN, en-US, ar-SA | Content, formatting, and RTL |
| Network | Stable, high latency, intermittent | Timeouts and asset loading |
| User role | Guest, member, admin | Permissions and functional flows |

### 7.1. Illustrative representative set

| Case | Browser/OS | Viewport/input | Locale/network | Role | Focus |
|---|---|---|---|---|---|
| WEB-01 | Chrome/Windows | Desktop wide, mouse+keyboard | vi-VN/stable | Member | Main flow and baseline |
| WEB-02 | Edge/Windows | Laptop, keyboard-only | en-US/stable | Admin | Permissions and accessibility |
| WEB-03 | Firefox/Windows | Laptop, mouse+keyboard | vi-VN/high latency | Guest | Rendering and slow loads |
| WEB-04 | Safari/macOS | Desktop wide, keyboard | en-US/stable | Member | WebKit compatibility |
| WEB-05 | Safari/iOS | Phone narrow, touch | vi-VN/intermittent | Member | Responsive UI and sessions |
| WEB-06 | Chrome/Android | Phone narrow, touch | en-US/high latency | Guest | Mobile browser and network |
| WEB-07 | Safari/iOS | Tablet, touch + keyboard | ar-SA/stable | Admin | RTL, permissions, and layout |

This representative set illustrates matrix formatting rather than a complete list for every product. Real matrices must be generated or reviewed against browser support policies, analytics, and risk. Mandatory targets such as minimum supported browsers or accessibility targets must be included even if pairwise omits them.

### 7.2. Testing responsiveness and accessibility

On the web, test more than a single viewport per device category. Check breakpoints, zoom, font scaling, reflow, keyboard navigation, focus order, contrast, and screen readers per committed support levels.

Layout bugs often appear at widths immediately above or below CSS breakpoints. Add viewports near critical breakpoints rather than relying exclusively on generic desktop/tablet/phone presets.

## 8. Example matrix for a mobile application

Suppose a mobile app supports Android and iOS. Key dimensions:

| Dimension | Example values | Risks to watch |
|---|---|---|
| OS/version | Android minimum, popular, latest; iOS minimum, popular, latest | API, permission, and lifecycle changes |
| Device tier | Low, mid, high | Memory, CPU, and performance |
| Form factor | Phone, tablet, foldable | Layout and state continuity |
| App state | Fresh install, upgrade, foreground, background, killed | Migration, sessions, and resume |
| Permission | Granted, denied, limited, revoked | Hardware/data access permissions |
| Network | Wi-Fi, cellular, switching, offline | Retries, caching, and sync |
| Hardware | Camera, GPS, biometrics, push | Hardware integration |
| Locale | vi-VN, en-US, varied timezones | Formatting and content |

### 8.1. Illustrative representative set

| Case | Platform/device | App state/permission | Network | Focus |
|---|---|---|---|---|
| MOB-01 | Popular Android, mid-tier phone | Fresh install, permission granted | Wi-Fi | Onboarding and core flow |
| MOB-02 | Minimum Android, low-tier phone | Upgrade, permission denied | Slow cellular | Compatibility and resources |
| MOB-03 | Latest Android, foldable | Background/resume, permission limited | Network switching | Lifecycle and layout |
| MOB-04 | Minimum iOS, phone | Fresh install, notification denied | Wi-Fi | OS support and notifications |
| MOB-05 | Popular iOS, phone | App killed then resumed, biometrics enabled | Intermittent | Sessions and biometrics |
| MOB-06 | Latest iOS, tablet | Upgrade, camera permission revoked | Offline then online | Migration and sync |

Real matrices must specify concrete models/versions per support policy. Labels like “popular Android” or “latest iOS” are illustrative placeholders; operational registries must record exact versions, models, builds, and reproduction steps.

### 8.2. Testing lifecycle transitions

Mobile apps must be tested across state transitions:

- Moving to background mid-form input.
- OS killing the process under memory pressure.
- User returning after a long idle period.
- Token expiration while backgrounded.
- Notification opening the app via deep link.
- Network switching between Wi-Fi and cellular mid-request.
- Permissions revoked externally in Settings.
- Device reboot or app version upgrade.

These cases are rarely covered by simple smoke runs. Define risk-driven scenarios using appropriate automation or real devices.

## 9. Choosing real devices, emulators, simulators, and browser automation

### 9.1. Real devices

Real devices are suited for verifying:

- Actual hardware and drivers.
- Cameras, GPS, biometrics, NFC, push, and sensors.
- Performance, battery, thermal throttling, and memory.
- Cellular network behavior and handoffs.
- OEM customizations and OS variants.

Drawbacks include procurement cost, lab size, automation complexity, and device maintenance overhead.

### 9.2. Emulators and simulators

Emulators/simulators help to:

- Cover broad OS versions and configurations.
- Run automated regressions with high repeatability.
- Check viewports, locales, simulated permissions, and lifecycles.
- Scale parallel execution cheaper than physical device labs.

They do not accurately model hardware, modems, drivers, raw performance, or OEM behavior. Never use simulator passes alone to claim verification of hardware-dependent capabilities without real-device evidence.

### 9.3. Browser automation

Browser automation suits web regressions across chosen browsers/versions. Track exact browser binaries, headless/headed modes, viewports, fonts, locales, permissions, and extensions. A test passing on Chromium does not automatically represent non-Chromium engines.

### 9.4. Combined strategy

A typical distribution:

- Automation on emulators/simulators for broad combinations and frequent regression.
- Real devices for P0, hardware features, cellular networks, and OEM-specific risks.
- Exploratory testing on newly released devices or low-telemetry setups.
- Browser automation for web regression.
- Structured manual checks for accessibility or hard-to-automate interactions.

Document the exact execution environment in reports so readers understand evidence limits.

## 10. Distributing the matrix across testing stages

Do not run the entire matrix on every pull request. Tier execution:

| Stage | Matrix scope | Objective |
|---|---|---|
| Pull request | A few stable representative configs, fast tests | Early change feedback |
| Nightly/integration | Pairwise or broader set on common browsers/devices | Catch interactions and regressions |
| Pre-release | P0, P1, mandatory combinations, boundaries, and specialized tests | Release readiness evidence |
| Release candidate | Change-linked combinations and key platforms | Verify exact candidate artifact |
| Production canary | Safe synthetic/smoke checks on small cohort | Verify live config and rollout |
| Exploratory/periodic | New devices, rare platforms, preview versions | Discover emerging risks |

Rules must guarantee all mandatory combinations complete before their respective gates. Shifting a test from PR to nightly never justifies skipping it before release.

## 11. Designing data and conditions per combination

A platform combination is meaningful only when paired with appropriate input data and preconditions. For each case, record:

- Account/role and permissions.
- Dataset, locale, and timezone.
- Feature flags and tenant configuration.
- Backend/API version.
- App/browser build and cache state.
- Network profile and timeouts.
- Pre-execution state.
- Expected outcome and cleanup.

For instance, timezone tests need timestamps near midnight or date rollovers. RTL locale tests need sufficiently long strings and aligned UI components. Offline tests must specify which data remains readable, writable, and syncable.

Never share mutable accounts or test data across parallel runs if race conditions could arise. Use isolated data or explicit cleanup rules.

## 12. Versioning and maintaining the matrix

### 12.1. Tracking platform changes

Review the matrix whenever:

- Browsers or OSes ship major updates.
- Vendors change permissions/lifecycles/APIs.
- The product swaps frameworks or rendering engines.
- Support policies add or drop platforms.
- Analytics show shifting device usage mix.
- Incidents or defects surface on specific combinations.
- Hardware, network, or dependency changes occur.

### 12.2. Version window policy

Support windows may cover current versions plus N prior versions, provided they align with user telemetry, OS/browser lifecycles, and product commitments. Specify:

- Minimum supported version.
- Latest tested version.
- Best-effort versions.
- End-of-support dates or transition periods.
- Criteria to escalate priority while users remain on older versions.

Never update the matrix on gut feel or purely around vendor flagship releases. Evaluate impacted users and compatibility risks.

### 12.3. Deprecating old combinations

Before retiring a combination, inspect analytics, support tickets, contracts, special user cohorts, and dependencies. Announce changes via product processes. Retain matrix history to explain why a version was or was not supported in older releases.

### 12.4. Managing the matrix as an owned asset

Assign owners for:

- Support policies and platform lists.
- Browser/device inventory.
- Test selection and pairwise generation.
- Device labs, emulators/simulators, and automation.
- Data, accounts, and network profiles.
- Result reporting and risk acceptance.

When ownership changes, hand over instructions for updating versions, devices, and telemetry sources.

## 13. Measuring matrix effectiveness

Do not judge a matrix purely by combination or device counts. Useful metrics include:

| Metric | Meaning | Limitations to note |
|---|---|---|
| Supported platform coverage | Share of supported platforms with evidence in period | Does not reflect test depth |
| Risk coverage | Share of critical risks linked to combinations/tests | Depends on risk mapping quality |
| Pairwise coverage | Coverage of in-scope value pairs | Does not verify 3-way+ interactions |
| Real-device coverage | Share of key device groups tested on real hardware | Does not prove every model verified |
| Defect distribution | Bugs grouped by browser, OS, device, locale, or network | Depends on accurate labeling and reporting |
| Matrix execution time | Duration to execute combinations | Must be read alongside test count and evidence value |
| Flaky rate by platform | Stability broken down by platform | Must separate flaky tests from broken environments |
| User exposure | Share of users/traffic represented by tested combinations | Analytics may have gaps or bias |
| Unsupported usage | Usage volume on unsupported platforms | Not automatically a reason to expand support |

Metrics require clear definitions, denominators, time windows, and data sources. High pairwise coverage does not prove zero bugs; it only confirms modeled pairs were covered per generation rules.

## 14. Example matrix selection workflow

Suppose a scheduling application has web and mobile clients, supports multiple roles, and sends notifications.

**Step 1 – Identify journeys:** login, search schedules, book appointment, cancel appointment, and receive notifications.

**Step 2 – Identify dimensions:** browser/OS, device tier, viewport, app version, permissions, network, locale, role, and backend version.

**Step 3 – Gather usage data:** analytics show most web users use desktop Chrome/Edge, mobile users split between Android and iOS, and a segment runs low-tier hardware.

**Step 4 – Identify risks:** double booking, wrong timezone conversion, missed notifications, expired sessions, and broken layout on small screens.

**Step 5 – Select P0:** popular browsers, minimum and latest OS versions, popular Android/iOS, booking/cancellation flows, primary timezones, notification permissions, and stable network.

**Step 6 – Select supplemental combinations:** pairwise across platform, locale, network, and role; add targeted tests for timezones, notification permissions, and app resume due to specific risk interactions.

**Step 7 – Choose execution vehicles:** browser automation for web, emulators for broad mobile regression, real devices for notifications, lifecycle, and low-tier hardware.

**Step 8 – Schedule across stages:** P0 smoke at PR/release candidate; nightly pairwise; full P0/P1 ahead of major releases; canary and monitoring post-deploy.

**Step 9 – Review:** after incidents or OS/browser updates, update the risk register, matrix, and test selection.

## 15. Matrix specification template

~~~yaml
test_matrix:
  product: "booking-web-and-mobile"
  reviewed_at: "2026-11-16"
  owner: "quality-engineering"

support_policy:
  web:
    browsers:
      - name: chrome
        versions: "current-and-previous-supported"
        priority: P0
      - name: safari
        versions: "supported-major-versions"
        priority: P0
      - name: firefox
        versions: "supported-major-versions"
        priority: P1
  mobile:
    android:
      minimum_version: "defined-by-product-policy"
      priority: P0
    ios:
      minimum_version: "defined-by-product-policy"
      priority: P0

dimensions:
  - id: platform
    values: [web, android, ios]
  - id: device_tier
    values: [low, mid, high]
  - id: viewport
    values: [phone_narrow, tablet, desktop]
  - id: network
    values: [stable, high_latency, intermittent, offline]
  - id: locale
    values: [vi_VN, en_US, ar_SA]
  - id: user_role
    values: [guest, member, admin]
  - id: app_state
    values: [fresh_install, foreground, background_resume, upgraded]

constraints:
  - "Safari requires a supported Apple platform"
  - "app_state applies only to native mobile clients"
  - "hardware-dependent tests require a real device"

selection:
  strategy: "risk-based-plus-pairwise"
  mandatory:
    - "minimum-supported-platform"
    - "critical-booking-journey"
    - "timezone-boundary"
  additional:
    - "permission-denied"
    - "network-switch"
    - "background-resume"

execution:
  pull_request: "small-stable-p0-subset"
  nightly: "pairwise-regression"
  pre_release: "all-mandatory-p0-and-selected-p1"
  production_canary: "safe-synthetic-checks"

evidence:
  required:
    - platform_version
    - device_or_browser
    - app_or_build_version
    - environment_id
    - network_profile
    - locale
    - test_run_id
    - result_and_artifact
~~~

This is a structural template. Version lists, combinations, priorities, and schedules must be populated from the product's actual support policy and telemetry. Never record placeholder labels like “current” in place of exact versions in execution reports.

## 16. Common pitfalls

- **Cartesian-multiplying every dimension:** explodes combinations with invalid or low-value cases.
- **Testing only flagship devices:** misses minimum versions, legacy hardware, and low-resource conditions.
- **Relying solely on overall market share:** overlooks small user segments carrying high risk or obligations.
- **Treating pairwise as complete:** misses bugs requiring three-way interactions or special conditions.
- **Omitting constraints:** generates impossible combinations or drops valid ones.
- **Substituting emulators for all real devices:** fails to catch hardware, driver, modem, or OEM defects.
- **Recording only model names:** loses OS version, build, configuration, and execution details.
- **Conflating deployment environment with client platform:** obscures whether failures originate on server or client.
- **Skipping breakpoint-adjacent viewports:** misses responsive layout flaws.
- **Ignoring mobile permissions and lifecycle:** misses real runtime app states.
- **Excluding locale/timezone from the matrix:** misses date, currency, RTL, or day-rollover defects.
- **Unlinked combinations and risks:** turns the matrix into an aimless hardware inventory.
- **Letting the matrix go stale when support policy shifts:** wastes runs on retired platforms or misses new ones.
- **Failing to store per-combination evidence:** prevents reproducing bugs and confirming tested scope.
- **Running the whole matrix on every commit:** slows feedback and wastes compute.

## 17. Matrix selection and maintenance checklist

### Before building the matrix

- [ ] Support policy and minimum/maximum versions are defined.
- [ ] Business journeys and critical risks are listed.
- [ ] Deployment environments are separated from client platforms and device profiles.
- [ ] Dimensions genuinely influencing behavior are selected.
- [ ] Values, versions, constraints, and owners are documented per dimension.
- [ ] Analytics, support data, and defect history inform prevalence.

### When selecting combinations

- [ ] P0/P1 and mandatory combinations are identified.
- [ ] Boundary values and minimum versions are covered.
- [ ] Pairwise/t-way is applied alongside risk and constraints.
- [ ] Special interactions have dedicated tests where needed.
- [ ] Real-device versus simulated execution is explicitly distinguished.
- [ ] Every combination maps to a journey, risk, or test objective.

### During execution

- [ ] Browser/OS/device/app versions and builds are recorded accurately.
- [ ] Viewports, locales, timezones, permissions, and network profiles are set.
- [ ] Data, accounts, feature flags, and backend versions are aligned.
- [ ] Expected outcomes, timeouts, cleanup, and artifacts are defined.
- [ ] Mandatory tests complete prior to corresponding gates.
- [ ] Blocked, skipped, and not-run entries are recorded separately, never counted as pass.

### During maintenance

- [ ] Matrix is reviewed when OS/browser/device or support policies change.
- [ ] Defects and incidents are analyzed by platform/dimension.
- [ ] Old combinations retire only after impact analysis and consumer review.
- [ ] Pairwise coverage, risk coverage, and execution cost are tracked.
- [ ] Registry has an owner, version, and review schedule.
- [ ] Untested gaps and residual risks are disclosed openly.

## Conclusion

A test matrix for web or mobile products enables justified selection across diverse browsers, OSes, devices, viewports, networks, locales, permissions, and app states. Start from support policies, journeys, and risks; define dimensions alongside constraints; choose combinations by usage, boundaries, and risk; apply pairwise or t-way reduction while retaining mandatory rows. Combine browser automation, emulators/simulators, real devices, and exploratory testing within each medium's limits. When each combination has an owner, objective, evidence, and review cadence, the matrix delivers efficient validation while keeping unverified scope transparent.
