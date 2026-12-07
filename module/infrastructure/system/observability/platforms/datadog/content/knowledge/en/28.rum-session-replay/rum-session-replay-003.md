# Views, Actions, Resources, Errors, and Sessions

A user opens a product page, clicks purchase, waits for an API, and encounters an error message. In Datadog RUM, that journey is represented across multiple interconnected data types. Looking only at error counts or a single slow request risks missing the affected page, interaction, and user cohort.

This lesson focuses on Browser RUM for web applications. Sessions group the journey, views establish page context, actions describe interactions, resources describe assets/requests, and errors represent collected frontend failures. Mobile SDKs follow the same general model, though lifecycles and APIs must be checked per platform.

## 1. Five Data Types Answer Five Questions

| Type | Operational question | Example |
|---|---|---|
| Session | What happened during a tracked journey? | Browsed catalog, moved to checkout, then left the app |
| View | On which page or route did the experience occur? | `checkout` view loaded slowly on a mobile browser |
| Action | What did the user just do? | Clicked confirm button or custom action for a processing step |
| Resource | Which asset/request loaded and how long did it take? | API fetch, product image, or JavaScript bundle |
| Error | Which frontend failure was recorded? | Unhandled exception or manually reported handled error |

Basic hierarchy model:

```mermaid
flowchart TD
    S[Session S1] --> V1[View catalog V1]
    S --> V2[View checkout V2]
    V1 --> A1[Action open product]
    V1 --> R1[Resource product image]
    V2 --> A2[Action confirm]
    V2 --> R2[Resource checkout API]
    V2 --> E1[Error UI handling]
```

