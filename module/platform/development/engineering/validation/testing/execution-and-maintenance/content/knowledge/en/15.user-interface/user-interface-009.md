# Running Intentional Browser Matrices and Recording Reproduction Details

A web interface can work properly on one browser while failing on another. Differences can arise from rendering engines, browser versions, operating systems, screen sizes, input methods, languages, session-stored data, or network conditions. Consequently, UI testing requires an intentionally chosen browser matrix and a recording format detailed enough for others to reproduce outcomes.

Within testing and maintenance workflows, the matrix informs the team which combinations must run on each release, which run periodically, and what evidence must be saved on failure. The objective is not running every conceivable combination. The objective is covering critical risks, catching discrepancies early, and keeping every test result traceable.

## 1. Defining Support Scope Before Building the Matrix

First, identify which browsers and platforms the product commits to supporting. Information sources should include the product support policy, real usage analytics, customer requirements, specialized integrations, and defect history. If no clear policy exists, align scope with product owners and document that decision. Never infer support scope merely from browsers available on test machines.

When choosing scope, evaluate these factors:

- **Usage volume:** Which browsers, operating systems, and device types drive most real traffic.
- **Flow criticality:** Login, navigation, form submissions, file transfers, or core operations with high failure impact.
- **Compatibility risk:** Different engines, minimum supported versions, newer web APIs, newer CSS, or noticeably divergent form control behaviors.
- **Device characteristics:** Small screens, high pixel density, touch keyboards, touch interactions, orientation changes, or memory limits.
- **Deployment conditions:** Feature configs, third-party services, authentication, cookie policies, and network environments that can alter behavior.

Distinguish browser name from engine. Chrome and Edge typically use Chromium, Firefox uses Gecko, and Safari uses WebKit. Testing multiple Chromium-based products remains valuable when products have specific integrations or deployment policies, yet does not deliver engine diversity equivalent to testing Firefox or Safari. Similarly, running WebKit inside an automation tool does not prove every real Safari version behaves identically; critical Safari flows should be verified on supported Apple devices and operating systems.

## 2. Designing a Risk-Based Matrix

A test combination is a set of values across dimensions affecting the UI. Common dimensions include:

| Dimension | Values to Consider | Why Record It |
|---|---|---|
| Browser and engine | Product name, engine, exact version | Differences in APIs, CSS, JavaScript, and rendering |
| Operating system | Name, version, update level | Fonts, system permissions, keyboards, and window behavior may differ |
| Device and screen | Desktop/phone/tablet, viewport size, DPR, orientation | Responsive layout, touch targets, overflow, and sharpness |
| Input method | Mouse, keyboard, touch, virtual keyboard | Focus, hover, tab order, and control manipulation |
| Language and region | Locale, timezone, date, number, and currency formats | String lengths, sorting, formatting, and regional content |
| Application state | User role, permissions, cookies, local storage, initial data | Input conditions and reproducibility |
| Execution conditions | Network, latency, offline mode, feature flags | Asset loading, timeouts, and enabled UI branches |
| Accessibility and display | Zoom, contrast mode, reduced motion, keyboard navigation | Usability and UI stability |

Not every dimension must be multiplied against every other dimension. Combining six browsers, four operating systems, three screen sizes, two locales, and three network conditions yields 432 combinations before factoring in user roles and data. Reduce combinations by tiering by risk:

1. **Mandatory tier (P0):** Most common combinations, critical business flows, distinct engines, and high-risk platforms. Run in release checks or main pipelines.
2. **Extended tier (P1):** Minimum supported versions, browsers or devices with substantial usage, key locales, and representative network conditions. Run on schedule or before appropriate release milestones.
3. **On-demand tier (P2):** Less common combinations, special configs, or combinations tied to a single feature. Run when changes touch that area, on defect reports, or during targeted test cycles.

The illustrative example below is only a starting point. Teams should adapt platform names and priorities to product support policies and usage data.

| ID | Browser / Engine | Platform and Configuration | Priority | Purpose |
|---|---|---|---|---|
| B01 | Current Chrome / Chromium | Windows, desktop, common viewport, mouse and keyboard | P0 | Primary flows on broadly used platform |
| B02 | Current Firefox / Gecko | Supported Windows or Linux, desktop | P0 | Coverage for non-Chromium engine |
| B03 | Current Safari / WebKit | macOS, desktop | P0 | Verify Safari on Apple desktop |
| B04 | Safari / WebKit | iPhone, mobile viewport, touch input | P0 | Mobile navigation, forms, and layout |
| B05 | Chrome / Chromium | Android, phone, touch input | P0 or P1 | Verify real Android devices |
| B06 | Edge / Chromium | Windows, desktop | P1 | Verify supported browser product and integrations |
| B07 | Browser at minimum supported version | Corresponding platform | P1 | Detect accidental use of overly recent APIs or CSS |

