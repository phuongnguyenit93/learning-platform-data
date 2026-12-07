# Combining RUM, Synthetic Tests, and Traces to Investigate Frontend Errors

A checkout page may load without displaying a price, a button may accept clicks without completing the journey, and an API may return HTTP 200 while the user still hits an error. Investigating these cases requires observing UI state, browser requests, and server-side execution together.

This hands-on lab uses Datadog RUM, a Synthetic browser test, and APM traces to follow a concrete journey: opening the quote page, clicking load quote, waiting for the result, and confirming the total price appears. The illustrative system has frontend `shop-web`, backend `quote-api`, and environment `lab`. This is a synthetic read-only flow and does not perform real payments.

The URLs, versions, timestamps, and figures below are defined by the learning scenario. Replace them with your lab environment's values and record actual observed results; never treat illustrative examples as evidence of a deployed system.

## 1. Framing investigation questions and completion criteria

Three data sources answer three distinct questions:

- RUM: which users or browser sessions are affected, on which page, after which action, and on which version?
- Synthetic browser test: can a defined journey be reproduced under controlled conditions, and at which step does it fail?
- APM trace: how did the specific request travel through the backend, where was time spent, and were there processing errors?

The lab is complete when you build an evidence chain from the failing journey step to the browser resource and matching backend trace—when the request actually reached the server and trace data is available. For pure frontend errors or requests blocked before the server, you must explain why no matching trace exists.

Deliverables include recorded observation configs, a Synthetic script with UI-outcome assertions, one passing baseline, at least two controlled fault runs, a root-cause classification table, and fix-verification results.

Do not aim for "every error must have a trace." A JavaScript error before sending a request and a CORS preflight failure require different investigation paths than an HTTP 500 handled by the backend.

Every conclusion needs scope: frontend/backend versions, browser, test location, time range, test run or RUM session, and reproduction conditions. "The frontend is broken" is not actionable enough for another team to verify.

## 2. Mapping the journey path and connection points

Illustrative topology:

```mermaid
flowchart LR
    U[Lab user browser] --> W[shop-web]
    S[Synthetic browser test] --> W
    W --> Q[quote-api]
    Q --> D[Synthetic data store]
    U -. RUM events .-> R[RUM]
    S -. Per-step results .-> T[Synthetic results]
    Q -. APM spans .-> A[APM]
    R -. Resource with valid context .-> A
    T -. Linked test request .-> A
```

A RUM session, a Synthetic test run, and an APM trace are not the same identifier. One session contains many views; a view contains many actions/resources; a test run has many steps; each step can trigger multiple requests and multiple traces.

Build a correlation table from coarse to fine:

| Level | Information to record | Meaning |
| --- | --- | --- |
| Journey | Test name, step, and assertion | What the user must achieve |
| Browser session | Related session, view, and action | Experience context |
| Resource | Normalized URL, method, timing, outcome | One specific request or asset |
| Trace | Trace ID and related spans | Backend work for the request |
| Deployment | Frontend version and backend version | Which code is running on each side |

Matching Trace IDs between a resource and a trace is stronger correlation evidence than two charts spiking around the same minute. Still, correlation alone does not prove the backend caused a UI bug; inspect both the API response and the frontend code consuming it.

If a resource redirects, verify which request you are inspecting. The trace for the initial endpoint does not necessarily explain the response of the post-redirect endpoint. Likewise, a single click may fire multiple APIs; pick the request responsible for the failing UI result.

## 3. Preparing the environment and version identifiers

Use a lab page with fixed data, for example:

```text
Frontend: https://shop.lab.example.com/lab/quote
Frontend service: shop-web
Frontend version: web-lab-a
Backend: https://api.lab.example.com/v1/quote
Backend service: quote-api
Backend version: api-lab-a
Environment: lab
Normal response:
{"quote":{"total":129000,"currency":"VND"}}
```

