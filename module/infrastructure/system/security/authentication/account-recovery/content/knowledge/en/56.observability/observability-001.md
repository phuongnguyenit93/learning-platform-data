# Recovery metrics collection — Collecting metrics for the account recovery flow

## 1. What questions should metrics help answer?

**Recovery metrics collection** is the measurement, aggregation, and transmission of metrics about the account recovery process to understand system load, reliability, latency, and anomalous signals.

In a service supporting users who have lost a password, MFA, passkey, or authentication device, common questions are:

- How many requests is the system receiving, and how is traffic changing?
- Is the evidence verification step operating reliably?
- Which queues are users waiting in?
- How long does a technical operation take to finish, and how long does a recovery transaction take to resolve?
- Is a post-deployment change caused by a system error, a security policy, or traffic composition?
- Is the observability system dropping data, making dashboards appear falsely normal?

Metrics are aggregate signals. They do not prove a requester's identity on their own, do not replace the audit trail of a transaction, and do not grant recovery authority.

| Observability source | Best suited to answer | Limitations |
| --- | --- | --- |
| Metrics | How many, how fast or slow, increasing or decreasing | Does not fully explain the history of a single account |
| Trace | Which components a single execution passed through | May be sampled or missing segments |
| Operational logs | Technical details of a failure or operation | Carries storage cost and its own data protection requirements |
| Audit | Which sensitive event occurred, from what origin, and with what outcome | Not every analytical query is appropriate to run against the audit store |
| State data | Where a request currently stands and what conditions remain | Does not by itself represent the entire history |

The design in this article uses illustrative metric names and enums. These are proposed contracts to explain how collection works, not the default schema of a specific library or platform.

## 2. Define counting units before adding instrumentation

An HTTP request, a recovery request, a token check, and an MFA replacement are different units. If a single generic counter named "recovery attempts" is used, operators will have a hard time knowing what it is actually counting.

For example, the same user might:

1. Send three HTTP requests due to repeated clicks or client retries.
2. Create only one recovery request thanks to idempotency.
3. Perform two evidence verification checks.
4. Receive one authorization decision permitting the action.
5. Complete one enrollment of a new factor.

In that example, the correct counts could be 3, 1, 2, 1, and 1, respectively. There is no contradiction if each metric is clearly defined.

A metric specification should include at least:

- The question the metric serves.
- The unit of observation and instrument type.
- The start point or increment point.
- The meaning of each outcome.
- The allowed label set.
- The component responsible for emitting the metric.
- How retries, rollbacks, restarts, and late-arriving data are handled.

Do not count a transaction as created merely because the endpoint returned HTTP 200 or 202. Public responses may intentionally look identical across multiple branches to limit account enumeration. HTTP outcomes and internal business outcomes need separate metrics.

## 3. Metric catalog across flow steps

An initial metric set may include:

| Illustrative metric | Type | Measured unit |
| --- | --- | --- |
| recovery_http_requests_total | Counter | Each HTTP request handled by an endpoint |
| recovery_requests_created_total | Counter | Each new recovery request successfully persisted |
| recovery_operations_total | Counter | Each execution of an internal operation with a defined outcome |
| recovery_authorization_decisions_total | Counter | Each decision granting or denying permission for an action |
| recovery_actions_completed_total | Counter | Each protected action successfully committed |
| recovery_requests_closed_total | Counter | Each request making a valid transition to a terminal state |
| recovery_operation_duration_seconds | Histogram | Processing duration of a single operation execution |
| recovery_request_resolution_duration_seconds | Histogram | Duration from request creation to request completion |
| recovery_pending_requests | Gauge | Number of pending requests within a scope at observation time |
| recovery_oldest_pending_age_seconds | Gauge | Age of the oldest pending request within a scope |
| recovery_notification_delivery_attempts_total | Counter | Each delivery call, including retries |

Counting points should be tied to actual events:

- requests_created increments when a new creation is committed, not when returning the same request for an idempotent call.
- authorization_decisions reflects a specific decision, not inferred from opening a confirmation screen.
- actions_completed increments when the corresponding password change, factor change, or session state action has committed.
- requests_closed increments only for a valid terminal transition, not each time a closed request is read.
- delivery_attempts increments per send attempt; it is not the count of unique notifications or confirmed recipients.

