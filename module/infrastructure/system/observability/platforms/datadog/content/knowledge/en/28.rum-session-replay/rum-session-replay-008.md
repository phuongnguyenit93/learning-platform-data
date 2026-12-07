# Configuring Sampling for RUM and Session Replay

Sampling determines which sessions are collected and which recordings remain available during investigations. Rates set too low can miss rare errors; rates set too high generate telemetry nobody uses. Choose rates from operational questions, traffic volume, and data budgets while understanding exactly where each rate applies.

This lesson belongs to the RUM and Session Replay chapter of the Datadog module. Configuration examples use the Browser SDK to explain relationships among RUM, Session Replay, retention, and APM. Concepts carry over to mobile planning, though exact API names and conditions must be checked per SDK. All rates below are learning examples—not default recommendations for every application.

## 1. Distinguish the Data Selection Checkpoints

A session passes through several gates before it can be viewed in full inside Datadog:

```mermaid
flowchart TD
    A[Application usage session] --> B[SDK active and tracking consented]
    B --> C[Session sampling at SDK]
    C --> D[RUM data sent and ingested]
    D --> E[Metrics from ingested data]
    D --> F[Retention filters and quota]
    F --> G[Queryable detailed sessions]
    C --> H[Session Replay selection and start timing]
    H --> I[Captured Replay data]
    I --> F
    D --> J[Trace correlation per config]
```

The diagram separates three questions:

1. **Is the session collected and sent?** That is SDK-level sampling.
2. **Is replay recorded, and starting when?** That is Replay selection and recording control.
3. **Is the detailed session retained for querying?** That is retention scope when using that model.

Datadog separates client-side sampling at session start from server-side retention filtering post-ingestion. Server-side retention filters belong to RUM without Limits. [Best Practices for RUM Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/).

Not every data gap stems from sampling. Failed SDK loads, consent, blockers, network issues, wrong site configuration, or wrong time windows can equally hide data from investigators.

## 2. Two Browser RUM Rates to Know

| Parameter | Meaning in Browser configuration |
| --- | --- |
| `sessionSampleRate` | Percentage of sessions selected for RUM collection at the SDK |
| `sessionReplaySampleRate` | Percentage of RUM-sampled sessions selected for Replay |