These domains are placeholders. Choose an environment reachable by both the practitioner's browser and the Synthetic runner location. If the app lives on a private network, use a runner/method suited to that network; document the actual path rather than assuming public locations can reach it.

The backend needs tracing on the target HTTP endpoint. The frontend needs RUM initialized before the observed interaction. Prepare read access for the right RUM application, test results, and APM service; links may exist even if a viewer lacks permission to open the destination.

Do not use the same version string to hide that the two sides release independently. In reports, record `web-lab-a` and `api-lab-a` separately. Keep `env` consistent and `service` names stable.

Capture the following per run:

| Group | Minimum data |
| --- | --- |
| Browser | Type/version, viewport, login state if any |
| Network | Location, proxy/VPN, API/CDN path |
| Application | Frontend/backend versions, lab feature flag |
| Workload | One journey run, agreed repeat count |
| Time | Absolute UTC start/end |
| Collection | SDK, sampling, replay on/off, trace integration settings |

Avoid initializing multiple separate RUM SDK instances just to get test data. Lock in one app instrumentation setup and one explicit Synthetic RUM configuration; verify each session's source when reading results.

## 4. Configuring RUM for a bounded lab session

Initialize the Browser SDK early in the app lifecycle. The RUM application provides `applicationId` and `clientToken`; `site` must match your Datadog site. [Datadog Browser Monitoring Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Example for a short, bounded lab session:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID>',
  clientToken: '<RUM_CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'shop-web',
  env: 'lab',
  version: 'web-lab-a',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,
  defaultPrivacyLevel: 'mask',
  allowedTracingUrls: [{
    match: (url) => {
      try {
        return new URL(url, window.location.href).origin
          === 'https://api.lab.example.com';
      } catch {
        return false;
      }
    },
    propagatorTypes: ['tracecontext'],
  }],
  traceSampleRate: 100,
  traceContextInjection: 'sampled',
});
```

This is an illustrative config and does not cover all production needs. Replace placeholders, verify your installed SDK version, and use the right token type. API keys for build/admin steps belong in CI or tooling—never inside the browser bundle.

In this example, Session Replay is disabled so initial focus stays on RUM events. If you enable replay in a separate lab run, do so deliberately with synthetic data and inspect captured content. `sessionReplaySampleRate` applies within sampled sessions; it does not replace `sessionSampleRate`. [Datadog Browser Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

`defaultPrivacyLevel: 'mask'` configures replay masking; it does not guarantee URLs or custom context are scrubbed. Audit every field you emit and keep tokens, payment info, and customer data out of URLs and context. [Datadog Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser).

With high lab sampling rates, bound session counts and test duration. Afterward, restore sampling and schedules to your environment's budget.

## 5. Connecting RUM resources to the backend and checking CORS

`allowedTracingUrls` defines which requests receive trace context headers from the Browser SDK. The backend must understand the chosen propagator; this example explicitly uses W3C Trace Context. Connection applies to requests observed by the SDK after initialization, not initial HTML document loads. [Datadog Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

The example `match` function compares exact origins after parsing the URL. That keeps the lab from accidentally matching a host whose name merely contains a similar substring. When changing domain or port, update the config to the actual origin and re-test requests.

For cross-origin APIs, confirm the browser is allowed to send the active tracing headers. Example CORS response headers for a lab using `traceparent`/`tracestate`:

```http
Access-Control-Allow-Origin: https://shop.lab.example.com
Access-Control-Allow-Methods: GET, OPTIONS
Access-Control-Allow-Headers: traceparent, tracestate
Vary: Origin
```

This is illustrative, not a full server config. If requests use extra headers, methods, or credentials, handle them accordingly. Check `OPTIONS` preflight requests, actual requests, and final responses at the exact proxy/server enforcing CORS. If the SDK emits additional tracing headers, the allowlist must match. [Datadog Browser SDK Upgrade: APM Integration](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

In browser developer tools, verify:

1. Does the target request hit the expected URL and method?
2. Are trace context headers present on the outgoing request?
3. Did `OPTIONS` succeed and did the actual request proceed?
4. Did proxies/gateways preserve trace context to the backend service?
5. Does APM show a trace for the right request, time, and backend service?
6. Does the RUM resource open the matching trace?

Never type a trace ID into custom context and pretend distributed tracing is set up. Trace context must traverse the request and be consumed by backend instrumentation.

RUM session sampling, trace sampling decisions, and later trace queryability are separate layers. Having a RUM resource does not guarantee its trace is retained for later lookup. Record sampling settings and investigation windows when encountering missing links.

## 6. Preparing source maps to read frontend errors

A minified stack usually points only to a bundle filename and cryptic column offset. Preparing source maps for the exact frontend build maps stacks back to source code; it does not fix bugs or replace reproduction.

Datadog supports matching source maps by debug ID or by `service`/`version`. In this lab's `service`/`version` approach, values must match RUM events and the actual served bundle URLs. [Datadog Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Illustrative syntax for a build/CI step configured by the team:

```text
datadog-ci sourcemaps upload ./dist
  --service=shop-web
  --release-version=web-lab-a
  --minified-path-prefix=https://shop.lab.example.com/assets
