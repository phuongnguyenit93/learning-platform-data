# Collecting Screenshots, Videos, Traces, and Browser Console Logs

When a UI test fails, a message like "element not found" or "expected text but was empty" is rarely enough to explain what happened in the browser. The page might not have finished loading, an API request might have failed, JavaScript might have thrown an exception, layout might have shifted with viewport size, or a prior action might have left the application in an unexpected state. If only pass/fail results are stored, investigators must attempt to reproduce the bug in an environment that may have already changed.

**Screenshots, videos, traces, and browser console logs** are complementary forms of evidence. Screenshots show the UI at a single point in time. Videos show how an interaction session unfolded. Traces record the sequence of actions and related events such as DOM snapshots, network requests, and execution timings. The browser console captures JavaScript logs, warnings, and errors. When tied together with the same test ID, run ID, and correlation ID, this evidence helps teams pinpoint whether a defect belongs to the UI, application logic, API, or environment.

This lesson explains how to select evidence types, capture at the right moment, integrate capture into automation, store artifacts in CI/CD, and protect sensitive data. The goal is to produce an evidence bundle sufficient to understand and reproduce defects without inflating storage costs or leaking data from browser sessions.

After this lesson, learners can:

- Distinguish screenshots, videos, browser traces, network logs, and distributed traces.
- Choose capture timing and scope suited to each type of UI failure.
- Capture viewport, full-page, and element-level screenshots.
- Record browser session videos and ensure files flush before upload.
- Use Playwright traces, HAR files, and browser event listeners.
- Collect browser console messages, page errors, failed requests, and HTTP error responses.
- Integrate capture into teardowns, test hooks, and CI artifacts.
- Attach metadata, test IDs, attempt numbers, and correlation IDs to evidence.
- Mask sensitive data and control access and retention.
- Verify artifact completeness before closing defects.

## 1. Role of Each Evidence Type

No single artifact answers every question. Choose evidence based on what needs investigation.

| Evidence Type | What It Shows | Useful When |
|---|---|---|
| Screenshot | UI state at a moment in time | Broken layout, wrong text, button states, modals, or validation messages |
| Video | Sequence of actions and responses over time | Race conditions, animations, out-of-order actions, transient glitches |
| Browser trace | Sequence of actions, snapshots, timings, and browser events | Locator timeouts, navigation, slow requests, DOM mutations |
| HAR/network log | Recorded requests/responses, statuses, timings, and headers | API errors, redirects, timeouts, payloads, or dependencies |
| Browser console | JavaScript logs, warnings, and exceptions | Script errors, promise rejections, resource loads, or framework errors |
| Performance trace | Main-thread activity, rendering, scripting, and timing | Slow UI, long tasks, layout shifts, or jank |
| Distributed trace | Requests crossing gateways, services, and dependencies | Slow or failing API/backend behavior after UI actions |

### 1.1. Screenshots Capture Point-in-Time State

A screenshot proves what the page displayed at the moment of capture, but does not reveal preceding steps. A screenshot taken after a test fails might no longer reflect the failing state if the application navigated away or auto-dismissed a notification.

Capture right at the point of failure or when an important condition is observed. For layout bugs, also record viewport, device scale factor, browser, and window dimensions.

### 1.2. Videos Show Sequence

Videos help reviewers see which action occurred first, how the UI reacted, and when the error appeared. Videos do not replace logs because it is hard to identify exact failing requests, stack traces, or timed-out selectors from video alone.

Videos may be truncated, compressed, or miss certain frames depending on the browser/runner. Verify the video exists, plays properly, and covers the relevant time window.

### 1.3. Traces Provide Detailed Event History

Traces typically contain timelines, actions, snapshots, network activity, and metadata. For instance, Playwright Trace Viewer displays each action, before/after DOM snapshots, associated screenshots, and recorded requests/responses.

A browser trace is not the same as a distributed trace. A browser trace focuses on activity inside the automation session; a distributed trace follows requests through backend services. Both can be linked via trace ID or correlation ID if the application propagates context.

### 1.4. Browser Console Shows Client-Side Errors

The console can contain:

- JavaScript errors.
- Unhandled promise rejections.
- Framework or library warnings.
- Script, font, or stylesheet load failures.
- CORS or mixed content warnings.
- Debug output logged by the application.

The console does not necessarily contain every network error. An HTTP 500 request may generate no console error if the application handles the response gracefully. Therefore, capture both response statuses and failed requests.

## 2. Defining Capture Goals Before Running Tests

Before enabling every recording mechanism, define the diagnostic questions.

| Symptom | Primary Evidence | Supporting Evidence |
|---|---|---|
| Element not found | Screenshot, trace, and DOM snapshot | Console, network |
| Misaligned or broken layout | Viewport/full-page screenshot | Browser version, viewport, video |
| Unresponsive button | Video, trace, console | Requests/responses |
| Blank page or crash | Screenshot, page error, console | Trace, network |
| API returns error | Network log/HAR and response | Console, distributed trace |
| Slow page load | Trace timings, performance trace | Network log, video |
| Intermittent failure | Video, trace, console per attempt | Run metadata, environment |
| Cross-browser discrepancy | Screenshot and browser metadata | Trace, viewport, fonts |
| Background job fails to update UI | Video, trace, polling/network | Job ID, backend trace |