Both accept percentages from 0 to 100. `sessionReplaySampleRate` applies downstream of RUM session sampling—not independently over all visitors. [Browser RUM & Session Replay Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Example:

```javascript
datadogRum.init({
  // Other application, site, and service parameters
  sessionSampleRate: 40,
  sessionReplaySampleRate: 25,
});
```

Under the simple model:

```text
RUM:    40% of eligible sessions
Replay: 25% of those RUM sessions

Replay share of initial eligible sessions:
40% × 25% = 10%
```

It is not `40% + 25% = 65%`. Replay is an added capability on a subset of RUM sessions, not a separate pool added onto RUM volume.

### 2.1. An Expectations Table

Suppose 100,000 eligible sessions occur, ignoring data loss, manual recording controls, and retention:

| RUM rate | Replay rate | Expected RUM | Expected Replay | Replay of initial pool |
| ---: | ---: | ---: | ---: | ---: |
| 100% | 0% | 100,000 | 0 | 0% |
| 100% | 10% | 100,000 | 10,000 | 10% |
| 50% | 10% | 50,000 | 5,000 | 5% |
| 40% | 25% | 40,000 | 10,000 | 10% |
| 20% | 50% | 20,000 | 10,000 | 10% |
| 10% | 100% | 10,000 | 10,000 | 10% |

The last three rows produce identical expected replay counts yet very different RUM volumes. They are not equivalent for metric fidelity, error analysis, or sessions without Replay.

For instance, keeping RUM at 10% and Replay at 100% yields visual playback for a narrow slice of traffic. Keeping RUM at 100% and Replay at 10% gives broad RUM coverage while recording Replay selectively. Choose based on goals rather than final replay counts alone.

### 2.2. Formulas for Planning

Let:

```text
N = eligible sessions in population
r = sessionSampleRate / 100
q = sessionReplaySampleRate / 100

Expected RUM                = N × r
Expected Replay             = N × r × q
Expected RUM without Replay = N × r × (1 - q)
```

These apply to standard sampling. Sessions that never reach manual recording triggers, forced recordings, SDK failures, retention, and quotas must be accounted for separately.

"Eligible" means collection conditions are satisfied per application rules. Never equate raw CDN HTTP hits with `N` and expect matching RUM session counts; one session spawns many requests, and not every request comes from a tracked browser.

## 3. Session Sampling Is Not a Per-Event Coin Flip

### 3.1. Preserving Journey Context

With client-side sampling, the Browser SDK decides whether to keep a session at its start. Views and related telemetry for dropped sessions are omitted on the standard path. [Browser Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

This differs from:

```text
Every click → random 10%
Every error → random 10%
Every resource → random 10%
```

Adding your own `Math.random()` inside error handlers introduces an extra event-level filter with different behavior. A sampled session could still drop the exact error you need to investigate.

Prefer supported sampling mechanisms so dataset semantics remain clear. Add custom logic only for well-defined needs with clear impact evaluation.

### 3.2. Reloading Does Not Guarantee a Fresh Sampling Draw

A session spans multiple page loads and navigations. Reloading the same tab does not prove an independent session started or a fresh sampling draw ran.

When verifying sampling rates in a lab, create independent sessions via supported APIs. Never reload ten times and expect "10% must send exactly once."

Datadog provides an API to stop the current session so the next interaction starts a new one. This works well for lab testing in compatible SDK versions, though it should never be called repeatedly in production to force re-sampling. [Browser SDK Public API](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.DatadogRum.html).

### 3.3. Sessions, Views, Users, and Requests Have Different Denominators

One session can have 2 views or 100 views. Sampling 20% of sessions therefore does not guarantee exactly 20% of resource events, transmitted bytes, or identified users in any given period.

Example:

| Hypothetical session | Resource events |
| --- | ---: |
| A | 10 |
| B | 20 |
| C | 1,000 |

If C is sampled while A and B are dropped, one-third of sessions were kept yet most resource events came from that single retained session. Account for session length and activity density when forecasting bandwidth.

Never treat session sampling rates as exact multipliers for every telemetry type or billing dimension.

## 4. Expected Values Are Not Hard Quotas

### 4.1. Small Samples Diverge from Configured Percentages

With 100 sessions at 10%, the selected count need not equal 10. Random variation produces higher or lower counts.

Under independent selection, the probability of capturing zero sessions out of `n` is:

```text
P(zero samples) = (1 - r)^n
```

Suppose a bug affects only 10 sessions and RUM sampling is 10%:

```text
P(zero failing sessions collected)
  = 0.9^10
  ≈ 34.9%
```

This illustrative calculation assumes independent, equal-rate draws. It demonstrates how a rate suited for huge total traffic can easily miss small cohorts.

### 4.2. Size Sampling for the Smallest Critical Cohort

Suppose an app handles one million daily sessions, yet only 20 sessions visit a new feature. App-wide 1% RUM creates plenty of aggregate data, yet expected sessions on the new feature drop to 0.2.

Ask these questions before lowering rates:

- How many sessions does the smallest critical cohort generate?
- Is the goal tracking broad trends or catching concrete examples of rare bugs?
- How many contextualized sessions are needed per incident?
- Do canary or rollout cohorts need higher visibility?
- Can server-side retention keep critical sessions after broad ingestion?

Never use app-wide session totals to assume every browser, release, or region receives adequate samples.

### 4.3. Head-Based Sampling Cannot Predict Future Errors

Head-based sampling does not know at session start whether the session will hit an error or slowdown. Once a session is dropped at the client, server-side retention filters cannot recover unsent events.

To prioritize keeping error sessions after errors occur, maintain broad ingestion paired with appropriate retention filters. To ensure Replay covers actions preceding an error, recording must already be active; keeping a RUM error cannot retroactively capture unrecorded DOM frames.

## 5. An Intentional Browser SDK Configuration

Lab application example:

```javascript
import { datadogRum } from '@datadog/browser-rum';

const samplingPolicy = {
  id: 'lab-baseline-01',
  rumRate: 40,
  replayRate: 25,
};

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',

  service: 'storefront-web',
  env: 'lab',
  version: 'lab-01',

  sessionSampleRate: samplingPolicy.rumRate,
  sessionReplaySampleRate: samplingPolicy.replayRate,

  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,

  trackingConsent: 'not-granted',
  defaultPrivacyLevel: 'mask',
});

datadogRum.setGlobalContextProperty(
  'sampling_policy',
  samplingPolicy.id
);

export function applyObservabilityPreference(allowed) {
  datadogRum.setTrackingConsent(
    allowed ? 'granted' : 'not-granted'
  );
}
```

This is a JavaScript snippet for a lab app with the SDK installed, not a full app integration. Supply valid application, site, and client tokens, initialize at the proper lifecycle point, and connect `applyObservabilityPreference` to real user choices. [Browser Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

`sampling_policy` is a self-defined context tag identifying this example policy; it does not alter Datadog sampling or retention rules.

### 5.1. Set Rates Explicitly Instead of Relying on Defaults

Browser SDK docs note that starting in v5, `sessionReplaySampleRate` defaults to 0 and Replay-sampled sessions start recording automatically unless configured for manual start. Verify per-version behavior when upgrading older setups. [Browser SDK Upgrade](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Track these settings explicitly:

```text
SDK version
Application and site
RUM rate
Replay rate
Automatic vs manual recording
Privacy/consent rules
Retention/quota if applicable
Effective date and owner
```

Simply writing "RUM sampling 10%" leaves on-call engineers unsure whether that refers to 10% SDK collection or 10% post-ingestion retention.

### 5.2. Consent and Privacy Are Not Sampling Knobs

`trackingConsent: 'not-granted'` and sampling percentages answer unrelated questions. The Browser SDK supports updating consent via `setTrackingConsent()`; the application must supply the right state from its flow. [Browser Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Sampling 1% does not magically make that 1% privacy-safe. Configure and test Replay privacy independently; elements masked at the SDK are never transmitted in raw form to be unmasked later. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/).

## 6. Control When Replay Recording Starts

### 6.1. Record Full Sampled Sessions or Start at Specific States?

If investigating errors requires seeing earlier steps, recording sampled sessions from the start helps. If only a sensitive flow like checkout matters, start recording upon entering that flow to trim unnecessary capture.

Additional config snippet for the lab app:

```javascript
datadogRum.init({
  // Application/site/service and other required options
  sessionSampleRate: 100,
  sessionReplaySampleRate: 20,
  startSessionReplayRecordingManually: true,
  defaultPrivacyLevel: 'mask',
});
```

Combine options into the single `init()` call of your application; never call `init()` twice just because snippets appear separately in documentation.

When entering and leaving the target state:

```javascript
export function onCheckoutEntered() {
  datadogRum.startSessionReplayRecording();
}

export function onCheckoutLeft() {
  datadogRum.stopSessionReplayRecording();
}
```

`startSessionReplayRecordingManually`, start, and stop are supported Browser Replay APIs. Calling standard `startSessionReplayRecording()` does not override the configured Replay sampling rate for unsampled sessions. [Session Replay Setup](https://docs.datadoghq.com/session_replay/browser/setup_and_configuration/).

If a session never enters checkout, it can have RUM telemetry without Replay. Even at the same `sessionReplaySampleRate`, state-gated recording produces fewer recordings than automatic full-session recording.

### 6.2. Starting After an Error Cannot Recover Prior Activity

Suppose an error happens at 10:05 and the app triggers Replay recording afterward. The 10:00–10:05 window was never recorded and cannot be reconstructed.

Earlier RUM events can still be inspected, while visual replay obeys its recording boundary. Name policies accurately:

```text
Replay from start of a subset of sessions
≠ Replay from checkout entry
≠ Replay from incident detection
```

Select based on reproduction needs, not merely a clean percentage on a dashboard.

### 6.3. Force Recording Is a Special Collection Path

The Browser SDK provides `startSessionReplayRecording({ force: true })` to start recording the remainder of a session even if it was not initially sampled for Replay. Check SDK version, constraints, and volume impact before adopting it. [Browser Replay Manual Recording](https://docs.datadoghq.com/session_replay/setup_and_configuration/#start-or-stop-the-recording-manually).

With RUM without Limits, forced replays follow dedicated retention rules. Do not forecast total Replay solely via `N × r × q` if app code triggers forced recording on separate conditions.

Never bind forced recording to every click or error without tight bounds. A tight error loop or overly broad trigger can spike recording volume far beyond baseline budgets.

## 7. RUM without Limits: Selecting Data to Retain Post-Ingestion

### 7.1. Ingested Metrics Scope vs. Retained Session Scope

RUM without Limits decouples ingestion from detailed session retention. Metrics over ingested data are computed before retention filters keep or drop detailed sessions; sessions already dropped at the SDK are never included. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/), [Analyze Performance with Metrics](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/).

Example:

```text
100,000 eligible sessions
SDK keeps 50%
→ roughly 50,000 sessions enter ingestion

Retention keeps a subset of those
→ detailed sessions may be under 50,000

Pre-retention metrics reflect ingested sessions,
not the 50,000 dropped by the SDK.
```

Never say "100% metrics" without naming the denominator. State "100% of ingested data" when that is the true scope.

### 7.2. Retention Filters Evaluate Events to Keep Whole Sessions

Retention filters match events by condition and rate. Once a keep decision triggers, the entire session and its events are retained; an unmatched single event does not preclude later events in that session from matching. [Retain Data with Retention Filters](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/).

Example policy design:

| Priority | Scope to retain | Illustrative rate |
| --- | --- | ---: |
| High | Sessions with needed Replay | 100% within selected scope |
| High | Critical errors or canary releases | 100% per defined condition |
| Medium | High-value investigation business flows | 50% or evaluated rate |
| Baseline | Remaining completed sessions | 5% |

Table rates are not universal recommendations. Estimate volumes, overlap across groups, and quotas before enabling.

### 7.3. Order Specific Filters Above Broad Fallbacks

Each event stops at the first matching filter during evaluation. Placing a broad catch-all filter first prevents narrower high-value filters below it from evaluating those events.

Datadog recommends placing high-rate/specific filters at the top and broad fallbacks at the bottom. For fallbacks, `@session.is_active:false` waits until the session finishes so priority filters have first claim. [Retention Filter Best Practices](https://docs.datadoghq.com/real_user_monitoring/guide/retention_filter_best_practices/).

Example lab ordering:

```text
1. Keep sessions with needed replay
2. Keep sessions with errors in critical features
3. Keep sessions from canary release under watch
4. Keep small percentage of remaining completed sessions
```

Sample queries require matching the right event scope in the UI, such as:

```text
@session.has_replay:true

@type:error

@type:session @session.is_active:false
```

Never use `@session.error.count:<2` as a guarantee of an "error-free session" at session start—the counter can increment later while the session remains active.

### 7.4. Do Not Sum Filter Percentages

A single session can carry both a replay and an error, matching multiple rules. Never add `100% + 50%` into 150% or multiply across filters when forecasting volume.

Plan using set unions:

```text
Sessions with Replay
∪ sessions with errors
∪ canary sessions
∪ baseline sample
```

Avoid double-counting intersections. Event arrival order, session updates, and retention evaluation make actual counts subtler than row-by-row addition.

Compare estimates against observed usage metrics after rollout and tune policies accordingly.

## 8. Recorded Replay Is Not Automatically Retained Replay

### 8.1. Two Separate Decisions

On the browser, you decide whether to record Replay. In Datadog under retention models, you decide which sessions to keep.

If the SDK records Replay for many sessions while retention filters discard those sessions, search results will not match a plan assuming "every recorded replay is viewable." Configure Replay-related retention filters explicitly.

Retention docs detail how keeping sessions with Replay preserves recordings alongside usage impact. Forced Replays follow dedicated default retention rules. [Retention Filters and Replay](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#how-retention-filters-work-with-replays).

Example:

```text
Goal:
Keep roughly 2,000 Replay sessions per day for investigation

Insufficient on its own:
SDK configured to record ~2,000 Replays/day

Also required:
Verify Replay sessions retained,
quotas, recording conditions, and actual received data.
```

### 8.2. Retaining Errors Does Not Mean Having Replays of Errors

If only 5% of sessions record Replay while retention keeps 100% of ingested error sessions, most retained error sessions will still lack visual playback.

That works fine when the strategy prioritizes broad metrics and error stacks alongside occasional visual samples. If visual playback is needed for every critical error, design recording coverage and budget intentionally—retention cannot invent unrecorded video.

Policy tables should pair both columns:

| Group | Replay collection policy | Detailed retention policy |
| --- | --- | --- |
| Baseline traffic | Small percentage | Baseline sample |
| New canary | Budgeted rate | Priority retention by release |
| Checkout flow | Full session or state-triggered | Keep target investigation set |
| Error sessions | Depends on recorded traffic or intentional capture | Keep per error conditions |

## 9. Quotas Cap Detailed Retention, Not All Observability Costs

Retention quotas cap daily retained sessions per application. Once hit, Datadog can stop retaining or throttle to 10% of otherwise-retained sessions; permanent retention filters are exempt from this quota. [Retention Quotas](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/).

### 9.1. Understand Investigation Impact

Suppose the quota fills at 15:00. With stop-retaining enabled, an outage at 18:00 may lack detailed sessions even though the SDK kept collecting normally.

Every quota must document:

- Reset time and application scope.
- Diurnal traffic profile.
- Priority data groups.
- Behavior when approaching or hitting the cap.
- Owner monitoring usage.
- Acceptable investigation blind spots.

Never set a quota purely to match a budget figure and assume incidents remain well-evidenced afterward.

### 9.2. Stopping vs. Throttling Carry Different Trade-Offs

| Behavior at cap | Planning benefit | Limitation |
| --- | --- | --- |
| Stop retaining | Hard cap on quota-scoped retention | Can leave complete detail gaps until reset |
| Throttle retention | Keeps partial visibility flowing | Not a strict hard ceiling across all products |
| Adjust filters pre-cap | Actively preserves high-priority cohorts | Requires active monitoring and change process |

Track quota-blocked sessions using Datadog's `rum.measure.usage.quota_blocked_sessions` metric. [Monitor Quota Usage](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/#monitor-quota-usage).

Retention quotas do not automatically limit browser bandwidth, APM volumes, or total observability bills. Govern each data stream separately.

## 10. Raising RUM Without Accidentally Spiking Replay

Suppose the prior setup was:

```text
N = 100,000 sessions/day
RUM rate = 20%
Replay rate = 10%

Expected Replays = 100,000 × 0.2 × 0.1 = 2,000
```

You raise RUM to 100% for broader ingested metrics. Leaving Replay at 10% produces:

```text
New Replays = 100,000 × 1 × 0.1 = 10,000
```

Expected Replay jumps fivefold even though you only intended to expand RUM.

To keep roughly 2,000 Replays under unchanged conditions:

```text
new q = old r × old q / new r
      = 0.2 × 0.1 / 1
      = 0.02

New Replay rate = 2%
```

Datadog similarly recommends recalculating Replay rates when expanding RUM under RUM without Limits. [Adjust Sampling for Existing Apps](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

### 10.1. Constant-Volume Math Relies on Assumptions

The formula assumes:

- Traffic `N` remains steady.
- Eligible session rules stay constant.
- Auto/manual recording modes remain unchanged.
- No extra forced recording is added.
- Session durations and collection rules stay comparable.

If traffic doubles during the same rollout, Replay counts can still double even with the product of rates held fixed.

### 10.2. Track Absolute Counts Alongside Percentages

A chart showing `"Replay rate = 2%"` does not reveal whether 200 or 200,000 recordings are generated. Pair ingested, retained, and Replay session counts alongside policy versions and percentages.

Before and after policy updates, record:

```text
RUM rate
Replay rate
Recording trigger mode
Retention/quota rules
Expected traffic
Linked APM sampling
Target data volume
Re-evaluation date
```

## 11. APM Trace Sampling Is a Separate Pipeline

### 11.1. `traceSampleRate` Is Not Replay Rate

Browser `traceSampleRate` governs backend trace selection; it does not replace RUM `sessionSampleRate`. Propagation also depends on `traceContextInjection` and backend settings. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

Keep these states distinct:

```text
Has RUM session
≠ has Replay
≠ has ingested backend trace
≠ has indexed searchable backend trace
```

Raising RUM rates can increase linked trace traffic unless downstream tracing config is reviewed. When moving RUM from 20% to 100%, check `traceSampleRate` and span volume as well as Replay.

### 11.2. Trace Retention Cannot Create Uncollected Traces

Cross-product retention can keep or index existing traces tied to retained sessions, but cannot materialize backend spans that were never instrumented or sampled.

If a session hits a frontend error yet the API endpoint is missing from `allowedTracingUrls` or lacks backend instrumentation, setting trace retention to 100% will never link that call to backend code.

If end-to-end frontend–backend visibility is your goal, measure correlation coverage directly instead of just counting Replays.

### 11.3. Do Not Multiply Every Rate into One Coverage Number

`r × q` models standard Replay selection within RUM. Do not keep multiplying tracing and indexing rates together and call the result "full-stack observed users" when each decision operates on different units and denominators.

Traces attach to requests; sessions hold multiple requests; backends apply independent retention rules. Model each path separately and verify with real data rather than one blanket multiplication.

## 12. Intentional Retention Biases the Detailed Session Pool

Suppose 10,000 sessions are ingested:

```text
100 error sessions
9,900 normal sessions
```

A policy keeps 100% of error sessions and 1% of normal sessions:

```text
Retained error sessions:   100
Retained normal sessions:  ~99
Total retained:            ~199
```

The error ratio inside the retained set is roughly 50.25%, while the ingested error ratio is 1%.

This is expected behavior for an investigation-focused dataset. It becomes wrong only when reported as "half of users hit errors."

### 12.1. Pick the Data Source Matching the Question

| Question | Source to inspect |
| --- | --- |
| How many error examples exist to inspect? | Retained detailed sessions/events |
| What is the performance trend across ingested data? | Appropriate pre-retention metrics |
| How many Replays can actually be viewed? | Retained Replay sessions and access checks |
| How much is the SDK sending? | Ingestion metrics and source config |
| Do rare error groups have enough samples? | Per-group counts and collection/retention rules |
| Why is a session missing? | Sampling, consent, transport, retention, quota, and scope |

Datadog distinguishes pre-retention metrics from post-retention details; metrics can also emit at different points in the session/view lifecycle. Avoid dividing start counters by end counters inside overly short windows. [RUM Performance Metrics](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/).

### 12.2. Never Scale Up Every Metric by Dividing by Sample Rate

At 10% sampling, multiplying observed errors by 10 provides only a rough estimate under ideal conditions. It cannot recover lost sessions, remove consent/SDK bias, or reconstruct exact percentiles.

Never multiply p95 latency by 10. A percentile is a position in a distribution—not an unscaled count.

When reporting impact, specify whether numbers describe observed samples, ingested totals, or modeled site-wide estimates.

## 13. Configuration Changes Take Time to Propagate

### 13.1. Deployed Code and Running SDKs Can Differ

A new release updates sampling only for clients that load and initialize the updated bundle. Long-lived tabs and cached assets continue running the prior policy.

Never invoke `init()` repeatedly inside the app to force rate updates. Manage settings cleanly at initialization via supported mechanisms and log active policy/version tags.

Track rollouts sequentially:

```text
Config edited
→ deployed
→ new clients load bundle
→ SDK initializes with target config
→ fresh sessions reflect new policy
→ usage shifts within expected bounds
```

### 13.2. Remote Configuration Has Its Own Support Scope

RUM Remote Configuration supports specific settings such as Replay sample rate and trace sample rate, subject to SDK and org eligibility. Docs list Browser SDK 7.13.0+ for this feature; do not assume every `init` option is UI-editable. [RUM Remote Configuration](https://docs.datadoghq.com/real_user_monitoring/remote_configuration/).

The SDK reads cached remote config at init, fetches updates in the background for subsequent initializations, and falls back to local/cached config if remote fetch fails. Published remote config overrides enabled fields.

Therefore, "changed in the UI" does not mean open tabs switch rates instantly. Check SDK version, remote config ID, publish status, network/CSP access, and which fields are actually managed.

### 13.3. Plan Temporary Increases with Explicit Rollback

During an incident, you may temporarily raise sampling for a targeted release or branch using approved, supported controls. Record:

- Application, env, and version scope.
- Purpose of the temporary increase.
- Before and after rates.
- End time or rollback trigger.
- Impact on Replay, traces, and retention.
- Owner monitoring usage.

Never let temporary incident rates become permanent defaults once the outage ends. Nor should you expect higher sampling to retroactively recover telemetry from before the change.

## 14. Sample Strategy for a Web Application

This is a planning example, not a standard prescription:

| Environment/scenario | SDK RUM rate | Replay | Retention and extra rules |
| --- | --- | --- | --- |
| Low-traffic lab | 100% | 100% during controlled tests | Retain enough to verify, revert after |
| Production baseline | Per ingest coverage target | Budgeted percentage | Keep critical errors/groups plus baseline sample |
| Canary release | Broad enough to sample new build | Elevated selectively if needed | Prioritize retention by version |
| Low-traffic critical flow | Avoid overly low rates | Capture per reproduction needs | Verify adequate real examples |
| Active incident | Planned temporary bump | Review alongside RUM and traces | Monitor usage and rollback deadline |

### 14.1. Start from the Investigation Question

Example:

```text
Need to see why mobile users get stuck at checkout
```

Identify minimum required signals: sessions/views, related errors and resources, enough contextual Replays, version tags, and traces if issues reach the backend.

If you only need broad LCP trends, wide RUM ingestion with lean detailed retention fits better than recording Replay on every session. If reproducing a rare interaction bug, aggregate metrics alone will fall short.

### 14.2. Review After Data Arrives

Signs a policy needs tuning:

- Errors spike without contextualized sessions.
- Key user cohorts have nearly zero samples.
- Many Replays exist yet nobody uses them in investigations.
- Quotas exhaust too early in the day.
- A policy unexpectedly inflates trace volume.
- Usage jumps without matching traffic growth.
- Retained sets lack baseline error-free sessions for comparison.

Adjust one layer at a time whenever possible so cause and effect stay clear.

## 15. Hands-On Lab: Verifying Three Sampling Layers

### 15.1. Preparation

Use a lab app with a pinned Browser SDK, matching application/site, and synthetic test data. Record baseline policy, privacy/consent, and active retention settings.

Assign each test run a distinct policy ID/version and time window to prevent mixing data. Verify no unintended remote overrides or forced recordings alter the run.

### 15.2. Run A: Verify Full Collection in Lab

Set RUM to 100% and Replay to 100% in a small consented lab scope. Generate a few independent sessions running a short journey and view both sessions and Replays.

Goal: confirm the SDK, transport, and viewer work. If 100/100 produces no data, fix transport or scope before testing fractional rates.

Then set Replay to 0 to confirm RUM sessions still arrive without visual recordings.

### 15.3. Run B: Test Nested Rates

Configure:

```text
RUM = 50%
Replay = 20%
```

Predict roughly 10% Replay across the initial pool under the baseline model. Generate enough independent sessions for learning verification and record counts.

Do not expect a 10-session sample to produce strictly five RUM and one Replay. Interpret results against sample size and statistical expectation.

Avoid generating massive synthetic loads against production just to "prove percentages." Keep lab runs small enough to verify mechanics, relying on organic traffic and usage metrics for long-term evaluation.

### 15.4. Run C: Start Replay Upon Entering Checkout

Enable manual Replay recording while keeping a clear baseline rate. Create two lab session groups:

- Group browsing only the catalog.
- Group entering checkout and invoking start.

Verify RUM appears without Replay for the catalog-only group. For mid-journey Replay starts, note that earlier activity is not guaranteed to have visual playback.

Do not call `force` in this run so standard Replay selection behavior stays clear.

### 15.5. Run D: Intentional Retention (If Supported)

If your lab uses RUM without Limits:

1. Confirm data arrived at ingestion.
2. Generate one controlled error group and one normal group.
3. Place specific filters above the fallback filter.
4. Inspect retained sessions alongside pre-retention metrics.
5. Explain why the retained error ratio exceeds the ingested error ratio.
6. Verify Replay retention follows policy goals.
7. Review quotas and permanent filter exemptions.

If your lab tier lacks this model, stop at that boundary and document scope rather than attributing unavailable features.

### 15.6. Wrap Up and Record Results

| Run | Policy | Observed RUM | Viewable Replay | Retention/quota | Explanation |
| --- | --- | --- | --- | --- | --- |
| A | 100/100 | Record count | Record count | Note status | Verifies collection path |
| B | 50/20 | Record count | Record count | Note status | Compare against 10% Replay expectation |
| C | Manual | Record count | Record count | Note status | Tied to recording start point |
| D | Group retention | Record count | Record count | Note filters | Separates ingestion from retention |

Restore lab policies, stop test traffic and temporary rules. Findings should specify which layer dropped data rather than merely saying "fewer sessions appeared."

## 16. Troubleshooting Unexpected Volumes

| Observation | Check first |
| --- | --- |
| RUM exists without Replay | Replay rate, SDK version, manual start, recording eligibility, retention, and view permissions |
| Set 20% yet small sample differs | Random variance, actual session count, and sample independence |
| Repeated reloads do not change outcome | Likely still inside the same session |
| Replay spikes after raising RUM | Product `RUM rate × Replay rate` increased |
| Far more Replays than expected | Force recording, manual triggers, traffic spike, or remote override |
| Retained sessions lower than ingested | Retention filters, quota cap, or active sessions still open |
| Explorer error rate looks abnormally high | Error-biased retention, query scope, or wrong denominator |
| Metrics and session counts differ in short window | Data source and lifecycle evaluation timing |
| Changed UI yet clients use old rates | SDK support, caching, publish state, init order, network/CSP |
| 100% still misses a user segment | Consent, failed SDK load, blockers, platform, or ingestion |
| RUM/Replay exist without traces | Separate tracing instrumentation, sampling, and correlation rules |
| Quota fails to stop all new sessions | Permanent retention filters and chosen quota behavior |

Datadog provides Browser SDK troubleshooting covering config, networking, and client blockers. Rule those out before blaming sampling for missing telemetry. [Troubleshooting Browser SDK](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/).

## 17. Dashboards and Alerts for Sampling Policies

A policy monitoring view should include:

- Ingested sessions by application/env/version.
- Detailed retained sessions.
- Sessions with viewable Replay.
- Sessions blocked by quota.
- Trace correlation rate against needs.
- Active policy/release tags and change annotations.
- Count of well-contextualized sessions for critical cohorts.

Under RUM without Limits, metric-based monitors evaluate pre-retention data, while event-based monitors evaluate indexed detailed events. Pick the source matching the alert's goal. [Alerting with RUM](https://docs.datadoghq.com/real_user_monitoring/guide/alerting-with-rum/).

An alert on "retained error sessions increased" may reflect a retention filter tweak rather than a buggy app release. Display policy changes right beside deploy markers.

Never treat sessions dropping to zero as recovery if collection just broke. Monitor telemetry pipeline health alongside product health.

## 18. Self-Check

1. **40% RUM and 25% Replay correspond to roughly what Replay percentage of the initial pool?**  
   Roughly 10% under standard sampling, before other collection or retention conditions.

2. **Does setting Replay to 100% raise RUM from 10% to 100%?**  
   No, not on the standard sampling path. Replay selects within already-sampled RUM sessions.

3. **Does retaining 100% of error sessions on the server recover sessions dropped by the SDK?**  
   No. Unsent telemetry cannot be restored by retention filters.

4. **When raising RUM from 20% to 100% while keeping Replay volume roughly steady, what should you do?**  
   Recalculate the Replay rate from the product of rates, then monitor traffic and other triggers.

5. **Why are ten page reloads insufficient to verify 10% sampling?**  
   They may stay inside one session, and tiny sample sizes vary around expected rates.

6. **Does retaining more error sessions bias the error rate seen in retained Explorer views?**  
   Yes. Always cite the right dataset and denominator when reporting user impact.

7. **Do retention quotas cap all data and all observability costs?**  
   No. They have explicit scope and exemptions; ingestion, Replay, and APM require separate tracking.

8. **Can you call start after an error and watch everything before the error?**  
   No, if the earlier segment was never recorded.

9. **Does editing Replay rate in the UI guarantee open tabs immediately adopt the new rate?**  
   No. Account for SDK support, overrides, caching, and initialization timing.

10. **What defines a good sampling policy?**  
    Sufficient contextual data for critical cohorts, transparent scope, and sustainable usage—not merely a tidy percentage number.

RUM and Session Replay sampling is a layered design: select sessions at the source, control Replay timing and scope, and filter retained details where supported. Defining denominators clearly, validating against real data, and monitoring usage after changes balances diagnostic depth with operational volume.