```

These lines describe flags for a single invocation; in a terminal, join lines using your shell's syntax. The output folder and prefix must match your build. Never upload source maps from a different build even if the service name matches.

You can use a Datadog build plugin to integrate upload into the build instead of a separate CLI step. The plugin does not generate source maps if your bundler doesn't emit them; choose one matching method instead of mixing options from two methods. [Datadog Source Maps Build Plugin](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/build_plugins/source_maps/).

Once a lab error event arrives, confirm the stack displays expected source locations. If it remains minified, inspect `version` on the event, actual bundle URLs, build source maps, and matching config. A successful upload alone does not prove the event you are viewing matched that artifact.

Source maps help decode JavaScript stacks. They do not replace the network waterfall, make blocked browser requests appear, or conjure a missing backend trace.

## 7. Creating a Synthetic browser test checking user outcomes

Give the test a specific name such as `lab-quote-displays-total`. Pick one browser, one viewport, and one location first; expand the matrix after the first baseline stabilizes. Record whether the test starts clean or with existing cookies/sessions.

Suggested steps:

| Step | Action or assertion | Why it is needed |
| --- | --- | --- |
| 1 | Open `/lab/quote` | Reach the right page and build |
| 2 | Assert "Load quote" button is visible and enabled | Distinguish unready pages |
| 3 | Click the button once | Trigger one controlled interaction |
| 4 | Wait for status area to transition to success | Don't stop at merely recording a click |
| 5 | Assert total price element matches lab data | Verify business outcome |
| 6 | Assert loading state has ended | Catch stuck UI spinners |

Use stable locators such as application test attributes rather than screen coordinates. When asserting currency text, lock locale or normalize formatting assertions so whitespace/symbol differences do not cause false failures.

Browser tests can run across browsers/locations with custom assertions. Datadog recommends ending journeys with assertions confirming the expected end state. In the lab, keep CORS and CSP active like a real browser; options that disable them can hide the very bugs you need to reproduce. [Datadog Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Never replace the final assertion with a fixed sleep. Wait for element/state conditions using a timeout chosen for the journey. Document that timeout so when a test fails, you know which condition timed out.

Configure bounded run counts, schedule, and retries. Keep both the initial failure and post-retry results when reading reports; a passing retry does not erase that the first attempt failed.

If adding an API test for `/v1/quote`, treat it as a separate check layer. An API returning valid JSON does not prove the frontend parses and renders it properly; only a browser test with end-state assertions checks that.

## 8. Setting up Synthetic's two correlation paths

Distinguish two settings:

| Link path | Purpose | What to confirm |
| --- | --- | --- |
| Synthetic browser test → APM | Find traces for test-generated requests | Endpoint traced; URL allowed to receive integration headers |
| Synthetic browser test → RUM | View sessions, resources, errors, and replays from test runs | Test RUM collection enabled and right RUM application selected |

For APM integration, allowlist the lab backend URL in Synthetic Integration Settings and confirm the endpoint is instrumented. This is a Synthetic setting, separate from `allowedTracingUrls` in your app's RUM SDK. After a test run, open the linked trace from the request result and check service/timestamps. [Datadog Synthetic APM](https://docs.datadoghq.com/synthetics/platform/apm/).

Do not assume the W3C-only CORS header snippet earlier covers every Synthetic injection style. Inspect the headers actually sent by the test and your active propagator; proxies/servers must pass them accordingly.

Synthetic RUM lets you enable RUM collection in integration settings and pick the target application when recording a browser test. From a test run's details, use the RUM widget to open the matching session or replay. [Datadog Synthetic RUM](https://docs.datadoghq.com/synthetics/platform/rum/).

Record which application receives Synthetic data and which `service`/`version` actually appear on the session. Never assume they match every value in your end-user RUM snippet. Use direct links from the test run rather than guessing a session by nearby timestamps.

In RUM, `session.type` distinguishes user sessions from Synthetic sessions. Start user analysis with `@session.type:user`, or inspect Synthetic runs with `@session.type:synthetics`, within the selected application. [Datadog RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

Never add Synthetic sessions into the denominator of "affected real users." Synthetics tell you whether a controlled check failed; user RUM tells you impact across observed user sessions. Keep the two cohorts side by side for comparison.

If only `test → APM` is enabled, you can still investigate from test results and traces while noting `test → RUM` is missing. If Synthetic RUM works while traces are missing, inspect APM integration separately. One working link never proves the other works.

## 9. Running a baseline and building a correlation logbook

Run one manual pass in the lab browser and one Synthetic run with normal responses. Keep frontend/backend versions and inputs unchanged.

A baseline is usable only after verifying:

- UI shows the total price and finishes loading.
- RUM shows matching views/actions/resources for the manual session.
- API requests reach the right backend and return lab-contract data.
- Traces are available for the selected requests with matching correlation IDs.
- Synthetic passes its final assertion with inspectable step details.
- If Synthetic RUM is enabled, the session opened from the test run matches that exact run.

Maintain a correlation logbook with real values:

```text
Run: baseline-01
UTC window: <start> to <end>
Frontend / backend version: <web> / <api>
Browser / viewport / location: <values>
RUM application / session / view: <identifiers>
Target action and resource: <links>
Synthetic test ID / run ID / final step: <identifiers>
Trace ID / backend service: <identifiers>
Displayed outcome: <verified-value>
Observation limits: <if-any>
```

Compare what each duration naturally measures rather than forcing them to match. A Synthetic step includes test waits and interactions; resource timing covers one browser request; a backend span measures a server segment. Gaps between them are investigation clues, not clock bugs.

Mark a "baseline verified with evidence" checkpoint before introducing faults. If correlation doesn't work when healthy, missing traces during faults become very hard to explain.

Keep only one primary change per run. Use run names in your lab notes rather than stuffing random run IDs into metric tags. Built-in session/test-run/trace IDs already handle opening specific events.

## 10. Run A: API succeeds while frontend rendering fails

Run A tests whether the final assertion catches a pure frontend bug. The backend continues returning:

```json
{"quote":{"total":129000,"currency":"VND"}}
```

In a controlled buggy lab frontend build, the formatter reads the wrong structure:

```javascript
function formatQuote(quote) {
  // For buggy lab build only: API does not return quote.amount.
  return quote.amount.value.toLocaleString('vi-VN') + ' VND';
}
```

The request completes HTTP 200 and the backend trace has zero errors, yet JavaScript throws when reading `amount.value`. Synthetic must fail on the success-display assertion; if it still passes, check whether your assertion tests actual outcomes or merely page existence.

To illustrate controlled error handling, the lab UI can use these elements:

```html
<button id="load-quote" data-testid="load-quote">Load quote</button>
<p id="quote-status" role="status">Not loaded</p>
<output id="quote-total" data-testid="quote-total"></output>
```

Illustrative controller inside a module initialized after the SDK and DOM elements exist:

```javascript
import { datadogRum } from '@datadog/browser-rum';

