# Measuring Actual Outage, Errors, Data Loss, and Recovery Time

A system may report healthy nodes or a switched load balancer while users still cannot complete their work. Databases may be promoted yet miss a fraction of confirmed transactions; APIs may return HTTP 200 with wrong content; queues may hold backlogs delaying business state updates. Therefore, failover and incident recovery evaluation must measure outcomes from the user and data perspectives rather than relying solely on infrastructure component states.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLI/SLO, long-running soak testing, fault injection, failover, and post-incident recovery. Within the Failover chapter, it focuses on measuring outages, error rates, data loss, and actual recovery times; defining incident start/end milestones; reconciling confirmed transactions; and proving RTO/RPO via telemetry, transaction markers, and business validation results.

## 1. Why Measure Actual Outcomes?

Failover spans multiple milestones: fault occurs, detector observes, controller decides, routing updates, new backend receives traffic, and users complete operations again. These milestones are not synonymous.

For example, a load balancer shifts traffic to the standby region in 10 seconds. However, the database in the new region needs another 15 seconds to open write authority and queues need 20 seconds to drain backlogs. Measuring only route-change time would report a 10-second failover even though users needed 45 seconds before order creation worked stably.

A reliability test must answer at least four questions:

1. **How long did the outage last?** When were users first impacted, when did impact end, and did functionality recover stably?
2. **How many errors occurred?** How many requests, operations, or business journeys failed, timed out, returned wrong data, or remained ambiguous?
3. **Was any data lost or corrupted?** Did confirmed transactions survive failover/restore; are there duplicate, missing, or out-of-order records?
4. **What was actual recovery time?** Which evidence measures RTO and RPO, and do they meet committed targets?

Do not collapse these answers into one "failover duration" figure. Separate availability, error rate, data integrity, RTO, RPO, and post-recovery stabilization time.

## 2. Defining Service and Incident Scope Before Measuring

Before running tests, specify exactly which services and journeys are evaluated. A system may answer health checks while core business capabilities remain unusable.

For example, in an ordering service:

- Catalog browsing may still work.
- Order creation may fail because the database has not finished promoting.
- Payment may have been accepted by the provider while the order service missed recording the result.
- Workers may not yet have processed outbox events, delaying order status updates.

Relying solely on a `/health` endpoint misses these business failures. Define critical capabilities and user journeys, each with distinct success criteria, deadlines, and data oracles.

### 2.1. Defining Units of Measurement

Common units include:

- **Request:** a single API call or protocol exchange.
- **Attempt:** one try to execute a request; retries generate new attempts.
- **Logical operation:** one distinct business operation, potentially spanning multiple requests/attempts.
- **User journey:** a sequence of operations a user must complete, such as placing an order and receiving confirmation.
- **Transaction/event:** a data mutation or event recorded under system semantics.

Do not mix these units. One logical operation may have three attempts due to retries; counting all three attempts as three separate business failures distorts error rates and data loss.

Each test operation should have a unique ID, idempotency key where appropriate, and reconcilable final state. Record both attempt IDs for retry analysis and operation IDs for business outcomes.

### 2.2. Defining Success Criteria

A request counts as successful only when satisfying the full contract:

- Accurate response content and status.
- Completed within business deadlines.
- Side effects recorded exactly once per required semantics.
- Data readable back under the consistency contract.
- Zero unresolved states past the reconciliation deadline.

HTTP 200 does not automatically mean an operation succeeded. An API might return success before data is durable, or return "accepted" while background processing remains unfinished. Define the exact commit/acknowledgment point treated as business success.

## 3. Distinguishing Errors, Outages, and Partial Degradation

An incident does not necessarily take down the entire service. Only one region, tenant, request class, or dependency may be affected.

| State | Description | Appropriate measurement |
|---|---|---|
| Complete outage | No valid requests succeed for the capability under test | Outage duration and affected operation count |
| Partial outage | A subset of requests, regions, tenants, or endpoints fail | Segmented error rates and affected user scope |
| Degraded service | Requests succeed yet latency, freshness, or capacity miss targets | Latency SLIs, data age, queue age, and saturation |
| Data correctness failure | Service returns responses yet data is wrong, missing, or duplicated | Oracles, invariants, and reconciliation |
| Recovery in progress | Some capabilities recovered while backlogs or replicas still lag | User SLIs, queue drain, replication lag, and data |
| Stable recovery | Critical capabilities meet criteria continuously across verification window | Stable SLIs, no new error bursts, data reconciled |

