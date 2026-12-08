# Defining Supported Versions, Platforms, Browsers, and Configurations

A product may run fine on the development team's machines yet fail when users open it in an older browser, on a low-memory device, on an unpatched operating system, or under a different network configuration. Therefore, the testing scope must clearly define which environments the product commits to supporting and which combinations must be verified before release.

The list of supported environments is both a product and an operational decision. It determines whether users can keep using the product after their devices update, how many test environments the team must maintain, how compatibility bugs are handled, and when support for a version ends. This decision should be based on target customers, usage data, risk, platform lifecycles, and maintenance capacity.

## 1. Distinguishing Supported Environments from Tested Environments

These concepts are related but serve different purposes:

- **Supported environment:** an environment in which the product commits to operating according to published or agreed quality standards.
- **Tested environment:** an environment chosen to execute verification activities, which may cover all or a representative subset of supported environments.
- **Conditionally compatible environment:** an environment that can be used with published limitations, such as certain features being unavailable.
- **Unsupported environment:** an environment outside current policy; the team does not commit to fixing defects specific to that environment.

Do not infer that an environment is supported just because the product happens to run on it. Nor can you claim every environment is supported simply because a few combinations passed testing.

For example, a web application may publish support for stable browser versions still maintained by their vendors, while running full regression suites only on a few representative versions. The policy must state the criteria for supported versions, the versions actually tested, how defects on unmatrixed versions are handled, and known limitations.

When building scope, separate three decisions:

1. On which environments are users permitted to use the product?
2. On which environments does the team need to run full testing, smoke testing, or compatibility checks?
3. Which environments will be dropped from support, and how are users notified or transitioned?

## 2. Gathering Evidence to Select Target Environments

Do not choose platforms simply because the team happens to have certain devices or testing tools on hand. First, understand the conditions under which users actually use the product.

Useful information sources include:

- **Customer segments:** enterprise or consumer, organization size, industry, region, and procurement requirements.
- **Usage data:** OS versions, browsers, device types, screen sizes, languages, and user shares per environment.
- **Customer and contract requirements:** approved platform lists, organization-managed devices, support durations, and integration requirements.
- **Vendor lifecycles:** release dates, support windows, security updates, and end-of-support schedules for OSes, browsers, or runtimes.
- **Product architecture:** UI technologies, libraries, APIs, drivers, hardware, or dependent services.
- **Defect history:** incidents by browser, version, device, resolution, configuration, or region.
- **Product roadmap:** upcoming features, UI changes, framework upgrades, and new integration requirements.

If using telemetry data, check whether the data represents target customers. Infrequent users, new customers, or environments appearing only in critical business workflows may be underrepresented in aggregate statistics. Observational data must also comply with collection purpose, privacy, and retention policies.

Record when the data was extracted and the observation period. Six-month-old statistics may no longer reflect user environments after a browser upgrade wave or a new enterprise device rollout.

## 3. Listing Environment Dimensions to Consider

An environment is not just an OS or browser name. It is a combination of interacting factors.

| Environment dimension | Example values | Why consider it |
|---|---|---|
| OS and version | Windows, macOS, Linux, Android, iOS, and specific versions | System APIs, permissions, fonts, notifications, storage, and security policies can differ |
| Platform and app type | Web, mobile web, native app, desktop, embedded device | Installation, updates, lifecycles, and integration capabilities differ |
| Browser and engine | Chrome, Edge, Firefox, Safari; Chromium, Gecko, WebKit | Web standards interpretation, APIs, cookies, media, and rendering can differ |
| Runtime or framework version | Java, .NET, Node.js, JVM, mobile runtime, UI framework | Differences in APIs, library behavior, and security support |
| Device and hardware | Phones, tablets, laptops, scanners, printers, GPUs | Resources, sensors, drivers, and display characteristics vary |
| Display and input methods | Resolution, pixel density, touch, mouse, keyboard | Layout, interactions, scrolling, and accessibility can change |
| Network and connectivity | Low bandwidth, high latency, disconnections, proxies, VPNs | Affects page load, timeouts, sync, and recovery |
| Locale and regional formats | UI language, time zone, calendar, number and currency formats | Can alter content, sorting, dates/times, and input validation rules |
| Security configuration | Cookies, camera permissions, certificates, CSP policies, SSO, proxies | Can block login, integrations, or resource loading |
| Product configuration | Feature flags, service tiers, tenants, enabled/disabled modules | The same app version can exhibit different behavior |