const button = document.getElementById('load-quote');
const status = document.getElementById('quote-status');
const output = document.getElementById('quote-total');

button.addEventListener('click', async () => {
  let stage = 'request';
  button.disabled = true;
  status.textContent = 'Loading';
  output.textContent = '';

  try {
    const response = await fetch(
      'https://api.lab.example.com/v1/quote',
      { credentials: 'omit' },
    );

    stage = 'http';
    if (!response.ok) {
      throw new Error('QuoteHttpStatus_' + response.status);
    }

    stage = 'parse';
    const payload = await response.json();

    stage = 'render';
    output.textContent = formatQuote(payload.quote);
    status.textContent = 'Success';
  } catch (error) {
    datadogRum.addError(error, {
      feature: 'quote',
      stage,
    });
    status.textContent = 'Unable to load quote';
  } finally {
    button.disabled = false;
  }
});
```

`addError` sends application-handled exceptions into RUM with context. Unhandled errors are captured automatically by the SDK; avoid reporting the exact same error through multiple paths and inflating affected-user counts. [Datadog Collecting Browser Errors](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/collecting_browser_errors/).

In this example, the `catch` block logs the error once without rethrowing. `stage` uses a small fixed vocabulary distinguishing `request`, `http`, `parse`, and `render`. Never attach response bodies or customer inputs to error context.

Gather evidence: which step failed in the test run, the HTTP 200 resource, linked backend trace, unminified error stack, and buggy frontend version. The conclusion is "frontend misread the data contract during the render stage"—not "backend is fine so there is no incident."

## 11. Run B: backend returns errors or responds slowly

Revert the formatter back to the working build before Run B. Change only one lab backend branch—for instance, returning HTTP 503 on the synthetic endpoint for a bounded number of calls. Disable the fault after the agreed count and record the API version/feature flag.

`fetch()` does not reject automatically on HTTP 4xx/5xx responses. Applications must check `Response.ok` or `status`; network errors behave differently. [MDN: Window.fetch](https://developer.mozilla.org/en-US/docs/Web/API/Window/fetch).

Because Run A's controller checks `response.ok`, HTTP 503 emits an error with `stage: 'http'` and updates UI status to failed. Simultaneously, browser resources and backend traces confirm the request reached the server.

Expected evidence set:

| Source | What to look for |
| --- | --- |
| Synthetic | Success assertion fails with clear step and timestamp |
| RUM | API resource and custom error from the same journey |
| APM | Matching server span, status/error, and downstream calls |
| Backend logs if present | Context matching the trace and test branch |
| Test configuration | Enable/disable timestamps, iteration count, API version |

A failed resource and a custom error may represent two views of the same single failure. Do not add them together as "two failed requests." Pick a unit—request, action, or session—and keep denominators consistent.

A separate variant is a slow backend: add a small fixed delay in the lab endpoint with bounded duration and concurrency. Do not change test timeouts at the same time. If you cannot safely inject a delay in the lab, analyze an existing slow trace run and mark it as analysis of existing data.

Read the trace critical path. Separate app processing time from dependency calls, queues, or retries. A long backend trace supports the hypothesis that the server slowed the journey, yet still needs correlation against browser requests and assertions.

If a request takes long enough to fail yet the formatter is still buggy, the run has two simultaneous faults. Separate faults into distinct runs so results stay explainable.

## 12. Run C: browser blocks the request and breaks the link

Run C checks a mismatch easily hidden by overly permissive tests: cross-origin frontend requests blocked by CORS. Change only the lab endpoint's config or inspect a recorded case; record rollback steps explicitly.

Keep Synthetic CORS/CSP enabled. Compare `OPTIONS` preflight requests, actual requests, and console/network errors. Cases to distinguish:

| Observation | Valid inference |
| --- | --- |
| `OPTIONS` fails, `GET` never sent | No business request arrived to create a `GET` server trace |
| `GET` reached backend, response lacks valid CORS headers | Backend trace can exist even though JS cannot read the response |
| RUM fails to reach intake | Telemetry pipeline issue, distinct from business API errors |
| Synthetic passes with CORS disabled while users fail | Test conditions differ from real browsers |
| Trace context not propagated while API succeeds | Correlation issue; not necessarily a business outage |

When browsers block JS from reading a response, do not expect `response.status` in app code to report detailed reasons. Use network/console inspection and server config to distinguish CORS from DNS, TLS, CSP, or extension blocks.

Removing a URL from `allowedTracingUrls` is a different experiment from breaking CORS. The first loses correlation while requests still succeed; the second breaks the journey itself. Never lump both under "missing trace."

If trace context appears in the browser yet vanishes at the server, check intermediate gateways/proxies and the backend propagator. If the server has a trace while RUM cannot open it, check scope, time range, sampling, trace retention, and access permissions.

End Run C by reverting lab configs and re-running the baseline. Save both the failure and recovery runs to prove the change behaved as hypothesized.

## 13. Using a decision table when data sources disagree

RUM and Synthetic can disagree because they observe different sets of conditions. Start by asking "are both running the exact same journey under the same conditions?" before deciding one source is wrong.

| Scenario | First check | Hypotheses to keep open |
| --- | --- | --- |
| Synthetic fails, user RUM shows few errors | Location, test account, assertions, observed user session count | Localized issue, broken test, or users haven't hit the condition |
| Synthetic passes, user RUM shows many errors | Browser/device, feature flag, inputs, cache, auth, final assertion | Test doesn't cover affected cohort or failing path |
| RUM shows errors, backend trace succeeds | Frontend stack, response contract, render logic | Frontend bug after a successful response |
| Both Synthetic and RUM fail, trace fails too | Linked request, API version, critical path | Backend or dependency affecting the journey |
| Test result exists, no RUM session | Whether Synthetic RUM is enabled, selected app, permissions | Missing `test → RUM` instrumentation/config |
| RUM resource exists, no available trace | Context headers, whether request reached server, sampling/retention, permissions | Broken linking, unretained data, or no server request |
| Neither RUM nor trace exists for a click | SDK init, UI behavior, network, collection conditions | Click fired no request or telemetry failed to send |

For missing RUM entirely, ad blockers, network filters, VPNs, or SDK init failures can be responsible. Check the telemetry upload path separately from business APIs. [Datadog Troubleshooting Browser SDK Issues](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/).

A Synthetic test running in a fresh browser with empty cache does not reproduce stale open tabs still running an old bundle version. When bugs appear only right after deploy, record the actual bundle URL/hash and `version` on events rather than relying solely on current backend version.

Similarly, a Synthetic test using a lab account may hit a different feature branch than certain users. Add those differences to your conditions table and add a targeted test if that flow is critical and testable with safe data.

If only one test location fails, check DNS, routing, CDN, certificates, and reachability from that location. Never extrapolate global user outage from a single location failure.

The goal of a decision table is picking the next check. It does not replace evidence anchored to a specific request, stack trace, or end state.

## 14. Comparing latencies without mixing clocks

Build a timeline for each run. Illustrative example for a render error:

| UTC timestamp | Event | Source |
| --- | --- | --- |
| 10:00:00.000 | Click load quote | Action/test step |
| 10:00:00.040 | Browser sends request | Resource |
| 10:00:00.080 | Backend receives request | Server span |
| 10:00:00.180 | Backend finishes | Trace |
| 10:00:00.240 | Browser reads response | Resource/lab code |
| 10:00:00.245 | Formatter throws exception | RUM error |
| 10:00:05.000 | Success assertion times out | Synthetic |

In this example, a test failing after ~5 seconds does not mean the API took 5 seconds. Most of that time was the test waiting for a UI state the frontend could never reach.

Do not subtract trace duration from resource duration and call the remainder "network time." Those two measurements can differ in boundaries, start/stop markers, sampling, and processing components. Use available timing breakdowns or document the gap as unexplained.

For a slow journey, break down segments:

1. User interaction to app firing the request.
2. Browser request phases using observed timing components.
3. Backend critical path and dependencies.
4. Browser receipt, parsing, and processing.
5. UI update reaching the success assertion condition.

A long task near an error is a clue worth inspecting, not proof it caused the error. Verify whether the task blocked the interaction path, repeats for identical input, and disappears after fixing the suspected cause.

A page with fast initial load metrics can still fail on subsequent interactions. Keep the "quote journey completed" goal alongside page load metrics; each answers a different part of user experience.

With retries or parallel requests, map each key request individually rather than summing all spans. Concurrent requests overlap in wall-clock time; their summed span durations do not equal user wait time.

## 15. Fixing the bug and re-running the exact failing conditions

An illustrative fix for the formatter checks the data contract before formatting:

```javascript
function formatQuote(quote) {
  if (
    !quote ||
    !Number.isFinite(quote.total) ||
    quote.currency !== 'VND'
  ) {
    throw new Error('QuoteSchemaMismatch');
  }

  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
    maximumFractionDigits: 0,
  }).format(quote.total);
}
```

In the lab contract, `total` is in whole VND units and `currency` is `'VND'`. If a real system uses minor units or multiple currencies, handle them per your real contract rather than copying this formatter mechanically.

Assign a new frontend `version`, upload matching source maps via your chosen method, and confirm the browser actually loads the new build. Illustrative record naming:

| Role | Frontend | Backend |
| --- | --- | --- |
| Passing baseline | `web-lab-a` | `api-lab-a` |
| Controlled render bug | `web-lab-bug` | `api-lab-a` |
| Render fix | `web-lab-fix` | `api-lab-a` |

These names are illustrative conventions; use actual deployed values. For backend fault runs, record the backend's version or lab flag separately.

Re-run the previously failing inputs and conditions, then record:

- Browser test passes the total-price assertion and ends loading state.
- API resource shows expected status; APM link remains working when trace data is available.
- Target exception no longer occurs when processing the prior failing input.
- UI shows an appropriate error message when the API fails rather than hanging on a spinner.
- Malformed-schema responses are handled safely; tests must not mistake an error banner for success.
- CORS/CSP remain active and were not disabled to make the test pass.

Then expand one dimension at a time: browser, viewport, location, or test data. You do not need every permutation up front; pick cohorts where RUM shows impact or journey requirements apply.

If adding retries to reduce test flakiness, still inspect initial failures. If loosening timeouts, explain the UX target shift; longer timeouts just make assertions wait longer without fixing a broken UI flow.

Seeing zero errors in a window lacking representative traffic is weak evidence. Reports must state run counts, tested conditions, and uncovered scope.

## 16. Building dashboards and alerts by experience unit

A lab dashboard should place three groups side by side:

| Group | Question | Scope to preserve |
| --- | --- | --- |
| RUM-observed users | How many sessions/actions hit errors or failed to complete? | Application, user sessions, version, browser |
| Synthetic | Is the journey meeting assertions, in which location/browser? | Test, run, step, retry |
| Backend | Which endpoints fail/slow down and on which call paths? | Service, resource, version, trace |

In RUM Explorer, select application, event type, and time range before filtering. Example filter for user sessions:

```text
env:lab service:shop-web @session.type:user
```

To inspect test data, select the application receiving Synthetic RUM and filter to the corresponding session type. Filtering user sessions is documented in Datadog's RUM search guide. [Datadog Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

When building error ratios, align numerator and denominator units. "Sessions with at least one render error / observed sessions in the same cohort" differs from "error events / requests." One session firing many error events is not many users.

Never mix Synthetic sessions into real-user impact percentages. Conversely, never treat real-user RUM percentages as proof that automated tests covered all flows. Keep sources and conditions explicit in widget labels.

Choose actionable alerts:

- Synthetic journey fails assertions under defined conditions.
- Target frontend errors rise in a version/cohort with sufficient sample size.
- Backend errors/latency on the related endpoint, with links to open traces.
- Critical telemetry loss, distinct from low/zero traffic.

Thresholds, windows, location counts, and retries come from baseline and system tolerance. These are lab operational choices, with no universal defaults fitting every application.

Notifications must carry journey name, failing step, environment, version if available, time range, test run or RUM query, and trace-opening instructions. Avoid sending a bare screenshot lacking IDs to continue investigating.

Watch costs when raising session sampling, trace sampling, replay, or Synthetic combinations. `locations × browsers × schedule × retries` multiplies test executions fast. Expand coverage only when closing an identified observability gap.

## 17. Writing a symptom-to-evidence report

Reports must let someone else reproduce conditions and evaluate conclusions. Short template:

```text
Symptom:
Clicking load quote fails to display the total price.

