# Measuring User Actions and Critical Journeys in Applications

A button clicked repeatedly does not prove a feature succeeded. A fast API response does not prove the user saw the result. Measuring a critical journey with Datadog RUM requires defining the start point, intermediate steps, outcomes, and counting units explicitly.

This lesson uses Browser RUM and a checkout flow as an example. The same design applies to login, search, report downloads, or form submissions. The goal is to link interaction telemetry with performance, errors, and actual outcomes while keeping event names and context stable across releases.

## 1. Choose Journeys by Value and Concrete Endpoints

A critical journey is a sequence of activities producing a meaningful outcome for the user. It typically spans multiple views, requests, and UI states.

```mermaid
flowchart LR
    A[Open checkout] --> B[Enter and validate data]
    B --> C[Start a valid submission]
    C --> D[App submits and awaits result]
    D --> E[UI updates confirmation]
    D --> F[UI updates rejection]
    D --> G[Technical error or unclear outcome]
```

Before adding events, write a measurement contract:

| Question | Example definition |
|---|---|
| What is one attempt unit? | One valid submission accepted by the app for processing |
| When does it start? | After client validation and before sending the request |
| What is success? | Backend confirms accepted and UI updates the result region |
| What is rejection? | Valid business response declining the request |
| What is a technical error? | Failure in an identified processing layer |
| What is an unclear outcome? | Lost response or observation ended before outcome was known |
| Where does measurement stop? | At the specified UI milestone, not extending into unmeasured work |
| What is the completion window? | Duration suited to the task type and target |

If checkout only places an order onto a queue for asynchronous processing, "accepted" cannot be renamed "delivered." RUM measures instrumented frontend milestones; downstream completion requires its own state and signals.

For search, success could mean "results mounted in the DOM" or "user selected a result." Two definitions need different events. An empty result list can also be a valid outcome, not a technical error.

## 2. Distinguish Clicks, Attempts, and Outcomes

The Browser SDK captures auto click actions when `trackUserInteractions` is enabled. `data-dd-action-name` sets stable labels, while `action.loading_time` reflects page activity after the click. Both help analyze interactions and latency observed by the SDK. [Tracking User Actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/).

Example click label:

```html
<button type="submit" data-dd-action-name="Submit checkout">
  Confirm
</button>
```

After a click, various things can happen:

| Sequence | Click exists? | Valid attempt? | Success? |
|---|---|---|---|
| Invalid form | Yes | Not yet, per example contract | No |
| Double click while submitting | Multiple interactions possible | One accepted attempt | Depends on outcome |
| Request rejected by business rules | Yes | Yes | No |
| Backend accepted, UI updated properly | Yes | Yes | Yes |
| Browser disconnects after sending | Yes | Yes | Not necessarily determinable |

Do not use click counts as the denominator for every conversion metric. Some clicks are aggregated by the SDK, auto tracking depends on browser/configuration, and clicks do not equate to unique business requests.

