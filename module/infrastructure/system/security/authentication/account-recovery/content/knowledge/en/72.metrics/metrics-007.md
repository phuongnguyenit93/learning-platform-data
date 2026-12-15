# Recovery time measurement — Measuring account recovery time

## 1. Which duration is being measured?

A recovery endpoint responding in 150 ms does not mean the user regained their account in 150 ms. They may still wait for an email, enter a code, submit evidence, wait for review, or re-enroll an authenticator. If dashboards only display HTTP latency, a technically fast system can still leave users waiting for hours.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, **recovery time** is the duration between two clearly defined business milestones of an account recovery process. It relates to losing a password, MFA factor, passkey, or authenticator device, and is not by default the Recovery Time Objective (RTO) of disaster-recovery infrastructure restoration. The two durations may intersect during an incident, but require distinct names and definitions.

The goal of measurement is to find bottlenecks, evaluate experience, and verify policy enforcement. Never optimize speed by skipping identity verification, arbitrarily extending tokens, or leaving risky sessions active.

NIST SP 800-63B-4 notes that account recovery may be less convenient than normal authentication and may require extended waiting periods. That is why intentional wait periods should also be measured rather than treating every waiting minute as a technical fault. See [NIST — Authenticator Event Management, Account Recovery section](https://pages.nist.gov/800-63-4/sp800-63b/events/).

This lesson uses illustrative event names, metrics, and thresholds defined for the lesson. They are not mandatory names from NIST, OpenTelemetry, or a Java library, nor evidence that a live system has been measured.

## 2. Write the measurement contract before building dashboards

A duration metric must answer at least seven questions:

1. Is the observation unit an HTTP request, verification attempt, recovery transaction, or user journey?
2. Which start milestone is used, and which system has authority to record it?
3. What does the end milestone mean precisely?
4. Is the time unit seconds, milliseconds, or another unit?
5. How are incomplete, denied, cancelled, or expired states handled?
6. Does reporting sample by start time, end time, or event-ingestion time?
7. Do policy or definition changes break comparability between before and after results?

Example internal measurement contract:

```text
Metric: recovery_access_ready_duration_seconds
Definition: access-ready-v1
Unit of observation: one logical recovery transaction
Start: transaction is durably created and RECOVERY_STARTED event is recorded
End: conditions to sign in with the new factor are complete per policy
Observation: one duration per transaction reaching ACCESS_READY for the first time
Excluded from this histogram: transactions that have not reached ACCESS_READY
Companion reporting: starts, outcomes, age of open cases, and matured cohorts
Security boundary: a password reset grant does not authorize MFA/passkey changes
```

“Eligible to create a transaction” does not mean the requester has been confirmed as the account owner. A transaction may end in denial due to insufficient proof. Keep those outcomes in the measurement system per the finalized contract; never drop them after seeing bad numbers just to make metrics look cleaner.

Public APIs still need appropriate responses to avoid revealing accounts. The existence of a backend event for a valid account is no reason to leak that information externally. You can measure total public requests, blocked requests, and actual created logical transactions separately.

## 3. Observation units and business milestones

### 3.1. Request, attempt, transaction, and journey

| Unit | Example | What is it used to measure? |
| --- | --- | --- |
| Request | A call to check a code | Backend latency, timeouts, transport errors |
| Attempt | One user proof submission | Verification time, retry count, and anti-abuse |
| Transaction | A recovery session with ID, purpose, and state | Completion time of a clearly bounded process |
| Journey | User tries multiple transactions, switches channels, or contacts helpdesk | Overall experience across multiple tries |

One transaction may involve many requests and attempts. One journey may involve many transactions. Never sum all request latencies and call that user wait time; most waiting may sit between requests.

If journey measurement is needed, define linking rules and corresponding data-handling permissions. Do not infer two requests belong to the same person just because they share an IP, and do not put emails or account IDs into metric labels for convenient linking.

### 3.2. Choose the end milestone by the question asked

| End milestone | Illustrative meaning | Limitation |
| --- | --- | --- |
| `CREDENTIAL_CHANGED` | New password or factor durably recorded | Mandatory steps may remain before sign-in |
| `ACCESS_READY` | Conditions to sign in with the new factor are met | User may not have actually signed in yet |
| `FIRST_AUTHENTICATED` | First successful post-recovery authentication per criteria | Depends on when user returns; not purely processing speed |
| `SECURITY_ACTIONS_EFFECTIVE` | Tracked protective actions took effect within defined scope | Must specify sessions, tokens, services, and propagation lag |
| `NOTIFICATION_ACCEPTED` | Provider accepted send request | Does not prove message arrived or user read it |

If policy requires revoking risky sessions before restoring access, that condition must be part of the `ACCESS_READY` gate. If an action is merely follow-up monitoring work, record a separate milestone; do not declare all protections effective solely from a password-change event.

For lost MFA or passkey, define whether the end is starting enrollment of the new factor or completing valid enrollment. A frontend “success” page is insufficient as an authoritative source if the backend has not committed the action.

## 4. Decompose time without double-counting wait intervals

A hypothetical timeline in UTC:

| Milestone | Timestamp | Interpretation |
| --- | --- | --- |
| Transaction created | 09:00:00 | Start of business clock |
| Provider accepts code send | 09:00:04 | Send result, not proof of delivery |
| Initial proof verified | 09:02:00 | Example policy waiting period begins |
| Manual review starts | 09:03:00 | Can run while policy wait is still active |
| Policy wait ends | 09:12:00 | One condition satisfied |
| Manual review ends | 09:15:00 | Another condition satisfied |
| New credential committed | 09:15:05 | Durable change recorded |
| Mandatory protective actions effective | 09:15:08 | Per gate scope in the example |
| Account reaches `ACCESS_READY` | 09:15:10 | End of end-to-end metric |
| Successful authentication occurs | 09:17:00 | Subsequent experience milestone |

Under the measurement contract above:

```text
T_access_ready = 09:15:10 - 09:00:00 = 910 seconds
T_credential_changed = 09:15:05 - 09:00:00 = 905 seconds
T_first_authenticated = 09:17:00 - 09:00:00 = 1,020 seconds
```

The policy wait lasts 600 seconds and manual review lasts 720 seconds. They overlap by 540 seconds, so their sum of 1,320 seconds is not how long the user waited for these two conditions. The union of both spans runs from 09:02:00 to 09:15:00, which is 780 seconds.

Decomposing by phase helps find root causes, but parallel phases cannot be simply summed into elapsed time. You can choose one of two approaches:

- Keep each phase duration independent, note overlaps explicitly, and use timelines to examine the critical path.
- Design mutually exclusive states to partition time, while publishing precedence rules when multiple causes coexist.

Do not classify all time after sending an email as “slow user.” Without telemetry proving when the email arrived, you can only call it the interval between two observable milestones.

## 5. Clocks for technical measurement vs. clocks for long processes

### 5.1. Measuring elapsed time within the same JVM

Java `System.nanoTime()` measures elapsed time within the same JVM; its values are not wall-clock time and must not be subtracted across different JVMs. The documentation also distinguishes representation precision from actual resolution. See [Java SE 21 — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()).

Illustrative instrumentation pattern for a synchronous step:

```java
long startedNanos = System.nanoTime();
try {
    verifyEvidence();
} finally {
    double durationSeconds =
            (System.nanoTime() - startedNanos) / 1_000_000_000.0;
    observeVerificationSeconds(durationSeconds);
}
```

`verifyEvidence()` and `observeVerificationSeconds()` are application-defined hooks in the example. Metric-recording hooks must be designed so they never alter verification outcomes or mask business errors. Recording in `finally` measures failed attempts too, yet outcomes must still be tracked separately; do not mix all attempts into a “successful verification” metric.

This measures time until the synchronous method returns. If the method only kicks off an async task and returns, attach measurement to actual task completion; do not use initiation latency as completion latency.

### 5.2. Measuring transactions spanning multiple processes

A recovery can span restarts, queues, multiple services, and multiple days. Persist business milestones using absolute timestamps with clear recording sources; never store `nanoTime` and subtract it after a restart.

If two milestones are recorded by two machines, clock skew can corrupt durations. Synchronize and monitor clocks, record timestamp sources, and designate authoritative sources for critical milestones. Where high precision is required, establish error-assessment methods suited to the architecture.

Never silently clamp negative durations to 0. Record a data-quality error, isolate it from valid distributions, and investigate the cause. Clamping to 0 can make p50 look better while hiding clock bugs or out-of-order events.

## 6. Business events and the measurement pipeline

An illustrative event model:

```json
{
  "eventId": "evt-example-0007",
  "transactionRef": "opaque-transaction-reference",
  "eventType": "RECOVERY_ACCESS_READY",
  "occurredAt": "2026-11-24T09:15:10Z",
  "observedAt": "2026-11-24T09:15:14Z",
  "sequence": 7,
  "flow": "mfa-loss",
  "routeClass": "assisted",
  "policyVersion": "recovery-policy-example-v3",
  "measurementDefinition": "access-ready-v1"
}
```

Values are synthetic placeholder data. `transactionRef` supports reconciliation in authorized systems, not as a Prometheus label. Never log OTPs, tokens, recovery codes, passwords, document images, or session cookies in measurement payloads.

`occurredAt` is the business milestone per the event contract. `observedAt` shows when the pipeline observed the event. The 4-second difference in the example is pipeline lag; do not add those 4 seconds into recovery duration if the metric is defined by event time.

If the pipeline lags by an hour, reports can miss newly completed cases even though recovery finished. Therefore, measure telemetry lag separately and display when data is considered sufficiently up to date.

### 6.1. Preventing double-counting and lost observations

Ideally, state changes and business events are produced via an appropriate consistency mechanism, such as a transactional outbox within one database. Consumers use `eventId`, transaction, and state version to prevent duplicate processing by design.

However, deduplicating events does not automatically make updating a histogram in another system atomic. A consumer can crash between saving a checkpoint and updating a metric. Publish pipeline guarantees; for cohort reports needing high precision, reconcile from business records or replayable/reconcilable aggregates.

Near-real-time operational metrics and reconciled analytical reports can serve different purposes. Do not assume every monitoring counter is an exact recovery ledger.

### 6.2. Out-of-order and late-arriving events

A completion event may reach the consumer before the start event. Do not immediately produce a negative duration or fake start time using arrival time. Hold for reconciliation, fetch canonical state, or process per defined late-event rules.

If milestones are corrected due to bad initial data, record an audit trail and update analytical reports in a controlled manner. An already-incremented histogram cannot arbitrarily delete one bad observation; correcting numbers may require recomputing at the analytics layer rather than emitting a negative duration to offset it.

## 7. Retries, channel switches, and temporary waits

### 7.1. Do not reset the clock just because the user retried

Code resends, wrong proof entries, or network retries are not necessarily a new recovery. If they belong to the same logical transaction, preserve the end-to-end start milestone. Measure individual attempts as well if needed for analysis, but do not replace the initial start timestamp with the final attempt’s timestamp.

If policy genuinely requires creating a new transaction, link it to the prior transaction within authorized data boundaries and clarify whether reports track transactions or journeys. Repeatedly recreating transactions can make each duration look short while the user struggled for a long time.

When switching from self-service to helpdesk, retain both the initial route and whether escalation occurred. Do not label solely by final route and compare self-service with assisted as pre-assigned groups; the assisted group was selected by difficulty along the way.

### 7.2. Customer waits and policy waits remain part of experience time

You can separately measure total calendar time, active processing time, and time within service hours. These are three distinct quantities. A case opened Friday evening and handled Monday morning has low service-hours duration while the user still waited over the weekend.

If a rule pauses the clock while waiting for the user to provide evidence, publish start/stop criteria and event sources. Never overwrite `updatedAt` on every reminder and treat it as a new start time.

Do not automatically label every silent interval as “user waiting.” When the cause is unknown, keep an unclassified bucket. Misclassifying time shifts operational responsibility onto users without evidence.

## 8. Incomplete cases and right-censored data

Suppose at data cutoff, a transaction has run for 3 hours without reaching `ACCESS_READY`. We know it did not finish within the 3 observed hours; we do not know its final completion time. In time-to-event statistics, this can be a **right-censored** observation at cutoff if its state continues to be tracked reliably.

Never set completion duration to 0, to 3 hours, or silently erase that observation from all reports. A completion-time histogram may include only completed cases, but dashboards must state sample conditions and surface open-case information.

The concept of censored data and how to handle it is described in [NIST/SEMATECH — Censoring](https://itl.nist.gov/div898/handbook/apr/section1/apr131.htm). Applying it to recovery here is this lesson’s modeling choice, not a statistical mandate set by identity standards.

### 8.1. Distinguish open, other terminal outcomes, and missing data

| Observation status | Has recovery completion duration? | How to represent |
| --- | --- | --- |
| Reached `ACCESS_READY` | Yes | Success duration and completion timestamp |
| Open at cutoff, tracking reliable | Not yet | Current age and observation-cutoff status |
| Denied by final decision | Not a successful completion | Outcome and time to denial |
| Expired or cancelled | Not a successful completion | Own outcome; never substitute a slow success |
| Lost events or lost reconcilability | Uncertain | Data-error bucket; never default to user abandonment |

Denied, expired, or cancelled are distinct business outcomes in this model. Do not treat them all as ignorable right-censoring and infer completion probability as if they were guaranteed to still complete within the same transaction.

If using survival analysis or advanced time-to-event models, define target outcomes, censoring assumptions, and competing-risk handling appropriately. This lesson does not derive a completion probability curve from a success-only histogram.

### 8.2. Example of a 100-transaction cohort

A hypothetical cohort of 100 identically defined transactions, each observed for a full 24 hours from start:

| Outcome within 24 hours | Cases |
| --- | ---: |
| `ACCESS_READY` within 10 minutes | 60 |
| `ACCESS_READY` after 10 minutes but within 24 hours | 10 |
| Still open at 24 hours | 20 |
| Denied | 5 |
| Expired | 5 |
| Total | 100 |

The cohort’s 10-minute completion rate is `60 / 100 = 60%`. Its 24-hour completion rate is `70 / 100 = 70%`. Within the 70 cases that completed within 24 hours, the share taking at most 10 minutes is `60 / 70 ≈ 85.7%`.

60% and 85.7% answer two different questions. If a dashboard displays only the second figure labeled “share of users recovering within 10 minutes,” it omits incomplete and other terminal cases.

The 20 still-open cases have no completion duration at cutoff. The 10 denied or expired cases have separate outcomes. Do not add them to the success numerator and never drop them from the locked cohort denominator just to raise the rate.

## 9. Event windows differ from start-time cohorts

### 9.1. Reporting by completion events

A histogram over the last 6 hours typically reflects observations recorded during those 6 hours. It can include transactions started yesterday. It can also omit events that already occurred whose telemetry has not yet arrived.

This metric is useful operationally: “What durations did recently finished cases have?” It does not by itself answer: “Among cases started in these 6 hours, how many finished quickly?”

For instance, in the last 15 minutes 100 older cases completed and 40 new cases started. `100 / 40 = 250%` is not a success rate. Numerator and denominator come from different populations.

### 9.2. Reporting cohorts with sufficient observation time

For horizon H, an interpretable metric is:

```text
CompletionWithin(H, cohort) =
    cohort transactions reaching ACCESS_READY within H from start
    / total cohort transactions per measurement contract
```

To report direct observed ratios without mixing immature cases, select cohorts where every member has had the full observation time H. If the cohort is start interval `[A, B)`, cutting off after `B + H` conservatively guarantees age maturity, after which you still verify data lag and completeness.

For immature cohorts, display “provisional figures” or apply suitable analytical methods with published assumptions. Do not assume cases started minutes ago already failed a 24-hour SLI.

### 9.3. Backlogs can worsen while completed durations look better

If a system processes only easy cases and leaves hard ones sitting in queues, the p95 of completed cases can drop. Meanwhile, open-case counts and maximum backlog age rise. Therefore, view completed-duration distributions, horizon completion rates, and open-case ages side by side.

When a long-standing backlog finally gets cleared, the p95 of newly completed cases can spike even as operations fixes the problem. Do not penalize teams simply for clearing old cases that previously did not appear in the success histogram.

## 10. Means, medians, percentiles, and histograms

A hypothetical sample of 10 success durations, in seconds:

```text
60, 90, 120, 150, 180, 240, 300, 600, 1,800, 7,200
```

The sum is 10,740 seconds; the mean is 1,074 seconds. The median by averaging the two middle values is 210 seconds. The two metrics show how a long tail strongly pulls up the mean.

Using the nearest-rank percentile convention, the p95 of this sample takes position `ceil(0.95 × 10) = 10`, yielding 7,200 seconds. Other percentile methods can yield different values on small samples; publish the convention or approximation used along with observation counts.

Never call p95 the maximum time. Nor does it represent all users starting recovery if the sample contains only succeeded cases.

### 10.1. Choose buckets by operational questions

An illustrative sequence of second boundaries for a classic histogram:

```text
1, 5, 15, 30, 60, 120, 300, 600, 1,800, 3,600,
14,400, 86,400, 172,800, 604,800, +Inf
```

This is a design example, not standard thresholds. Bucket sets must cover measured flows and provide enough resolution around decision thresholds. Millisecond verification-latency metrics need a different configuration from multi-hour helpdesk workflows.

Do not configure only short buckets so every multi-hour case falls into an indistinguishable tail. To check a specific threshold via bucket counts, include a matching boundary and preserve bucket compatibility when aggregating across instances.

Prometheus supports aggregating histograms to estimate quantiles; never average per-instance p95 values and call that the service-wide p95. See [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

## 11. Illustrative operational metric dictionary

| Internal metric name | Type | What is observed |
| --- | --- | --- |
| `recovery_transaction_started_total` | Counter | Transactions created per start definition |
| `recovery_transaction_terminal_total` | Counter | Terminal outcomes per model, e.g., ready, denied, expired, cancelled |
| `recovery_access_ready_duration_seconds` | Histogram | One end-to-end duration when reaching `ACCESS_READY` first time |
| `recovery_phase_duration_seconds` | Histogram | Duration of a phase or phase execution, with outcome |
| `recovery_open_transactions` | Gauge | Currently open transactions per authoritative snapshot |
| `recovery_oldest_open_age_seconds` | Gauge | Oldest open-case age within snapshot scope |
| `recovery_telemetry_delay_seconds` | Histogram | Lag from event milestone to defined observation milestone |
| `recovery_measurement_invalid_total` | Counter | Invalid observations by bounded reason group |

Names are this lesson’s own proposals. Each metric needs an owner, unit, definition version, recording criteria, deduplication rules, and label bounds.

Backlog gauges must avoid counting the same transaction across multiple processing regions. A sharded snapshot needs ownership rules or non-overlapping aggregation. Oldest-age gauges must likewise not be summed across shards; when shards are disjoint and snapshots fresh, take the maximum over the appropriate scope.

### 11.1. PromQL for classic histograms

The following queries assume classic histograms exported with the exact internal names and labels above. They illustrate query syntax; they do not imply metrics exist or are running on a system.

Estimating p95 by flow for observations recorded over a 6-hour window:

```promql
histogram_quantile(
  0.95,
  sum by (le, flow) (
    rate(recovery_access_ready_duration_seconds_bucket{
      definition_version="access-ready-v1"
    }[6h])
  )
)
```

Observation-weighted mean over the same window and definition:

```promql
sum by (flow) (
  rate(recovery_access_ready_duration_seconds_sum{
    definition_version="access-ready-v1"
  }[6h])
)
/
sum by (flow) (
  rate(recovery_access_ready_duration_seconds_count{
    definition_version="access-ready-v1"
  }[6h])
)
```

Queries apply `rate` before aggregating; for classic histograms, keep `le` when computing quantiles. Usage is documented in [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).

If there are no observations, the denominator can be 0 and the result undefined or empty. Dashboards must distinguish “no data” from “0 duration.” Never turn missing values into 0 and interpret them as instant recovery.

Histogram outputs reflect the observation window and do not automatically convert into start-time cohorts. Reporting `CompletionWithin(24h)` for a cohort requires a data source or rollup storing start–end relationships per transaction.

### 11.2. Do not confuse metric timestamps with recovery start times

OpenTelemetry Metrics has timestamps and temporality attributes describing accumulation or export intervals. A metric series’ `StartTimeUnixNano` is not automatically the `startedAt` of a recovery transaction. See [OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/).

A histogram in one export interval can contain transactions started on different days. Metric point timestamps are insufficient to reconstruct per-case timelines. Business milestones must be recorded in the proper data layer, not inferred backward from scrape timestamps.

## 12. Useful grouping and data protection

You can segment by bounded dimensions serving operational questions: loss type, self-service or assisted route, managed policy class, processing region, or outcome. Each dimension needs a catalog and owner; never spontaneously create a new label for arbitrary request data.

| Grouping dimension | Question it can answer | Things to watch out for |
| --- | --- | --- |
| `flow` | Where is lost MFA slower than forgotten password? | Define categories without unintended overlap |
| `initial_route` | How do groups starting in self-service fare? | Preserve initial grouping in cohort analysis |
| `escalated` | How many cases had to move to support? | This is an in-process outcome, not a start-time attribute |
| `policy_class` | Are groups with waits or reviews bottlenecked? | Do not mix policies with different rules to infer speed shifts |
| `outcome` | How do completed, denied, cancelled, and expired differ? | Do not put all of them into success duration |
| `processing_region` | Are there bottlenecks by processing location? | Do not call this user residency or legal jurisdiction |
| `definition_version` | Do numbers share the same measurement contract? | Manage concurrent versions to avoid unbounded series |

Combining dimensions can produce huge series counts. For example, 4 flows × 3 routes × 5 policy classes × 4 regions × 3 definition versions equals up to 720 combinations before multiplying by buckets, instances, or outcomes. Not every combination occurs, yet you must estimate and bound them before rollout.

Never use email, phone number, account ID, token, transaction ID, ticket name, or arbitrary error messages as labels. Hashing an ID can still generate huge cardinality and still permits linkage; it does not automatically solve metric cardinality or privacy.

Where tenants have very high cardinality, use tenant tiers in metrics and keep granular analysis in access-controlled data stores. Specific choices depend on needs and system limits; never multiply every tenant by every bucket without evaluation.

Per-transaction reconciliation belongs in access-controlled event stores or investigative tools. Separate granular data from broad dashboards, limit retention, and log only fields required for the defined measurement purpose.

## 13. Designing SLIs and targets without trading off safety

An SLI suite can ask three independent questions:

1. What are the end-to-end durations of completed cases?
2. Within a start cohort observed for full H, how many cases complete within H?
3. How many cases are currently open, and how long have they waited?

There is no single time threshold right for every recovery. An operation where a valid authenticator remains available differs from losing all factors and needing review. Every target number must bind to definitions, populations, policies, and operational capacity.

An illustrative target specification could read:

```text
SLI: rate of ACCESS_READY within H for a matured start cohort
Population: transactions belonging to the specified flow and policy class
Denominator: all cohort transactions per measurement contract
Numerator: members reaching ACCESS_READY no later than startedAt + H
H: value chosen by organization after risk and data analysis
Data completeness: checks late events and reconciles state
Companions: outcomes, backlog age, data-quality signals, and security guardrails
```

Cases blocked before transaction creation are outside this denominator, yet still need separate request and block-outcome metrics. If the transaction-creation gate changes, the denominator changes and comparability must be evaluated. Never let shifting failures outside the denominator make an SLI look better while making recovery harder for users.

### 13.1. Speed must travel alongside account-protection signals

A change can reduce duration by dropping reviews, making MFA resets easier, or not waiting for protective actions to take effect. That is not an acceptable optimization merely because a dashboard turns green.

Guardrails should be selected from the threat model—such as privilege-boundary test outcomes, confirmed policy violation rates, grant-reuse alerts, session-handling results, and user-repudiated recovery events. These are signal groups, not a single metric proving the right owner acted.

When tracking post-recovery takeovers or complaints, state observation windows and detection lag. “Zero complaints” right after rollout does not equal “every recovery confirmed safe.”

### 13.2. Do not exclude slow groups just because they make the SLI look bad

You may report separately by policy or route, while keeping overall reporting with a meaningful denominator. If an organization publishes a self-service metric, clarify where cases handed off to helpdesk appear in experience reporting.

If excluding synthetic tests or internal QA data, predefine criteria and identify via trusted sources. Never let clients send `isTest=true` to evade recording, and never silently strip classifier-suspected accounts without preserving bias-assessment capability.

## 14. Dashboards and how to read them during incidents

A concise dashboard can divide into parallel information sections:

| Information group | Contents | How to use |
| --- | --- | --- |
| Traffic | Requests, started transactions, attempts, and outcomes | Check denominator shifts and load levels |
| Completion time | Median/p95, observation count, and definition | See whether completed cases are faster or slower |
| Cohort | `CompletionWithin(H)` of matured cohorts | Assess probability observed within chosen horizon |
| Backlog | Open count, max age, age buckets, and phases | Detect stranded cases or queued bottlenecks |
| Phase | Send wait, verification, review, policy, and credential write | Locate bottlenecks at measurable milestones |
| Data quality | Lag, missing events, duplicates, invalid durations | Know when not to trust the main charts |
| Account protection | Defined relevant guardrails | Verify whether speed brings new risk |

Dashboards must show time interval, units, sample size, and data cutoff. A p95 from a few observations does not carry the same practical meaning as a p95 from a large sample; never hide sample counts to declutter UI.

### 14.1. Distinguish causes that share the same symptom

| Observation | Possibilities to inspect |
| --- | --- |
| p95 drops, backlog grows | Hard cases still unfinished so absent from histogram; or case mix shifted |
| p95 rises, backlog shrinks | Clearing old cases; or new cases genuinely got slower |
| Good duration, within-H completion drops | Only easy cases finished; other outcomes rose; or missing telemetry |
| No new observations | Traffic is 0, pipeline broke, metric renamed, or no cases completing |
| Faster reviews, denials spike | Decision workflow changed; examine quality and user impact |
| Codes sent fast, proof arrives slow | Could be delivery, UI, user, or missing milestone data; insufficient to assign blame |

Investigate in testable order: verify data freshness, check whether volume and definitions changed, inspect policy/flow breakdowns, then examine sample case timelines within authorized boundaries.

### 14.2. Alerts must tie to action

A backlog alert should state scope, phase, age, and remediation runbook. A p95 alert at very low traffic can be noisy; define minimum sample conditions and appropriate windows rather than applying the same rule mechanically to every flow.

Metric errors must never become a reason to skip verification to cut times. When backlogs must be reduced, valid actions include fixing send routes, adding review capacity, or fixing confirmed workflow bugs. Any change to protection objectives still requires authorized approval.

## 15. Example: the overall mean improves even though every group slows down

Suppose we examine only completed-case durations across two groups fixed by analytical definition:

| Group | Before: cases | Before: mean | After: cases | After: mean |
| --- | ---: | ---: | ---: | ---: |
| Self-service | 100 | 120 seconds | 200 | 130 seconds |
| Assisted | 20 | 7,200 seconds | 10 | 7,500 seconds |

Overall mean before change:

```text
(100 × 120 + 20 × 7,200) / 120 = 1,300 seconds
```

Overall mean after change:

```text
(200 × 130 + 10 × 7,500) / 210 ≈ 481 seconds
```

Every group got slower, yet the overall mean dropped because the share of assisted cases became smaller. You cannot conclude the system processes faster within each group from that overall figure.

It is also unknown whether the 10 fewer assisted cases compared to before occurred because fewer users needed help or because hard cases are still open. Inspect starts, escalations, outcomes, backlog, and cohorts. If slow cases have not yet finished, comparing completed cases adds another layer of selection bias.

When comparing releases, keep grouping conditions and definitions consistent. If mix-adjusted comparisons are needed, publish the method and weights; never choose weights after seeing favorable results.

A/B tests also require an appropriate randomization unit so retries do not arbitrarily switch arms. Watch horizon completion and security guardrails alongside succeeded-case duration. An experience improvement must be evaluated with proper scope and observation lag.

## 16. Verify measurement quality before trusting results

The following test cases are a plan for instrumentation and pipelines, not confirmation that they were run in the module:

| Scenario | Property to verify |
| --- | --- |
| Transaction completes through normal phases | Accurate start/end milestones; one duration observation in right unit |
| Multiple wrong inputs then success | Attempts increment appropriately; transaction clock does not reset |
| Resend or route switch | Does not duplicate transaction beyond definition; retains needed history |
| Duplicate event delivered | Reconciled reports do not add extra cases or durations |
| Consumer crashes around metric update | Bounds on possible loss/duplication known; reconciliation fixes canonical reports |
| Out-of-order events arrive | Does not emit bogus duration; reconciliation mechanism works |
| End milestone arrives late after cutoff | Report restatement rules and provisional data status exist |
| Clock skew produces negative duration | Observation flagged invalid; not zeroed out to hide the bug |
| JVM restarts mid-process | Business milestones remain usable; never subtracts `nanoTime` across processes |
| Transaction denied, cancelled, or expired | Own outcome; excluded from success duration histogram |
| Zero traffic | Distinguishes no data from 0 duration |
| Policy or definition changes | Versioned; never silently mixes distinct definitions |
| Two regions both report backlog | No double-counting; max age aggregates meaningfully |
| Provider exception or payload has secrets | Telemetry never emits tokens, OTPs, or sensitive proof |

You can use a small synthetic timeline with known timestamps to verify subtraction, units, and counting rules. For real data, sample and reconcile within authorized tools; never copy recovery records to unauthorized locations.

Several useful invariants of the analytics layer:

- `ACCESS_READY` assigned a duration must have a valid start milestone under the same definition.
- Each logical transaction has at most one first-ready milestone for the corresponding metric.
- End milestones do not precede start milestones in valid data per the time contract.
- Outcome classification at a cutoff uses explicit rules and never double-counts the same case.
- The sum of status groups forming a partition reconciles back to the cohort, including missing-data groups.
- Every ratio result traces its numerator and denominator back to the same defined population.

Operational dashboards need not match finalized warehouse tables instantaneously. Understand and disclose differences in latency, late updates, and assurance levels so readers make sound decisions.

## 17. Self-check questions

**Question 1:** A reset endpoint responds in 100 ms, yet users wait one hour for review. Can we say recovery takes 100 ms?

No. That is the measured request latency. End-to-end duration must be calculated between locked business milestones, including waiting periods in the definition.

**Question 2:** Out of 100 started cases, 70 completed and 60 completed within 10 minutes. Can we report the 10-minute recovery rate as 85.7%?

Only if explicitly labeled as a conditional rate among the 70 completed cases within the observed scope. The rate across the full 100-case cohort is 60%, once every case has had full observation time for that threshold and data is complete.

**Question 3:** Why not average the p95 across instances?

Because quantiles do not aggregate additively that way. Aggregate compatible distributions, such as compatible histogram buckets, then compute the quantile on the combined distribution while keeping the same population and definition.

**Question 4:** Is a case open for 24 hours a case that took 24 hours to complete?

No. We only know it had not completed during the observed interval. Record its age and observation status; do not invent a completion milestone.

**Question 5:** Why can p95 rise after operations successfully clears a backlog?

Because older cases with long durations just entered the completed sample. Read backlog and cohorts alongside the histogram rather than concluding from one p95 curve.

**Question 6:** When a metric collector stops working, should recovery bypass verification so SLOs are not violated?

No. Measurement systems support observability; they grant no authority to alter protection goals. Fix the telemetry failure and keep recovery workflows compliant with policy.

## 18. Measurement documentation sufficient for others to understand and use

A recovery time measurement is ready for handoff when readers know the observation unit, start and end milestones, policy/definition version, time unit, retry rules, outcome and incomplete-case handling, and reconciliation data sources.

Reports should present completed-case speeds, horizon completion rates of matured cohorts, and open-case statuses together. Context on sample counts, cutoffs, telemetry lag, and measurement errors prevents readers from over-interpreting a single figure.

Recovery time is valuable only when tied to regaining access under sound account-protection controls. Cutting wait times caused by system bugs is an improvement; removing verification boundaries just to make metrics prettier introduces risk that metrics are supposed to surface.