Not every test needs every artifact type. A unit/component test that does not launch a browser needs no video. A visual bug may need screenshots and viewport info more than a full HAR capture.

### 2.1. Tiered Capture Levels

Capture can be organized into three levels:

- **Basic level:** Test report, failure screenshot, and console errors.
- **Investigation level:** Add traces, failed requests/responses, and videos for unstable tests.
- **Deep-dive level:** Add HAR, performance traces, and distributed traces for timing or multi-service bugs.

Enabling heavy recording across the entire suite increases run times, artifact storage, and the risk of capturing sensitive data. Start with capture-on-failure or capture-on-retry, then expand when justified.

## 3. Designing Artifact Storage Conventions

Artifacts must be identifiable without opening every file to guess which test produced them.

### 3.1. Directory Structure

A reference structure:

~~~text
artifacts/
  run-2026-12-11-1842/
    checkout/
      test-create-order/
        attempt-1/
          screenshot-failure.png
          video.webm
          trace.zip
          browser-console.json
          network-errors.json
          metadata.json
          test-result.xml
~~~

Directory names should contain run ID, test ID, and attempt. Never include emails, customer names, tokens, or personal data in filenames.

### 3.2. Minimum Metadata

Each artifact group should include metadata:

| Field | Purpose |
|---|---|
| `run_id` | Identifies the CI or local execution |
| `test_id` | Identifies the test case |
| `attempt` | Distinguishes retry attempts |
| `timestamp` | Capture timestamp and timezone |
| `commit/build` | Source version under test |
| `browser/version` | Browser and engine version |
| `operating_system` | Runner OS and architecture |
| `viewport` | Width, height, and device scale factor |
| `locale/timezone` | Formatting and time context |
| `environment` | Test environment, containing no secrets |
| `test_data_ref` | Sanitized fixture ID or namespace |
| `correlation_id` | Links browser requests to backend logs |
| `artifact_refs` | Paths to screenshots, videos, traces, and logs |

### 3.3. Sample Metadata Manifest

~~~json
{
  "run_id": "UI-CI-1842",
  "test_id": "checkout.create-order",
  "attempt": 1,
  "commit": "7f3a2c1",
  "browser": {
    "name": "Chromium",
    "version": "recorded-by-runner"
  },
  "viewport": {
    "width": 1440,
    "height": 900,
    "device_scale_factor": 1
  },
  "environment": "staging-test",
  "correlation_id": "corr-ui-1842",
  "artifacts": {
    "screenshot": "screenshot-failure.png",
    "video": "video.webm",
    "trace": "trace.zip",
    "console": "browser-console.json"
  }
}
~~~

This is an illustrative format. In real runs, browser/version, commit, timestamp, and artifact references must come from the runner. Do not record cookies, authorization headers, or storage state in manifests.

## 4. Capturing Screenshots at the Right Time

### 4.1. Viewport Screenshots

A viewport screenshot captures what is currently visible inside the browser content area. It is usually strong evidence for button positioning issues, modals, toasts, validation messages, or screen state at failure.

With Playwright:

~~~javascript
await page.screenshot({
  path: "artifacts/screenshot-failure.png"
});
~~~

Screenshots default to the viewport. Save viewport dimensions as well so reviewers understand the frame size.

### 4.2. Full-Page Screenshots

A full-page screenshot captures the entire vertical length of the page, useful for long layout bugs, missing content, or displaced sections.

~~~javascript
await page.screenshot({
  path: "artifacts/full-page.png",
  fullPage: true
});
~~~

Full-page capture can produce huge images and may not accurately reflect lazy-loaded content outside the viewport. If the page loads content on scroll, scroll or trigger loading before capturing.

### 4.3. Element Screenshots

Element screenshots focus on a single component such as a form, table, modal, or card:

~~~javascript
await page.locator("[data-testid='checkout-summary']")
  .screenshot({ path: "artifacts/checkout-summary.png" });
~~~

Before capturing, verify the element exists and is capturable. If the locator times out, that timeout itself is evidence; do not simply catch the exception and skip capturing without saving the current page state.

### 4.4. Screenshots in Selenium

Selenium WebDriver supports screenshots via `TakesScreenshot`:

~~~java
File screenshot = ((TakesScreenshot) driver)
    .getScreenshotAs(OutputType.FILE);

Files.copy(
    screenshot.toPath(),
    Path.of("artifacts", "screenshot-failure.png"),
    StandardCopyOption.REPLACE_EXISTING
);
~~~

Import `File`, `Files`, `Path`, `StandardCopyOption`, `TakesScreenshot`, and `OutputType` as needed for the project. The driver must still be alive at capture time; capturing after `driver.quit()` will fail.

Standard WebDriver screenshots capture the viewport. Full-page screenshots are not uniformly standardized across all browsers/drivers. If full-page capture is needed, use browser-specific APIs or a verified solution in the project environment and document the capture method.

### 4.5. Masking Sensitive Areas

Screenshots can contain names, emails, addresses, phone numbers, payment details, or internal data. Use synthetic test data and mask sensitive regions before saving or sharing.

Playwright supports masking locators in screenshots:

~~~javascript
await page.screenshot({
  path: "artifacts/screenshot-safe.png",
  fullPage: true,
  mask: [
    page.locator("[data-testid='customer-email']"),
    page.locator("[data-testid='payment-reference']")
  ]
});
~~~