Counting only HTTP 5xx misses client timeouts, connection resets before HTTP headers, stale reads, or overly slow successes. Capture both client-side and server-side outcomes.

### 3.1. Classifying Request Outcomes

Each attempt can be classified as:

- `SUCCESS`: completed accurately within deadline.
- `APPLICATION_ERROR`: application returned an intentional or processing error.
- `TIMEOUT`: client or gateway exceeded wait time.
- `CONNECTION_ERROR`: DNS, TCP, TLS, reset, or transport error.
- `REJECTED`: cleanly rejected via rate limit, circuit breaker, or maintenance mode.
- `INVALID_RESPONSE`: response violated expected schema or content.
- `CANCELLED`: caller intentionally cancelled.
- `PENDING`: operation still processing.
- `UNKNOWN/UNRESOLVED`: final outcome indeterminable at reporting time.

`TIMEOUT` does not prove the server skipped committing. If the client lost the response after server writes completed, the operation may have succeeded server-side. Reconcile these via operation IDs / idempotency keys rather than immediately counting them as confirmed business failures.

## 4. Defining the Outage Window

To measure downtime, agree on start and end milestones. One model uses:

- \(t_f\): when the fault is injected or incident starts per scenario.
- \(t_i\): when first user impact is observed.
- \(t_d\): when the system detects and confirms the fault.
- \(t_a\): when the failover/mitigation decision is made.
- \(t_m\): when mitigation actions begin taking effect.
- \(t_s\): when the first valid business request completes post-incident.
- \(t_r\): when the service meets recovery criteria again.
- \(t_{stable}\): when the stability verification window ends.

Intervals with distinct meanings:

\[
T_{impact\_detection} = t_d - t_f
\]

\[
T_{mitigation} = t_m - t_d
\]

\[
T_{first\_success} = t_s - t_i
\]

\[
T_{recovery} = t_r - t_i
\]

\[
T_{stabilization} = t_{stable} - t_r
\]

`T_recovery` should follow the agreed user-facing definition. If a service requires multiple capabilities to count as recovered, `t_r` is when all mandatory capabilities pass, not when the first component turns healthy.

### 4.1. Identifying Impact Start Time

In fault-injection tests, `t_f` comes from the fault controller. However, fault start does not always cause immediate user errors. For instance, stopping one node when the load balancer retains enough healthy backups may produce zero observable outage.

Therefore, record both `t_f` and `t_i`. To measure fault detection speed, use `t_f`. To measure user downtime, use `t_i` to `t_r` per agreed convention.

For real incidents lacking a fault-injection timestamp, use the earliest reliable impact evidence: failed synthetic probes, failing requests, alerts, or telemetry. Note any milestone as estimated when exact timestamps are absent.

### 4.2. Determining Stable Recovery

One successful request does not prove recovery. The system may still flap, grow queues, lag in replication, or leave clients on stale endpoints.

Criteria may require:

- Success SLIs and latency staying within thresholds across a continuous window.
- All key regions/client groups showing passing probes.
- Zero new error bursts inside the verification window.
- Queues/backlogs dropping to acceptable levels or draining steadily.
- Replica lag and business data meeting criteria.
- Zero lingering faults, temporary routing rules, or half-finished failover states.

Define stabilization window duration upfront based on traffic cycles and service targets. Never pick windows after seeing results just to make a test pass.

## 5. Measuring Availability and Error Rate

Availability should reflect accurate functional completion per contract, not just running processes or open TCP ports.

### 5.1. Request-Based Availability

One request-based calculation:

\[
Availability = \frac{Good\ Requests}{Eligible\ Requests} \times 100\%
\]

Where:

- `Good Requests` are valid requests completing accurately within deadlines and correctness criteria.
- `Eligible Requests` are total valid requests inside SLI scope, including failures caused by service faults.

Specify handling for client cancellations, invalid requests, health probes, and test traffic. Never drop failed requests from the denominator just because they failed to reach backends; if a user tried calling the service and DNS/connection failed, that still reflects journey availability.

### 5.2. Error Rate

\[
Error\ Rate = \frac{Failed\ Eligible\ Requests}{Eligible\ Requests} \times 100\%
\]