If a recovery request permits multiple actions, actions_completed may differ from requests_closed. The contract should clarify what action counts as one unit rather than forcing the two numbers to match.

For passkeys, "recovery completed" must be tied to the concrete behavior the system performs, such as permitting registration of a new credential after verification. Do not name a metric in a way that implies a lost private key was recovered if the system cannot do that.

## 4. Counters, gauges, and histograms have different roles

A **Counter** fits event occurrence counts. Its value typically increases over the lifetime of a process and may reset when the process restarts. To find a rate, calculate change over time using a mechanism that understands resets; do not use the current cumulative value as the request count for the past minute.

A **Gauge** fits point-in-time state: the number of queued jobs, in-flight tasks, or the age of the oldest job. Its value can go up or down.

A **Histogram** fits distributions: evidence verification duration, provider call latency, or time spent waiting for request resolution. An average alone can hide very slow transactions.

[Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) distinguishes instrument types and notes the cost of each label set. For this topic, choosing an instrument starts from the semantics of the quantity rather than picking by available function names.

Do not use a manually accumulated gauge in place of a counter and reset it every minute. Nor should you use a counter to represent pending requests by only incrementing on creation without a decrement or reconciliation model.

A gauge for in-flight tasks in a process can be incremented on entry and decremented in a `finally` block. However, it only describes that process. It does not replace a gauge for durable pending recovery requests in the database.

## 5. Classify outcomes by security semantics

Invalid evidence is not necessarily a technical error. A denial that follows policy may be the desired protective behavior.

For recovery_operations_total, a bounded set of `result` values can be used:

| result | Illustrative meaning |
| --- | --- |
| success | The defined operation completed successfully |
| denied | The operation ended in a decision not to allow |
| error | The operation did not complete due to a technical error |
| timeout | No final outcome within the execution deadline |
| cancelled | Execution was cancelled according to the defined contract |

This list is not mandatory across every operation as-is. Valid `result` values should be defined per operation, and two different codes must not be assigned the same meaning.

For example:

- An invalid or expired token may be `denied` when the verifier made that determination.
- An unreachable database is `error`.
- A provider not responding in time is `timeout`; this does not always prove that external side effects did not occur.
- A request rejected for insufficient evidence is a business outcome, not automatically a service outage.

Reason codes, if included in metrics, must be grouped into a bounded catalog. Never use raw exception messages or input content as a `reason`.

Do not label every failed check as "fraud." It could be a user mistyping a code, an already-used code, or an attack wave. Metrics help spot trends; drawing conclusions requires additional context and properly authorized data access.

## 6. Place measurement points at the right processing boundaries

Instrumentation should have a single responsible emitter per event. If a controller, service, and consumer all increment requests_created for one transaction, dashboards will overcount.

Responsibilities can be divided as follows:

- HTTP middleware measures each request handled by an endpoint.
- The evidence verification component measures each time the verifier actually runs.
- The decision component measures policy decisions.
- A post-commit event source or corresponding aggregator measures completed actions.
- The delivery worker measures each provider call.
- A job reading durable state measures backlog by scope.

Pseudocode for measuring a technical operation:

~~~text
start = monotonicClock()
result = error

try:
    decision = executeOperation()
    result = mapToBoundedResult(decision)
    return decision
catch OperationTimeout:
    result = timeout
    throw
finally:
    increment operation counter once with operation and result
    observe elapsed monotonic duration with the same dimensions
~~~

This pseudocode only describes operation execution counts. It does not prove that a business change committed. The completed-actions counter must have its own recording point.

Avoid two symmetric mistakes:

1. Incrementing a success metric before commit, followed by a transaction rollback.
2. Measuring only the success branch, causing errors, timeouts, and cancellations to disappear from latency statistics.

When retries happen, each technical execution can be counted separately. However, the count of new requests or unique business actions must not automatically increase with every retry. If distinction is needed, use a bounded label such as `attempt_kind` with values `initial` or `retry`; never attach unbounded attempt numbers as a label.