Custom actions record higher-level milestones such as `checkout_started` and `checkout_finished`. `addAction(name, context)` sends names with curated context so events retain full RUM correlation. [Send RUM Custom Actions](https://docs.datadoghq.com/real_user_monitoring/guide/send-rum-custom-actions/).

Do not replace all auto actions with identical custom events. Keep roles clear: clicks represent interactions; custom milestones represent journey state. When analyzing, filter to the exact type/milestone rather than summing everything.

## 3. Design a Small, Stable Event Schema

A proposed measurement schema for checkout:

| Event name | Emission point | Required context |
|---|---|---|
| `checkout_opened` | Checkout step opens per contract | `flow`, measurement version |
| `checkout_started` | Valid submission begins | `flow`, flow type, measurement version |
| `checkout_finished` | Terminal outcome known per contract | `outcome`, `duration_ms`, error category if applicable |

This is an application-defined schema, not events Datadog natively interprets as checkout transactions. Keep identical semantics across views and code paths; when milestone definitions change, bump `measurement_version` or document the change.

Example synthetic payload context:

```javascript
datadogRum.addAction('checkout_finished', {
  flow: 'checkout',
  measurement_version: 1,
  outcome: 'succeeded',
  duration_ms: 1240,
  checkout_variant: 'standard'
});
```

Outcome values should come from a bounded set such as `succeeded`, `rejected`, and `failed`. Never send free-form error messages in `outcome`, as each unique string creates a new group.

| Context | Usage |
|---|---|
| `flow` | Select the logical journey |
| `measurement_version` | Distinguish contracts when instrumentation changes |
| `outcome` | Aggregate outcomes |
| `duration_ms` | Measure duration in a declared unit |
| Bounded variant | Compare meaningful product branches |
| Bounded error category | Investigate failure types when genuinely known |

Do not attach emails, auth tokens, form contents, or full carts to custom actions for ad-hoc filtering. If an investigation correlation ID is needed, define its transmission/retention scope and access controls; never use it as an event name or unbounded aggregation dimension.

### Assign Clear Ownership for Each Milestone

A shared submission handler can own `checkout_started` and `checkout_finished`. Avoid having a click handler, a component effect, a router callback, and an HTTP wrapper all emit the same milestone.

In SPAs, re-renders and mount/unmount cycles can fire repeatedly without representing a new attempt. Tie feature milestones to meaningful state transitions. Disabling buttons or using an in-flight guard helps curb duplicate client submissions; server-side idempotency remains a separate requirement.

Transport retries within one attempt must not emit a fresh `checkout_started` if the contract treats it as a single attempt. When a user explicitly retries after a resolved outcome, that may count as a new attempt. Rules must align with your denominator.

## 4. Separate Timing Types So Charts Are Named Accurately

| Measurement | Start/end boundaries | What not to infer |
|---|---|---|
| Auto action loading time | Post-interaction activity per SDK | Entire business transaction completed |
| Resource duration | Browser request/asset load window | Backend execution time alone |
| Contract custom duration | Two app-defined milestones | Coverage of uninstrumented steps |
| Journey time to convert | Steps defined in analysis | Pure app processing time excluding user think time |

A journey includes user input time, network waits, and UI updates. If your goal is post-submit responsiveness, start after validation and stop at the target UI state. If your goal is open-form-to-completion time, use a different contract and account for user input time.

To measure elapsed time within one page runtime, subtract `performance.now()` timestamps and store them as `duration_ms`. Never mix custom millisecond fields with standard nanosecond measures without converting units.

The Browser SDK also supports custom duration vitals to bracket start/stop spans. In SDK v7, the API takes `vitalKey` to distinguish concurrent measurements of the same name; do not copy the older `DurationVitalReference` pattern. [Browser SDK Duration-Vital Migration](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/#startdurationvital-and-stopdurationvital-api-change).

```javascript
const measurementKey = 'attempt-local-17';
datadogRum.startDurationVital('checkout_response', {
  vitalKey: measurementKey
});
// Execute the processing segment defined in the contract.
datadogRum.stopDurationVital('checkout_response', {
  vitalKey: measurementKey
});
```

The key above is merely an active measurement identifier. In production code, each concurrent measurement needs a unique key while `name` stays stable for aggregation. Start/stop within one runtime cannot span a full-page redirect or work finished on another device.

Custom vitals and terminal actions play two roles: vitals record an interval, while terminal actions capture outcome plus context. Do not name a metric `checkout_succeeded_latency` if the chart actually aggregates all terminal outcomes.

## 5. Choose Denominators and Observation Windows

Suppose a cohort has 100 valid submissions started during a period, observed through the full completion window:

| Illustrative outcome | Attempts |
|---|---:|
| Succeeded | 80 |
| Rejected with clear business outcome | 10 |
| Confirmed technical failure | 5 |
| No terminal outcome observed yet | 5 |

Under this contract:

```text
Success rate per started attempt = 80 / 100 = 80%
Rejection rate = 10 / 100 = 10%
Confirmed technical failure rate = 5 / 100 = 5%
Unknown outcome rate = 5 / 100 = 5%
```

Looking only at the 95 terminal events (`80 / 95`, roughly 84.2%) gives the success rate among resolved outcomes—not across all 100 started attempts. Label that distinction clearly if used.

### Event Counts Do Not Always Equal Attempt Counts

One attempt can produce multiple resources, logs, errors, and auto clicks. Duplicate terminal events skew ratios. Counting attempts requires single-emission milestone contracts, duplicate guards, and reconciliation checks.

One session can complete checkout twice. If the metric is "converted sessions," that may count as one; if the metric is "successful checkout attempts," it counts as two. Unique users is yet another measurement.

### Do Not Substitute Identical Query Windows for Cohort Logic

An attempt started at the end of one hour may finish at the start of the next. Dividing finished events by started events inside the same fixed hour does not guarantee both counts come from the same attempts.

Two common design patterns:

- Cohort analysis grouped by start timestamp, waiting for the full conversion window.
- Throughput analysis of terminal outcomes per period, explicitly labeled as completions occurring within the period.

If Explorer event queries alone cannot perform strict cohort pairing, document that limitation. Two independent totals do not become an ordered funnel.

### A Missing Terminal Event Is Not Proof of Abandonment

A user may close the tab, drop offline, trigger a full-page navigation, revoke consent, or still have work running. The SDK or transport can also fail to deliver events. An attempt lacking a terminal event should be classified as unknown/pending after the configured window—never automatically labeled abandoned solely from missing telemetry.

If measuring abandonment, define timeout/navigation rules and coverage criteria upfront. Nor does a browser timeout prove the backend failed to commit; server state may require independent reconciliation.

## 6. Analyze Funnels and Ordered Journeys

A checkout funnel might be:

```text
checkout_opened
  -> checkout_started
  -> checkout_finished with outcome=succeeded
```

Datadog offers Funnels in Product Analytics to define ordered steps, conditions, and conversion rates, counting unique sessions, users, accounts, or total conversions. Check product capabilities and population coverage in your organization before choosing a counting unit. [Datadog Funnel Analysis](https://docs.datadoghq.com/product_analytics/charts/funnel_analysis/).

Example where a single session emits:

```text
opened -> started -> succeeded -> started -> succeeded
```

Custom success events total two; unique converted sessions total one. Total conversions also depend on step definitions and event ordering rules; do not treat raw terminal event counts as equivalent to funnel calculations.

When building an analysis, record:

| Decision | Why it matters |
|---|---|
| Ordered steps | Seeing A and C in a session does not prove B happened in between |
| Per-step conditions | Separate successful outcomes from failures |
| Unit: session/user/account/attempt | Controls how repeated attempts aggregate |
| Conversion window | Multi-day journeys differ from single-session journeys |
| Global filters vs step filters | Misplaced filters skew denominators |
| Retained dataset | Error-biased session retention misrepresents full traffic |

Never change definitions between two releases under comparison. If the old release emits success on HTTP 200 and the new one emits after UI rendering, duration and conversion shift purely from instrumentation.

For journeys crossing login redirects, domains, or sessions, design appropriate identity and data sources. One `session.id` is not a permanent key for business journeys. Correlate users or accounts only through approved app and product identifiers—never push raw email addresses as telemetry keys.

## 7. Read Performance Alongside Outcomes and Segments

A minimum measurement set can cover:

| Question | Required data |
|---|---|
| Are users starting the feature? | Opened/started counts per defined unit |
| Are they completing it? | Terminal outcomes plus unknown/pending |
| How long to reach outcome? | Durations across exact boundaries, split by outcome |
| Where are errors happening? | Errors, resources, and view/session timelines |
| Who is impacted more? | Meaningful browser/device/region/variant segments |
| Do slowdowns correlate with lower completion? | Same cohort/population and time window |

Examine distributions and percentiles rather than averages alone. A p95 of successful attempts cannot be presented as overall user wait time if the slowest attempts never reached a terminal state or timed out.

Suppose a release speeds up successful attempts while increasing unknown outcomes. A success latency chart improves while overall experience worsens. Always display latency alongside outcomes, volume, and missingness.

Compare across browser/device, route, app version, and meaningful variants. If mobile traffic share surges, the app-wide average shifts even if each individual segment stayed flat. Check sample sizes before declaring a small-group difference a regression.

### Frustration Signals Help Pick Samples for Investigation

RUM captures rage clicks, dead clicks, and error clicks to surface interactions worth reviewing. These are behavioral clues to examine with timelines and replays—not substitutes for transaction failure metrics. [Browser Frustration Signals](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/frustration_signals/).

Repeated clicks can stem from missing UI feedback, slow requests, deceptive static elements, or genuine failures. Inspect surrounding UI and network activity and verify in code rather than inferring user mood from a label.

## 8. Lab: Instrumenting Three Synthetic Checkout Outcomes

This lab uses a bundled frontend with `@datadog/browser-rum` v7 pinned to a compatible version. RUM is already initialized with the right application/site/service/env/version, consent is granted via the lab flow, and a view is active. Use appropriate session sampling for verification; do not load the SDK twice.

Verify `trackUserInteractions: true`, active view tracking, and collection scope for the lab application. Use synthetic payloads only; this exercise never calls real payment systems or places real orders.

HTML controls:

```html
<button type="button" id="lab-success" data-dd-action-name="Checkout lab success">
  Test success
</button>
<button type="button" id="lab-slow" data-dd-action-name="Checkout lab slow">
  Test slow
</button>
<button type="button" id="lab-reject" data-dd-action-name="Checkout lab rejected">
  Test rejected
</button>
<button type="button" id="lab-error" data-dd-action-name="Checkout lab technical error">
  Test technical error
</button>
<p id="checkout-lab-status"></p>
```

The JavaScript below mocks processing inside the same page. It emits actions, one duration vital per attempt, and a custom error for the technical error path. Because no business HTTP request runs, the lab does not demonstrate resource or APM correlation.

```javascript
import { datadogRum } from '@datadog/browser-rum';

const status = document.getElementById('checkout-lab-status');
const modes = {
  'lab-success': 'success',
  'lab-slow': 'slow',
  'lab-reject': 'rejected',
  'lab-error': 'error'
};
const buttons = Object.keys(modes).map(id => document.getElementById(id));
let busy = false;
let sequence = 0;

function mockCheckout(mode) {
  return new Promise((resolve, reject) => {
    const delay = mode === 'slow' ? 1600 : 250;
    setTimeout(() => {
      if (mode === 'error') {
        reject(new Error('lab_checkout_processing_failure'));
      } else {
        resolve({ accepted: mode !== 'rejected' });
      }
    }, delay);
  });
}

async function runAttempt(mode) {
  if (busy) return;
  busy = true;
  buttons.forEach(button => { button.disabled = true; });
  sequence += 1;
  const vitalKey = `lab-attempt-${sequence}`;
  const started = performance.now();
  let reported = false;
  const common = {
    flow: 'checkout',
    measurement_version: 1,
    scenario: mode
  };

  function finish(outcome) {
    if (reported) return;
    reported = true;
    datadogRum.addAction('checkout_finished', {
      ...common,
      outcome,
      duration_ms: performance.now() - started
    });
  }

  datadogRum.addAction('checkout_started', common);
  datadogRum.startDurationVital('checkout_response', { vitalKey });
  status.textContent = 'Processing synthetic data...';

  try {
    const result = await mockCheckout(mode);
    if (result.accepted) {
      status.textContent = 'Updated synthetic confirmation';
      finish('succeeded');
    } else {
      status.textContent = 'Updated synthetic rejection';
      finish('rejected');
    }
  } catch (error) {
    status.textContent = 'Updated synthetic technical error';
    datadogRum.addError(error, {
      ...common,
      component: 'checkout-lab'
    });
    finish('failed');
  } finally {
    datadogRum.stopDurationVital('checkout_response', { vitalKey });
    busy = false;
    buttons.forEach(button => { button.disabled = false; });
  }
}

for (const [id, mode] of Object.entries(modes)) {
  document.getElementById(id).addEventListener('click', () => {
    void runAttempt(mode);
  });
}
```

Ensure this script runs after the DOM controls exist. The completion boundary here is when code updates the result DOM element; it does not verify pixels painted on screen or real transactions committed. `duration_ms` measures up to the milestone inside `finish`, whereas the vital stops in `finally`, so the two numbers may differ slightly.

In the rejected scenario, do not emit an error merely because a business request was declined. The error scenario emits both a custom error for investigation and a `failed` terminal outcome. In real apps, classify based on API contracts and business logic rather than button names.

## 9. Verify the Lab in RUM Explorer

Perform all four scenarios using real clicks, waiting for each run to finish before clicking the next. Record the application/env/version, start time, and browser used.

Expected results per the lab contract:

| Scenario | Started | Finished outcome | Intentional error | Relative duration |
|---|---:|---|---|---|
| Success | 1 | `succeeded` | No | Around 250 ms plus overhead |
| Slow | 1 | `succeeded` | No | Around 1,600 ms plus overhead |
| Rejected | 1 | `rejected` | No | Around 250 ms plus overhead |
| Technical error | 1 | `failed` | Yes | Around 250 ms plus overhead |

These are expectations of the synthetic code, not measurements from your environment. Timers, browser scheduling, background tasks, and overhead can push actual numbers higher than mock delays.

In Explorer:

1. Select the matching application and lab time window.
2. Select Actions and locate the emitted custom event names; check `action.name`, action type, and Custom Attributes in the event side panel.
3. Verify `flow`, `measurement_version`, `scenario`, `outcome`, and `duration_ms` carry expected values.
4. Note the `session.id` and `view.id` of one run to trace back to its timeline.
5. Locate the synthetic error from the error scenario under Errors.
6. Locate the `checkout_response` vital using `vital.name` in your product version's vitals view.

RUM Explorer lets you select event types, filter by attributes, and create facets or measures from event panels. Custom attributes must be indexed/configured as facets or measures in your tier to support filtering or graphing. [Search RUM Events and Configure Attributes](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

When using custom duration vitals, duration is emitted when measurement stops. Use the exact vital field and unit in the UI when comparing against the lab's custom `duration_ms`. [Custom Performance Telemetry](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/#create-custom-performance-telemetry).

Do not assume every action attribute exists on errors or vitals, or that every custom field can be grouped immediately. Inspect an actual event first and build queries using the schema paths shown in the panel.

Example filters using modern action attributes after verifying real values:

```text
@action.type:custom @action.name:checkout_started
@action.type:custom @action.name:checkout_finished
```

Standard action attributes are documented under Browser RUM data; custom action names and auto-click target names must be queried under the right fields. [Browser RUM Action Attributes](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/#action-attributes).

### Check for Duplicates and Missing Events

Across the four completed runs, the lab code expects four `started` and four `finished` events—not eight combined auto/custom actions. Inspect event IDs and timestamps if counts differ; one session may hold multiple lab runs.

To test the start of a funnel, emit `checkout_opened` once when the app enters the checkout step per contract, never on every re-render. This lab primarily verifies `started`, terminal outcomes, and durations; it does not set up an end-to-end Product Analytics funnel calculation on its own.

A useful negative test is closing or navigating away from the page mid-way through a slow run. Terminal actions and vital stops may no longer be observed. Record this as a lifecycle/telemetry limitation rather than attributing a backend failure to that navigation; mocks also do not represent real backend systems.

## 10. From a Slow Journey to the Layer at Fault

In a real app, open the session/view holding a slow attempt and examine actions, errors, resources, long tasks, and replay if recorded. The timeline identifies which request or UI step to probe; exact IDs and timestamps matter far more than matching URLs alone.

| Observation pattern | Next investigation step |
|---|---|
| Click exists, no `started` | Validation, disabled/in-flight guards, handlers, and emission contract |
| `started` exists, no terminal event | Pending work, navigation, runtime errors, or dropped telemetry |
| Slow resource matches rising terminal duration | Network/backend and payload, after verifying the exact request |
| Resources normal yet UI updates slowly | Main thread, rendering, data transformation, and component lifecycle |
| HTTP succeeded yet outcome `rejected` | Data contracts and business rules |
| Success event emitted yet UI looks broken | Premature success milestone or unmeasured render path |
| More `finished` than `started` events | Duplicate emission, unaligned cohort window, or mis-instrumented steps |
| Slowness/errors isolated to one variant | Branch release/config and sample distribution |

Correlation alone never proves causation. An image loading concurrently may sit completely off the checkout critical path. Confirm via code flow or backend traces and logs where available.

Replay reveals UI state and user actions, whereas telemetry quantifies timing and outcomes. Masked, partial, or unrecorded sessions must be documented as evidence limits. Never use a handful of replays as the error rate for an entire population.

### Keep State Explicit During Timeouts

If the browser times out after submission, the server may still have accepted the transaction. Provide an idempotent status-check flow using a designed identifier before allowing users to submit a new request. User-action telemetry never replaces idempotency or transactional databases.

Across external provider redirects, same-runtime measurements can stop before the user returns. Multi-step analysis needs appropriate milestones and identities; never treat a timer lost on page unload as a duration of 0.

## 11. Journey-Based Dashboards and Alerts

An operational dashboard can arrange four sections side by side:

| Section | Content |
|---|---|
| Volume | Started attempts, terminal outcomes, and sample size over time |
| Outcomes | Success/rejected/failed/unknown within the defined population |
| Duration | Duration distributions per outcome and per segment |
| Diagnostics | Errors/resources/frustration with links to sessions/views |

Explicitly state the unit: "attempts," "unique sessions," or "unique users." Name charts specifically—such as "p95 checkout UI result update time for successful attempts"—rather than untethered labels like "checkout latency."

For alerts, start from user goals and sufficient traffic volume. Thresholds built on a handful of events flap easily; conversion alerts also need an adequate completion window so they do not false-alarm when fresh attempts have just started.

Separate actionable alert conditions:

- Error outcomes spike in a key release or segment.
- Step duration breaches target while volume is sufficient.
- `started` events continue arriving while terminal observations drop abnormally.
- Frustration signals rise around a critical step, warranting sample session review.

These conditions represent operational design; exact monitor capabilities depend on available metric/query sources and product configuration. Verify previews against real data before gating releases on them.

Before/after release comparisons must keep contract, segment, and collection rules constant. If sampling, event schemas, or success milestones change, annotate the timeline and separate instrumentation shifts from experience changes.

## 12. Keep Cost and Collected Data Useful

Pick a few critical journeys and emit only milestones answering concrete operational questions. Avoid emitting custom actions on every keystroke, item render, or polling tick without an analytical purpose.

Keep event names, outcomes, components, and variants within bounded vocabularies. Attempt IDs can aid selective correlation, but never use them as action/vital names or default dashboard dimensions. Never attach raw forms, sensitive search queries, or payment details as context.

Factor SDK collection, data retention, and Replay together when planning usage. Datasets retained specifically for errors are selectively filtered for investigation; never treat them as random samples for estimating site-wide conversion.

When upgrading the SDK, check the migration guide and re-run a known small workload. Changes to action naming, privacy defaults, or timing logic can alter charts even when business code is untouched. Versioning your measurement schema keeps historical trends interpretable.

## 13. Completion Criteria for an Instrumented Journey

A solid implementation record follows this template:

```text
Journey and owner:
Unit: click / attempt / session / user:
Start milestone, terminal milestone, and conversion window:
Definitions for succeeded / rejected / failed / unknown:
Event names and measurement version:
SDK/runtime/application/env/service/version:
Duration source and unit:
Duplicate guard and retry semantics:
Analyzed population, sampling, and retention:
Four lab scenarios and real event evidence:
Scope of linked resources/errors/replay/backend:
Navigation, redirect, and telemetry-loss limitations:
```

You meet the goal when you can demonstrate exactly where an attempt starts, which outcome ends it, up to which milestone timing runs, and how it is counted in the journey. RUM data can then pinpoint where users wait or fail while keeping conclusions strictly grounded in what the application actually observed.