When one logical operation spans multiple attempts, report attempt error rate and final operation failure rate separately. A request timing out then succeeding on retry is an attempt failure yet an operation success; it still affects latency and resource usage.

### 5.3. Time-Based Availability

In some SLOs, availability is measured by time a capability remains available:

\[
Availability_{time} = \frac{Total\ Eligible\ Time - Downtime}{Total\ Eligible\ Time} \times 100\%
\]

If only a subset of tenants or regions is affected, calculate per corresponding scope rather than marking the entire system down. Report both regional time ratios and global request success rates to avoid masking partial outages.

### 5.4. Error Budget in the Incident Window

For a 99.9% availability SLO over a window, error budget is 0.1% of eligible requests or equivalent time depending on the chosen metric. A brief incident during peak traffic can burn more request error budget than a longer outage during quiet hours.

Do not convert request-based SLOs into downtime minutes under uneven traffic without stating assumptions. Report in the SLO's native units and real impact.

## 6. Measuring Scope and Severity of Impact

A single aggregate error rate can hide severely affected user segments. Break down by:

- Capability/endpoint and business flow.
- Region, zone, cluster, and backend.
- Test tenant or customer segment.
- Client type, runtime, address family, or network path.
- Request class, priority, and transaction type.
- Operation state: success, failed, pending, unresolved.

For each slice, record affected request/operation counts, impact duration, degradation severity, and recovery timestamp. Avoid high-cardinality metric labels like user ID or operation ID; use controlled logs/traces and synthetic test IDs.

### 6.1. User Journeys and Synthetic Probes

Synthetic probes should mimic real user journeys rather than calling bare health endpoints. For example, place a test order, read it back, verify state, and clean up test data per procedure.

Probes should:

- Run from multiple representative regions or network vantage points.
- Use dedicated tenants/datasets with easily traceable IDs.
- Measure DNS, connect, TLS, request latency, and business completion separately.
- Enforce sensible timeouts without generating excessive load.
- Use idempotency to avoid duplicates on probe retries.
- Exclude test records from real business reporting.

Probes offer one viewpoint. Pair them with live request telemetry or load generators to understand impact at scale.

## 7. Measuring Data Loss After Failover or Restore

Restoring service while losing confirmed transactions may violate reliability requirements. Define clearly which transactions count as committed, ACKed, or durable before the incident.

### 7.1. Distinguishing Transaction States

An operation may occupy these states:

- **Submitted:** client dispatched the request.
- **Accepted:** server acknowledged receipt for processing.
- **Committed:** change committed per system semantics.
- **Acknowledged:** client received final confirmation.
- **Replicated/durable:** data reached required replication/flush durability.
- **Visible:** data readable via tested query paths.

These milestones need not align simultaneously. If the server commits while the response drops, the client sees a timeout while the transaction actually exists. If an API returns accepted before workers finish, accepted does not equal completed.

To measure data loss, use an independent manifest recording operation IDs, idempotency keys, commit/ack status, and timestamps from a trusted source. After failover or restore, query recovered data state and compare against the manifest.

### 7.2. Transaction Markers and Sequences

One technique writes markers with monotonically increasing sequences or unique IDs alongside business transactions. Markers must share the same transaction or maintain consistent relationships with checked data.

Post-failover:

1. Retrieve the list of markers confirmed prior to the incident.
2. Read surviving markers on the recovered system.
3. Identify ACKed markers that are missing.
4. Identify markers appearing multiple times or holding wrong state.
5. Reconcile linked tables/events by operation ID.
6. Record the latest recoverable data point.

Do not rely on aggregate row counts. Two datasets with identical row counts can still differ in content, ordering, or relationships. Use partitioned/ranged checksums, versions, and business invariants to catch drift.

### 7.3. Classifying Data Loss and Ambiguous Outcomes

| Post-recovery result | Interpretation | Handling |
|---|---|---|
| ACKed pre-incident, data intact and accurate | Transaction preserved | PASS for corresponding data check |
| ACKed pre-incident, data missing | Confirmed transaction lost | Count toward data loss/RPO and investigate replication/restore |
| Timed out pre-incident, data exists | Client outcome unknown yet server committed | Reconcile and ensure idempotent retries |
| Un-ACKed, data absent | Likely uncommitted request | Classify per contract; do not auto-count as confirmed data loss |
| Data appears multiple times | Duplicate side effects or faulty replay | Inspect deduplication, idempotency, and event replay |
| Record exists yet relations missing | Inconsistent business state | Reconcile entire aggregate/transaction |
| Newer data overwritten backward | Stale replica or restore point used | Inspect versions, timelines, and write fencing |