For each row, specify the applicable test suite. A useful matrix must answer: which suite runs on this combination, at which pipeline stage, who owns it, and what criteria add or retire a combination.

### Selecting Combinations Without Missing Risk

When dimensions grow large, pairwise testing can select a set of combinations where critical value pairs appear at least once. This cuts run count compared to a full Cartesian product, though it does not replace risk analysis. High-consequence pairs must still be designated directly—such as Safari on iPhone with file uploads, or minimum browser versions on pages using newer APIs.

Do not test only the home page. Choose flows representative of user behavior: sign in and sign out, cross-page navigation, validated form submission, search and filtering, file upload or download, pagination, error messages, empty states, and offline recovery if supported. For each flow, verify both success paths and potential failure states.

## 3. Standardizing Configuration Before Running

Results are only comparable when input conditions are controlled. Before each run, identify and record:

- Commit hash or build version, environment URL, and deployment configuration.
- Browser name, full version, engine if known, OS, and OS version.
- Device, viewport in CSS pixels, device pixel ratio, orientation, and zoom level.
- Locale, timezone, UI language, and regional formatting.
- Account role, permissions, authentication state, and test data.
- Feature flags, service configs, relevant cookie and storage state.
- Network conditions, proxy or VPN if used, simulated latency and bandwidth limits.
- Execution timestamp and runner timezone.

Test data should be created via repeatable fixtures or setup steps. Avoid relying on shared accounts whose state changes from other users' actions. Each test should prepare its own data, use unique identifiers during parallel execution, and clean up afterward. If a bug appears only with long-lived existing data, document how to build that state instead of merely writing "use old data."

For automated testing, lock runtime and browser versions in CI and record test tool versions. For example, a Playwright config can split projects by engine and device:

```ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  use: {
    baseURL: process.env.BASE_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium-desktop',
      use: { ...devices['Desktop Chrome'], browserName: 'chromium' },
    },
    {
      name: 'firefox-desktop',
      use: { ...devices['Desktop Firefox'], browserName: 'firefox' },
    },
    {
      name: 'webkit-desktop',
      use: { ...devices['Desktop Safari'], browserName: 'webkit' },
    },
    {
      name: 'webkit-mobile',
      use: { ...devices['iPhone 13'], browserName: 'webkit' },
    },
  ],
});
```

This is an illustrative example of project organization. Device descriptors only configure emulated viewports and device traits; they do not replace real mobile phone testing. Playwright WebKit is also not a direct proxy for every Safari release. For critical Safari compatibility requirements, add runs on real Safari across supported macOS or iOS versions. In CI, log Playwright version, OS image, and browser binary versions so future runs can reproduce exact conditions.

## 4. Executing the Matrix in Testing Workflows

Execute in tiers to receive fast feedback while controlling cost:

1. On pull requests, run smoke tests on a small P0 subset: page load, login, navigation, and one critical flow.
2. After merge or deployment to a test environment, run P0 regression across primary engines.
3. On schedule or pre-release, run P1, responsive checks, locales, network conditions, and representative devices.
4. When changes target a specific area, add relevant P2 combinations and focused exploratory testing.

Parallel execution reduces duration, provided each worker owns isolated data and sessions. Never let two workers edit the same record, share a test inbox, or overwrite the same download file. If the test environment shares resources, cap concurrency or allocate unique namespaces per run.

Set timeouts according to realistic behavior and environment; do not raise timeouts indefinitely to mask defects. Retries can help detect unstable tests, but must never turn a failure into a green result without preserving failure traces. When a test fails and then passes on retry, flag it as a flaky signal for investigation; record attempt count, initial error, and final result. Never automatically skip chronically failing tests without an assigned owner and resolution deadline.

Pipelines should store results per project, browser, and test. When a combination fails, readers must know exactly which matrix row was impacted. A generic "browser suite failed" summary is insufficient for root-cause tracking.

## 5. Recording Details for Others to Reproduce Failures

When a discrepancy surfaces, record it immediately while the failure is observable. A good report lets someone else recreate the exact conditions, perform the exact steps, and observe the same result. Minimum required fields:

| Information Group | Details to Record |
|---|---|
| Identification | Defect ID, discovery timestamp, reporter, severity |
| Build/Run | Environment, URL, build/commit, branch or release tag |
| Browser | Name, full version, engine; OS and version |
| Device | Device type, viewport, DPR, orientation, zoom, input method |
| State | Locale, timezone, account role, permissions, feature flags, data, and session state |
| Conditions | Network, setup steps, preconditions, and failure frequency |
| Reproduction | Numbered steps, expected result, actual result |
| Evidence | Screenshots, video, traces, console logs, network errors, and correlation IDs if available |

Reproduction steps must be specific and independently executable. For example, "open page and submit form" lacks detail. Instead write: "Sign in with an editor-role account; open Profile; set locale to `vi-VN`; enter a valid email address in the Email field; click Save; observe the notification and value after reloading the page." When data is sensitive, use approved test accounts and synthetic data.