Not every project needs every dimension in its matrix. Choose dimensions that impact the product's requirements, architecture, or risks. If the application does not use a camera, building a matrix of all camera permission versions may add no value. Conversely, if the camera is a core feature, access permissions, browsers, devices, and media APIs must be in scope.

## 4. Building a Supported Version Policy

A version policy defines the minimum, maximum, or set of supported versions, how the list is updated, and when support ends.

### 4.1. Choosing a Model Based on Platform Lifecycle

Common models include:

| Model | How it applies | Best suited when |
|---|---|---|
| Minimum version | Publish the lowest version meeting requirements; newer versions supported conditionally | Native apps or products dependent on OS APIs |
| Long-term support (LTS) branches | Support selected LTS branches for a defined period | Runtimes, enterprise platforms, or systems needing stable upgrade cycles |
| Current stable release | Support the current stable release and roll forward with release cycles | Auto-updating browsers or services able to keep up with short cycles |
| Approved version set | List exact versions or configurations approved by customers | Version-locked enterprise environments or specialized systems |
| Device or vendor policy | Support specific device models, firmware, or drivers on a list | Hardware-dependent software, scanners, POS terminals, or industrial equipment |

There is no one-size-fits-all model for every product. Choose a model based on update control, vendor lifecycle, backward compatibility, and the criticality of customers running that platform.

### 4.2. Defining the Minimum Version

The minimum version must be recent enough to provide needed APIs, protocols, security mechanisms, and performance. However, raising the minimum version can exclude users still running older devices.

Before raising the minimum version:

1. Identify the feature or technical requirement forcing the upgrade.
2. Check the affected customer share and segments using current data.
3. Evaluate contracts, support commitments, and customers' ability to upgrade.
4. Estimate transition time and alternative options.
5. Set announcement dates, warning start dates, and end-of-support dates.
6. Update the test matrix, support documentation, and product notices.

If possible, maintain a transition period during which users receive clear warnings and upgrade instructions before features are restricted.

### 4.3. Managing New Versions and End-of-Support Versions

Vendors can release new versions frequently. The team needs rules for when new versions enter scope, who evaluates them, which checks must run, and how compatibility defects are handled.

For versions nearing end-of-support, assess security risks, remaining user count, contract obligations, and maintenance costs. End-of-support dates must be communicated in advance, approved, and backed by a transition plan. Do not silently drop an environment from the matrix, as doing so undermines accountability to customer commitments.

## 5. Selecting Operating Systems, Platforms, and Devices

For web applications, the OS can affect fonts, input methods (IMEs), system permissions, notifications, window management, peripherals, and browser integration with the system. For native applications, differences in APIs, privacy, background policies, and process lifecycles can directly affect functionality.

Group devices by meaningful characteristics:

- Devices common among target customers.
- Low-spec or resource-constrained devices.
- Devices with special screen sizes or aspect ratios.
- Devices with mandatory hardware or accessories.
- Enterprise-managed devices with custom configuration policies.
- Older devices still within support commitments.

For hardware, specify device models or families, firmware versions, drivers, connection interfaces, and dependent configurations. Simply writing "supports scanners" is insufficient if models differ in behavior, protocols, or drivers.

