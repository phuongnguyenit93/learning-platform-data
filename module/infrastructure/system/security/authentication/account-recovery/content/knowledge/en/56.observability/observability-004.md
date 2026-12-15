# Recovery dashboard design — Designing dashboards for the account recovery flow

## 1. What decisions should the dashboard support?

An account recovery dashboard must help operators detect and isolate issues affecting the ability to regain access safely. Simply displaying request volume and success rate is not enough.

A system can return HTTP 200 steadily while failing to send verification codes. Completion rate can also rise because a verification policy was disabled, or drop because the system is correctly blocking an abuse wave.

Across recovery for lost passwords, MFA, passkeys, or authentication devices, a dashboard should answer four questions:

1. **Is the service operating?** Are APIs, queues, data stores, and dependencies meeting their contracts?
2. **Where are users getting stuck?** Creating requests, receiving instructions, proving identity, enrolling new factors, or completing?
3. **Are safety controls behaving abnormally?** How are abuse blocking, single-use token enforcement, factor replacement, and session revocation behaving?
4. **Is the data on screen trustworthy?** Are there missing events, missed scrapes, delayed callbacks, or changed metric definitions?

Dashboards serve observation and investigation. Recovery authorization decisions remain enforced by transactional systems and security policies; a green chart never grants permission to bypass verification.

## 2. Select audiences and data scopes

Different teams need different levels of detail.

| Dashboard user | Primary question | Appropriate data level |
| --- | --- | --- |
| SRE or on-call operator | Is an incident impacting recovery? | Aggregate metrics, latency, errors, queues, and dependencies |
| Security or anti-fraud team | Does traffic show signs of abuse or control bypass? | Normalized policy events and outcomes, controlled investigation access |
| Support team | Which step is an authorized case currently at? | Minimal timeline for the specific assigned case |
| Product team | Where are legitimate users struggling? | Cohort funnels, recovery methods, and wait times |
| Service owner | How is SLA/SLO attainment trending? | Aggregated SLIs, trends, and impact |

Not everything belongs on a single page. There can be a shared overview page and specialized pages with separate access controls.

Default scope must be explicit: environment, region, service, time range, and recovery type. Production dashboards must not mix in staging data or synthetic monitoring requests.

In multi-tenant systems, display-level filtering is not enough to protect data. Query APIs, data sources, and drill-down paths must also enforce tenant authorization. Never rely on a user "not seeing a dropdown for other tenants."

## 3. Define measurement units before drawing charts

A user button click, an HTTP request, a recovery request, and an SMS send are different units.

For example:

```text
One recovery request R:
    3 HTTP requests due to client retries
    2 email sends
    4 code-entry attempts
    1 successful verification
    1 committed security change
```

Summing all of these into "11 recoveries" prevents the dashboard from reflecting the actual journey.

Standardize a metric dictionary:

| Concept | Unit | Counting rule |
| --- | --- | --- |
| API attempt | One HTTP or RPC handling | Count each handling at the defined completion boundary |
| Recovery request | One recovery intent with a durable ID | Count once upon successful creation |
| Challenge attempt | One attempt to satisfy a challenge | Distinguish valid, invalid, expired, and rate-limited |
| Notification attempt | One delivery submission | Distinguish from business notification and delivery outcome |
| Recovery completion | One committed security change | Count by business operation, not recounted when returning a receipt on retry |
| Session revocation work | One revocation barrier enforcement request | Distinguish decision recording time from when parties satisfy the condition |

A generic response for a nonexistent account identifier can still be valid API handling. It does not necessarily create a real recovery request. Separate public call volume from workflows actually created in the system, while protecting that distinction from unauthorized users.

Each key metric should specify source, unit, recording point, exclusions, and owner. Changing a metric's semantics must be governed as a data contract change.

## 4. Lay out the dashboard in investigation order

A pragmatic layout progresses from overall impact to verifiable root cause:

```text
+------------------------------------------------------------------+
| Scope: environment / region / recovery type / time / data age    |
+------------------------------------------------------------------+
| API system error | p95 server latency | pending recovery | data  |
+------------------------------------------------------------------+
| Traffic and policy outcomes   | Deploy / policy / incident notes |
+------------------------------------------------------------------+
| Funnel by cohort & recovery branch | Age of pending requests     |
+------------------------------------------------------------------+
| Instruction delivery | Evidence check | Commit | Session revoke  |
+------------------------------------------------------------------+
| Abuse and safety signals | Support / reconciliation queues       |
+------------------------------------------------------------------+
| Database / worker / provider | Telemetry lag and dropped events  |
+------------------------------------------------------------------+
```

Each panel should include:

- A title reflecting accurately what is measured.
- Unit and time window.
- Applied filters.
- Sample count or coverage where relevant.
- A no-data state.
- Link to the corresponding investigation path or runbook.

Do not use a "Recovery health: 99%" tile if viewers do not know the denominator, request types, and meaning of that percentage. An arbitrary composite score can hide severe failures in a low-traffic step.

Colors should be paired with labels or symbols. `UNKNOWN`, missing data, and normal must look different; do not turn everything green simply because no errors were recorded.

## 5. Service health layer: speed, load, errors, and limits

Google SRE recommends tracking four golden signals: latency, traffic, errors, and saturation. For recovery, use them as a base and layer business and safety state on top. See [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/).

| Panel group | Recovery examples | How to read |
| --- | --- | --- |
| Traffic | API attempts by step and method | Where demand is growing |
| Latency | p50, p95, and p99 server processing time | Whether a request group is abnormally slow |
| Errors | Timeouts, storage errors, provider call errors, commit failures | Whether the service fulfills its technical responsibility |
| Saturation | Busy workers, connection pools, backlog, oldest job age | Whether bottlenecks are accumulating |

Distinguish system errors from policy outcomes:

```text
system_error:
    unable to read recovery state
    provider timeout
    transaction failed to complete due to infrastructure outage

policy_outcome:
    incorrect challenge
    expired token
    rate-limited request
    insufficient evidence
    requires additional review
```

Policy outcomes can still cause a poor user experience or reflect misconfiguration, but lumping them into infrastructure errors destroys diagnostic clarity.

Also do not use HTTP status as the sole source. An endpoint returning 200 to prevent account existence disclosure can still hit internal errors that must be safely recorded. Conversely, an intentional rejection response does not necessarily indicate a broken service.

Break down latency by outcome. If failing requests return very quickly, overall average latency can drop right as actual user experience degrades. Sample counts should also be displayed alongside percentiles.

## 6. Cohort funnels instead of dividing two mismatched totals

A recovery funnel might include:

```mermaid
flowchart LR
    A[Request created] --> B[Challenge issued]
    B --> C[Evidence accepted]
    C --> D[Security change committed]
    D --> E[Session control conditions met]
    B --> F[Expired or user abandoned]
    C --> G[Support or additional review needed]
```

This is an illustrative model. Some branches use pre-saved recovery codes without sending email; identity proofing branches may wait for review. Do not force every journey through the exact same sequence and treat inapplicable steps as failures.

Common calculation mistake:

```text
completion_rate = completions in 1 hour / requests created in 1 hour
```

The numerator may belong to requests created in the previous hour. When traffic fluctuates, the result can be skewed or exceed 100%.

A clearer cohort metric:

```text
C = set of recovery requests created in [t0, t1)

completion_within_H =
    requests in C completed within H of creation
    ------------------------------------------------
    requests in C with at least H observation time
```

Clearly define the policy for requests without enough observation time yet. You can publish only matured cohorts, or show interim results alongside the count still pending. Never treat a request created a few seconds ago as "abandoned."

Illustrative example with H = 30 minutes:

| Cohort | Matured observation time | Completed within H | Insufficient observation time |
| --- | --- | --- | --- |
| 09:00–09:10 | 100 | 76 | 0 |
| 10:00–10:10 measured at 10:15 | Not yet complete for full cohort | Inconclusive | Pending requests exist |

Thirty minutes is only an illustrative parameter, not an appropriate deadline for every workflow. Manual support branches may require a different window.

Beyond completion rate, display absolute counts, expired requests, cancelled requests, support-pending requests, and step-by-step duration distributions.

## 7. Account-recovery-specific panels

### 7.1. Tokens and challenges

Track counts issued, attempted, successfully used, expired, superseded, and rejected as already consumed.

A spike in "already used" errors can result from double-clicks, client retries, or intentional replay. The dashboard should link to authorized investigation data rather than asserting on its own that it is an attack.

A high valid-token rate does not prove safety either. It could stem from a phishing campaign, leaked delivery channel, or a policy change that lowered verification requirements.

### 7.2. Notifications

Separate these milestones:

- Send intent durably recorded.
- Provider accepted.
- Provider reported delivery.
- Delivery failed.
- Outcome unknown.
- Pending reconciliation or fallback.

Do not infer "user verified" from "delivered." Track the age of notifications without a final result and the time remaining before the challenge expires.

### 7.3. Identity proofing and support

Display backlog by work type, oldest dossier age, turnaround time, and normalized outcomes. Distinguish automated processing time, staff wait time, and user wait time.

Pending dossiers often cause major impact without yet producing a "completed" observation. Therefore, relying solely on a processing-time histogram of finished dossiers can hide a growing backlog.

### 7.4. Committing security changes

Track commit outcomes, version conflicts, operations rejected due to state change, and indeterminate commit outcomes requiring reconciliation.

Count completions from committed business outcomes, not from method entry or returning HTTP success. Retries returning the same receipt must not produce another completion.

### 7.5. Post-recovery sessions

Display pending revocation work, enforcement latency, and events where a component has not yet met the version barrier per contract.

If a gateway caches session state, invalidation latency is an important signal. An event saying "revocation command issued" is not enough to conclude old sessions are rejected everywhere.

The dashboard reflects the coverage of the measurement mechanism. Seeing no stale-session acceptance events does not prove the invariant always holds, especially when telemetry is sampled.

## 8. Explainable metric and query design

An illustrative metric set:

| Metric | Type | Meaning |
| --- | --- | --- |
| `recovery_api_attempts_total` | Counter | API attempts by step and technical outcome |
| `recovery_api_duration_seconds` | Histogram | Server-side API processing duration |
| `recovery_transition_total` | Counter | Recorded business state transitions |
| `recovery_pending_requests` | Gauge | Pending requests by step |
| `recovery_oldest_pending_created_timestamp_seconds` | Gauge | Creation timestamp of oldest pending request in group |
| `recovery_notification_attempts_total` | Counter | Send attempts by channel and submission outcome |
| `recovery_reconciliation_pending` | Gauge | Indeterminate tasks awaiting reconciliation |
| `recovery_telemetry_lag_seconds` | Gauge | Observability pipeline lag per published definition |

Counters measure cumulative events; gauges measure state that can increase or decrease. When plotting counter rates, handle resets from process restarts. Do not use a gauge's rate of change as if it were the incoming request rate.