Scope:
Environment; frontend/backend versions; browser/viewport/location.
UTC window; RUM application; session type.

Reproduction:
Lab inputs; cookie/auth state; feature flags.
Synthetic test name; run ID; failing step/assertion; retries.

Evidence chain:
RUM session/view/action/resource.
HTTP outcome and linked trace if request reached server.
Error stack/source map; UI state.
Differences between user sessions and test conditions.

Root cause or hypothesis:
Mechanism fitting the evidence.
Ruled-out hypotheses and unverified items.

Change:
Target code/config; fix version; deployment timestamp.

Verification:
Re-runs; final assertion; previously failing input.
Checked cohorts and uncovered scope.

Monitoring:
Monitor/dashboard, owner, and follow-up actions.
```

Example conclusion for Run A:

> The quote request returned HTTP 200 with a `quote-api` trace, but the buggy frontend build read a property missing from the response. The RUM error pointed to the formatter and Synthetic failed the total-price display assertion. The fix build handled the exact input successfully across recorded lab runs; not all browsers/locations were tested.

Example conclusion for Run C:

> The browser never sent the business `GET` request after preflight failed. Finding no `GET` trace matches the observed path. After reverting the lab endpoint's CORS configuration, requests and assertions passed again.

If `GET` reached the server while the browser blocked reading the response, write a different conclusion. Both cases can surface `"Failed to fetch"` in the app yet fail at different points.

Separate observation from inference: "resource has no openable trace" is an observation; "backend never received the request" requires additional network/server evidence. Keep links, scope, and timestamps so readers can check that reasoning step.

## 18. Wrapping up the lab and reviewing the investigation path

Disable fault/delay branches, revert experimental CORS/CSP changes, and verify the baseline passes. Stop lab Synthetic schedules or restore your environment's chosen cadence. Return sampling and replay to intentional final settings.

Verify no lab-only UI branches remain exposed in normal flows. Retain any screenshots, HAR files, or replays within authorized access and retention limits; stick to synthetic responses whenever they suffice to prove the mechanism.

Before handoff, answer:

1. Does your final assertion verify the user outcome or merely that the page loaded?
2. Did you separate user sessions from Synthetic sessions?
3. How many requests does one click send, and which trace corresponds to the failing output?
4. Did the browser actually send the business request or stop at preflight?
5. Did trace context traverse the gateway and get read by the backend?
6. Which build produced the frontend stack, and do source maps match that build?
7. Can HTTP 200 still allow parse/render failures on the frontend?
8. Did Synthetic disable CORS/CSP or run under conditions different from users?
9. Is a missing trace due to no request, lost context, sampling, retention, or permissions?
10. Was the fix re-tested on previously failing inputs and cohorts with verified versions?

Good lab work does not force every tool to show the exact same error. It explains which source observes which layer, how identifiers connect them, and where evidence gaps remain.

Effective frontend investigations start from the outcome users expect, then follow the exact request and version to verify root cause.
