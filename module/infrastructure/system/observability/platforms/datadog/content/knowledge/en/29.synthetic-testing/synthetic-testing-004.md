# Browser tests for user journeys

A homepage returning HTTP 200 does not prove users can log in, add an item to their cart, or complete checkout. JavaScript can error after page load, buttons can be obscured on small screens, or an API can return success while the UI never transitions to a confirmation state.

A Browser test in Datadog Synthetic Monitoring simulates a journey in a browser and checks defined conditions. When run periodically from selected locations, it provides an active measurement for critical flows even when no real users are currently traversing them. [Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

This lesson builds a sandbox checkout journey, from designing states to recording steps, assertions, alerting conditions, and investigating results. The goal is to know which journey broke, where it broke, and what additional evidence is needed to operate the application.

## 1. Choose the right question for a browser test

A browser test should answer a sufficiently specific question, such as:

> With a valid test account, from the selected location and browser configuration, can a lab product be added to the cart and receive a sandbox checkout confirmation?

This is a conditional check. It does not prove all accounts, devices, data sets, or network regions work properly.

| Tool / signal | Appropriate question |
|---|---|
| API test | Does the endpoint return the right status, content, and timing? |
| Multistep API test | Does the transaction chain at the API layer pass its steps? |
| Browser test | Do the UI and its dependencies together produce the expected user outcome? |
| RUM | What are real users experiencing on actual devices and journeys? |
| APM, logs, metrics | How are internal components behaving around failures or latency? |

Datadog provides different Synthetic test types for APIs, browsers, and mobile apps. A browser test with a small viewport is still a web check inside a browser; it does not turn into native Android/iOS binary testing. [Synthetic test types](https://docs.datadoghq.com/getting_started/synthetics/).

A browser test is also not a load test. A periodically running journey helps detect functional breakage or performance shifts under its own conditions; load capacity testing requires separate planning and tools.

## 2. Write the journey contract before recording actions

A short contract helps prevent creating a long recording without knowing what success looks like.

```text
Journey name: Sandbox checkout for lab product
Environment: staging/lab
Starting point: Login URL of the lab application
Identity: Synthetic account with sandbox test-purchase permissions
Data: Fixed product SYNTHETIC-DEMO, controlled lab inventory
Path: login → catalog → details → cart → sandbox checkout
Success: New confirmation from this run, right product and state
Side effects: Sandbox data only, no real payment/shipping
Cleanup: Clear test cart/order per lab system contract
Owner: Team responsible for the checkout flow
```

Product names, URLs, and attributes here are conventions for the practice app, not default fields auto-created by Datadog. Use your own lab domain; do not record a real transaction just to see if the recorder works.

### Turn the journey into verifiable states

```mermaid
flowchart LR
    A[Login page] -->|Submit lab credentials| B[Lab account catalog]
    B -->|Select demo product| C[Details page for exact product]
    C -->|Add to cart| D[Cart with exact item and quantity]
    D -->|Sandbox checkout| E[New confirmation and valid state]
    E --> F[Clean up test data]
```

Each arrow is an action; each node needs state evidence. Being able to click a button only proves the browser could interact with an element. Post-click conditions prove the application executed the intended business step.

An assertion merely searching for the word "Success" anywhere on the page might accidentally match an old notice or unrelated element. It is better to check the exact confirmation region, product code, and state tied to the run if the app provides them.

### Keep scope tight enough to isolate failures

Do not bundle registration, email verification, profile editing, purchasing, and refunds into one long test just to cover many features. When an early step fails, everything behind it goes untested. Pick one critical flow and one clear endpoint; other branches can become separate tests.

If every post-login test repeats the exact same stable login steps, you might consider a reusable subtest. However, keep a test that actually exercises login when login itself needs monitoring; bypassing login with a pre-baked session changes the scope of evidence.

## 3. Prepare the execution environment and test configuration

In Synthetic Monitoring, create a Browser test per your account permissions. Interfaces may evolve, but the configuration choices to record still include starting URL, name/tags, browsers/devices, locations, schedule, and alert conditions.

Lab configuration example:

| Property | Illustrative value | Reason |
|---|---|---|
| Name | `[lab] checkout sandbox - main flow` | Name conveys flow and scope at a glance |
| Starting URL | `https://shop.lab.example/login` | Replace with an actual authorized URL |
| Tags | `env:lab`, `service:web-checkout`, `team:storefront`, `journey:checkout` | Filter results and identify owner |
| Initial browser/device | One supported desktop browser | Establish a baseline before expanding |
| Initial location | One suitable managed or private location | Reduce variables during initial debugging |
| Login credentials | Protected variables, lab account | Avoid hard-coding secrets in recordings |
| Schedule | Enable only after manual runs are meaningful | Avoid repeating config errors and side effects |

The `.example` domain is an illustrative placeholder, not a live site for running tests. Tags in the table are this lesson's suggested conventions; pick keys/values matching your managed system.

### Managed locations and private locations offer different perspectives

Managed locations fit websites reachable from the public internet. Private locations let checks run from a private network or custom site, such as an internal staging app. The worker needs network reachability to the app and the ability to exchange configs/results with Datadog per deployment docs. [Private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

A page that opens on a laptop running a VPN is not guaranteed to open from the chosen location. At the start, verify DNS, TLS, routing, proxies, and access controls from the execution site itself. Do not expose an internal app to the internet just to use a managed location.

Private-network and public-internet locations answer different questions. A passing internal test does not prove CDN/WAF/public DNS work; a failing public test does not prove the internal backend is broken.

### Choose the browser matrix by risk

Record browser, screen size, locale/timezone, and settings relevant to the journey. If prices or dates render by locale, assertions need to know which format they verify. If the flow uses responsive menus, desktop and small-screen checks are two distinct variants to observe separately.

Do not immediately multiply every browser × device × location before establishing a baseline. Pick the combination critical to the product, prove the test measures the right outcome, and then expand one dimension at a time to understand differences.

## 4. Record the journey and add assertions

Datadog lets you record interactions with the recorder and then edit or add manual steps. Record only actions needed for the flow; accidental clicks, exploratory navigation, and personal setup steps should not become part of the test.

Before recording login, start unauthenticated. The recorder could reuse a personal browser session, showing post-login screens immediately and omitting steps needed in test execution. Documentation recommends using the recorder's incognito mode for an isolated recording session. [Testing applications that require login](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/).

Design blueprint for the lab app:

| Step | Action | Evidence to verify |
|---|---|---|
| 1 | Open starting URL | Login form of the right app appears |
| 2 | Enter username/password from variables | Correct fields receive input; no literal secrets stored |
| 3 | Click log in | Lab catalog/account area appears |
| 4 | Select demo product | Details page shows SKU `SYNTHETIC-DEMO` |
| 5 | Click add to cart | Cart holds exact item, quantity, and expected lab data |
| 6 | Choose sandbox checkout | App follows the sandbox checkout flow |
| 7 | Check confirmation | Confirmation region contains state and info of the new test transaction |
| 8 | Clean up data if contract requires | Prevent this run's state from breaking the next run |

Step names should describe meaning, such as "Cart contains demo item," instead of just "Click 5." This helps alert recipients see which stage of the journey was blocked.

A recording should end with an assertion verifying the expected state. If cleanup runs at the end, keep the business-outcome assertion before cleanup and add an appropriate assertion for the final state; do not let successful deletion mask a failed checkout. [Browser test steps](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/).

## 5. Assertions must verify outcomes, not just presence

You can use assertions on elements, text content, attributes, URL, or JavaScript conditions depending on the situation. Pick the simplest type that expresses the contract; there is no need to write JavaScript if a content assertion suffices.

Suppose the lab app provides a confirmation region like this:

```html
<section data-testid="checkout-confirmation"
         data-mode="sandbox"
         data-status="confirmed">
  <h1>Checkout complete</h1>
  <p data-testid="confirmed-product">SYNTHETIC-DEMO</p>
  <p data-testid="confirmation-id">LAB-824613</p>
</section>
```

This is illustrative HTML defined by the lab app. `data-testid` is not an attribute Datadog adds automatically. Confirmation IDs are dynamic, so do not assert literal `LAB-824613` across all runs.

Levels of evidence:

| Assertion | What does it catch? | Remaining gap |
|---|---|---|
| URL contains confirmation path | Navigated to expected URL pattern | Page might not render right data |
| Checkout confirmation region exists | Result structure is present | Could be stale/empty region or wrong status |
| Region content has demo product | Result relates to exact item | Not sure a new transaction was created |
| Status attribute is confirmed | Matches defined UI state | Need to know where UI gets status from |
| Has new confirmation ID tied to run | Stronger evidence of new result | Still does not prove all post-processing finished |

In the lab, use built-in assertions for content/attributes on the exact region. If a specific combination of conditions must be checked, a JavaScript assertion reading the DOM can return a boolean, such as:

```javascript
const region = document.querySelector(
  '[data-testid="checkout-confirmation"]'
);
const product = region?.querySelector(
  '[data-testid="confirmed-product"]'
)?.textContent?.trim();
const confirmationId = region?.querySelector(
  '[data-testid="confirmation-id"]'
)?.textContent?.trim();

return Boolean(
  region &&
  region.getAttribute('data-mode') === 'sandbox' &&
  region.getAttribute('data-status') === 'confirmed' &&
  product === 'SYNTHETIC-DEMO' &&
  confirmationId
);
```

This fragment is for a JavaScript assertion on the active page in the lab example. It checks only the current DOM, not whether the confirmation ID is fresh or persisted on the backend. To verify correlation with the run, you need correlation/expected values supplied by the test flow and separate assertions. [JavaScript assertions](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/#test-your-ui-with-custom-javascript).

Do not mutate the DOM or app state directly to make assertions pass. When a test needs to verify user behavior, perform real interactions and read the resulting state. Changing `data-status` via script destroys the meaning of the measurement.

With multiple tabs or popups, ensure the page interacted with is the target of the assertion. A right URL in another tab is insufficient if the test inspects content on the current page.

## 6. Keep interaction targets stable across UI changes

Datadog uses multiple reference points to locate elements instead of relying on a single selector. When a writer-specified selector is needed, CSS or XPath can be used in advanced options and verified with Highlight. [Element location](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#locate-an-element).

A design choice for the lab app is maintaining a finite UI contract:

```css
[data-testid="login-username"]
[data-testid="login-password"]
[data-testid="login-submit"]
[data-testid="product-SYNTHETIC-DEMO"] [data-testid="add-to-cart"]
[data-testid="checkout-confirmation"]
```

Use custom locators when there is a specific reason, such as two buttons sharing the same label for two different products. First inspect what the recorder picked and the highlight result; do not replace all default locators just out of CSS habit.

A positional selector like `div:nth-child(4) button` can change meaning if a banner is added. Build-generated random classes can also change every release. If customization is needed, pick attributes expressing stable roles and narrow to the appropriate container.

For example, a page has three "Add to cart" buttons. The test must click the button for `SYNTHETIC-DEMO`, not whichever button happens to appear first. After clicking, still check the cart for the right product to catch a valid locator picking the wrong target.

Documentation provides an option to fail if the user-specified locator does not match or fall back to the default algorithm. Make that choice deliberately: fallback helps with minor UI tweaks, but must not let the test silently select a different object from the contract. [User specified locator](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#user-specified-locator).

## 7. Wait for state and separate timeouts from performance criteria

SPAs often render a shell first and fetch data afterward. "Page loaded" does not always mean the cart has data or the checkout button is ready. Use a meaningful condition at state transitions—such as the cart region containing the demo product—before interacting further.

Test steps have a timeout for finding/acting on the target; current docs state a default of 60 seconds configurable in advanced options. This is a test waiting mechanism, not a commitment that users have a good experience at 60 seconds. [Step timeout](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#timeout).

If the UI normally takes 1 second, adding a hard 10-second wait on every screen slows every run, still fails if 11 seconds are needed, and hides regressions. Only add fixed waits when a state condition cannot express the reason; document why and review when the app changes.

Distinguish:

```text
Timeout waiting for confirmation region: limit so the test does not hang forever
Flow performance threshold:              separate target defined by the product
Test duration:                           includes steps, waits, and related overhead
Backend span duration:                   processing traced on the backend
```

A test passing after 40 seconds may still be far too slow for users. Conversely, an assertion failing because an element was not found might be a wrong selector rather than API latency.

### Do not allow critical steps to be skipped

Optional popups might not appear on every run. If using continue-on-step-failure, check whether the option still marks the overall test as failed; continuing execution and final status are two separate decisions. [Optional step behavior](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#optional-step).

Keep login, adding the item, checkout, and outcome assertions as mandatory points in this flow. Do not mark them optional just to keep dashboards green. When dismissing a popup, target that exact popup; do not click a generic area that could accidentally accept another action.

## 8. Variables, login, and test data

Separate shared values from recordings: per-environment URLs, usernames, passwords, and fixture data. Global variables managed in Synthetic Settings can be imported into tests; use scope-clear names such as `LAB_CHECKOUT_USERNAME` to reduce mix-ups between lab and production. [Synthetic global variables](https://docs.datadoghq.com/synthetics/platform/settings/#global-variables).

For secrets, enable obfuscation, restrict access, and use dedicated test accounts. Obfuscating a variable does not mean everything the app renders is masked in screenshots or network artifacts. Evaluate both input data and what test results may store. [Synthetic Monitoring data security](https://docs.datadoghq.com/data_security/synthetics/).

In input steps, reference variables via recorder mechanisms, such as `{{ LAB_CHECKOUT_USERNAME }}`, instead of literals. Do not store a real password in the recording and merely rename the step "hidden password."

### Decide whether to measure login or only post-login features

These two tests have different scopes:

| Design | What it measures | What cannot be inferred |
|---|---|---|
| Record UI login then checkout | Journey including authentication and checkout | All login methods work |
| Configure auth/session to enter feature directly | Checkout within a pre-granted context | User login UI/SSO works |

Headers/cookies or auth mechanisms in configuration can assist tests, but understand how they apply at runtime. Do not rely on cookies present on a laptop and assume workers share that session. [Browser test authentication options](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/#leverage-browser-test-configuration-options).

For TOTP, Datadog has an MFA variable to generate codes from a secret via supported mechanisms; configure the secret for the lab account and restrict access accordingly. Do not enter a static OTP into a recording and expect it to work in future runs. [TOTP in browser tests](https://docs.datadoghq.com/synthetics/guide/browser-tests-totp/).

If a WAF/IdP blocks automation, identify Synthetic traffic and coordinate test-scope configuration with operations. Do not disable bot protection or MFA for all users just so tests pass. How test traffic is permitted must also be documented in the contract, as it can alter the path compared to real users. [Identify Synthetic bots](https://docs.datadoghq.com/synthetics/guide/identify_synthetics_bots/).

### Every run must tolerate retries and parallel execution

Two locations may check out simultaneously; a fast retry can repeat a transaction just created before confirmation rendered. Design fixtures before enabling schedules:

- Use sufficiently stable sandbox products/data independent of real stock or random banners.
- Supply per-attempt correlation when the lab system supports it; the backend must handle repeats per the appropriate contract.
- Do not let multiple runs share one cart where one test deletes another's item.
- Cleanup should target only the attempt's data, and you still need a mechanism to clear stale data if a test stops mid-way.

A cleanup subtest can be configured to always run when earlier steps fail. This is a best-effort cleanup inside the test flow, not a guarantee resources will always be deleted if a worker or network fails. [Conditional logic and cleanup](https://docs.datadoghq.com/synthetics/guide/conditional-logic-subtests/).

## 9. Schedule, matrix, and alert conditions

Before enabling a schedule, perform a positive control in the lab: a healthy flow must pass with strong outcome assertions. Then introduce a controlled change so assertions fail, and restore it. A test that stays green even on wrong outcomes does not yet provide reliable operational signal.

Different test execution modes serve different purposes: scheduled monitoring to detect incidents over time, manual runs to verify config or investigate, and CI runs to evaluate changes. Alerting behavior depends on run type and test state; do not automatically equate a failed CI run with a production monitor Alerting. [Understanding Synthetic monitor alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

### Estimate execution counts before expanding

At a 5-minute frequency, 2 locations, and 2 browser/device combinations, basic estimate:

```text
Scheduled slots per day = 24 × 60 / 5 = 288
Baseline attempts ≈ 288 × 2 × 2 = 1,152 per day
```

This model estimates execution demand for the illustrative matrix, excluding retries, manual/CI runs, subtests, and exact scheduling mechanics. It is not a billing formula. Check usage and your active plan when making cost decisions.

A long test also consumes more worker/location resources and creates more side effects than a short one. Rather than expanding everything at once, you can monitor the core flow frequently on a small matrix and run a wider compatibility matrix as needed for releases.

### Distinguish three tuning levers

| Lever | Intended effect | Trade-off |
|---|---|---|
| Increase frequency | Earlier opportunities to observe incidents | More runs and test transactions |
| Fast retries | Re-check after failure before finalizing location state | May mask brief errors and add latency/attempts |
| Duration/location rules | Choose scope and persistence of errors needed to notify | May miss single-region issues if set too broadly |

A test with `n` fast retries can execute up to `n + 1` attempts for that run, counting the original and retries. Do not raise retries to compensate for unstable locators. [Fast retry behavior](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#fast-retries).

For example, a lab policy might require a 3-minute persistent failure with any 2 of 3 locations, plus a small retry count. This is an illustrative choice; assess single-region failure impact before applying to real systems. Inspect the monitor config itself and its timeline to confirm alerts/recoveries, rather than inferring them by counting a few run rows.

Detection timing depends on when the incident begins relative to the schedule, test length, retries, and evaluation time. "Runs every 5 minutes" is not a guarantee that alerts always arrive 5 minutes after an error starts.

### Write notifications clear enough to start investigation

Notifications should include journey name, environment, suspected impact, owner, and first check. Suggested content example:

```text
Sandbox checkout is failing the contract on the monitored matrix.
Inspect the failed run and the first step failing its assertion.
Check frontend/network errors and checkout traces if available.
Owner: storefront team.
Runbook: internal link provided by operations team.
```

When using Datadog template variables to add step descriptions or run info, select variables from current docs/UI, preview both alert and recovery, and avoid putting secrets or extracted payloads into messages. [Browser notification template variables](https://docs.datadoghq.com/synthetics/notifications/template_variables/browser/).

## 10. Investigate from failed step down to internal systems

When a failure happens, pinpoint a specific run: test version, timestamp, location, browser/device, and run type. In browser test results, use steps, screenshots if stored, errors, and resources to see what state occurred. Compare against a recent passing run under equivalent conditions. [Browser test results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

A useful investigation order:

1. Check the first failed step, expected/actual, and the immediately preceding action.
2. Verify the app is on the right page, account, and state.
3. Check whether the element was missing, present with wrong content, or not interactable.
4. Cross-check requests/errors around that step and the active release.
5. Follow the trace to the backend if integrated, then inspect related logs/metrics.
6. Classify the cause and save evidence before editing the test or application.

Do not assume every logged JavaScript error is the cause. An unrelated warning may appear in both passing and failing runs; chronological order, relation to requests/steps, and release changes determine whether a hypothesis holds.

| Initial evidence | Possibility to check | Next evidence |
|---|---|---|
| Cannot open Starting URL | DNS, TLS, routing, proxy, or location access | Connection errors and comparison with other locations |
| UI shows login despite test expecting logged in | Credentials, SSO, session, or fixture | Login step, redirects, and lab account state |
| Button not found | Selector, new UI, loading, or layout | Screenshot/state and locator target |
| Button clicked but cart wrong | Wrong item picked, stale state, or app bug | Item ID, cart response, and attempt correlation |
| Confirmation missing after failed request | API/backend or dependency | Status/resources and corresponding trace |
| Only one browser/device fails | Layout, JS compatibility, or test config | Run at same location and release on another combination |
| Only private location fails | Internal network or worker, or internal app | Worker health, access path, and other tests on same location |

### Conditional APM linking

Backend endpoints must be instrumented and use compatible distributed tracing. For browser tests, Synthetic Settings has a configuration for URLs allowed to receive APM integration headers; when matching endpoints are traced, test results can link to that request's trace. [Synthetic APM](https://docs.datadoghq.com/synthetics/platform/apm/), [APM integration settings](https://docs.datadoghq.com/synthetics/platform/settings/#apm-integration-for-browser-tests).

Restrict URLs to necessary endpoints within test scope. Do not allow every domain to receive tracing headers just to try finding a trace. When links are missing, check the allowlist, instrumentation, and propagation across hops before claiming the request never reached the backend.

In the trace, look for slow/error spans tied to the resource of the step under investigation. Then open correlated logs or service/dependency metrics in the same window. Total browser step duration also includes rendering, network, and UI waits; do not attribute that entire duration to one backend span.

### Monitor uptime and run pass rate are calculated differently

Do not divide passing runs by total runs and treat that as the global uptime displayed in the UI. Alerting docs describe global uptime based on how long the monitor is in a healthy state; retries and alert policies affect how failures appear. Recovery also does not mean every location is passing if the alert condition is no longer met. [Global uptime and monitor state](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#global-uptime-and-alert-state).

When reporting, explicitly state whether you are citing run pass rate, monitor uptime, test duration, or a page performance metric. Keep time range, matrix, and test version comparable when making comparisons.

## 11. Practice exercise: prove the test separates right from wrong

Run on the described lab app using synthetic data. Do not induce errors in production or send real transactions.

### A. Baseline

Create a test with one browser/device and one reachable location. Record login, product selection, adding to cart, and sandbox checkout. Replace literal credentials with variables, name steps, and add assertions at key boundaries plus final outcome assertions.

Run a positive control and record run ID, test version, timestamps, and appropriate screenshots/evidence. Confirm the test started from the defined initial state rather than inheriting a cart or confirmation left over from an earlier attempt.

### B. Negative control for assertions

In the lab configuration under verification, change the expected product to a nonexistent value, such as `DELIBERATELY-WRONG-DEMO`, and run again. The test should fail at the relevant assertion; the UI can still work fine. Record this as an expected error from changing the expected value, then restore the right assertion.

This test confirms assertions execute and distinguish wrong outcomes; it does not prove the whole flow is bug-free. If the test still passes, check whether the right test version ran, whether assertions are optional/skipped, and whether they truly target the intended data region.

### C. Controlled application failure

If the lab supports fault injection for the sandbox checkout endpoint, use an error mode scoped solely to the test request/account per lab procedures. Observe where the test fails, which resource failed, and whether traces help pinpoint the cause. Do not add fault injection if the environment lacks proper isolation.

An API error can cause the UI assertion step to fail later than the click step. Distinguish detection point from origin: an empty confirmation screenshot is the symptom; the failed request and backend span point toward the source.

### D. Restore and verify subsequent runs

Remove the wrong expected value or lab fault mode, re-run the baseline, and confirm test data cleans up properly. Expand by one browser/device or location while keeping the same contract, and explain differences if any appear.

When ready to enable schedules, review alert policies and recipients for the lab environment so test results are not mistaken for production incidents. Steps here are practice instructions; this content does not imply a test was already created or executed in a Datadog account.

## 12. Maintain the test as an owned measurement

Whenever the app changes navigation, authentication, or checkout contracts, the test owner must confirm the test still measures the right outcome. Fixing a valid locator differs from loosening assertions until they no longer catch business errors.

Watch for signs of test degradation:

- Frequent fast retries are needed to pass while users still report brief failures.
- Waits/timeouts rise continuously without data-backed explanations.
- Critical steps become optional or get deleted to silence alerts.
- Lab accounts expire, shared data collides, or cleanup leaves stale junk.
- Editing one subtest alters many journeys' behavior simultaneously.
- Browsers/devices/locations expand without understanding cost and coverage impacts.

Screenshots, payloads, and replays if enabled can contain app data. Pick appropriate privacy options to limit artifacts while accepting that fewer artifacts make investigation harder. Do not assume an obfuscated secret variable protects all data rendered on the page. [Privacy options for Synthetics](https://docs.datadoghq.com/data_security/synthetics/#privacy-options).

If managing configurations as code, Datadog offers an API and Terraform to manage browser tests. Keep one clear source of truth and avoid UI/code overwriting each other; do not export real secrets into repositories. [Manage browser tests programmatically](https://docs.datadoghq.com/synthetics/guide/manage-browser-tests-through-the-api/).

A handover note should be brief enough for on-call use:

```text
Journey / environment / owner:
Starting point and success outcome to prove:
Account, fixture, and side effects:
Browsers/devices and locations:
Frequency, retries, and alert policy:
Variables and access permissions:
Mandatory business assertions:
Verified positive control and negative control:
Run ID/test version used as evidence:
APM/logs/metrics links if available:
Cleanup mechanism and remaining limitations:
```

The practice succeeds when learners build a journey with a clear contract, point out assertions proving the outcome, explain with evidence whether failures stem from the app or config, and understand how retries, matrices, and schedules interact. That forms the foundation for using browser tests as an active operational signal alongside real user experience and internal system telemetry.
