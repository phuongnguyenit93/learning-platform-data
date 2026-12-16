# Defining Acceptable Degradation Levels

A reliable system does not necessarily have to keep every function unchanged in every situation. When a dependency slows down, traffic spikes, or an infrastructure region suffers an outage, a service may need to shed or reduce part of its functionality to protect critical journeys. What must be decided in advance is **which parts are allowed to degrade, to what extent, for how long, who is affected, and how recovery must happen**.

That is the acceptable degradation level. It is a measurable operational and product requirement, not a generic remark like “the system can still run.” Requirements must tie to user experience, SLIs/SLOs, data limits, blast radius, and recovery goals. In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, these requirements form the basis for building scenarios covering dependency failures, overload, fault injection, failover, long-running tests, and RTO/RPO recovery.

## 1. Describe Degradation in Terms of User Behavior

Start from user journeys and business outcomes. An API returning 200 does not necessarily mean the function is usable: the response may lack data, arrive too slowly, or contain stale state. Similarly, an endpoint returning an error does not mean the entire product is down if that feature is optional and has a clear fallback.

Distinguish three basic states:

- **Normal operation:** functions and service quality remain within published targets.
- **Controlled degradation:** some non-core functions are disabled, throttled, or replaced by a fallback; priority journeys still meet quality thresholds and data/security invariants remain intact.
- **Outage or unacceptable degradation:** critical journeys cannot complete, quality exceeds allowable limits, data is corrupted or lost, or the system cannot recover within target.

For example, when a product recommendation service fails, the storefront can show a cached list of popular items for a bounded period. Users can still search and check out. If the payment system cannot confirm a transaction result, treating the transaction as successful just to inflate availability is unacceptable. Degradation levels must reflect journey semantics and business risk, not merely technical state.

## 2. Identify Priority Functions and Inviolable Boundaries

Not all functions carry equal importance. For each journey, identify what the user needs to accomplish, the consequence of failure, whether an alternative exists, and which data is impacted.

| Function group | Behavior during an incident | Boundaries to preserve |
|---|---|---|
| Core, with financial or data impact | Maintain if still safe; if outcome cannot be confirmed, reject cleanly or place into pending verification | Never create duplicate transactions, never report false success, never lose confirmed records |
| Core, yet deferrable | Can be queued, processed asynchronously, or rate-limited | Never exceed queue limits, never reorder when order matters, provide status for user tracking |
| Supporting, non-critical | Can serve cache, bounded approximate results, or temporarily disable | Must surface data freshness and fallback expiration; never mislead |
| Analytics, personalization, or background jobs | Can reduce frequency, defer, or pause | Must not consume resources that hurt core functions; backfill data upon recovery if needed |

After classifying, define the **invariants** that must not be violated in any degraded mode. Examples: authorization checks must still run; never return another tenant's data; never record a payment as successful without reliable confirmation; never lose durably acknowledged writes. These requirements are hard boundaries and cannot be traded away for a nicer availability SLI.

Also define user groups and geographic or tenant scope. An incident affecting a single tenant might be acceptable while other tenants keep working; conversely, if every tenant slows down together, the severity is completely different. Describe both expected blast radius and maximum allowable blast radius.

## 3. Translate Expectations into SLIs and SLOs

An SLI (Service Level Indicator) measures actual service quality. An SLO (Service Level Objective) is the target set for that metric over a time window. To define degradation levels, pick SLIs that accurately reflect the journey and can be measured under both normal and fault conditions.

| Aspect | Possible measurement | Degradation question |
|---|---|---|
| Journey availability | Proportion of valid operations completing successfully | How many requests or transactions may fail within the measurement window? |
| Latency | p50, p95, p99 per journey or endpoint | What maximum latency can users still tolerate? |
| Correctness | Proportion of accurate results; invariant checks; invalid transaction count | Which types of wrong results are strictly forbidden? |
| Data freshness | Data age, replication lag, read-after-write visibility lag | How stale may cached data be, and for which functions? |
| Processing capacity | Throughput, queue depth, wait time | How much work can be deferred and for how long? |
| Recovery | Service recovery time and recovered data point | When must the service return and how far back may data roll? |