Prometheus notes that each label combination adds time series and resource cost. Therefore, control cardinality rather than placing every ID into metrics. See [Instrumentation](https://prometheus.io/docs/practices/instrumentation/).

Dimensions that may be suitable if their value sets are controlled:

```text
environment
region
recovery_purpose
factor_class
step
outcome_class
channel
```

Avoid using account ID, recovery ID, email, phone number, IP address, or token as labels. Even a hashed ID can create unbounded cardinality and still allow behavioral correlation.

Breakdowns by high-cardinality dimensions like tenant or policy version may fit better in an event store or dedicated analytics system with permission filters and query cost bounds.

Example SQL query classifying technical outcomes from a normalized table:

```sql
SELECT
    step,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (
        WHERE technical_outcome = 'SYSTEM_ERROR'
    ) AS system_errors,
    COUNT(*) FILTER (
        WHERE technical_outcome = 'SYSTEM_ERROR'
    )::numeric / NULLIF(COUNT(*), 0) AS system_error_ratio
FROM recovery_api_observation
WHERE observed_at >= :from_time
  AND observed_at < :to_time
  AND environment = :environment
  AND region = :region
GROUP BY step;
```

This illustrative query counts API attempts, not recovery completion rate. If there are no samples, the ratio result must be unknown or no-data; do not default it to 0% errors.

To compute oldest request age, subtract the creation timestamp of the oldest pending request from current time. When no requests are pending, display "no pending requests"; when an exporter loses data, display "unknown." Those two cases are different.

## 9. SLIs and SLOs: measure the system's true responsibility

An SLI is meaningful only when `good` events and `eligible` events are clearly defined.

Example technical-processing SLI for a step:

```text
eligible:
    valid API attempts within the published scope

good:
    attempts ending in a contract-compliant technical outcome,
    including durable request acceptance or valid policy decision

bad:
    system errors or deadline violations per contract
```

A policy denial can be a `good` event for technical reliability, yet still analyzed separately for safety and user experience. Do not use this classification to mask a misconfigured policy blocking legitimate users.

Another SLI can measure time from when the server receives an authorized completion command until durable commit result. Do not put the time a user spends searching for a device or waiting for support into the same server-processing histogram.

For asynchronous pipelines, measure both completed outcomes and overdue pending work. Counting only finished jobs can make the system look normal while jobs are stuck.

Every SLO needs:

- Evaluation window.
- Target and applicable scope.
- Event source.
- Missing-data handling.
- Approved exceptions.
- Owner and action when violated.

Do not copy a number like 99.9% from another service and apply it by default to every recovery step. Automated and manual branches have different timing responsibilities.

## 10. Safety signals and interpretation limits

Safety panels may include:

| Signal | What to investigate further |
| --- | --- |
| Request spike | Abuse campaign, login outage, or product change |
| Rate-limit denials rising | Blocking abusive behavior accurately or overly tight configuration |
| Expired-token attempts rising | Slow delivery, confusing UI, or automated probing |
| Post-recovery MFA or passkey changes rising | Real user demand, flow changes, or suspicious activity |
| "Wasn't me" complaints rising | Confirmed incident severity, impact, and intake lag |
| Pre/post-policy discrepancy | Whether cohorts and request types are truly comparable |

Annotate deploys, provider switches, policy updates, and incidents on the timeline. Temporal coincidence helps narrow scope, but does not prove causality.

Safety metrics also carry lag. An account takeover may only be reported hours or days later. A "zero complaints so far" rate does not equal a "safe recovery" rate.

Do not optimize a dashboard solely to raise completions. If lowering verification checks increases completions while increasing takeover risk, that is not an improvement.

Similarly, "blocking more" does not prove better abuse defense if legitimate users are pushed into losing access. Combine findings with verified investigations and grounded support feedback.

## 11. Link metrics, logs, traces, and audit without exposing secrets

Each source has its own role:

```mermaid
flowchart TD
    A[Committed business events] --> B[Audit and event store]
    A --> C[Projections and cohort metrics]
    D[API and worker telemetry] --> E[Metrics and traces]
    F[Verified provider callbacks] --> B
    B --> G[Access-controlled dashboards]
    C --> G
    E --> G
    G --> H[Authorized investigation timeline]
```

Metrics help spot trends. Traces help follow a single execution across components. Audit describes durable security events and who performed an action.

Do not use sampled traces as the authoritative source for complete completion counts. A post-commit counter can also be lost if a process stops before exporting metrics. For reports needing business accuracy, use durable events with deduplication and reconciliation.

Drill-downs should carry scope and time range, and only allow authorized personnel to look up required IDs. Do not place tokens or full recovery URLs in dashboard links.

OWASP recommends excluding or protecting sensitive data such as passwords, access tokens, and session identifiers in logs, and controlling access to recorded data. The same principle applies to the data backing dashboards. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Identity information, verification documents, and contact addresses should appear only when strictly necessary, in an authorized investigation mode. Avoid overview tables listing large numbers of people experiencing recovery issues.

Dashboards should be read-only by default. Actions like replacing MFA, revoking sessions, or approving recovery require a separate flow with authorization checks, operation reasons, and auditing; do not attach sensitive actions directly to a chart widget merely for operational convenience.

## 12. Monitor the observability pipeline itself

A dashboard showing zero errors may mean the collector stopped receiving data.

Display:

- Time of the most recent successful data refresh.
- Latency between event occurrence and query availability.
- Events dropped due to invalid schemas.
- Duplicate events received and processed.
- Callback lag and events awaiting correlation.
- Health of scrapers, exporters, and aggregation workers.
- Active version of metric or projection definitions.

If a chart has no samples, preserve gaps or display a "No data" label. Do not interpolate as normal activity or replace with zero.

For timestamps, distinguish business time from ingestion time. Late-arriving callbacks must be attributed to the proper analysis window per the metric definition; do not arbitrarily use arrival time to alter already-reported cohorts.

If using synthetic monitoring, separate synthetic requests from real users. They require controlled accounts and destinations, rate limits, and must not add load or notify customers unintentionally. Synthetic success on one branch also does not represent all recovery methods.

Retention periods of detailed data and aggregated data may differ. Deleting a record from a screen does not mean it has been purged from caches, exports, or log stores; retention policies must cover all those locations.

## 13. A dashboard reading scenario

Suppose in one region, recovery requests jump 40% compared to a comparable period. API latency and system errors have barely changed, yet expired challenges begin rising.

An investigation path:

1. Verify whether data is still fresh and the selected scope is accurate.
2. Check which recovery methods saw request growth, and verify synthetic traffic and retries are separated.
3. Open the notification panel: provider acceptance is normal, while indeterminate delivery outcomes are rising.
4. Inspect notification age and callback lag to distinguish slow sending from slow outcome ingestion.
5. Compare cohorts with sufficient observation time; do not conclude from a brand-new cohort.
6. Correlate timestamps of provider changes, policy updates, and deploys.
7. Assess impact severity and consult the appropriate runbook before proposing mitigations.

The 40% increase in this example is strictly scenario data. It is not a universal alert threshold.

If the callback pipeline is lagging while emails still arrive, the impact differs from a provider failing to deliver. If worker queues are stuck before sending, job age helps locate the bottleneck. None of these three should be addressed by extending token lifetimes or disabling anti-abuse controls.

## 14. Minimum specification for a panel

Before implementation, a panel can be described by a short contract:

```yaml
panel:
  title: Requests waiting for verification beyond observation window
  purpose: Detect accumulation at the verification step
  unit: recovery_request
  source: durable_recovery_projection
  population:
    environment: production
    step: awaiting_proof
  time_basis: request_entered_step_at
  aggregation: count_and_oldest_age
  breakdown:
    - region
    - recovery_purpose
  no_data_behavior: unknown
  empty_population_behavior: no_pending_requests
  freshness:
    show_last_successful_refresh: true
  access:
    mode: aggregate_only
  owner: account_recovery_operations
  drilldown: authorized_recovery_timeline
```

This is a content specification example, not the configuration of a specific dashboard product.

A panel is valuable when viewers understand what the data represents, what limitations exist, and what step to inspect next. Only when panels share consistent units, scopes, and definitions can dashboards support safe recovery without trading security for prettier metrics.