When testing every model is impossible, select representative devices based on chipset, screen size, OS version, resource level, and defect history. Keep at least some real devices for hardware- or sensor-dependent features; emulators do not always accurately reproduce physical behavior.

## 6. Selecting Browsers, Engines, and Usage Modes

For web applications, the supported browser list should be based on users, customer requirements, and technical differences. Two browsers with similar interfaces can still differ in engines, cookies, sandboxing, permissions, codecs, fonts, or security policies.

Clarify:

- Which browsers and release channels are supported.
- Which stable, ESR, or enterprise-managed channels are in scope.
- On which operating systems the browsers run.
- Whether the app supports private browsing mode, third-party cookie blocking, or tracking prevention policies.
- What conditions apply to features requiring specialized APIs like camera, microphone, notifications, file downloads, or clipboard.
- Whether embedded browsers inside other apps (webviews) are supported.
- Which extensions, proxies, or enterprise policies are out of scope.

For mobile web apps, do not assume the same browser behaves identically between desktop and mobile. Address bars, virtual keyboards, screen safe areas, app switching, sensor permissions, and memory limits can create unique scenarios.

Distinguish application defects from defects caused by extensions or external policies. However, if enterprise customers enforce a specific managed browser policy, that policy may become a supported configuration requiring verification.

## 7. Selecting Configurations and Combinations to Test

The number of combinations grows rapidly when combining OSes, versions, browsers, devices, resolutions, languages, networks, and feature flags. Testing the full Cartesian product is usually infeasible.

For example, with 4 operating systems, 3 browsers, 3 browser versions, 4 device groups, and 3 network configurations, the theoretical number of combinations is:

\[
4 \times 3 \times 3 \times 4 \times 3 = 432
\]

This count does not even include locales, permissions, tenant configurations, or backend versions. Therefore, combinations must be selected based on risk and cross-dimensional interaction.

### 7.1. Tiering Verification Depth

Environments can be divided into tiers:

| Tier | Testing approach | Purpose |
|---|---|---|
| Tier 1 – critical | Full regression suite, key business flows, security, and relevant non-functional tests | Protect high-usage or high-risk environments |
| Tier 2 – representative | Smoke testing, core features, UI, and key integrations | Validate compatibility across representative environment groups |
| Tier 3 – supplementary | Startup, login, rendering, and a few basic flows | Catch common compatibility bugs at low cost |
| Outside support matrix | Targeted checks when investigating or evaluating transitions | Gather information without automatically creating support commitments |

Tier names and contents should be tailored to the project. Each environment must have a rationale for its tier placement and corresponding test suite.

### 7.2. Choosing Representative Combinations

A practical approach combines several methods:

- **Full coverage of critical environments:** combinations tied to key transactions, major customers, or contractual obligations.
- **Per-dimension coverage:** ensure each key OS, browser, device, or configuration appears in at least one check.
- **Pairwise or combinatorial testing:** select combinations so every pair of key values appears at least once when interaction risk primarily involves pairs.
- **Risk-based testing:** add combinations with defect history, recent changes, or high consequences.
- **Exploratory testing:** use real devices to uncover issues hard to predict from a theoretical matrix.

Pairwise testing does not guarantee catching three-way or higher interaction bugs. If a bug depends simultaneously on OS, browser, and cookie policy, add targeted combinations to test that exact scenario.

### 7.3. Example Environment Matrix

The table below is a hypothetical example of a web admin portal. Environment names illustrate organization only; they are not a default support list for a real product.

| Environment | Test tier | Primary scope | Rationale |
|---|---|---|---|
| Windows + current stable Chromium browser | Tier 1 | Full regression, SSO, data export, and admin flows | Common environment in the hypothetical enterprise customer base |
| macOS + current stable Safari | Tier 1 | Core regression, cookies, file uploads/downloads, and rendering | Engine and browser policies differ significantly |
| Windows + current stable Firefox | Tier 2 | Smoke tests, data tables, and forms | Ensure compatibility with a different engine |
| Android + current stable Chrome | Tier 2 | Login, touch interactions, and profile viewing flows | User segment accessing from mobile devices |
| iOS + current stable Safari | Tier 2 | Login, virtual keyboard, safe areas, and file transfers | Mobile browser behavior has specific quirks |
| Small-screen device, slow network | Tier 3 or supplementary | Page load, network recovery, and core actions | Test resource and connectivity limits |