An SLI must clearly state its denominator and exclusions. For example, success rate should be computed over predefined valid operations; failed requests must not be excluded simply because they occurred while the system was under load. For latency, pick suitable percentiles because averages can conceal users suffering extreme latency. For data, a fast yet stale or wrong response must not be counted as successful if the contract requires fresh, accurate data.

An SLO needs a measurement window, threshold, and scope. Saying “99.9% available” without defining the journey, request classes, time window, and success criteria cannot serve as a pass/fail condition. An error budget is the remaining allowable SLO deviation in the measurement window; as the budget nears exhaustion, the team may curtail risky changes or prioritize reliability remediation.

No single SLO figure fits all systems. Thresholds must be agreed upon from user commitments, business impact, technical capability, and maintenance cost. Numbers in illustrative examples must be replaced with targets approved by service owners and stakeholders.

## 4. Specify Degraded Modes and Transitions Clearly

A good degraded mode has predetermined behavior. The system must know which signals trigger the mode, which component makes the decision, which functions are throttled, what response users receive, and which conditions allow returning to normal.

Common strategies include:

- **Disable optional features:** pause recommendations, advanced reports, or personalized content to free resources for core flows.
- **Serve cached or fallback data:** keep serving stored data within an explicit age limit; display the last-updated timestamp when freshness matters to users.
- **Shift to asynchronous processing:** accept requests into a queue and return a tracking ID, but only when the business allows deferral and capacity/wait-time bounds exist.
- **Selective load limiting:** rate limiting, load shedding, or prioritizing critical requests to prevent cascading overload.
- **Controlled quality reduction:** reduce detail or update frequency of a supporting feature while keeping core results accurate.
- **Failover:** route to another region or node when safety conditions for capacity, data, and write authority are met.

```mermaid
flowchart TD
    A[Monitor SLIs and health signals] --> B{Trigger threshold exceeded?}
    B -->|No| A
    B -->|Yes| C[Assess scope and dependencies]
    C --> D[Select defined degraded mode]
    D --> E[Preserve priority journeys and invariants]
    E --> F[Measure SLIs, impact, and duration]
    F --> G{Recovery conditions stable?}
    G -->|No| D
    G -->|Yes| H[Restore gradually and verify]
    H --> A
```

Trigger thresholds should include hysteresis or stabilization windows to prevent flapping between modes when metrics oscillate around a threshold. During recovery, reintroduce load gradually and monitor SLIs to avoid triggering a second overload wave. Record who or which component triggered the mode, start/end timestamps, and the transition reason.

## 5. Assess Risks During Degradation

Every degradation choice carries trade-offs. Caching lowers dependency load yet can return stale data. Queues absorb spikes yet can increase latency and cause work to expire. Retries overcome transient errors yet can amplify overload. Failover maintains availability yet can risk split-brain or shift load onto an under-provisioned node.

Assess at least these risk categories:

| Risk category | Assessment question | Evidence to collect |
|---|---|---|
| Dependencies and fault propagation | Does a failing dependency exhaust workers, connections, or queues? | Cross-service traces, timeouts, retry counts, queue depth, circuit breaker state |
| Overload and resource exhaustion | When does the system start rejecting or slowing down? Do resources recover after peak load? | Throughput, p95/p99, CPU, memory, connections, file descriptors, queues |
| Data consistency and durability | Is stale data served only where permitted? Do ACKed writes survive failover? | Data reconciliation, replication lag, transaction logs, idempotency keys |
| Blast radius | Does the incident spill into other tenants, regions, or functions? | Error rate by tenant/region/journey, dependency map, traffic distribution |
| Security and privacy | Does fallback bypass authorization checks or expose data? | Authorization tests, audit logs, tenant-isolation checks |
| Recovery | Does the system recover within RTO/RPO and clear all pending work? | Timeline, data recovery point, queue drain, post-recovery invariant checks |

Do not place security, privacy, integrity, or data-retention requirements into the “degradable” bucket. They must be mandatory invariants across all modes. If those conditions cannot be guaranteed, the system must reject the operation or transition to a safe verification process.

## 6. Set Quantitative Thresholds and Time Limits