Keep ambiguous operations in `UNRESOLVED` status until reconciled. Never silently convert them into successes or failures to polish reports.

## 8. Measuring Actual RPO

RPO (Recovery Point Objective) is the maximum acceptable data loss after an incident. Tie RPO to data types and business semantics rather than a single replication lag figure.

One time-based calculation defines:

- `t_failure`: when the incident lost the data source or triggered recovery.
- `t_recovery_point`: the latest timestamp for which recovered data is provably consistent and usable.

When both timestamps share a trusted timeline:

\[
RPO_{actual} = t_{failure} - t_{recovery\_point}
\]

If actual RPO exceeds target, the test fails. If no confirmed data was lost while some in-flight requests remain ambiguous, report unresolved operations separately rather than folding them into confirmed data loss.

### 8.1. RPO by Transaction Count

In sequence-marker workloads, also report:

- Count of transactions ACKed pre-incident.
- Count of ACKed transactions surviving recovery.
- Count of missing ACKed transactions.
- Last recovered sequence/version.
- Count of duplicate or unresolved operations.

A tiny time RPO can still represent many lost transactions at high throughput. Report both the time window and affected record counts/types.

### 8.2. RPO Differs from Current Replication Lag

Replication lag is a point-in-time signal that may track only receive/apply positions. Actual RPO is proven only after choosing a recovery point, promoting or restoring, and reconciling data. A replica with low lag that misses key transactions or cannot safely promote can still breach RPO.

When using backups, the recovery point is the latest restorable consistent backup/log-chain point, not necessarily when the backup job finished. Verify real restores and inspect how far transaction logs replay.

## 9. Measuring Actual RTO

RTO (Recovery Time Objective) is the target time to restore service after disruption. Actual RTO must reflect the agreed definition of "service recovered."

A common measurement:

\[
RTO_{actual} = t_{service\_recovered} - t_{service\_impact}
\]

`service_recovered` must mark when critical capabilities complete accurately and satisfy recovery criteria—not merely when processes restart or DNS updates.

### 9.1. Breaking Down RTO

Recovery time can be decomposed into:

| Phase | Example activities |
|---|---|
| Detection | Probes, alerts, and incident confirmation |
| Decision | Choosing failover, replica, or recovery point |
| Fencing/Isolation | Blocking the old primary or faulty component from acting |
| Provision/Promotion | Allocating resources, promoting replicas, starting services |
| Routing | Updating DNS, load balancers, service discovery, and client paths |
| Warm-up | Caches, connection pools, indexes, and workers becoming ready |
| Backlog drain | Processing queues and pending operations |
| Validation | Checking business requests and consistency |

Phases may run in parallel. Reports should use real timestamps, highlight overlaps, and avoid summing overlapping durations as if they ran sequentially.

### 9.2. Functional Recovery vs. Full Capacity Recovery

A service may restore core functionality before regaining full normal capacity. If SLOs require 100% traffic or specific throughput, measure both minimal functional recovery and return to full normal capacity.

Example:

- 20 seconds: order creation begins succeeding in standby zone.
- 35 seconds: critical read/write endpoints meet SLIs.
- 2 minutes: queue backlogs finish draining.
- 8 minutes: capacity and traffic distribution return to normal configuration.

Report these milestones separately. Do not cite the 20-second mark to declare full system recovery if backlogs or data have not yet converged.

## 10. Post-Recovery Correctness Checks

Passing availability and RTO does not guarantee accurate data. After failover or restore, verify business and technical invariants.

Example for an ordering service:

- Each idempotency key produces at most one logical order.
- Paid orders carry matching payment references.
- Inventory reservations are neither lost nor double-deducted.
- Outbox events and message consumers produce zero duplicate side effects.
- Order states never regress to older versions.
- Summary ledgers balance against linked transactions.
- Queues retain zero skipped messages outside dead-letter policy.

### 10.1. Integrity Checks

Checks may include:

- Counts per partition or time range.
- Checksums/hashes per batch or key range.
- Comparing sequences/versions and transaction markers.
- Checking foreign keys or inter-aggregate relations.
- Reconciling ledgers or independent sources of truth.
- Checking duplicates by idempotency key.
- Checking business invariants, such as balanced debit/credit totals.

Pick checks strong enough yet proportional to scale. Full-table scans can overload recovering systems; run markers, partitioned checksums, and critical invariant checks first, then deeper reconciliation.

### 10.2. Queues and Background Jobs

An API may already return success while workers are still draining messages. Measure:

- Queue depth and oldest message age.
- Consumer lag and drain rate.
- Retry/dead-letter message counts.
- Pending/unresolved operation counts.
- When final business state converges.

If queues grow faster than processing rates, the service has not recovered stably even if new requests succeed. Clarify whether business-workflow RTO includes background processing.

## 11. Measurement Design and Telemetry

To keep milestones comparable, every test event needs a run ID and well-sourced timestamp. Node clocks must be synchronized appropriately; measure in-process intervals with monotonic clocks.

### 11.1. Event Timeline

A minimal timeline records:

| Event | Fields to retain |
|---|---|
| Fault injected | run ID, fault ID, target, timestamp, profile |
| First user impact | probe/operation ID, capability, vantage point, result |
| Detection | detector, threshold, health state, and timestamp |
| Failover decision | decision ID, candidate, reason, quorum/replica position |
| Mitigation applied | routing/promotion/fencing action and timestamp |
| First success | operation ID, backend/region, latency, and correctness result |
| Stable recovery | verification window, SLIs, queues, replicas, and data checks |
| Reconciliation complete | marker range, missing/duplicate/unresolved counts |

Record more than bare timestamps. Document event definitions and emitters so readers know whether a timestamp means "command sent," "command applied," or "outcome observed."

### 11.2. Clocks and Measurement Error

If timestamps come from separate client, control plane, and database clocks, clock skew can scramble event ordering. Record clock sources, timezones, precision, and observed offsets. Use monotonic durations inside the same process. For distributed events, rely on synchronized clocks and note uncertainty bounds.

If clock uncertainty is ±500 ms, do not treat a 100 ms gap between two phases as exact. Report measurement intervals or appropriate confidence bounds.

### 11.3. Required Telemetry

| Group | Metrics/evidence |
|---|---|
| User-facing | Synthetic journey success, request success, p95/p99 latency, timeouts, and error codes |
| Routing | Selected backend/zone, traffic share, connection drain, and old/new endpoints |
| Detection | Probe results, health transitions, alerts, and detector timeline |
| Capacity | CPU, memory, connection pools, queues, network, and saturation |
| Data replication | Receive/flush/apply lag, log position, quorum, and promotion candidate |
| Data correctness | Markers, sequences, checksums, missing/duplicate records, and invariants |
| Recovery | Actual RTO, actual RPO, backlog drain, and stable recovery window |
| Control actions | Fault ID, failover decision, fencing, routing changes, and cleanup results |

## 12. Designing Fault Injection and Failover Tests

Start each test with an explicit hypothesis, baseline state, and pass criteria. Inject one primary fault per run to isolate cause and effect before combining faults to test interactions.

### 12.1. Core Scenarios

| Scenario | Measurement goal | Key evidence |
|---|---|---|
| Stop one backend | Error window and traffic switchover | Request timeline, backend ID, probes, and routing state |
| Lose primary database | RTO/RPO and ACKed data | Promotion timeline, markers, replica position, and fencing |
| Lose one zone | Impact scope and remaining zone capacity | Per-zone SLIs, traffic share, latency, and saturation |
| Dependency timeout | Partial degradation and retry impact | Attempt/operation states, dependency latency, and circuit breakers |
| Network partition | Split-brain, quorum, and divergent data | Epochs, fencing tokens, write outcomes, and reconciliation |
| Cache/data store restart | Cold starts, backlogs, and correctness | Cache hit/miss, rebuilds, queues, and operation markers |
| Restore from backup | Restore procedure RTO/RPO | Backup point, log replay, restore duration, and checksums |
| Queue consumer stop | Drain time and business state | Queue age, consumer lag, dead-letters, and op completion |
| Failback | Impact of returning old node/region | Replica catch-up, traffic ramp-up, duplicate/missing data |
| Post-failover overload | Post-switchover capacity and stability | Queues, saturation, request errors, and stable window |