Masking applies only to the specified regions. If a locator is not found or content sits inside a canvas/video, use another safeguard. Do not treat masking as an absolute guarantee; review artifacts before sharing them with people lacking data access rights.

### 4.6. When Should You Capture?

Capture:

- Immediately when an assertion fails.
- Before teardown closes the browser or navigates away.
- When an abnormal state is detected that might disappear.
- Before and after a critical action if comparison is needed.
- On test retries to distinguish the first attempt from subsequent attempts.

Do not capture excessively without clear purpose. Taking one image before an action, one after, and one at failure is often sufficient.

## 5. Recording Browser Session Videos

### 5.1. When Videos Are Useful

Videos are particularly helpful for:

- Stalled animations or transitions.
- Clicks firing before an overlay disappears.
- Sluggish or flickering UI updates.
- Race conditions in tests.
- Action-order-dependent bugs.
- Short-lived toasts or dialogs.

Videos should accompany traces or console logs when technical root cause analysis is needed. Videos show only what the user sees.

### 5.2. Recording Video with Playwright

Video recording can be enabled when creating a browser context:

~~~javascript
const context = await browser.newContext({
  recordVideo: {
    dir: "artifacts/videos"
  }
});

const page = await context.newPage();

try {
  await page.goto(baseUrl);
  await runScenario(page);
} finally {
  await context.close();
}
~~~

Closing the context is essential to finalize and flush the video file. If only the page is closed or the process terminates abnormally, the video may not flush completely. Save the artifact path provided by the runner or retrieved from the video object per your Playwright version's API.

### 5.3. Retaining Video Only on Failure

With Playwright Test, configure videos to be kept only when a test fails:

~~~javascript
// playwright.config.js
export default {
  use: {
    video: "retain-on-failure",
    screenshot: "only-on-failure",
    trace: "retain-on-failure"
  }
};
~~~

Mode names must match the project's Playwright Test version. When using another runner or Playwright Library directly, manage video recording and retention in custom code/hooks.

### 5.4. Recording Video Metadata

Save alongside the video:

- Test ID and attempt.
- Browser/version.
- Viewport and device scale factor.
- Start/end timestamps.
- Video duration.
- Time of failure, if applicable.
- Trace/screenshot from the same attempt.
- Correlation ID.

Do not rely on timestamps in filenames as the sole linkage key, as clock precision and timezones can differ across runners.

## 6. Collecting Playwright Traces

### 6.1. What Does a Trace Record?

Playwright Trace Viewer can provide:

- List of executed actions.
- Action start/end timestamps.
- Before/after DOM snapshots for actions.
- Timeline screenshots if enabled.
- Network requests/responses.
- Console messages and page errors.
- Source or call locations in certain configurations.

Traces answer "what did the test do before failing?" and "what state did the browser see at that moment?".

### 6.2. Starting and Stopping Traces with Playwright Library

~~~javascript
await context.tracing.start({
  screenshots: true,
  snapshots: true,
  sources: true
});

try {
  await runScenario(page);
} finally {
  await context.tracing.stop({
    path: "artifacts/trace.zip"
  });
}
~~~

Call `tracing.stop()` before closing the browser context. If the test runner already manages traces automatically, do not start a duplicate manual trace without reason.

### 6.3. Configuring Traces in Playwright Test

In Playwright Test, trace settings can be configured under `use`:

~~~javascript
export default {
  use: {
    trace: "retain-on-failure"
  }
};
~~~

Another option is `on-first-retry`, which captures traces on the first retry. Choose based on goals:

- `on`: Record every run; large storage footprint.
- `on-first-retry`: Record the first retry to investigate flaky tests.
- `retain-on-failure`: Keep traces for failing tests.
- `off`: Disable trace recording.

Check supported values in your current runner version before changing configuration.

### 6.4. Opening and Reading Traces

Trace ZIP files can be opened with Playwright Trace Viewer. When analyzing:

1. Select the relevant test and attempt.
2. Inspect the action timeline to find the last operation before failure.
3. Open before and after snapshots of the action.
4. Inspect locator, selector, and element state.
5. Inspect related requests/responses.
6. Cross-check console messages and page errors.
7. Note timings, timeouts, and correlation IDs.

Do not simply send a trace file to someone without noting the test ID, attempt, and reason for capture.

### 6.5. Traces Do Not Replace Distributed Traces

Browser traces show request URLs, timings, and statuses. They do not necessarily reveal which internal service was slow or whether a backend transaction rolled back. When backend tracing is needed, propagate trace context per the active standard—such as W3C Trace Context via `traceparent`—then correlate browser evidence with the distributed tracing platform.

## 7. Collecting HAR and Network Evidence

### 7.1. What Is HAR?

HAR (HTTP Archive) is a structured format recording HTTP requests and responses, typically including URLs, methods, statuses, headers, timings, and optional body content.

HAR is useful when investigating:

- APIs returning 4xx/5xx.
- Redirected requests.
- Failed CORS or preflights.
- Timed-out or canceled requests.
- Payloads differing from expectations.
- Slow responses or missing headers.

HAR does not replace the browser console or videos. It focuses on network exchanges.

### 7.2. Recording HAR with Playwright

Playwright `BrowserContext` supports HAR recording at context creation:

~~~javascript
const context = await browser.newContext({
  recordHar: {
    path: "artifacts/network.har",
    mode: "full",
    content: "omit"
  }
});

try {
  const page = await context.newPage();
  await runScenario(page);
} finally {
  await context.close();
}
~~~

Close the context to finalize HAR writing. `mode` and `content` options must match the Playwright version in use. If bodies are unnecessary, consider omitting content to reduce size and data exposure risk.

### 7.3. Logging Failed Requests and Responses via Event Listeners

Network errors can be collected directly inside tests:

~~~javascript
const networkErrors = [];

page.on("requestfailed", request => {
  networkErrors.push({
    type: "requestfailed",
    method: request.method(),
    url: request.url(),
    failure: request.failure()
  });
});

page.on("response", response => {
  if (response.status() >= 400) {
    networkErrors.push({
      type: "http-error",
      status: response.status(),
      method: response.request().method(),
      url: response.url()
    });
  }
});
~~~

A request failing at the network layer differs from an HTTP 500 response. An HTTP 500 still has a response; `requestfailed` generally means no complete response arrived or the request was aborted/dropped on the network. Distinguish the two types in reports.

### 7.4. CORS and Preflight

When a browser calls a cross-origin API, an `OPTIONS` preflight request may precede the main request. If preflight fails, the business request may not even be sent. Network evidence should retain `OPTIONS` requests and relevant response headers like `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.

Do not simply see a missing `POST` request and conclude the frontend never called the API; check preflights and console CORS errors.

### 7.5. Risks of HAR Files

HAR files can contain:

- Cookies and session identifiers.
- `Authorization` headers.
- Request/response bodies.
- URLs with sensitive query parameters.
- Personal data or proprietary business details.
- Responses containing internal information.

Never store full HAR files in public artifacts. Filter or strip sensitive content, restrict access permissions, and enforce retention limits.

## 8. Collecting Browser Console Logs and JavaScript Errors

### 8.1. Classifying Console Messages

Browser consoles can record several message types:

- `log`: Debug info.
- `info`: Informational messages.
- `warning`: Warnings.
- `error`: Errors.
- `debug`: Browser-dependent detailed diagnostics.

Do not treat every warning as a defect. Classify by severity, origin, and impact on test behavior. Some warnings originate from extensions, browser policies, or third-party libraries.

### 8.2. Collecting Console Logs with Playwright

~~~javascript
const consoleMessages = [];
const pageErrors = [];

page.on("console", message => {
  consoleMessages.push({
    type: message.type(),
    text: message.text(),
    location: message.location()
  });
});

page.on("pageerror", error => {
  pageErrors.push({
    name: error.name,
    message: error.message,
    stack: error.stack
  });
});
~~~

The `console` event captures messages written to the browser console. `pageerror` captures unhandled exceptions on the page. Both complement each other.

### 8.3. Collecting Console Logs with Selenium

With ChromeDriver, browser logging can be enabled via capabilities:

~~~java
LoggingPreferences logging = new LoggingPreferences();
logging.enable(LogType.BROWSER, Level.ALL);

ChromeOptions options = new ChromeOptions();
options.setCapability("goog:loggingPrefs", logging);

WebDriver driver = new ChromeDriver(options);

try {
    // Execute test.
    LogEntries entries = driver.manage().logs().get(LogType.BROWSER);
    for (LogEntry entry : entries) {
        System.out.println(entry.getLevel() + ": " + entry.getMessage());
    }
} finally {
    driver.quit();
}
~~~

This example targets ChromeDriver configurations supporting browser logs. Log availability and activation differ across browsers/drivers; for Selenium Grid or WebDriver BiDi, verify supported capabilities for your version.

Write logs to structured artifacts rather than only printing to test runner stdout. When available, save timestamp, level, source URL, and message.

### 8.4. Distinguishing Console Errors from Request Failures

Examples:

- JavaScript calls `fetch()` and receives HTTP 500 while handling the response: there may be a failed network response with no console error.
- A downloaded script returns 404: both a network error and a console message may appear.
- An uncaught promise rejection occurs: a page error or unhandled rejection may fire.
- A request is blocked by CORS: both a request failure and a corresponding console message may appear.

For complete analysis, collect console messages, page errors, and network events in parallel.

### 8.5. Limiting Log Size

Console output can grow huge. Limit it by:

- Retaining only warnings/errors.
- Retaining only messages from the application's origin.
- Retaining the last N messages before failure.
- Capping the size of each message.
- Ignoring messages classified as noise by policy.

Do not filter so aggressively that critical errors are dropped. When investigating flaky tests, keep enough timeline before and after the failure point.

## 9. Combining Screenshots, Videos, Traces, and Console Logs

The strongest evidence usually combines multiple artifact types from the same attempt, linked via metadata.

### 9.1. An Example Failure Chain

Suppose a test clicks "Create order" and never sees the confirmation page:

1. Screenshot shows the spinner still rotating.
2. Video shows the click occurred and the spinner never stopped.
3. Trace shows `POST /orders` took 15 seconds and timed out.
4. Network log shows the request received no response.
5. Console has no JavaScript exceptions.
6. Correlation ID helps the backend team locate the request in gateway logs.

From this evidence, the team can focus on network/backend latency instead of editing locators or CSS.

### 9.2. Unified Timeline

A manifest can record milestones:

| Timestamp | Event | Artifact |
|---|---|---|
| T0 | Open checkout page | Trace |
| T1 | Click Create order | Video/trace |
| T2 | Send POST /orders | HAR/network |
| T3 | Request timeout | Network log |
| T4 | Assertion timeout | Test report |
| T5 | Screenshot at failure point | Screenshot |
| T6 | Collect console and flush video | Console/video |

Timestamps should use a consistent timezone or ISO 8601 format with offsets. When comparing browser logs with backend logs, account for clock skew between machines.

### 9.3. Never Merge Artifacts Across Multiple Attempts

When tests retry, each attempt must have its own directory. Never overwrite the first failure's screenshot or trace with artifacts from a passing retry. Keeping attempts separate helps diagnose flakiness and compare conditions.

## 10. Integrating Capture into the Test Lifecycle

### 10.1. Capturing Before Closing the Browser

Screenshots, console logs, and traces must be collected while the page/context is still active. Videos and HAR files usually require closing the context to flush files. Therefore, teardown order matters:

1. Detect test failure or capture trigger.
2. Take screenshot.
3. Save console/network snapshot.
4. Stop trace and save file.
5. Close context to flush video/HAR.
6. Verify artifacts exist and have valid sizes.
7. Upload artifacts.
8. Close browser/process.

Closing the browser before capturing loses evidence. Failing to close the context properly leaves videos/HAR files incomplete.

### 10.2. Capturing on Assertion Failure

Use `try`/`catch`/`finally` inside tests or framework hooks:

~~~javascript
try {
  await runScenario(page);
  await assertExpectedState(page);
} catch (error) {
  await page.screenshot({
    path: "artifacts/screenshot-failure.png",
    fullPage: true
  });
  throw error;
} finally {
  await context.close();
}
~~~

Simplified example. In practice, if screenshot capture also fails, preserve the original test exception and log the capture error separately. Never let a secondary artifact-saving error hide the real reason the test failed.

### 10.3. JUnit and Selenium

With JUnit 5, integrate capture in an extension or `TestWatcher`. Design the extension to access the test's driver/page and capture before the driver quits.

A straightforward approach is holding the driver in test context, capturing inside `catch`, and then tearing down:

~~~java
try {
    checkoutPage.submitOrder();
    checkoutPage.assertConfirmation();
} catch (AssertionError | RuntimeException failure) {
    captureScreenshot(driver, artifactPath);
    captureBrowserLogs(driver, artifactPath);
    throw failure;
} finally {
    driver.quit();
}
~~~

This is a conceptual example. If `captureScreenshot` or `captureBrowserLogs` throws an error, catch it separately so it does not replace the original exception. For large suites, centralize this logic in a shared extension/hook instead of duplicating it across tests.

### 10.4. Avoiding Redundant Capture

If the framework already saves screenshots, videos, and traces on failure automatically, custom hooks can produce duplicates or slow down teardown. Designate one primary owner for each evidence type.

## 11. CI/CD Integration

### 11.1. Failure/Retry Capture Policy

A typical policy:

- Screenshot: Only on failure.
- Video: Retain on failure.
- Trace: Record on first retry or retain on failure.
- Console: Always collect errors/warnings, size-limited.
- Network errors: Save failed requests and 4xx/5xx responses.
- HAR: Enable per suite or when investigating API bugs.
- Performance trace: Enable only for performance tests.

Policies must balance diagnostic power, execution speed, and storage capacity.

### 11.2. Uploading Artifacts Even When Tests Fail

Pipelines must run the upload step unconditionally, even when the test command exits with a non-zero code. If upload only runs when tests pass, the most critical evidence is lost.

GitHub Actions example:

~~~yaml
- name: Run UI tests
  run: npm test

- name: Upload UI evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: ui-evidence
    path: artifacts/
    if-no-files-found: ignore
    retention-days: 7
~~~

This example illustrates structure only. Use actions/versions approved by your organization and set retention per internal policy. On other CI systems, use the equivalent always-run condition.

### 11.3. Artifact Upload Must Preserve Test Status

A successful artifact upload does not turn a failed test into a pass. Pipelines must separately record:

- Test exit code.
- Artifact upload outcome.
- List of generated artifacts.
- Whether uploaded artifacts are complete.
- Artifact links or IDs in the report.

If upload fails, keep the test status as failed and record an evidence-collection error so the team knows evidence is missing.

### 11.4. Storage Size and Retention

Monitor:

- Average size per failed test.
- Size per run and suite.
- Retention days per artifact.
- Download counts.
- Rate of artifacts expiring before defects are triaged.
- Rate of artifacts deleted by policy.

Keeping screenshots is generally cheaper than videos/HAR/traces. Apply tiered retention based on artifact type and defect severity.

## 12. Protecting Sensitive Data in Browser Evidence

Screenshots, videos, traces, and HAR files can hold far more data than plain text logs.

### 12.1. Data Requiring Attention

- Usernames, emails, addresses, and phone numbers.
- Payment or order details.
- Cookies and session identifiers.
- `Authorization` headers, access tokens, and refresh tokens.
- Request/response bodies containing personal data.
- Query strings with sensitive tokens or IDs.
- Admin page contents and internal data.
- Source code or internal paths embedded in traces.

### 12.2. Risk Mitigation Measures

- Use synthetic test accounts and dummy data.
- Mask sensitive areas on screenshots/videos if supported by tools.
- Strip `Authorization`/`Cookie` headers from network artifacts.
- Omit bodies when unnecessary.
- Use HAR `content: "omit"` when sufficient for investigation.
- Filter query parameters and headers before sharing.
- Restrict artifact access permissions to the team.
- Set retention policies and purge on schedule.
- Do not attach traces/HAR files to public issues.
- Review artifacts before sharing outside the team.

### 12.3. Videos Are Harder to Redact Than Screenshots

Masking an area in a screenshot does not automatically mask that content in videos. If videos record screens with sensitive data, use synthetic data, redact areas during recording, or post-process videos before sharing. Do not assume recording tools automatically strip sensitive data.

### 12.4. Do Not Store Unnecessary Browser Storage State

Playwright storage state can contain cookies and tokens. This is authentication data capable of granting application access. Save it only when genuinely needed for reproduction, guard it like a secret, and apply short retention. Never upload storage state alongside public artifacts.

## 13. Reading and Analyzing Browser Evidence

### 13.1. Analyzing Screenshots

Check:

- Is it the right page and state?
- Do viewport and scale match the original run?
- Does an overlay, modal, or spinner obscure the element?
- Is text truncated or showing font fallback?
- Are there layout breaks at responsive breakpoints?
- Is the expected fixture data present?
- Was the screenshot taken before or after teardown?

For visual bugs, compare baseline and actual under the same browser, viewport, fonts, and device scale factor.

### 13.2. Analyzing Videos

Look for:

- Did the click occur?
- Was the element covered by an overlay?
- Was there an unexpected navigation or reload?
- How long did the spinner or skeleton remain?
- Did the UI flicker or shift dimensions?
- Did any interaction happen out of order?

Use traces to map video frames to exact actions and requests.

### 13.3. Analyzing Traces

Focus on the last action before failure:

- Did the locator find the element?
- Was the element visible, enabled, and stable?
- Was a navigation pending?
- Which request was slow or failed?
- Do before/after snapshots differ from expectations?
- At which step did the timeout begin?
- Were there corresponding page errors or console errors?

Do not rush to raise timeouts if the trace shows a hanging request or wrong locator. Raising timeouts can mask symptoms without addressing causes.

### 13.4. Analyzing Console Output

Distinguish:

- Errors from application source code.
- Errors from third-party scripts.
- Errors caused by extensions or browser policies.
- Warnings without functional impact.
- Errors occurring only in the test environment.
- Whether the error appeared before or after the failing action.

Record URL/source lines and timestamps if provided by the browser. Do not assume every console error is the direct cause of the test failure.

### 13.5. Analyzing Network Activity

For each relevant request:

- Sanitized method and URL.
- Status code.
- Request/response timing.
- Redirect chain.
- Whether the request failed or returned an HTTP response.
- `Content-Type` and response size.
- Correlation ID.
- Whether retries or duplicate requests occurred.

Compare the network timeline with videos and backend traces to determine whether the failure originated in the browser, gateway, or service.

## 14. Playwright Example: Comprehensive Evidence Capture on Failure

The example below illustrates organizing manual capture. In real projects, use test runner hooks and dedicated artifact paths per test ID/attempt.

~~~javascript
import fs from "node:fs/promises";
import path from "node:path";

async function runWithEvidence({ browser, baseUrl, artifactDir }) {
  await fs.mkdir(artifactDir, { recursive: true });

  const context = await browser.newContext({
    recordVideo: { dir: path.join(artifactDir, "videos") },
    recordHar: {
      path: path.join(artifactDir, "network.har"),
      mode: "full",
      content: "omit"
    }
  });

  const page = await context.newPage();
  const consoleMessages = [];
  const pageErrors = [];
  const networkErrors = [];

  page.on("console", message => {
    consoleMessages.push({
      type: message.type(),
      text: message.text(),
      location: message.location()
    });
  });

  page.on("pageerror", error => {
    pageErrors.push({
      name: error.name,
      message: error.message
    });
  });

  page.on("requestfailed", request => {
    networkErrors.push({
      method: request.method(),
      url: request.url(),
      failure: request.failure()
    });
  });

  page.on("response", response => {
    if (response.status() >= 400) {
      networkErrors.push({
        type: "http-error",
        status: response.status(),
        method: response.request().method(),
        url: response.url()
      });
    }
  });

  let failure;
  let traceStarted = false;
  const evidenceErrors = [];

  try {
    await context.tracing.start({
      screenshots: true,
      snapshots: true,
      sources: true
    });
    traceStarted = true;

    await page.goto(baseUrl);
    await page.getByRole("button", { name: "Create order" }).click();
    await page.getByText("Order created").waitFor();
  } catch (error) {
    failure = error;

    try {
      await page.screenshot({
        path: path.join(artifactDir, "screenshot-failure.png"),
        fullPage: true
      });
    } catch (captureError) {
      consoleMessages.push({
        type: "evidence-capture-error",
        text: captureError.message
      });
    }
  } finally {
    if (traceStarted) {
      try {
        await context.tracing.stop({
          path: path.join(artifactDir, "trace.zip")
        });
      } catch (captureError) {
        evidenceErrors.push("trace: " + captureError.message);
      }
    }

    try {
      await fs.writeFile(
        path.join(artifactDir, "browser-console.json"),
        JSON.stringify({ consoleMessages, pageErrors, networkErrors }, null, 2)
      );
    } catch (captureError) {
      evidenceErrors.push("console log: " + captureError.message);
    }

    try {
      await context.close();
    } catch (captureError) {
      evidenceErrors.push("context close: " + captureError.message);
    }
  }

  if (failure) {
    if (evidenceErrors.length > 0) {
      console.error("Evidence collection issues: " + evidenceErrors.join("; "));
    }
    throw failure;
  }

  if (evidenceErrors.length > 0) {
    throw new Error("Evidence collection failed: " + evidenceErrors.join("; "));
  }
}
~~~

This example combines video, HAR, screenshot, trace, and browser events in one attempt. When implementing, ensure file-writing or context-closing errors do not mask the original exception, and sanitize URLs/messages before saving.

## 15. Selenium Example: Screenshot and Browser Console on Failure

~~~java
public void captureFailure(WebDriver driver, Path artifactDir) {
    try {
        Files.createDirectories(artifactDir);

        byte[] screenshot = ((TakesScreenshot) driver)
            .getScreenshotAs(OutputType.BYTES);

        Files.write(
            artifactDir.resolve("screenshot-failure.png"),
            screenshot
        );
    } catch (WebDriverException | IOException captureError) {
        System.err.println("Screenshot capture failed: " + captureError.getMessage());
    }

    try {
        LogEntries entries = driver.manage().logs().get(LogType.BROWSER);
        List<String> lines = entries.getAll().stream()
            .map(entry -> entry.getLevel() + ": " + entry.getMessage())
            .toList();

        Files.write(
            artifactDir.resolve("browser-console.txt"),
            lines
        );
    } catch (WebDriverException | IOException captureError) {
        System.err.println("Browser log capture failed: " + captureError.getMessage());
    }
}
~~~

Call the capture method before `driver.quit()`. Verify your Java version because `Stream.toList()` requires Java 16 or newer; on older Java versions use `Collectors.toList()`. With Selenium Grid, log capabilities and screenshot behavior may depend on the remote driver.

## 16. Evidence for Visual Regression

Visual regression compares the current screenshot against an approved baseline.

### 16.1. Conditions for Meaningful Comparison

Control:

- Browser engine and version.
- Viewport and device scale factor.
- OS and font rendering.
- Locale/timezone.
- Test data.
- Animations and transitions.
- Dynamic timestamps, avatars, or ads.
- Scroll position.
- Loading state.

If environments differ, pixel diffs may report numerous differences unrelated to defects.

### 16.2. Masking Dynamic Regions

Regions with time-varying data can be masked per contract, such as random avatars or timestamps. Never mask regions carrying critical behavior like prices, order statuses, or error messages just to force tests to pass.

### 16.3. Reading Visual Diffs

Visual diffs usually present:

- Baseline image.
- Actual image.
- Difference image.
- Threshold or percentage of changed pixels.

Review visually and check against requirements. A minor shift in an icon may be harmless; a slight change on a payment button or confirmation message can have severe impact.

## 17. CI/CD Integration and Artifact Management

### 17.1. File and Directory Naming Rules

Filenames should be stable and easy to locate:

~~~text
<run-id>/<test-id>/<attempt>/
  screenshot-failure.png
  screenshot-full-page.png
  video.webm
  trace.zip
  network.har
  browser-console.json
  network-errors.json
  metadata.json
~~~

If a test ID contains filesystem-unsafe characters, normalize it into a safe slug while keeping the original test ID in metadata.

### 17.2. Uploading Even on Test Failure

The upload step should run unconditionally after tests, even if the test runner exits with a non-zero exit code. Separate test status from upload status:

| Test Result | Artifact Upload | Status to Report |
|---|---|---|
| Pass | Succeeded | Pass |
| Fail | Succeeded | Fail, with evidence |
| Fail | Failed | Fail, evidence incomplete |
| Pass | Failed | Pass test, evidence upload error if policy requires |

Never turn a failed test into a pass solely because artifact upload succeeded.

### 17.3. Retention by Artifact Type

Retention periods can vary:

- Screenshots: Retain for the defect-handling duration.
- Videos: Retain shorter if storage size is large.
- Traces/HAR: Restrict access and retention as they may hold payloads.
- Console summaries: Retain longer once filtered.
- Metadata: Retain per defect lifecycle and audit policies.

Retention must follow organizational policies and data regulations. Never keep artifacts containing session data or personal information indefinitely.

### 17.4. Linking Artifacts to Defects

Defects should contain:

- Run ID and attempt.
- Test ID.
- Browser/version and viewport.
- Reproduction steps.
- Screenshot/video/trace references.
- Console/network summary.
- Correlation ID.
- Expected and actual behavior.
- Failure timestamp.

Do not merely paste an image into a ticket without metadata; when reproducing, the team needs to know which exact run produced the image.

## 18. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Taking screenshots only after closing browser | Missing image or lost state | Capture before teardown |
| Saving images without test/run IDs | Hard to correlate with runs | Use manifests and stable artifact names |
| Recording video without closing context | Video unflushed or corrupted | Close context and verify file |
| Using full-page screenshots for every test | Huge artifacts, hard to review | Choose viewport or element screenshots |
| Collecting console only, skipping network | Missing failed HTTP responses | Capture both responses and request failures |
| Treating `requestfailed` like HTTP 500 | Misidentifying the failing layer | Separate network failures from HTTP responses |
| Enabling full HAR on every test | High storage usage and payload exposure | Enable selectively, sanitize, and set retention |
| Using traces without preserving attempts | Loses retry context | Separate directories by attempt |
| Uploading artifacts only on pass | Loses evidence for failing tests | Use always-run upload conditions |
| Unbounded console logs | Oversized and noisy artifacts | Bound and filter cleanly |
| Omitting viewport/browser version | Visual diffs are hard to reproduce | Save environment metadata |
| Sharing traces/HAR publicly | Leaks cookies, tokens, or user data | Redact and restrict access permissions |
| Over-broad masking | Hides real UI defects | Mask only identified sensitive data regions |
| Capture error overwriting original exception | Misguided triage | Preserve original exception and log capture errors separately |

## 19. UI Evidence Collection Workflow

Apply this workflow for each UI test:

1. **Prepare metadata:** Run ID, test ID, attempt, commit, browser/version, viewport, and environment.
2. **Initialize recorders:** Console listener, page error, network listener, and trace/video/HAR per policy.
3. **Execute test:** Propagate correlation ID across requests if supported by the app.
4. **Detect anomaly:** Record action, timestamp, and original exception.
5. **Capture at failure point:** Appropriate viewport or full-page screenshot.
6. **Finalize recorders:** Stop trace, close context to flush video/HAR.
7. **Verify artifacts:** Files exist, reasonable size, readable, and match the attempt.
8. **Redact:** Strip tokens, cookies, personal data, and unnecessary payloads.
9. **Upload:** Attach artifacts with test reports even when tests fail.
10. **Link defect:** Record expected/actual, run ID, correlation ID, and artifact references.
11. **Review:** Confirm evidence is sufficient for others to understand and reproduce the bug.
12. **Retention:** Retain or purge artifacts per policy and defect lifecycle.

## 20. Checklist for Reviewing Screenshots, Videos, Traces, and Console Logs

### Capture

- [ ] Screenshots are captured before the browser/context closes.
- [ ] Appropriate viewport, full-page, or element screenshot mode is selected.
- [ ] Videos cover the required investigation time window.
- [ ] Traces start/stop properly within the lifecycle.
- [ ] HAR is enabled when network analysis is required.
- [ ] Console messages, page errors, and request failures are classified.
- [ ] Artifacts are separated by test ID and attempt.

### Metadata and Traceability

- [ ] Run ID, test ID, attempt, and commit are stored.
- [ ] Browser/version, OS, viewport, and device scale factor are stored.
- [ ] Timestamps include timezones.
- [ ] Correlation IDs are linked to backend traces when available.
- [ ] Artifact references are recorded in test reports/defects.
- [ ] Expected and actual behaviors are clearly described.

### Safety and Operations

- [ ] Screenshots/videos use appropriate test data.
- [ ] HAR/traces contain no unredacted secrets or sensitive data.
- [ ] Storage state is not unintentionally uploaded.
- [ ] Artifacts have appropriate access controls and retention.
- [ ] Uploads run even when tests fail.
- [ ] Capture errors do not mask the original exception.
- [ ] Files are verified to exist and be readable.

## 21. Operational Metrics for UI Evidence Quality

| Metric | Meaning | Usage |
|---|---|---|
| Evidence completeness | Percentage of failed tests with full required artifacts | Detect missing hooks or upload steps |
| Screenshot capture success | Percentage of screenshots created successfully | Check timing and browser lifecycle |
| Trace availability | Percentage of failures with readable traces | Evaluate trace policy and flushing |
| Video retention usefulness | Percentage of videos used in investigations | Tune capture scope and retention |
| Console error rate | Number of tests emitting console/page errors | Monitor client-side defects |
| Network failure rate | Percentage of tests with request failures or HTTP errors | Detect dependency/API instability |
| Artifact upload failure | Percentage of artifacts failing upload | Improve CI storage and permissions |
| Time to diagnose UI defect | Time from failure to root-cause identification | Evaluate evidence quality |
| Sensitive data findings | Number of artifacts containing policy-violating sensitive data | Improve redaction and test data |

Do not optimize artifact volume mechanically. The objective is having the exact needed evidence, readable, linked to the run, and safe to share.

## 22. Operational Principles to Remember

- Screenshots capture state; videos capture progression; traces capture timelines and events; console captures client-side messages.
- Collect evidence before tearing down the browser/context.
- Recording video/HAR requires closing the context to flush artifacts.
- Distinguish browser traces from distributed traces.
- Collect both HTTP error responses and request failures.
- Attach run ID, test ID, attempt, browser metadata, and correlation ID.
- Separate artifacts per attempt to preserve flaky test history.
- Upload evidence even when tests fail.
- Strip cookies, tokens, payloads, and personal data before sharing.
- Preserve the original exception if artifact capture or upload fails.
- Verify artifacts can be opened and provide sufficient context before closing defects.

UI evidence is valuable when it reveals state, sequence, and related causes within the same run. When screenshots, videos, traces, and browser console logs are collected intentionally, linked via metadata, and protected properly, teams can analyze UI failures faster, reproduce them accurately, and maintain reliable test suites in CI/CD.