Events in a session share `session.id`; within a view context, related events link via `view.id`. Actions, resources, and errors sit at the same level inside a view—not every resource or error is necessarily a child of an action. [Understanding the RUM Event Hierarchy](https://docs.datadoghq.com/real_user_monitoring/guide/understanding-the-rum-event-hierarchy/).

Temporal or contextual association helps narrow an investigation, but does not automatically prove causation. An image loading at the same time a user clicks a button may be unrelated to the failure of the API triggered by that button.

## 2. A Session Is a Technical Journey, Not an Account

A session is the unit grouping activity tracked by the SDK within an application. Under the RUM definition, a session lasts at most four hours and expires after 15 minutes of inactivity; further interaction past that limit starts a new session. [RUM Session Definition](https://docs.datadoghq.com/real_user_monitoring/#session-definition).

Distinguish these concepts:

| Concept | Role |
|---|---|
| `session.id` | Identifies a RUM session |
| App-supplied user identity | Links permitted activities to a logical user |
| Login/authentication session | Authentication state of the application system |
| Browser tab/window | Surface the user interacts with |
| Session Replay recording | Recorded segment of the experience selected for playback |

One person can have multiple RUM sessions. Two sessions do not automatically mean two customers. Logging in or logging out also does not replace the SDK's session lifecycle definition.

Do not infer tab counts from session counts. Cross-tab and cross-domain behavior depends on session storage, SDK configuration, and browser rules. When distinguishing contexts, rely on collected attributes and verify settings rather than assuming one session always equals one tab.

Illustrative example:

```text
10:00  starts browsing catalog in session S1
10:04  moves to checkout, still within journey S1
10:05  stops interacting
10:25  resumes interacting after inactivity exceeds the limit
       -> a new session may be observed per SDK lifecycle
```

Use aggregate fields such as view, action, and error counts within a session to evaluate the journey. A long session does not automatically prove strong user engagement: the user could be waiting, idle on an open tab, or retrying a failing operation.

### Sessions and Replay Do Not Have a Mandatory One-to-One Relationship

Having a RUM session does not guarantee a recording exists. Browser Session Replay records DOM/CSS snapshots and mutations/interactions to reconstruct the experience; it adds visual context to RUM telemetry. [How Browser Session Replay Works](https://docs.datadoghq.com/session_replay/#how-the-session-replay-recorder-works).

Consequently, you can investigate a session via views, resources, and errors even without replay. Likewise, a masked recording does not mean RUM fields like URLs, action names, or custom context are scrubbed of sensitive data.

## 3. Views Define Page or Route Context

A view is the unit for asking: which page, on which visit, had what performance and errors? Two visits to the same page share `view.name` but receive distinct `view.id` values. Retain both the logical name for aggregation and the ID for inspecting a single occurrence.

| Attribute | Usage |
|---|---|
| `view.id` | Locate one specific view occurrence |
| `view.name` | Group by logical page or route |
| `view.url` | Identify the actual captured web location |
| `view.loading_time` | Loading measurement per SDK definition |
| `view.error.count` | Number of errors attached to the recorded view |

The Browser SDK automatically creates views for page and route changes; manual tracking is available when you need explicit control over view names and boundaries. When `trackViewsManually` is enabled, the application must call `startView` for every page or route transition to track. [Manual Browser RUM Views](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#override-default-rum-view-names).

Opening a modal on the same page does not necessarily warrant a new view. Decide based on investigative meaning and navigation structure, then apply consistently. Calling `startView` on every re-render creates artificial short views and distorts route comparisons.

Do not enable manual tracking and forget the initial view. Conversely, avoid letting automatic router tracking run alongside duplicate manual view creation for the same route without understanding integration behavior.

### URLs and Route Names Must Be Controlled

Use names such as `catalog`, `checkout`, and `order-details`. Avoid `checkout-for-email-customer@example.invalid` or names containing order IDs as page categories.

Query strings and paths can carry tokens, emails, or sensitive identifiers. Grouping paths to cut cardinality does not guarantee raw URLs are scrubbed. Design URLs and telemetry sanitization rules before sending real traffic.

### Do Not Conflate Different View Timings

Page loading time, content render timing, and time spent on a page answer different questions. View waterfalls show resources, long tasks, and errors within the same performance context. [Monitoring Page Performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/).

Staying on a page for 90 seconds does not mean the page took 90 seconds to load. Nor should all resource durations be summed into page loading time, since requests run concurrently and rendering work happens outside the network.

## 4. Actions Describe Interactions; Separate Intent from Outcome

The Browser SDK can automatically capture click actions when `trackUserInteractions` is enabled. `data-dd-action-name` sets stable labels, while `action.loading_time` reflects page activity following a click rather than an arbitrary business timer. [Tracking User Actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/).

Example of a stable label:

```html
<button type="button" data-dd-action-name="Confirm checkout">
  Confirm
</button>
```

A "Confirm checkout" action proves an interaction or instrumented event was observed. It does not prove an order was successfully created.

Distinguish three milestones:

```text
Intent: user clicks confirm
Technical response: API returns response
Business outcome: order is accepted according to contract
```

Custom actions can represent outcomes auto-clicks cannot capture, such as `checkout_succeeded` or `checkout_rejected`. Name them from a bounded vocabulary and attach curated context to differentiate scenarios.

Do not sum auto-click actions plus custom outcome actions and report that total as order count. One attempt can produce both; users can also click multiple times. Business metrics require explicit success event definitions and counting rules.

## 5. Resources Are Assets and Requests Seen from the Browser

Resources cover Fetch/XHR calls plus assets such as images, CSS, JavaScript, and fonts. They carry URL, resource type, and timings available to the browser/SDK; view context identifies where the user was when the resource occurred. [Monitoring Resource Performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_resource_performance/).

| Common attribute | Question |
|---|---|
| `resource.type` | Is this an API request or which asset type? |
| `resource.url` | Where did the request go; are host and path right? |
| `resource.method` | Which HTTP method, when available? |
| `resource.status_code` | What HTTP outcome was recorded? |
| `resource.duration` | What total load duration was observed? |

Status codes in this attribute set apply to Fetch/XHR; do not assume every asset exposes full status and detailed timing breakdowns. Check actual fields and metric units before querying or calculating. [Browser RUM Resource Attributes](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/#resource-attributes).

### Slow Resources Are Not Just Server Processing Time

Depending on browser-supplied timing, load duration also involves connection setup, TLS, waiting for the first byte, and download. Caching, connection reuse, cross-origin restrictions, or aborted requests cause fields to vary across samples.

Do not treat a missing timing field as 0. Neither should entire resource duration be labeled backend execution time: the browser may wait on the network or download payloads after the server finishes.

To locate backend root causes, follow APM links when configured and traces exist. A resource lacking a trace link remains valid browser-side evidence; not every third-party request can open into a trace within your system.

### HTTP Errors Differ from JavaScript Errors

Fetch does not automatically reject its Promise solely on a 404 or 500 response; application code must check `response.ok` or status to classify it as an app failure. [Fetch Response Handling](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).

Thus you may observe:

```text
Resource: POST /api/checkout -> HTTP 500
Application: handles response and displays a controlled message
Error event: present or absent depending on code and error collection setup
```

An HTTP 500 resource does not automatically equal an uncaught exception. Conversely, JavaScript can fail while parsing or rendering an HTTP 200 response. Assess impact using resource outcomes, error events, and UI/business results together.

## 6. Errors Are Collected Frontend Failures, Not Every Failure Mode

The Browser SDK collects errors from unhandled exceptions/rejections, `console.error`, and custom errors. Handled errors can be reported via `addError` when automatic collection does not capture them. [Collecting Browser Errors](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/collecting_browser_errors/).

Commonly useful fields:

| Attribute | Usage |
|---|---|
| `error.source` | Distinguish collection source |
| `error.type` | Group by error class |
| `error.message` | Controlled error message |
| `error.stack` | Locate code path when stack is available |
| `view.id`, `session.id` | Return to experience context |
| `service`, `env`, `version` | Compare releases and impact scope |

Example reporting a handled error in app code:

```javascript
try {
  renderOrderSummary();
} catch (error) {
  datadogRum.addError(error, {
    component: 'order-summary',
    flow: 'checkout'
  });
  showFallbackSummary();
}
```

This illustrates instrumenting an intentional case. Ensure both application functions exist and pass only curated context. Do not dump response bodies, auth tokens, or customer content just to make errors look "more complete."

Avoid reporting the same error through multiple uncontrolled paths: calling `addError`, `console.error`, and rethrowing as an unhandled exception can generate multiple records for a single fault. Assign clear ownership for error reporting and keep semantics consistent.

An error event also differs from an issue in Error Tracking. An event is an individual observation, whereas an issue groups and triages events per product rules. Do not treat issue counts as user error counts.

Absence of error events does not prove a feature succeeded. Business failures can return as valid payloads; SDK visibility is also affected by initialization timing, sampling, and data processing rules.

## 7. Stitch Timelines Using IDs, Not Just URLs

An illustrative journey:

| Time | Type | Content | Key relationship |
|---|---|---|---|
| 12:00:00 | Session | Start S1 | `session.id=S1` |
| 12:00:00 | View | Catalog V1 | S1, `view.id=V1` |
| 12:00:03 | Action | Click to checkout | Context where interaction was captured |
| 12:00:03 | View | Checkout V2 | S1, `view.id=V2` |
| 12:00:05 | Action | Confirm | S1, V2 |
| 12:00:05 | Resource | Checkout API | S1, V2 per captured context |
| 12:00:06 | Error | Render failure state | S1, associated view |

IDs in the table are illustrative symbols. During investigations, check actual event values; fast navigations and requests spanning route changes must be read using the timestamps and associations recorded by the SDK.

Investigation workflow:

1. Select the application, environment, and incident window.
2. Find a representative view or error and note `session.id` and `view.id`.
3. Open the session timeline to see how the user arrived there.
4. Review actions before the error and resources in the surrounding window.
5. Inspect waterfall/timings, stack trace, and release to form a hypothesis.
6. Use Replay if a recording is available, or reproduce with a lab workload.
7. Open backend traces/logs when links or correlation identifiers exist.

Never use the URL alone as a join key: thousands of people may be on `/checkout` simultaneously. Nor should you assert a click triggered a request solely because they occurred close together; verify associations, code flow, and backend telemetry when needed.

### Views and Sessions Can Be Updated Over Their Lifecycle

View events can be transmitted multiple times by the SDK to update state and counters, even after a newer view becomes active. Do not count network payloads sent by the SDK as unique pageviews. [Browser RUM View Updates](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#modify-the-content-of-a-rum-event).

When using `beforeSend`, avoid stamping the current route's view name onto updates belonging to an older view. Base context handling on each event's own identifiers and URL.

## 8. Choose the Right Event Type When Querying

In RUM Explorer, pick the event type first and then apply filters. The queries below are patterns; substitute real IDs/names and verify fields exist in your application. RUM Explorer supports `key:value` filtering. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

| Goal | Selected type | Illustrative filter |
|---|---|---|
| Find one journey | Sessions | `@session.id:"SESSION_ID"` |
| View checkout visits | Views | `@view.name:checkout` |
| View events in a specific view | Errors or Resources | `@view.id:"VIEW_ID"` |
| Find a stably named interaction | Actions | `@action.name:"Confirm checkout"` |
| Find HTTP error responses in requests | Resources | `@resource.status_code:>=400` |
| View errors for a release version | Errors | `version:1.0.0` |

If Errors is selected, filtering by resource status does not turn the result list into Resources. Similarly, selecting Sessions and filtering by an action name does not automatically join to every action inside sessions; choose the right event type, session counters, or journey analytics feature.

Split along stable dimensions such as browser/device, view name, and version to isolate cohorts. Do not start with overly restrictive filter combinations before verifying the dataset contains those attributes. A filter mismatch and uncollected data are distinct conditions.

## 9. Count Impact with an Explicit Denominator

Suppose an observed dataset contains 100 sessions. One session hits the same error eight times, while 99 sessions record zero errors.

```text
Error events = 8
Sessions with at least one error = 1
Affected session rate = 1 / 100 = 1%
```

`8 / 100 = 8%` is not the affected session rate; it mixes error events with sessions. If measuring user impact, define user identity and unique users over the same population. If measuring view impact, use matching views instead of sessions.

| Custom metric | Numerator/denominator must match |
|---|---|
| Session error rate | Sessions with errors / sessions evaluated |
| View error rate | Views with errors / views in the same scope |
| HTTP error request rate | Failed requests / requests with applicable status |
| Checkout completion rate | Successful outcomes per contract / defined attempts |

Keep application, env, time window, and filters consistent across both sides. A session passing through both catalog and checkout should not count as two unique sessions if measuring journeys.

Retention and sampling also shape the visible dataset. When examining sessions retained specifically because they had errors, never report that subset's error ratio as the overall traffic error rate. For aggregate figures, verify the metric source and population provided by the platform.

## 10. Lab: Creating a Journey with All Five Data Types

Use a bundled lab frontend, a dedicated Browser RUM application, and synthetic data. Pin a compatible version of `@datadog/browser-rum` in the project and record the exact version running. Consult the migration guide if changing SDK majors; tracking and privacy defaults can shift between releases. [Browser SDK Upgrade Guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

The app requires valid `applicationId`, `clientToken`, and `site` from your RUM setup. Client tokens are for browsers; never place a Datadog API key or application key in frontend code. Choose environment `lab` and a dedicated service name. [Client-Side Browser RUM Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

### Prepare UI Elements and a Same-Origin Asset

Lab page elements:

```html
<button id="begin-lab" type="button">Grant lab tracking and start</button>
<button id="catalog" type="button" data-dd-action-name="Open catalog" disabled>
  Catalog
</button>
<button id="checkout" type="button" data-dd-action-name="Open checkout" disabled>
  Checkout
</button>
<button id="load-data" type="button" data-dd-action-name="Load lab data" disabled>
  Load sample data
</button>
<button id="report-error" type="button" data-dd-action-name="Report lab error" disabled>
  Trigger handled error
</button>
<p id="lab-result"></p>
```

Configure the dev server so the same-origin URL `/rum-lab/sample.json` returns HTTP 200 with synthetic JSON:

```json
{"items":[{"category":"demo"},{"category":"demo"}]}
```

This path does not call any real business API. If the dev server lacks this asset, the lab will record a fetch/parse failure instead of the expected success path; inspect the HTTP response directly before reconciling results.

### Initialize the SDK and Wire Interactions

Run this code in the browser entry point after the HTML elements exist. Do not load a second copy of the SDK via a script tag. Replace placeholders with your lab application and site values before building:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID>',
  clientToken: '<RUM_CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'rum-event-model-lab',
  env: 'lab',
  version: '1.0.0',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackUserInteractions: true,
  trackResources: true,
  trackLongTasks: true,
  trackViewsManually: true,
  defaultPrivacyLevel: 'mask',
  trackingConsent: 'not-granted'
});

const result = document.getElementById('lab-result');
const controls = ['catalog', 'checkout', 'load-data', 'report-error'];
let active = false;

function showView(name) {
  datadogRum.startView({ name });
  result.textContent = `Lab view: ${name}`;
}

document.getElementById('begin-lab').addEventListener('click', event => {
  datadogRum.setTrackingConsent('granted');
  active = true;
  showView('catalog');
  controls.forEach(id => { document.getElementById(id).disabled = false; });
  event.currentTarget.disabled = true;
});

document.getElementById('catalog').addEventListener('click', () => {
  if (active) showView('catalog');
});

document.getElementById('checkout').addEventListener('click', () => {
  if (active) showView('checkout');
});

document.getElementById('load-data').addEventListener('click', async event => {
  if (!active) return;
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const response = await fetch('/rum-lab/sample.json', { cache: 'no-store' });
    if (!response.ok) throw new Error(`lab_http_status_${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data.items)) throw new Error('lab_unexpected_schema');
    result.textContent = `Read ${data.items.length} synthetic items`;
    datadogRum.addAction('lab_data_loaded', {
      scenario: 'synthetic-success',
      item_count: data.items.length
    });
  } catch (error) {
    datadogRum.addError(error, { component: 'lab-data-loader' });
    result.textContent = 'Recorded lab data load error';
  } finally {
    button.disabled = false;
  }
});

document.getElementById('report-error').addEventListener('click', () => {
  if (!active) return;
  datadogRum.addError(new Error('lab_handled_ui_error'), {
    component: 'lab-summary',
    scenario: 'synthetic-handled-error'
  });
  result.textContent = 'Synthetic error was handled and sent for observability';
});
```

The lab starts with consent ungranted and only enables collection when the learner clicks the start button. In real products, consent must originate from the application's decision mechanism; never substitute a lab button for that design. The SDK supports updating consent via `setTrackingConsent`. [Browser RUM Tracking Consent](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#user-tracking-consent).

`sessionSampleRate: 100` simplifies test verification, while Replay stays at 0 to focus on the event model. This is a lab setup; retention, privacy, and actual collection scope still require verification. Never infer a recording exists just because a session appears.

### Execute and Reconcile

Perform these actions with real clicks in the browser:

1. Open the lab page and click start to grant tracking for the test.
2. On Catalog, click load sample data and wait for the output.
3. Switch to Checkout.
4. Click trigger handled error once.
5. Open RUM Explorer in the matching application, environment, and time window.
6. Locate the `catalog` and `checkout` Views and record their actual session and view IDs.
7. Within the same journey, inspect click and custom actions, the resource request to `sample.json`, and the `lab_handled_ui_error` error.

Expected evidence to verify:

| Signal | Lab evidence |
|---|---|
| Session | Journey grouping events within the test lifecycle scope |
| Views | Views triggered via manual tracking calls |
| Actions | Captured click actions and custom `lab_data_loaded` if read succeeds |
| Resources | Request to the JSON asset while resource tracking is active |
| Errors | Manually reported synthetic error |
| Replay | No recording expected with this lab config |

Do not force every event to share a single action ID. Custom outcome actions and auto-click actions serve different purposes. A navigation click may also be attributed to the context preceding a new view start; inspect actual IDs and timestamps.

Data can take time to transmit and aggregate. Keep the same application, browser, and SDK version for the run; avoid refreshing repeatedly and treating everything as a single interaction.

## 11. Diagnosing Missing or Misattributed Event Types

| Observation | Check first | Conclusion to avoid jumping to |
|---|---|---|
| No events | SDK init, site/token/application, consent, intake, and browser storage | Zero active users |
| Views exist but no click actions | Tracking config, actual clicks, privacy/action naming | Feature is unused |
| View exists but expected resource is missing | Resource tracking, whether request fired, SDK/runtime, and filters | Backend was never called |
| Resource 500 exists without JS error | How app code handles HTTP statuses | Error collection is broken |
| On-screen error without error event | Business outcome vs exception, handled reporting | No errors affect users |
| Views grow too fast | Manual tracking vs router/re-renders | Real traffic spiked |
| Session exists without replay | Replay config, recording eligibility, and transport | All RUM data was lost |
| Same error appears multiple times | Multiple reporting paths and UI retries | That exact count of users was affected |

Verify the SDK version and effective configuration before reusing older snippets. Defaults, privacy-aware action naming, and early collection capabilities change across major versions. Pin versions and log changes so release comparisons do not confuse instrumentation shifts with product changes.

When investigating missing data, trace through the layers sequentially:

```text
Event actually occurs in the application
  -> SDK observes it
  -> config/consent/sampling permits collection
  -> event is processed and sent
  -> intake receives it
  -> data is stored/retained per active tier/filters
  -> query targets right application, time range, and type
```

An empty query only indicates nothing matched that query. Use a known positive-control lab journey and check each layer in order instead of blindly toggling on extra features.

## 12. Using the Event Model to Choose Metrics and Investigate Further

Name charts after real units: "sessions with error," "HTTP 5xx requests," or "checkout p95 loading time." Document application/env, population, sampling/retention, and window alongside conclusions.

Observations point to different next steps:

| Observation | Investigation direction |
|---|---|
| View loading time rises, API resources remain stable | Rendering, long tasks, assets, and browser segments |
| One API resource is slow across multiple views | Host/path, network, and backend traces if available |
| Errors spike after release in one view | Stack, version, browser/device, and actions preceding error |
| Clicks are high while custom success drops | Outcome contract, request failures, and UI feedback |
| Replay shows repeated clicking | Verify activity, errors, and delays via telemetry |

Keep view names, action names, and custom context within managed vocabularies. Never use user, order, or session IDs as route names or unbounded metric tags. Replay masking, URL scrubbing, and custom context filtering are separate layers; inspect actual transmitted data rather than assuming one privacy option hides everything.

Conclude the hands-on exercise with a short record:

```text
Application / env / service / version / SDK:
Tracking, consent, sampling, and replay config:
Test run Session ID:
View IDs and logical names:
Observed actions:
Available resource URL/status/timings:
Available error source/message/stack:
Verified ID/timestamp relationships:
Population and counting denominator:
Remaining data gaps or limitations:
```

You have mastered the model when you can trace an experience from session to view, interaction, request, and error while explaining the limits of each piece of evidence. At that point, "how many errors occurred" becomes an actionable question: which experience failed, where, across how many affected journeys, and which layer to investigate next.