## 7. In-process metrics vs. event-derived counts

An in-memory counter typically serves low-latency operational observability. It is not a transaction ledger.

Gaps can occur:

- A transaction commits, but the process stops before incrementing the counter.
- The counter increments, but the process stops before it is scraped or collected.
- A consumer reprocesses the same event and increments the counter again.
- A segment of data is missing when an exporter or collector fails.

Therefore, distinguish two sources:

| Source | Strengths | Limitations to disclose |
| --- | --- | --- |
| Direct in-process instrumentation | Fast; reflects technical errors and latency | Observations may be lost on crash or collection drop |
| Aggregation from durable events | Can be reconciled, handles late events and deduplication | Has latency and requires reliable aggregation state |
| Reading current state | Suitable for backlog and currently open state | Does not by itself reconstruct all past state transitions |

If reconcilable business figures are needed, a projection can be built from committed events. The aggregator uses the event ID to detect duplicates, though the event ID is internal processing data and not a time-series label.

A pattern of "increment total, then mark processed" can still double-count if the process stops between the two steps. Event tracking state and total updates need an appropriate consistency mechanism before emitting aggregated values per the metric contract.

Do not add direct counts and projection counts together if they describe the same set of events. If both are kept for reconciliation, label their names or sources clearly and document the difference in latency.

Metrics can be derived from audit or business events, but the existence of a metric data point does not replace inspecting the audit history when investigating a specific request.

## 8. Labels must have a bounded value set

Every label combination creates an additional time series. Using an account ID, request ID, or email as a label can cause series counts to grow with the user base while turning the metrics system into a store of identifying data.

Labels to consider when budget is clearly defined:

| Label | Example bounded value set |
| --- | --- |
| operation | initiate, challenge_verify, authorize, execute |
| purpose | password_reset, mfa_replace, passkey_rebind |
| result | success, denied, error, timeout |
| channel | email, sms, push |
| method_family | recovery_code, enrolled_factor, manual_review |
| queue | notification, review, audit_forwarding |

Not every label needs to be attached to every metric. Keep only the analytical dimensions that are actually used.

Do not put in labels:

- Account ID, recovery request ID, event ID, or session ID.
- Email, phone number, token, OTP, or backup code.
- IP address, full user agent, or URLs containing query strings.
- Trace ID or a new timestamp per observation.
- Exception messages or free-form client-supplied reasons.

[Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) advises against dimensions with very large or unbounded cardinality, including user IDs and emails.

Hashing an email or request ID does not reduce cardinality. Nor does it automatically remove identifiability or data correlation risk.

An illustrative budget calculation: if a metric has 5 operations, 4 results, and 3 purposes, it can create up to 60 combinations per resource set. Multiplied by 20 instances and multiple histogram buckets, the series count grows further. This is a theoretical upper bound for budgeting, not an assertion that every combination actually exists or is valid.

Tenant ID must also be evaluated as a potentially high-growth dimension. If deep per-tenant analysis is required, use an analytics system with appropriate access controls and cost models rather than attaching every tenant to every metric by default.

## 9. Collect and protect the telemetry pipeline

An architecture might include:

~~~mermaid
flowchart LR
    A[Recovery Service and workers] --> B[Metrics SDK or metrics endpoint]
    B --> C[Collector or scraping system]
    C --> D[Time-series store]
    D --> E[Dashboards and alerts]
    F[Committed events] --> G[Deduplicating aggregator]
    G --> C
    H[Request and queue state] --> I[Scoped backlog measurement job]
    I --> C
~~~

The diagram shows complementary source options. It is not mandatory to collect the same metric through every path, as doing so can create duplicate writers.

Specify:

- Whether metrics are pushed or scraped, and at which boundary.
- Which resource attributes distinguish instance, environment, and deployment version.
- Acceptable latency, buffer sizes, and resource limits.
- Who has read access to endpoints, collectors, and dashboards.
- How information in transit and connection configurations are protected.
- How to handle backend unavailability.

Instrumentation should not synchronously call a slow backend while holding a request or account lock. The metrics path needs resource bounds so an observability outage does not break the recovery flow.