### 12.2. Pre-Test Baseline

Before injecting faults:

1. Verify versions, topology, replicas, quorum, and routing config.
2. Check dependency health and business functions.
3. Run representative background load and measure SLI/SLO.
4. Initialize a manifest of known operation IDs/markers and save initial data state.
5. Record queue depth, replica lag, connection pools, and capacity.
6. Confirm dashboards, logs, traces, synthetic probes, and clock sync.
7. Lock guardrails, kill switches, and cleanup conditions.

Never start if baseline is already degraded or unresolved operations linger from an earlier run.

### 12.3. During the Fault

Inject the fault per profile and record timestamps. Collect request/operation outcomes continuously. Do not record only the first failure; track total failed requests, impact duration per segment, and when functions start recovering.

For retries, log attempt IDs and idempotency keys to link multiple attempts to one operation. Hold timed-out requests in unresolved status until reconciled.

### 12.4. Post-Failover

Confirm the new endpoint actively serves traffic, transaction markers survive, single write authority holds, and queues are draining. Continue probing across the defined stabilization window before ending the test and verifying fault removal.

## 13. Example Calculating RTO, RPO, and Error Rate

Suppose a team tests failover on an ordering service. The fault starts at 10:00:00. The first synthetic probe observes order creation failing at 10:00:03. The system confirms the primary unavailable at 10:00:08, starts promotion at 10:00:10, and routing shifts to the standby region at 10:00:18. The first order creation succeeds accurately at 10:00:27. Queues drain and all business checks pass at 10:01:10; the stabilization window finishes at 10:03:10.

Under the business recovery definition, with `t_i = 10:00:03` and `t_r = 10:01:10`:

\[
RTO_{actual} = 67\ seconds
\]

Route switching took only 18 seconds from fault start, yet that is not business RTO. Against a 60-second RTO objective measured from user impact, the test exceeds target by 7 seconds.

Suppose 50,000 logical operations were ACKed before the fault. Post-recovery, the manifest shows 49,998 operations intact, one verified missing operation, and one unresolved operation. The report must record:

- 1 verified lost ACKed operation.
- 1 unresolved operation requiring reconciliation.
- 0 duplicate operations if the oracle confirms zero duplicate records.

If the recovery point timestamp is 09:59:58 and the fault occurred at 10:00:00, time-based RPO is 2 seconds. Still, missing operation counts must be reported separately; a small time RPO does not make lost transactions trivial.

Suppose the impact window saw 12,000 eligible requests, with 480 ending in failure and 11,520 succeeding accurately. The error rate is:

\[
Error\ Rate = \frac{480}{12000} \times 100\% = 4\%
\]

If part of those 480 requests timed out and succeeded on retry, report attempt error rate and logical operation failure rate separately. Never count the same operation multiple times when scoring business outcomes.

## 14. Reporting Impact Severity and Recovery

Reports can follow this structure:

| Metric | Findings to record |
|---|---|
| Fault profile | Fault type, target, duration, and run ID |
| Impact start/end | First impacted timestamp and recovery timestamp per definition |
| Downtime | Duration capability failed to meet SLIs |
| Degradation window | Duration still serving with degraded latency/errors/freshness |
| Request errors | Total eligible requests, failed attempts, and failed logical ops |
| User scope | Affected regions, tenants, endpoints, and client groups |
| Data loss | Missing ACKed transactions, recovery point timestamp, and counts |
| Data correctness | Duplicates, staleness, invariant mismatches, and unresolved ops |
| RTO actual | From user impact to capability recovery per criteria |
| RPO actual | Potential data loss window and actual missing transaction count |
| Stable recovery | Stable SLI window, backlog, and replication lag |
| Evidence | Dashboards, traces, logs, marker manifest, and checksums |

Distinguish **observed**, **derived**, and **estimated**. For example, request timestamps are observed; downtime calculated from two timestamps is derived; impact start in a real incident without probes may be estimated. Note the source and confidence level of each milestone.

## 15. Common Mistakes

