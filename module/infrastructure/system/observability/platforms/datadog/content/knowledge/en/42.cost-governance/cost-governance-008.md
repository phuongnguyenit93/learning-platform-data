# Controlling RUM, Session Replay, and Synthetic Test Volume

RUM, Session Replay, and Synthetic tests provide three perspectives on user experience. RUM shows where real users encounter errors and latency; replay supplies context for a journey; Synthetic tests proactively execute scenarios to catch failures even when no users are visiting. As applications scale, all three can also generate large usage if sampling, schedules, and test coverage expand without deliberate intent.

Volume control must begin with an observability question: **what needs to be seen, at what coverage, and at what detection speed?** Only then should you choose session counts, replay rates, test frequencies, and location or device matrices. The goal is preserving operational evidence within explainable and predictable usage levels.

This lesson uses Browser RUM to illustrate configuration code. For mobile, use the parameters and APIs of the corresponding SDK. Rates, counts, and schedules in scenarios are hypothetical; they illustrate calculations rather than default settings for every system.

## 1. Measure accurately what is being controlled

| Component | Quantity to track | Configurations commonly affecting volume | Evidence to protect |
| --- | --- | --- | --- |
| SDK-side RUM | Sessions sent from application | Session sampling, app scope, and environment | Errors, performance, and user experience distribution |
| RUM without Limits | Ingested sessions and retained/indexed sessions | SDK sampling, retention filters, retention quotas | Performance overview and valuable detailed sessions |
| Session Replay | Sessions with recordings per account model | Replay sampling, recording start conditions | Interaction context during investigations |
| Synthetic API | API test runs | Schedule, locations, retries, and off-schedule triggers | Reachability, responsiveness, and required assertions |
| Synthetic Browser | Scenario runs, plus related usage dimensions | Schedule, browser/device/location matrix, script length, retries, CI | End-to-end business journeys functioning properly |