Each degradation requirement should answer six questions:

1. **Trigger condition:** which metric or event indicates a mode transition is needed? Example: p99 exceeding threshold continuously over a time window, rising dependency timeouts, or nodes failing health checks.
2. **Scope:** which tenants, regions, endpoints, or request classes are affected? What is the maximum allowable blast radius?
3. **Degradation level:** which features are disabled, how stale may data be, and what minimum throughput must still be served?
4. **Duration:** how long may the mode persist before additional action or user communication is required?
5. **Stop and recovery conditions:** which signals force stopping traffic intake, failing over, or switching to a safe procedure? How long must signals remain stable before restoring normal mode?
6. **Evidence:** which metrics, logs, traces, events, and reconciliations prove the requirement was met?

Thresholds need units, measurement windows, and aggregation methods. “Queue not too large” must become a maximum item count or wait time. “Cache fresh enough” must state maximum age and which operations may use that data. “Recover quickly” must tie to RTO. For RPO, define which write types count as confirmed and how to locate a consistent data point after recovery.

Illustrative example for a search service: when the recommendation dependency stops responding, the system may disable recommendations and continue basic search; cached results must be no older than 10 minutes; basic search p95 remains below the agreed SLO threshold; degraded mode lasts no longer than 30 minutes without an operational decision; once the dependency stabilizes, recommendations are re-enabled only after consecutive health checks pass. The 10- and 30-minute marks are merely examples illustrating requirement phrasing, not default product thresholds.

## 7. Connect Degradation Levels to RTO, RPO, and Data Consistency

Degradation levels describe what the service can still do during an incident; RTO and RPO describe recovery limits after an outage or data loss. All three elements must be mutually consistent.

- **RTO (Recovery Time Objective):** target maximum time to return the service to an acceptable operating level. Define clearly what that operating level means in terms of working journeys, SLIs back within thresholds, and served user scope.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually expressed as a time interval of data that may be lost. Define which data can be regenerated, which data must be preserved, and how confirmed writes are reconciled.

For example, a system might allow pausing report updates for 20 minutes while forbidding the loss of confirmed orders. Those are distinct requirements: reports may tolerate an update delay, whereas order RPO may be zero for contractually ACKed transactions. Do not apply one RPO across all data types if their criticality differs.

During failover and recovery testing, verify:

- In-flight requests complete, cancel, or transition deterministically to a retryable state.
- Retries and recovery actions do not create duplicate transactions; idempotency keys hold end-to-end.
- Reads from replicas or caches respect published freshness bounds.
- Confirmed records survive recovery; unconfirmed data follows a clear policy.
- Write authority belongs strictly to the valid node; no dual primaries or failback conflicts occur.
- Queues drain within limits without dropping or duplicating messages outside policy.

## 8. Acceptable Degradation Requirement Template

You can use the following structure to document requirements prior to test execution. Values must be replaced with agreed thresholds for the specific service.

```yaml
degradation_requirement:
  journey: basic-search
  criticality: core
  trigger:
    signal: recommendation-dependency-timeout-rate
    threshold: "<approved threshold>"
    evaluation_window: "<approved window>"
  degraded_mode:
    disabled_features:
      - personalized-recommendations
    fallback: cached-popular-items
    max_fallback_age: "<approved duration>"
  user_impact:
    affected_scope: "<tenant, region, or request class>"
    max_duration: "<approved duration>"
    minimum_supported_journey: basic-search
  service_objectives:
    success_rate: "<approved SLO>"
    latency_percentile: p95
    latency_limit: "<approved threshold>"
  invariants:
    - authorization_is_always_enforced
    - tenant_isolation_is_preserved
    - no_confirmed_write_is_lost
  recovery:
    rto: "<approved target>"
    rpo: "<approved target>"
    exit_condition: "<health signal stable for approved window>"
  evidence:
    - service_metrics
    - distributed_traces
    - dependency_health_events
    - data_consistency_reconciliation
```

This requirement translates into test criteria:

| Test phase | What to prove | Failing result |
|---|---|---|
| Baseline | Journey and SLIs work properly before fault injection | Missing baseline data or unverified business outcomes |
| Activation | Trigger thresholds detect the fault accurately and switch modes within target time | Switching too late, too early, or oscillating continuously |
| Degradation | Optional features throttled; priority journeys stay within bounds; blast radius contained | SLIs exceed limits, core features pulled down, or impact spreads |
| Data safety | Invariants, authorization, idempotency, and durability preserved | Wrong data, data leak, duplicate transactions, or lost confirmed writes |
| Recovery | Service returns to SLO within RTO and data remains within RPO | Endpoints respond yet SLIs, queues, or data have not recovered |
| Evidence | Timeline can be reconstructed and outcomes verified from metrics/logs/traces/reconciliation | Only manual notes or missing timestamps and comparison data |

## 9. Practical Example: Bounding Degradation in the Checkout Flow

Suppose checkout depends on an external payment service. When the dependency slows down, requests can time out while the transaction outcome remains unknown. If the system automatically resends the payment request without idempotency, customers may be double-charged. If the system immediately reports failure even though the transaction succeeded at the provider, orders and payments fall out of sync.

An appropriate degradation requirement must specify:

1. When a definitive result is not received, the transaction enters a “pending verification” or equivalent state; the UI communicates clearly to the user and does not claim success or failure without evidence.
2. Every payment request uses a stable idempotency key. Retries are bounded and query transaction status before initiating a new attempt.
3. Non-critical features can be disabled to protect checkout resources. The system caps pending-verification requests and defines handling when that queue reaches threshold.
4. Confirmed records must be preserved per approved RPO. Transactions with unknown outcomes must be reconciled with the provider before closing state.
5. After the dependency recovers, the system drains the queue within load limits, verifies orders and transactions match, and returns to normal only once SLIs stabilize.

Test scenarios can inject latency, timeouts, and dropped responses from the dependency at different points in the transaction. Measure checkout completion rate, p95/p99, pending-verification transactions, retry counts, queue depth, and reconciliation results. The test fails if response success rate stays high while duplicate transactions, lost states, or misleading user messages occur.

## 10. Use Requirements to Drive Reliability Testing

Once quantitative degradation levels exist, the team can choose appropriate tests:

- Use **load and stress tests** to find where SLIs begin leaving SLOs and verify load shedding and prioritization.
- Use **fault injection** to slow or break dependencies, checking timeouts, retry budgets, fallbacks, and blast radius limits.
- Use **soak tests** to verify prolonged degraded modes do not leak resources, grow queues indefinitely, or let cached data exceed allowed age.
- Use **failover tests** to verify region/node switchover preserves valid write authority, capacity, and minimum journeys.
- Use **recovery tests** to measure RTO/RPO, drain pending work, reconcile data, and confirm SLIs return to target.

Escalate test intensity gradually, record baselines, define stop conditions, and have a restoration method. Each run must save application version, configuration, topology, fault type, timestamps, simulated user scope, acceptance thresholds, and collected evidence. Whenever SLOs or degradation strategies change, update corresponding test scenarios.

## 11. Misleading Ways to Define Degradation Levels

- **Merely saying “there is a degraded mode.”** Without stating which functions degrade, what triggers it, and time limits, teams cannot test or operate consistently.
- **Measuring only HTTP 2xx rate.** Responses can be fast yet wrong, stale, or fail to complete the business operation. Measure journey outcomes and check invariants.
- **Allowing all functions to degrade equally.** Payment flows, access control, and confirmed data need tighter safety bounds than recommendations or reporting.
- **Setting no bounds on fallbacks and queues.** Cached data can turn infinitely stale; queues can hold expired work or exhaust capacity.
- **Treating failover as complete recovery.** Shifting traffic successfully does not prove data consistency, drained queues, or SLIs back inside SLO.
- **Lacking consensus on threshold ownership.** Product, operations, and engineering may interpret “acceptable” differently; each SLI/SLO and invariant needs an approving owner.

An acceptable degradation level must be expressed as bounded, demonstrable behavior: which users can still do what, what minimum quality applies, which functions may pause, how stale or lost data may be, what maximum blast radius is allowed, and what state the system must return to within RTO/RPO. When these conditions are explicit, reliability tests can verify both fault tolerance and system safety limits.