The matrix should include additional fields such as exact versions, OS, device, configuration, latest result, owner, and review date. When the stable version changes, "current stable" must be mapped to the actual version at execution time so results remain reproducible.

## 8. Designing Tests for Compatibility and Configuration

Compatibility testing is more than confirming a page opens. Select flows that represent the product's primary risks and verify behavior in the chosen environments.

Useful techniques include:

- **Flow-based functional testing:** login, creating or updating data, search, file export, payment, or core workflows.
- **Responsive UI testing:** screen sizes, orientation, zoom, fonts, scrolling, virtual keyboards, and touch actions.
- **Platform API and feature testing:** cookies, storage, camera, clipboard, notifications, file transfers, WebSockets, or service workers when used by the product.
- **Security configuration testing:** CSP, CORS, certificates, SSO, cookie policies, permissions, and proxies.
- **Network testing:** latency, low bandwidth, disconnections, recovery, retries, and timeouts.
- **Locale and language testing:** dates/times, time zones, separators, currency formatting, IMEs, and long text.
- **Resource testing:** CPU, memory, battery, and storage on constrained devices.
- **Upgrade testing:** updating the app, browser, or OS when data and settings from a previous version exist.

For each test, record the environment, version, configuration, data, execution steps, and expected result. Recording only "passed on Safari" makes results hard to reproduce once Safari or the OS updates.

When a bug occurs on only one combination, retain enough detail to reproduce it: user agent or appropriate version info, viewport size, permission settings, cookie state, locale, build ID, feature flags, and relevant logs. Do not collect unnecessary personally identifiable information or secrets in bug reports.

## 9. Organizing Environments and Testing Tools

Teams can access environments in several ways:

- **Real devices:** necessary for sensors, real performance, keyboards, drivers, cameras, and OS behaviors.
- **Virtual machines:** useful for testing OS versions, network configurations, browsers, and environment reproducibility.
- **Emulators / Simulators:** helpful for checking multiple sizes and device versions, though limited when simulating hardware or performance.
- **Cloud device farms:** expand access to devices and browsers without the team owning all hardware.
- **Containers:** suitable for runtimes, auxiliary services, and packageable backend configurations; containers do not fully replace testing real OSes or browsers.

In CI, pipelines can be tiered. Every change runs fast checks on critical environments; broader matrices run on schedules, before releases, or when changes affect compatibility.

Example pipeline structure:

~~~mermaid
flowchart TD
    A["Source code or configuration change"] --> B["Fast checks on standard environment"]
    B --> C["Smoke tests on critical matrix"]
    C --> D["Compatibility tests on representative environments"]
    D --> E["Extended tests on schedule or pre-release"]
    E --> F["Aggregate failures by environment and version"]
    F --> G{"Release-blocking failures?"}
    G -->|Yes| H["Investigate, fix, or evaluate exception"]
    H --> B
    G -->|No| I["Store evidence and review support scope"]
~~~

Keep environment configurations reproducible: browser versions, VM images, proxy configurations, locales, data, and feature flags must be recorded. Avoid letting test machines auto-update mid-run without capturing the actual version.

## 10. Managing Changes and Compatibility Defects

Environments change continuously. Vendors may release new versions, drop support for older ones, change cookie policies, or alter security behaviors. The product may also upgrade frameworks, libraries, or platform APIs.

Each significant change should be evaluated with these questions:

1. Which environment dimensions are affected?
2. Are there new versions or configurations to add to the matrix?
3. Are there old environments to remove or move to conditional support?
4. Which business flows, security controls, or data are at risk of being affected?
5. Which test suites must run and who validates the results?
6. Do support docs, contracts, or customer notices need updating?

When compatibility bugs are found, classify their impact:

- Bugs blocking users from completing critical tasks.
- Bugs corrupting data, access permissions, or transactions.
- Bugs affecting a feature that has a workaround.
- Visual or experience bugs with limited impact.
- Issues appearing only on environments outside the support policy.

Severity does not depend solely on user count. A bug occurring only on a specialized device can still warrant high priority if that device serves a safety-critical workflow or key transaction.

If the product cannot support an environment, provide predictable behavior: clearly display version requirements, upgrade instructions, or explanations of restricted features. Do not let users proceed with a transaction that could corrupt data simply because the UI still loads.

## 11. Publishing and Maintaining the Support Policy

The support policy must be published where customers can find it and align with contracts, release notes, installation guides, and support teams.

A clear policy should state:

- Supported platforms, operating systems, browsers, and versions.
- Minimum versions and how "current version" is defined.
- Conditional configurations or features.
- Unsupported environments.
- How vendor end-of-support for a version is handled.
- Review cadence and where changes are announced.
- Advance notice periods and end-of-support dates.
- Channels for reporting compatibility issues and information needed when filing bugs.

Establish a state transition process for environments:

| Status | Meaning | Action |
|---|---|---|
| Under evaluation | New environment or major change not yet validated | Gather information and run targeted tests |
| Supported | Approved under policy | Include in the test matrix at the assigned tier |
| Conditionally supported | Has published limitations or unavailable features | Monitor limits and verify fallback behavior |
| Deprecating / End-of-support planned | Decision and end date established | Notify, provide migration guidance, and monitor remaining users |
| Unsupported | Outside current policy | No commitment to specific fixes; direct users to supported environments |

Every change requires an approver and policy version history. If a customer has a custom commitment, clearly flag the customer-specific exception rather than blurring the general policy.

## 12. Support Environment Scoping Checklist

Before finalizing the matrix, verify:

- Have target users, customers, and critical workflows been identified?
- Does real usage data have clear timestamps, sources, and representativeness limits?
- Have relevant environment dimensions been listed, including versions, devices, browsers, engines, configurations, and networks?
- Have supported, tested, and conditionally compatible environments been distinguished?
- Are policies for minimum versions, updates, and end-of-support clear?
- Are real devices available for hardware- or sensor-dependent features?
- Does the matrix fully cover critical environments and key dimensions?
- Are remaining combinations chosen via risk or combinatorial testing with rationale?
- Do test results store actual versions and configurations for reproducibility?
- Does CI have appropriate fast and extended testing tiers?
- Are there processes for handling new versions, compatibility defects, and end-of-support platforms?
- Do policy publication, notifications, and customer-specific exceptions have clear owners?

The decision flowchart below summarizes how an environment enters or leaves support scope:

~~~mermaid
flowchart TD
    A["Collect user data and obligations"] --> B["List environment dimensions"]
    B --> C["Evaluate usage, risk, and lifecycle"]
    C --> D{"Within support scope?"}
    D -->|Yes| E["Select test tier and representative combinations"]
    E --> F["Run tests and store evidence"]
    F --> G{"Meets criteria?"}
    G -->|Yes| H["Approve and publish support"]
    G -->|Not yet| I["Fix bugs, apply conditional limits, or defer support"]
    I --> E
    D -->|No| J["Document rationale and alternatives"]
    H --> K["Track versions and review periodically"]
    J --> K
    K --> A
~~~

Properly defining supported environments helps the team focus testing on meaningful combinations, publish clear commitments, and proactively manage platform changes. A good matrix does more than list device or browser names; it explains why an environment is in scope, what level of evidence is required, who is accountable, and how the policy evolves over time.