A RUM session is a journey that can contain multiple page views and telemetry. Datadog documentation describes a session ending after 15 minutes of inactivity with a 4-hour duration limit. Hence, session count differs from distinct user count, page views, or requests. [RUM Session Definition](https://docs.datadoghq.com/account_management/billing/rum/).

Do not use "frontend data" as a generic combined unit. A session with replay still carries RUM data; one test definition can trigger many executions. Keep dimensions separate on dashboards and check the account's SKUs or contract before converting to currency.

### 1.1. Distinguish three control layers

```mermaid
flowchart TD
    A[User opens application] --> B[SDK decides whether to collect session]
    B -->|Selected| C[Data sent to Datadog]
    C --> D{Account RUM model}
    D --> E[Client-side sampling is primary layer]
    D --> F[RUM without Limits: server-side retention]
    F --> G[Retain detailed sessions per policy]
    C --> H[Replay if session and recording config permit]
    I[Synthetic test] --> J[Schedule or trigger]
    J --> K[Executes per test config]
```

Client-side sampling decides before collecting the session; server-side retention decides on data already sent. Server-side retention belongs to RUM without Limits. [Guide to RUM Sampling Methods](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/).

Consequently, lowering retention does not have the same effect as reducing sessions sent from browsers. At the same time, server-side retention cannot recover a session dropped by sampling prior to sending. Identify which layer you are changing to predict results accurately.

## 2. Build an inventory before changing configurations

For each RUM application, record:

- Application ID, service, environment, owner, and application version.
- Browser or mobile SDK, and SDK version currently deployed.
- Account RUM model and features actually enabled.
- Session sampling, replay sampling, and manual recording triggers if present.
- Retention filters, filter order, and active quotas if using RUM without Limits.
- Configuration linking RUM with backend traces.
- Baseline daily volume, peak hours, and recent changes.

For Synthetic tests, add test ID, purpose, schedule, locations, browser/device configurations, retries, step count, and CI trigger sources. Columns Frequency, Devices, Locations, Steps, and CI Execution can be viewed in the tests management page. [Search and Manage Synthetic Tests](https://docs.datadoghq.com/synthetics/explore/).

An inventory reveals small edits with multiplicative impacts: adding one browser across dozens of tests, putting all of staging on production schedules, or doubling CI batches after adding a new job.

### 2.1. Verify the effective configuration

Values in source code are not guaranteed to be what every user is running. A page may be served from cache, multiple mobile versions may coexist, or remote configuration may be active.

Datadog provides RUM Remote Configuration to update supported SDK settings without redeploying the app; supported parameters vary by platform. Changes appear in Audit Trail. [RUM Remote Configuration Documentation](https://docs.datadoghq.com/real_user_monitoring/remote_configuration/).

When investigating volume, check deployed configs, remote configs if used, and actually received data. Never treat one variable edit in a repository as proof all new sessions adopted that rate.

## 3. Control Browser RUM via session sampling

With the Browser SDK, `sessionSampleRate` selects the share of sessions tracked. `sessionReplaySampleRate` applies to the sessions already selected for RUM. Browser RUM sampling docs explain these two rates apply sequentially. [Browser RUM & Session Replay Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Let:

```text
N = eligible incoming sessions
p = sessionSampleRate / 100
q = sessionReplaySampleRate / 100

Expected selected RUM sessions ≈ N × p
Expected sessions selected for replay ≈ N × p × q
```

This is an estimation model for basic sampling. Actual volume also depends on collectible sessions, recording conditions, consent, config rollout, and account retention. Random sampling also does not guarantee hitting exact expected counts in short windows.

### 3.1. Two-tier sampling example

Suppose an application sees 1,000,000 eligible sessions per day:

| Configuration | Expected RUM sessions | Expected sessions selected for replay |
| --- | ---: | ---: |
| `sessionSampleRate: 20`, `sessionReplaySampleRate: 10` | 200 000 | 20 000 |
| `sessionSampleRate: 50`, `sessionReplaySampleRate: 10` | 500 000 | 50 000 |
| `sessionSampleRate: 50`, `sessionReplaySampleRate: 4` | 500 000 | 20 000 |

Keeping replay sample rate at 10% while raising RUM sampling from 20% to 50% multiplies sessions selected for replay by 2.5 under these assumptions. To keep an expectation of 20,000 replay sessions when raising RUM to 50%, the corresponding replay rate is 4%.

Do not add 20% and 10% to get 30%. The replay rate in the first example is 2% of incoming sessions, not 10% of total traffic.

### 3.2. Purposeful configuration code example

Example for a Browser app using client-side sampling; not yet a migration config to RUM without Limits:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'shop-web',
  env: 'prod',
  version: '<RELEASE_VERSION>',
  sessionSampleRate: 20,
  sessionReplaySampleRate: 10,
  defaultPrivacyLevel: 'mask',
});
```

Sampling parameters are described in the [Browser RUM Setup Guide](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/). Populate identifiers and SDK settings appropriate for the app; rates 20 and 10 are solely for calculation examples.

Track production separately from test environments using consistent identifiers. Sharing an account without distinguishing environments in data makes it hard for ops teams to explain volume jumps after every test run.

### 3.3. Understand the tradeoff of head-of-session sampling

Head-based sampling decides before knowing whether a session will encounter an error. If a rare error occurs only in a session dropped at the start, no server-side retention filter can recover that session.

Therefore, set sampling by investigative questions rather than solely by target cut percentages. For a rare yet critical flow, check actual observed session counts and issue reproducibility. Cutting sampling until teams can no longer see target user groups does not yield a satisfactory operational outcome despite lower volume.

When changing sampling, mark the timestamp on dashboards. Lower absolute error counts afterward can simply reflect fewer collected sessions; read alongside denominators and metric calculation methods.

## 4. Control Session Replay by investigative need

Replay helps most when explaining issues where metrics or error stacks lack sufficient context. Before raising rates, determine who uses recordings, for which flows, and how many samples are needed to investigate.

Since Browser SDK v5, sessions selected for replay can record automatically; a session only counts as having replay when a recording exists. Configuration and behavior differ from older versions, so declare rates explicitly when upgrading. [Browser SDK Upgrade Guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

### 4.1. Record from the start vs. starting at a specific state

Recording from the start provides fuller context. Starting when users enter checkout or hit a support state focuses recordings on target flows, yet cannot recreate actions prior to recording start.

The Browser SDK supports `startSessionReplayRecordingManually: true`, followed by calling `startSessionReplayRecording()` and `stopSessionReplayRecording()`. [Session Replay Setup and Configuration](https://docs.datadoghq.com/session_replay/setup_and_configuration/#start-or-stop-the-recording-manually).

Example extending an existing initialization config:

```javascript
// Inside datadogRum.init({...}):
// startSessionReplayRecordingManually: true

export function onEnterCheckout() {
  datadogRum.startSessionReplayRecording();
}

export function onLeaveCheckout() {
  datadogRum.stopSessionReplayRecording();
}
```

This snippet illustrates API call sites in an initialized app. Normal start calls must still be read alongside active sampling; do not treat it as a request to record 100% of all checkout sessions.

Documentation also provides `startSessionReplayRecording({ force: true })` to record the rest of a session even if initially excluded from replay. [Force Recording Documentation](https://docs.datadoghq.com/session_replay/setup_and_configuration/#start-or-stop-the-recording-manually). If choosing this mechanism, put trigger conditions into inventory and track separately; never use force as an implicit default that bypasses sampling plans.

### 4.2. Do not confuse recording length with session count

Stopping recording early can reduce captured and transmitted content, yet does not automatically mean that session leaves the replay usage dimension. When evaluating results, separate sessions with replay, recording duration, and transferred data from the account's actual billing rules.

Adjust masking solely to satisfy data-protection needs and recording legibility. Do not use masking levels as a substitute for replay sampling or retention. After edits, open an appropriate test session to confirm the recording still explains the expected journey.

## 5. Use targeted retention with RUM without Limits

RUM without Limits separates session ingestion from indexing. Datadog recommends sending 100% of sessions in the SDK under this model, then selecting sessions to retain via retention filters. Before changing, verify the feature is available on the account and application. [RUM without Limits Documentation](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

That recommendation does not mean every session must be kept in detail or every app should immediately raise sampling. It is a collection-model shift requiring accompanying retention policies and impact-monitoring plans.

### 5.1. Maintain overview and detailed data through two readings

RUM without Limits performance metrics are computed on ingested sessions prior to keep/drop decisions. They do not represent sessions dropped by the SDK before sending. In addition, some metrics emit at session/view start and others at end; ratios over very short windows can skew. [Analyze Performance with Metrics](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/).

Thus, separate two questions:

- How does overall performance look across ingested data?
- Are enough detailed sessions from target investigation groups present in Explorer?

Prioritizing only error sessions causes error rates computed directly on retained sessions to appear higher than the ingested set. Do not treat that rate as representative of all users without reviewing sampling selection.

### 5.2. Build session retention policies by investigative value

A policy design table can start as follows:

| Group to observe | Reason to keep | Retention considerations |
| --- | --- | --- |
| Checkout-blocking errors | Direct transaction impact | Prioritize keep rate sufficient for root-cause investigation |
| Very slow experiences | Need journey and related resources | Pick performance thresholds meaningful for the app |
| Newly released versions | Track rollout | Include expiration and owner to dial back post-rollout |
| Normal sessions | Need control sample | Maintain baseline sample instead of keeping every detail session |
| Identified internal or bot traffic | Different observability intent from real users | Separate or handle per clear policy |

Datadog evaluates events against filters; when one event is selected for retention, the entire session is retained. Guidance recommends placing specific filters with high retention rates before broad filters with low rates. Sessions/views can update over time, unlike immutable events. [Retention Filter Ordering Guide](https://docs.datadoghq.com/real_user_monitoring/guide/retention_filter_best_practices/).

The table above is a design proposal, not a default filter list. When implementing, pick event types and queries matching app schema, test on representative data, and observe actual retained session counts.

Do not sum filter percentages to infer an overall keep rate. One session can hold multiple events and match multiple groups over time. Inspect actual selected session counts after session deduplication and full effective config.

### 5.3. Read exclusions and permanent filters accurately

An exclusion filter acts on an event and makes that event skip custom retention filters. It does not by itself delete the whole session: another event in the same session can still cause the session to be kept. Permanent retention filters are evaluated first and cannot be arbitrarily edited or disabled. [Retention Filters Documentation](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/).

This matters when a noisy source still appears after edits. Before tightening exclusions, check which mechanism kept the session rather than looking only at the single filter just edited.

For sessions with replay, when retention keeps a session belonging to replay usage, session data and recording are retained together. Cross-product retention for APM can also increase APM indexed volumes. [Replay and Cross-product Retention](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#how-retention-filters-work-with-replays).

Therefore, a policy "keep all sessions with replay" must be evaluated alongside replay collection rates. If replay is already broadly enabled, this filter can raise overall retention more than expected.

### 5.4. Quotas cap retention, yet understand exceptions

Retention quotas cap sessions retained per day. Upon reaching the threshold, you can choose to stop retention or continue at 10% of sessions that would otherwise be kept. Quotas do not apply to sessions retained by permanent filters. Settings include threshold, reset hour, and post-threshold behavior at the application level. [RUM Retention Quotas Documentation](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/).

Do not treat this as an account-wide spend cap. It controls one retention tier with exceptions and does not replace monitoring other usage dimensions.

Operations teams must decide what happens if the quota is hit mid-peak. Stopping retention can leave late-day errors missing detailed data. If choosing throttled retention, verify whether critical groups still receive enough samples.

Quota-blocked sessions can be tracked via metric `rum.measure.usage.quota_blocked_sessions`. [Monitor Quota Usage Documentation](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_quotas/#monitor-quota-usage). Put this metric on dashboards alongside reset hour and retained session counts so on-call understands why counts changed.

### 5.5. Avoid unintended Replay and APM spikes during migration

Suppose before migration:

```text
sessionSampleRate = 20%
sessionReplaySampleRate = 10%
Expected selected replay = 2% of incoming sessions
```

Raising session sampling to 100% while keeping replay at 10% can raise sessions selected for replay from 2% to 10% of incoming traffic if other conditions remain constant. To maintain the expected 2%, set the replay rate to 2% on top of 100% RUM.

Migration guidance also requires reviewing tracing, because raising RUM sampling can increase APM ingestion; inspect `traceSampleRate` and `traceContextInjection` appropriately. [Migration Guide to RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/#for-existing-applications).

Before changes, record baselines for RUM ingest, indexed sessions, replay, and APM bytes. After rollout, verify each path; do not inspect only a single on-plan RUM chart while ignoring connected products.

## 6. Model Synthetic volume before adding tests

A Synthetic test definition is a configuration, not a single run. Browser tests can run periodically across multiple locations, browsers/devices, or be triggered manually and via CI/CD. [Browser Tests Guide](https://docs.datadoghq.com/getting_started/synthetics/browser_test/).

For a group of tests sharing the same configuration, estimate baseline executions:

```text
Baseline runs ≈ T × (H × 60 / f) × L × C

T = number of test definitions
H = hours actually scheduled per day
f = interval between runs, in minutes
L = number of applicable locations
C = number of valid browser/device configs actually run
```

For an API test without a browser/device matrix, use `C = 1`. For heterogeneous configs, compute per test or per group and sum. Do not assume every browser pairs with every device unless the actual matrix does.

This model omits retries, off-schedule triggers, skipped or delayed runs, and product usage counting rules. It serves execution forecasting, not billing calculation.

### 6.1. Multiplicative impact of a configuration edit

Suppose 8 browser tests run all day. Initially each runs every 15 minutes, from 2 locations, on 1 browser/device config:

```text
8 × (24 × 60 / 15) × 2 × 1 = 1,536 executions/day
```

The team changes all of them to every 5 minutes, 3 locations, and 2 browser/device configs:

```text
8 × (24 × 60 / 5) × 3 × 2 = 13,824 executions/day
```

Baseline volume jumped 9x while test definitions stayed at 8. Multipliers were 3x frequency, 1.5x locations, and 2x device matrix.

Per-change forecast tables let approvers see impacts before saving. Never evaluate a proposal with "just adding one browser."

### 6.2. Separate execution counts from billing units

Datadog notes browser test usage relates to script step counts. Thus, a longer script must be reviewed under product usage dimensions and account counting rules rather than counting only definitions or executions. [Synthetic Estimated Usage Metrics Guide](https://docs.datadoghq.com/synthetics/guide/monitor-usage/).

Use execution models to explain scheduling, then reconcile estimated usage and billable usage per product. Do not apply an invented single cost multiplier across API, multistep API, and browser tests.

## 7. Choose Synthetic coverage by operational risk

Keep every test tied to a clear purpose and owner. A good test answers: if it stops running, which failure mode loses detection?

| Group | Coverage to consider | Volume control approach |
| --- | --- | --- |
| Critical platform endpoints | Fast detection of reachability or response failures | Focused API tests, frequency matched to detection target |
| Checkout journey | Ensure end-to-end user flow works | Browser tests on core business milestones |
| Cross-browser compatibility | Catch environment-specific failures | Wider matrix on schedule or targeted release stages |
| Pre-deploy checks | Prevent regressions | CI suites scoped to changes and risk level |
| Ephemeral environments | Confirm test builds work | Expiration dates and teardown stop conditions |

This is an internal design taxonomy, not a built-in Datadog policy. Frequencies and coverage must be agreed with product owners and operational requirements.

### 7.1. Pick API vs. browser tests by what must be proven

An API test can confirm an endpoint returns the right response without proving the UI lets users complete checkout. A browser journey tests the real flow yet need not be replicated for every technical endpoint.

Keeping the right test layer avoids dozens of long browser tests re-checking a condition an API test already covers. Equally, do not drop a critical browser journey solely because API health checks stay green; the two pieces of evidence answer different questions.

### 7.2. Changing frequency requires revisiting detection targets

Moving from 5-minute to 15-minute intervals cuts baseline runs to one-third in the same scope. In exchange, checks happen less often. Alert speed also depends on retries and monitor conditions, so do not assume detection latency always equals the schedule interval.

Documentation distinguishes test frequency from minimum failure duration. Fast retries can execute up to `n + 1` times for one scheduled run when `n` retries are configured; alert timers evaluate after the final retry fails. [Synthetic Monitor Alerting Documentation](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

When reducing frequency, record the detection latency the team still accepts. If unmet, consider trimming matrices or lower-priority scripts before thinning production-guarding checks.

### 7.3. Retries are extra runs, not just noise suppression

Setting `n` retries does not mean every scheduled interval runs `n + 1` times. They trigger when retries are needed. During prolonged outages, retries can surge precisely when target systems are weak.

Monitor retry counts and initial failure rates. If raising retries makes monitors greener while initial failures climb, fix test stability, test data, or the app. Do not use retries to hide flaky scripts without investigating root cause.

### 7.4. Distinguish mute, pause, and downtime for Synthetics

Muting a monitor only silences notifications; tests keep running on schedule. Pausing a test stops execution and creates gaps without results. [Mute vs. Pause in Synthetic Monitoring](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Browser tests can also attach Synthetic Scheduled downtimes to auto-pause during configured windows. [Synthetic Downtimes in Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/#downtimes).

When the goal is halting executions during maintenance, verify actual test status and schedule rather than seeing notifications turned off. Continuing uptime measurements without paging on-call is a different requirement. Document the choice to avoid accidental monitoring blind spots.

## 8. Control executions coming from CI and off-schedule triggers

A lightly scheduled test can still generate heavy execution volume if every push, pull request, deploy, or CI job invokes the full suite. Inventories must tally trigger sources, not just Frequency on the test definition.

Hypothetical example with 20 tests selected per batch, 60 batches/day, one execution config per test:

```text
Baseline CI executions = 20 × 60 = 1,200/day
```

If pipelines accidentally fire two batches for the same change, baseline volume hits 2,400/day without touching Synthetic schedules. If batches retry, add actual test runs generated. Continuous Testing documentation defines retries as separate test runs; a test with two retries can yield up to three runs. [Continuous Testing Terminology](https://docs.datadoghq.com/continuous_testing/troubleshooting/#terminology).

A CI governance workflow can include:

- Short smoke suites for routine changes, with clear selection criteria.
- Broad regression suites run at release milestones or agreed schedules.
- Deduplication preventing multiple jobs from double-triggering on one change.
- Owners and expiration dates for ephemeral-environment tests.
- Tracking retries to fix flaky tests rather than endlessly increasing retry counts.

Do not assume a smaller suite is always sufficient. Owners must confirm excluded scopes have another check layer or still run at appropriate checkpoints.

### 8.1. Parallelization differs from reducing test runs

Parallelization lets tests run concurrently and affects completion time or runner capacity needs. It does not by itself reduce how many tests are selected per batch. Lowering concurrency should also not be treated as volume reduction if every test still runs eventually.

When CI slows down, diagnose whether the issue is too many tests, high retries, long individual scripts, or queuing. Optimizing one factor blindly can merely shift bottlenecks elsewhere.

### 8.2. Use execution results to verify forecasts

Results Explorer displays test runs, including fast retries, and CI batches. Each batch ties to one trigger call, which can fan out into many executions. [Synthetic Monitoring & Testing Results Explorer](https://docs.datadoghq.com/synthetics/explore/results_explorer/).

Compare daily batch counts, tests per batch, and retry rates. If actual runs exceed forecasts, find whether growth came from production schedules, CI, manual triggers, or retries before tweaking settings at random.

## 9. Build a volume-control dashboard

Dashboards need clear organization, application, or team scope; time windows; and units on each widget. Separate three monitoring groups:

| Group | Recommended contents | Questions answered |
| --- | --- | --- |
| RUM | Sessions by application, ingest/index models where applicable, version, and env | Did traffic rise or did collection rate change? |
| Replay | Sessions with replay, ratio to RUM in same scope, config change markers | Did replay rise from traffic, sampling, or force/manual recording? |
| Synthetic | Separate API/browser usage, team/app, runs and retries in Results Explorer | Which test or trigger source caused the rise? |
| Investigation capability | Error sessions with sufficient detail, flows with replay, location/browser coverage | After cutting volume, are operational questions still answerable? |
| Retention control | Retained sessions, quota hits, quota-blocked portion | Were detailed sessions lost to policy or broken collection? |

### 9.1. Track RUM usage by application and right SKU

Datadog docs use `datadog.estimated_usage.rum.sessions` to track sessions with dimensions Application ID, service, source, and SKU. Filter by application in the query builder or group by SKUs actually present on the metric. [Monitor Your RUM Usage](https://docs.datadoghq.com/real_user_monitoring/guide/monitor-your-rum-usage/).

Starting query example when corresponding tags exist:

```text
sum:datadog.estimated_usage.rum.sessions{*} by {service,sku}
```

With RUM without Limits, also check estimated metrics `datadog.estimated_usage.rum.ingested_sessions` and `datadog.estimated_usage.rum.indexed_sessions` if available in the account. [Estimated Usage Metrics Catalog](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Do not treat session counts returned in Explorer as a default proxy for ingested counts. Retention can separate the two datasets. If a tag exists only on events and not on usage metrics, pick supported dimensions rather than filtering into an empty chart.

### 9.2. Track Synthetic estimated usage

Datadog provides these queries for API and browser tests:

```text
sum:datadog.estimated_usage.synthetics.api_test_runs{*}.as_count()
sum:datadog.estimated_usage.synthetics.browser_test_runs{*}.as_count()
```

Scope or group by test tags such as `team` or `application`. [Synthetic Estimated Usage Metrics](https://docs.datadoghq.com/synthetics/guide/monitor-usage/).

Deliberately choose display as window totals or time trends. Do not add API test runs and browser test runs into one monetary figure under a single shared price.

### 9.3. Distinguish intentional cuts from data loss

A falling chart must be explained by a matching change:

| Chart change | Evidence to inspect |
| --- | --- |
| RUM ingest drops | SDK rates, version rollout, consent, and shipping status |
| Indexed sessions drop, ingest flat | Retention filters, quotas, and blocked portions |
| Replay drops, RUM flat | Replay sample rate, recording triggers, and upload health |
| Synthetic runs drop | New schedules, pauses, CI scope, skipped runs, or execution errors |
| RUM flat while APM rises | Tracing configuration and frontend-to-backend linking |

Never backfill missing data with 0. A green dashboard resulting from absent data needs different handling from a green dashboard reflecting healthy systems.

### 9.4. Alerts need owners and clear next steps

Conditions to consider include usage rising against baseline, period totals exceeding plan, or early quota hits. Pair percentages with absolute increases to avoid spending all attention on a tiny source rising from near zero.

Notifications should state application/test scope, unit, window, increase amount, recent changes, and links to configs or Results Explorer. Include the owner upfront. An alert reading only "high usage" without pointing to source and action is hard to handle promptly.

Estimated usage supports early response, whereas reconciliation needs data past latency delays and right billable dimensions. Finalized usage currently carries per-product delays; RUM/Session Replay belong to Next Day, while Synthetic API/Browser runs belong to Same Day. [Finalized Usage Metrics Documentation](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

## 10. Evaluable change workflow

### Step 1: record baselines and observability targets

Pick representative days; record traffic, usage, configurations, and investigative sample counts. Define outcomes to preserve: e.g., checkout errors on new versions remain investigable, browser journeys from primary user regions remain present, and detection speed stays acceptable.

### Step 2: forecast a change's impact

Use the two-tier sampling model for RUM/Replay; use the schedule, location, and config matrix model for Synthetics. For retention, inspect filter matches and overlaps rather than mechanically summing percentages.

Document assumptions, such as steady traffic or omitted retries. Volume forecasts must stay separate from cost forecasts until contracts are verified.

### Step 3: apply in a testable scope

Change the chosen application, test group, or environment per team workflows. Save before/after configs, owner, rationale, and effective timestamp. For mobile, track version adoption; do not expect all users to switch configs simultaneously.

If multiple factors must change together, record each expected effect. For example, raising RUM sampling during migration while lowering replay rate to hold expected replays steady involves two coupled changes that belong in the same record.

### Step 4: verify both usage and operational evidence

After changing, check:

- Actual usage against forecasts, over complete-data windows and comparable traffic.
- Whether error or slow sessions hold useful details to investigate.
- Whether replay captures intended flows and timings.
- Whether Synthetic executions match expected schedules, locations, and CI scopes.
- Whether retries, alerts, and detection targets still hold.
- Whether connected products such as APM shifted unexpectedly.

A volume reduction passes only when it cuts the intended dimension while protecting observability questions. Otherwise, adjust scope or revert to prior config per prepared plans.

### Step 5: maintain inventories and expiration dates

Temporary rollout tests or boosted retention need review dates. Decommissioned environments must be scrubbed for lingering schedules and triggers. Unowned tests must route back to governance teams to confirm purpose before expanding further.

Synthetic Default Settings allow setting defaults for locations, browsers/devices, frequency, and retries. Usage attribution tags can be required when creating or editing tests. [Synthetic Testing and Monitoring Settings](https://docs.datadoghq.com/synthetics/platform/settings/).

Use defaults to establish intentional starting points while allowing justified exceptions. During periodic reviews, prioritize tests or applications driving the biggest growth rather than imposing flat cuts across every source.

## 11. Practice exercise

### 11.1. Pre-calculate volume

Using these assumptions, before considering recording conditions and retention:

- 2,000,000 eligible sessions per day.
- `sessionSampleRate = 25%`, `sessionReplaySampleRate = 8%`.
- 6 browser tests running 24 hours, every 10 minutes, 2 locations, 1 browser/device config.
- CI runs 30 batches/day, each batch selecting 12 tests with one config per test.

Expected results:

```text
Selected RUM sessions = 2,000,000 × 0.25 = 500,000/day
Selected replay sessions = 500,000 × 0.08 = 40,000/day

Scheduled Synthetic executions:
6 × (24 × 60 / 10) × 2 × 1 = 1,728/day

Baseline CI executions:
30 × 12 = 360/day
```

If raising RUM sampling to 50% while wanting to keep expected replay sessions at 40,000, the corresponding replay rate is 4%. If switching all browser tests to every 5 minutes across 2 configs while keeping 2 locations, scheduled executions become 6,912/day—4x the prior rate.

These calculations exclude retries and have not determined billable units or costs. When practicing on a real account, reconcile against usage and Results Explorer.

### 11.2. Design an evidence-backed change

Pick an application or a group of Synthetic tests, writing a proposal only if you lack permissions to alter environments. Record using the template:

```text
Scope and owner:
Observability questions to preserve:
RUM model / Synthetic test types:
Current configuration and proposed configuration:
Baseline volume and traffic assumptions:
Expected post-change volume:
Impacts on replay, retention, tracing, or test matrix:
Usage unit and measurement source:
Post-change verification evidence:
Conditions requiring readjustment:
Review date for exceptions or temporary configs:
```

A strong proposal explains each multiplier separately, distinguishes ingestion from retention, and states which evidence remains adequate for investigation. Recipients must understand why the new volume suits the app, not merely see a lower number on a dashboard.