The following template can be used in tickets or defect tracking systems:

```text
Title:
Build / commit ID:
Environment and URL:
Discovery date & time (with timezone):
Browser / version / engine:
OS / version:
Device / viewport / DPR / zoom:
Locale / timezone:
Test account / role:
Feature flags / data state:
Network conditions:

Preconditions:
1.
2.

Steps to reproduce:
1.
2.
3.

Expected result:
Actual result:
Frequency: always / intermittent / once
Other combinations tried and results:
Attached evidence:
Console / network / trace:
Severity and impacted flows:
Notes on masked or sanitized data:
```

Screenshots should show the relevant UI area and pre- or post-action state. Videos help when failures depend on interaction sequences, animations, or load timings. Traces and logs pinpoint requests, selectors, wait times, and JavaScript errors. When attaching HAR files, cookies, tokens, auth headers, or personal data, strip secrets before sharing. Never put real passwords or tokens into tickets, logs, or screenshots.

If a bug cannot be reproduced later, retain the original run's details. Record attempt counts, environment changes, and remaining evidence. Do not close reports as "not a bug" simply because a subsequent run passed; intermittent failures are data requiring investigation.

## 6. Triaging and Investigating Cross-Browser Discrepancies

Upon receiving a report, first verify whether the build and combination fall within supported scope. Then try reproducing with the same data, account, viewport, and network conditions. When possible, run the same test on a known-good combination to determine whether the defect is isolated to one engine or affects all environments.

A helpful investigation sequence:

1. **Confirm conditions:** Verify exact build, browser version, OS, locale, feature flags, and data state.
2. **Narrow scope:** Identify the minimal page, component, interaction, and state that trigger the bug.
3. **Compare evidence:** Inspect console, failed requests, responses, computed styles, element dimensions, focus, and event ordering.
4. **Check platform differences:** Unsupported APIs, CSS syntax, fonts, date formats, cookies, storage, permissions, CORS, or default control behavior.
5. **Classify root cause:** Product defect, environment config, invalid data, test defect, or flakiness.
6. **Verify fix:** Re-run the failing combination, related P0 combinations, and regression for the affected area.

For example, a button may be unclickable on touchscreens because the UI reveals the action only on hover. A form may look different due to system fonts or default control styling. A date may be parsed wrongly due to locale or timezone. A request may fail only when cookies are blocked or a browser applies tracking protection. Determine causes from evidence; avoid vague conclusions like "browser incompatibility."

For automated tests, inspect whether selectors depend on fragile DOM structure, whether actions wait on proper states, and whether data leaks across tests. Separate flaky tests from product defects via controlled re-runs and trace comparisons. If the failure reproduces consistently on a supported combination, open or update a defect. If only the test is unstable, create a test-fix task and track it separately; do not mask the issue with retries.

## 7. Maintaining the Matrix and Test Suite

Review the matrix periodically as browsers, operating systems, and user behaviors evolve. Document rationale and effective dates whenever updating the matrix. Signals prompting review include:

- Changes in support policies or contractual requirements.
- Analytics showing rising usage of new browsers or devices.
- Browser versions approaching or reaching end-of-support.
- Major shifts in engines, web APIs, CSS, authentication, or privacy policies.
- Recurring defects on a specific combination or UI area.
- Rising execution costs without proportional coverage gains.

When retiring a combination, record the decision, approver, end date, and rationale. When adding a combination, state the new risk or requirement it covers. Avoid keeping unsupported configs indefinitely; equally, never drop a combination solely because it slows down pipelines if users or support commitments still depend on it.

Maintain the test suite alongside the matrix: replace fixed sleeps with state-based waits; use stable locators tied to roles or labels; provision independent data; keep assertions focused on user behavior; and store evidence on failure. Track flaky rates, execution duration, failure rates by browser project, and defects caught. These metrics let you tune the matrix using operational data instead of guesswork.

## 8. Pre-Completion Checklist for a Test Cycle

- [ ] Executed combinations match the published matrix version.
- [ ] Build, browser, OS, device, and configuration are recorded.
- [ ] Test data and accounts are prepared repeatably.
- [ ] Results are stored per browser, project, and test.
- [ ] Tests failing before passing on retry are still logged for flake investigation.
- [ ] Defects include reproduction steps, expected/actual results, and appropriate evidence.
- [ ] Logs and attachments are sanitized of secrets.
- [ ] Fixes are verified on the failing combination and related regression combinations.
- [ ] Matrix scope changes record rationale, owner, and effective date.

A well-maintained browser matrix is a living operational artifact: it links support scope, risks, test suites, pipelines, and defects. When every run preserves configurations alongside reproduction evidence, teams can compare results across releases, investigate failures faster, and maintain test suites grounded in real operational data.