Private metrics can still reveal activity: a very small user group, a sensitive review branch, or the timing of factor changes. Dashboards and query APIs require proper access control; aggregate metrics are not public data by default.

If exemplars are used to link observations to traces, apply a separate protection policy. Do not turn exemplars into a way to inject tokens or identifying data into metrics, and do not add trace ID as a regular label.

## 10. Temporality, restarts, and multiple instances

An aggregate value is only meaningful when the time interval it covers is known.

- Cumulative represents the total since a stream start time.
- Delta represents the change over a time interval.

[OpenTelemetry — Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) describes temporality types, stream start times, and the single-writer principle per stream. This is the foundation for properly interpreting resets, collection intervals, and collector conversions.

Do not treat a delta sum as a cumulative value and apply a `rate` formula as if it increases monotonically. If conversion is performed, configuration and routing must preserve stream state according to the contract.

Each instance must be distinguished at the resource layer before aggregation. If two writers write to the same stream without distinguishing source, data can overlap. Conversely, service-wide queries must aggregate across instances properly.

For gauges reading shared state, know how many sources are emitting the same value:

- Each worker reports non-overlapping local tasks: can be summed within the appropriate scope.
- Ten instances all read the total backlog of one shared queue: summing all ten erroneously multiplies the backlog by ten.
- Multiple disjoint queue partitions: snapshots can be summed when scope and timing are properly defined.

One option is having a single publisher for a shared snapshot. If publisher ownership transfers, ensure consumers do not accidentally sum both old and new values.

Missing data must not be silently interpreted as zero. A counter for a rare outcome may need initialization where appropriate; however, an unscraped target or stopped exporter must be detected through separate health signals.

## 11. Measure technical latency and request resolution time

These two quantities are fundamentally different:

| Quantity | Start and end points | Things to note |
| --- | --- | --- |
| Operation latency | Start and end of a single in-process execution | Use a monotonic clock for elapsed time |
| Dependency latency | Before and after an external service call | Record timeouts and retries explicitly |
| Queue wait time | From when eligible in queue to when picked up for processing | Requires consistent timestamps and semantics |
| Request resolution time | Request creation to valid terminal transition | May include user wait time or manual review |

For measurements spanning multiple processes, timestamps need a clear source and clock-synchronization assumptions. Negative or anomalous values must be flagged, not silently turned into zero to make dashboards look nicer.

Histogram buckets must match the quantity. A millisecond-to-few-seconds configuration may suit technical operations, but is insufficient for requests waiting hours in review. Use consistent units, such as seconds, and design bucket boundaries around the questions being asked.

A resolution-time histogram containing only finished requests omits requests still pending. If stuck requests grow, the latency of finished ones can still look healthy. Also monitor:

- Pending counts by bounded state.
- Age of the oldest pending request.
- Backlog age distribution if an appropriate measurement source exists.
- Closed request counts by outcome.
- Freshness of the backlog snapshot.

The age of the oldest pending request can rise even while the system continues processing other work. Do not interpret it as average latency, and do not use it as a substitute for the full distribution.

## 12. Illustrative queries and interpretation limits

The examples below use Prometheus-style export names and assume proper filtering by job, environment, and deployment scope. They are not commands required to author this article.

### 12.1. HTTP request rate to the initiation endpoint

~~~promql
sum(
  rate(recovery_http_requests_total{
    job="account-recovery",
    route="initiate"
  }[5m])
)
~~~

This metric counts HTTP requests, including calls that do not create a new recovery request. It is not the number of unique accounts currently losing access.

### 12.2. Technical error ratio of the challenge verification operation

~~~promql
sum(
  rate(recovery_operations_total{
    job="account-recovery",
    operation="challenge_verify",
    result=~"error|timeout"
  }[5m])
)
/
sum(
  rate(recovery_operations_total{
    job="account-recovery",
    operation="challenge_verify"
  }[5m])
)
~~~

The denominator includes executions recorded per the contract, including legitimate denials. This is the ratio of technical errors among verification calls, not the probability of account takeover.