- **Using route-change time as RTO:** users may still be unable to complete operations.
- **Using health checks as recovery criteria:** live processes do not prove business accuracy.
- **Counting only HTTP 5xx:** misses DNS/connect timeouts, resets, bad responses, and overly slow completions.
- **Conflating requests with logical operations:** retries skew denominators and failure counts.
- **Treating timeouts as uncommitted transactions:** the server may have persisted data before responses dropped.
- **Treating replica lag as actual RPO:** requires promotion/restore and post-recovery data reconciliation.
- **Comparing only row counts:** identical counts can still hide different missing or duplicate transactions.
- **Ignoring partial outages:** one region or capability may fail while global availability stays high.
- **Stopping probes after the first success:** misses flapping and undrained backlogs.
- **Ignoring background data:** APIs may recover before queues and workflows converge.
- **Dropping unresolved operations:** leads to premature data-loss or success claims.
- **Omitting clock uncertainty:** cross-system timelines between clients, control plane, and databases can appear out of order.
- **Skipping baseline and manifests:** leaves no proof of which transactions were lost or altered.
- **Reporting a single recovery figure:** obscures separate recovery times for function, capacity, and data.

## 16. Procedure for Measuring Outage, Errors, Data Loss, and Recovery

1. **Select capabilities and user journeys:** define functions to protect, user scope, and success conditions.
2. **Lock SLI/SLO and RTO/RPO:** agree on request/operation units, measurement windows, and recovery semantics.
3. **Establish baseline:** measure availability, latency, error rates, queues, replicas, and data state.
4. **Create manifest:** record operation IDs, idempotency keys, transaction markers, and ACKed transaction lists.
5. **Define timeline:** fault start, first impact, detection, mitigation, first success, recovery, and stable window.
6. **Inject fault:** execute a scenario with clear scope, duration, and guardrails.
7. **Collect outcomes continuously:** request outcomes, attempts, operation states, backends, telemetry, and control actions.
8. **Verify recovery:** probe user journeys, latency, error rates, capacity, and queue draining.
9. **Reconcile data:** check ACKed transactions, missing/duplicates, versions, checksums, and invariants.
10. **Compute actual RTO/RPO:** use verified milestones and recovery points; report affected operation counts too.
11. **Verify stability and cleanup:** remove faults, verify routing/replicas, continue probing across the set window.
12. **Report:** retain evidence, error margins, assumptions, limitations, and remediation actions.

General flow:

```mermaid
flowchart TD
    A[Select user journeys and SLI/SLO] --> B[Lock RTO/RPO and success criteria]
    B --> C[Baseline and transaction manifest]
    C --> D[Inject controlled fault]
    D --> E[Measure impact, errors, and timeline]
    E --> F[Failover/restore and user recovery]
    F --> G[Reconcile transactions and data]
    G --> H[Calculate actual RTO/RPO]
    H --> I[Stable window, cleanup, and report]
```

## 17. Completion Criteria and Evidence to Retain

A test is auditable when the report includes:

- Capabilities, user journeys, user scope, and success conditions.
- SLI/SLO, target RTO/RPO, and downtime definitions.
- Fault profile, run ID, target, timing, and stop conditions.
- Sourced timeline for first impact, detection, mitigation, first success, recovery, and stable recovery.
- Total eligible requests, attempts, logical operations, failures, pending, and unresolved counts.
- Impact breakdown by endpoint, region, tenant, and client group.
- Manifest of ACKed transactions, transaction markers, sequences, and recovery point.
- Lost, duplicate, mismatched, and unresolved transaction counts post-failover/restore.
- Actual RTO, actual RPO, error rate, and backlog drain duration.
- Logs, metrics, traces, probe results, checksums, and oracle data sources.
- Clock sources, timestamp uncertainty, assumptions, and telemetry limits.
- Cleanup outcomes and confirmation that no faults or half-finished transitions remain.

Conclusions must state explicitly which targets passed, which failed, and which evidence backs them. If only route updates were measured without user-facing success, business RTO cannot be claimed passed. If ACKed transactions were not reconciled post-restore, actual RPO cannot be concluded. If unresolved operations remain, preserve that status clearly and continue reconciliation.

Measuring actual outages, errors, data loss, and recovery time turns a failover exercise into concrete proof of service availability and data preservation. By accurately bounding impact windows, separating requests from logical operations, reconciling confirmed transactions, and confirming post-recovery stability, the team can evaluate RTO/RPO from real user and data outcomes rather than infrastructure state alone.