When the denominator is zero or data is insufficient, display an insufficient-observation state. Do not force it to 0% and conclude the system is healthy. At low traffic, also look at sample counts to assess significance.

### 12.3. Operation P95 latency from a classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(recovery_operation_duration_seconds_bucket{
      job="account-recovery"
    }[5m])
  )
)
~~~

This example requires instances to use compatible bucket boundaries for the aggregated metric. The result is an estimate from buckets and window data, not a guaranteed bound for every request.

[Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) explains aggregating histograms before computing quantiles. Do not average per-instance P95 values and call that the service-wide P95.

When changing bucket boundaries or histogram types, prepare a migration plan and update queries accordingly. Do not mix incompatible data and treat the post-deployment chart as semantically continuous.

## 13. Completion rates require clear populations and windows

The formula "completions in an hour divided by creations in that hour" is usually not the completion rate of the cohort created during that hour.

For example, 100 new requests arrive in an hour. In the same hour, 120 requests complete, consisting of 70 new requests and 50 created earlier. The ratio yields 120%, which does not mean the system has a completion rate above 100%; numerator and denominator belong to two different populations.

Distinguish:

1. **Outcome share among closed requests:** closed with outcome `completed` divided by total closed requests in the same scope. It describes the mix of resolved outcomes within the window.
2. **Completion rate of a creation cohort:** select requests created in the same time interval, then track the outcomes of that exact group after an appropriate observation window.
3. **Completion throughput:** number of requests or actions completed per unit time.

Cohort analysis typically requires event or state data joinable by request inside a protected analytics system. There is no need to put request IDs into metric labels to achieve this.

Requests still pending at the end of the observation window must be represented accurately. Do not drop them from the denominator and call the remainder the completion rate for all users.

A rising denial rate may stem from an attack, a policy change, usage errors, or a shift in flow composition. Do not optimize solely to raise "success rate" by removing evidence checks or weakening verification conditions.

## 14. Monitor the metrics collection pipeline itself

A quiet dashboard can mean either an idle system or a system that stopped emitting metrics. You need visibility into the health of the telemetry pipeline.

Signals to track include:

- Whether targets are being scraped or exporters are sending successfully.
- Metric export latency and age of the last snapshot.
- Whether telemetry buffers or queues are backing up.
- Whether observations are dropped due to resource limits or label cardinality caps.
- Whether collectors are rejecting data or encountering formatting errors.
- How far the event-based aggregator has processed and how much backlog remains.
- Whether a metric suddenly experiences a series spike after a configuration change.

Metrics pipeline latency must be distinguished from account recovery latency. A drop in charted throughput may mean data has not arrived yet, not that the business flow stopped completely.

Trace sampling should not accidentally become the selector for which executions increment a counter if the goal is to count every execution. If metrics are derived from sampled traces, explicitly state that they are estimates and understand the sampling mechanism before comparing against complete counts.

Investigation workflows can link aggregate metrics to logs, traces, and audit records under appropriate permissions. Metrics only provide signals for scoping; they are never sufficient on their own to revoke all sessions or lock a group of accounts.

## 15. Applied scenario

After a deployment, new recovery requests remain nearly unchanged, while the P95 of `challenge_verify` increases. At the same time, timeouts rise, the notification queue grows older, and the share of pending requests increases.

Reading the data requires keeping each meaning distinct:

1. Compare technical errors against `denied` to distinguish slow dependencies from legitimate security decisions.
2. Inspect per-operation latency to determine whether the increase lies in evidence verification, delivery, or another step.
3. Check collector health and snapshot freshness before trusting that backlog or throughput changed.
4. Read delivery attempt counts separately from unique notifications, as retries can inflate attempts.
5. Inspect pending requests alongside the resolution time of closed requests to avoid overlooking stuck flows.
6. Use appropriately authorized data to investigate specific transactions rather than adding emails or request IDs to labels.
7. Reconcile business counts from durable events if in-process counters could have been lost across restarts.

Every metric must keep clear **what entity is being counted, at which boundary, with which label set, and over which time scope**. Only when these definitions are consistent can collected metrics help evaluate the recovery flow without leaking secrets or drawing false conclusions about security control effectiveness.
