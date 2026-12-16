# Complete Failure, Partial Failure, and Slow Components

## Lesson Objectives

In distributed systems, a component may stop operating completely, fail only for a subset of requests, or still respond but abnormally slowly. These three situations create different handling behaviors and risks. If every failure is treated as "service down," the testing team may miss silent errors, cascading failures, late-completing transactions, or inconsistent data.

After this lesson, you will be able to:

- Distinguish complete failure, partial failure, and slow components.
- Recognize common failure models such as crash, omission, network partition, timing, and incorrect results.
- Explain why a component that is still "alive" can make a system unreliable.
- Design fault injection scenarios to test detection, isolation, fallback, retry, and failover.
- Select appropriate SLIs/SLOs and data evidence to confirm safe system recovery.

## 1. What is a failure model?

A **failure model** describes how a component can deviate from the behavior expected by other components. It helps the testing team identify which incident types to simulate, which symptoms to observe, and which system responses to prove.

Three concepts should be distinguished:

- **Fault (triggering cause/root defect):** a cause capable of triggering deviation, such as power loss, software bug, misconfiguration, or network segmentation.
- **Error (erroneous state):** an internal state that is no longer correct, such as a wrong counter, in-memory data differing from persistent data, or a stuck queue.
- **Failure (functional breakdown):** observable behavior failing to meet the contract, such as failed requests, incorrect responses, or completing too late.

A fault can create an internal error without causing the user to see a failure yet. Conversely, a failure can emerge after a chain of faults and errors. Reliability testing must observe both the injected cause and consequences at service and business boundaries.

## 2. Complete failure

Complete failure occurs when a function or entire service cannot complete any valid operations within the scope under evaluation. For example, all instances of the order write API cannot accept connections, or every write request fails because the primary database is unreachable.

### 2.1. Common manifestations

- Process stops, container exits, or instance no longer accepts requests.
- Connections are refused, DNS fails to resolve, or service port does not respond.
- All replicas of a function are unavailable.
- An essential component such as authentication, database, or routing service stops, preventing the business flow from continuing.
- Health checks may clearly report failure; however, a health check is only valuable if it checks the actual functionality users need.

### 2.2. Crash and fail-stop models

**Crash failure** is the case where a process or server stops executing and does not continue processing. Upon restart, it may operate again, but in-memory state is lost or must be recovered.

**Fail-stop** is an idealized model in which a component stops and the remaining components can reliably detect that stop. In real systems, distinguishing a crashed machine from a network-isolated machine is harder: receiving no response does not prove the process is dead.

Therefore, during testing, record the time the component stopped, the time the system detected it, and the time functionality actually recovered. Do not equate process restart time with the time business operations returned to normal.

### 2.3. Risks and expected behavior

Complete failures can cause direct disruption, yet are sometimes easier to detect than partial failures. The system should have deterministic behavior:

- Return clear errors within time limits instead of holding requests indefinitely.
- Fail over to a replica or standby zone when failover is designed and data qualifies.
- Reject controllably if safe processing is impossible, rather than confirming false success.
- Retain or enqueue work into durable queues if the business contract permits.
- When the component returns, restore state, drain backlogs, and reconcile in-flight transactions.

Not every function should have a fallback. For example, a catalog read service may return stale cached data within allowed bounds; a payment recording service should not fabricate success when unable to confirm the transaction.

## 3. Partial failure

Partial failure occurs when only part of the components, requests, data, zones, or functions fail while others continue working. This is common in distributed systems and often harder to recognize than complete failure.

Examples:

- One out of five replicas fails while the remaining replicas still process requests.
- Read API works while write API fails.
- Only users in one geographic region experience timeouts.
- 2% of requests to a dependent service fail due to an unstable connection pool.
- Order service writes successfully, but synchronization events to inventory are lost or arrive late.
- One tenant hits resource limits while other tenants continue operating normally.

### 3.1. Why are partial failures easily missed?

Aggregate metrics can mask localized failures. If 99% of requests succeed, system-wide dashboards may look healthy even while one user group or critical business flow fails completely.

To identify them, segment telemetry by:

- Region, cluster, instance, replica, or availability zone.
- Endpoint, operation type, dependency, and application version.
- Tenant, user group, or request source where permitted and appropriate.
- Business outcome, error code, timeout, and latency.

At the same time, compare request volumes across segments. A high error rate in a segment with only a few requests may warrant different investigation from a small error rate affecting millions of transactions.

### 3.2. Omission failure: dropped send or receive

Omission failure occurs when an expected message or operation is not sent, not received, or not processed.

- **Send omission:** a component fails to send a message, e.g., a producer fails to push an event to the broker.
- **Receive omission:** a message arrives, but the consumer fails to receive or process it, e.g., a worker is stuck or loses partition read permissions.

Symptoms may include input event count exceeding completed count, growing backlog, sequence gaps, or a transaction not appearing at the target system. Simply measuring HTTP request success can miss this failure if the API acknowledges before the event is durably persisted.

### 3.3. Network partition

A network partition is a condition where some components cannot exchange messages with one another even though each component is still running. For example, two data regions can no longer communicate; each region may observe a different state regarding the other.

Key risks include:

- One side assumes the other is dead and continues accepting writes, creating split-brain risk.
- Replicas do not receive updates, leading to data divergence or stale reads.
- Systems waiting for quorum cannot reach commit conditions.
- Retries and timeouts increase load while connectivity has not recovered.

Design must define write authority in each state, quorum rules, fencing/leases if applicable, and synchronization upon network restoration. Test scenarios must verify that only one side holds valid write authority when architecture requires a single-writer, and that data is reconciled after the partition ends.

### 3.4. Incorrect result or Byzantine failures

A component may still respond while returning incorrect, inconsistent, or varying data across calls. In distributed models, **Byzantine failure** describes arbitrary or conflicting behavior by a component, rather than simply stopping or omitting messages.

In ordinary application testing, more realistic cases include:

- A service returns HTTP 200 but the payload is wrong or missing required fields.
- One replica returns an old value while another returns a new value.
- System clock drift causes event ordering to be misinterpreted.
- Data is corrupted or a record is altered outside business rules.

One should not assume by default that a system can tolerate arbitrary Byzantine failures unless the architecture is designed for that model. Within application testing scope, identify types of incorrect data that can occur and verify validation checks, reconciliation, discrepancy detection, and isolation procedures.

## 4. Slow component

A slow component remains operational and may return correct results, yet processing time exceeds the threshold acceptable to the caller or business. This is a timing/performance failure mode. It is often dangerous because the system appears alive while resources and queues gradually deplete.

### 4.1. Common origins

- CPU or I/O overload, prolonged garbage collection, or memory shortage.
- Lock contention, missing-index queries, or transactions holding resources too long.
- Increased network latency, packet loss, or flaky connections.
- A dependent service responding slowly or having low throughput limits.
- Queues growing faster than worker processing speed.
- Certain requests having large payloads or particularly resource-intensive code paths.

### 4.2. Why can slowness turn into complete failure?

Suppose an API has a 2-second timeout and a dependency normally responds in 100 ms. When dependency latency increases to 5 seconds:

1. The caller's request times out after 2 seconds.
2. Server-side work may still keep running for the remaining 3 seconds.
3. The caller retries because it does not know whether the first operation completed.
4. Connections and workers are held longer, increasing concurrent requests.
5. Queues fill up, new requests are rejected, and the service can shift from slow to unavailable.

This is a pathway to **cascading failure**. Timeouts do not automatically cancel server-side work; cancellation mechanisms or operation status checks are needed to avoid unnecessary continued processing.

### 4.3. Tail latency and slow requests

Average latency can hide a group of very slow requests. Track p50, p95, p99, and latency distributions per endpoint/dependency. For instance, p50 remaining at 100 ms while p99 rises to 8 seconds means a small group of requests is severely impacted.

For asynchronous tasks, measure separately:

- Queue wait time before a worker begins processing.
- Worker execution time.
- Age of the oldest message in the queue.
- Time from ingestion to business completion.

Measuring only worker execution time misses wait time that can dominate the experience.

## 5. Comparing the three manifestation groups

| Criterion | Complete failure | Partial failure | Slow component |
|---|---|---|---|
| Manifestation | Unable to complete function within measured scope | Some requests, zones, or functions fail | Still responds but exceeds time threshold |
| Scope | Potentially entire service or entire function | Subset of replicas, tenants, zones, or requests | Potentially just one dependency or request group |
| Signs | Connection failures, crash, all probes fail | Segmented error rates, missing or divergent data | Rising p95/p99, growing queues and resource hold time |
| Prominent risk | Service outage | Failures masked by aggregate metrics, split-brain, or divergent data | Retry amplification, pool exhaustion, and cascading failures |
| Protections | Failover, controlled rejection, recovery | Segmentation, fault isolation, quorum, and reconciliation | Timeouts, deadlines, concurrency limits, and backpressure |
| Key evidence | Unavailable duration and recovery timestamp | Segmented errors, missing/divergent data | Latency percentiles, queue depth, throughput, and timeouts |

The three groups are not mutually exclusive. A slow dependency can cause partial failures first, then render the entire API unavailable. During incident analysis, explicitly document the initiating cause, direct manifestation, and secondary consequences.

## 6. Fault detection and isolation mechanisms

### 6.1. Timeouts and deadlines

A timeout limits the wait time of a single operation. A deadline is the final point in time by which the entire journey is allowed to complete. When calling multiple dependencies sequentially or in parallel, remaining time budgets must be propagated downstream so one dependency cannot consume all of the caller's time.

Timeouts that are too long hold resources and spread failures; timeouts that are too short can drop valid requests. Thresholds must be based on latency distributions, business requirements, and recovery capability.

### 6.2. Bounded retries

Retries are useful for transient errors, but unbounded retries can worsen an overloaded dependency. A safe policy usually includes:

- Maximum attempt count and overall deadline.
- Exponential backoff and jitter to avoid many clients retrying simultaneously.
- Retrying only recoverable errors and operations safe to repeat.
- Idempotency keys or deduplication mechanisms for write operations.
- Request-level or service-level retry budgets to cap additional load.

In particular, when a client times out while the server may have committed, retries must check prior outcomes using an idempotency key or operation ID before re-executing.

### 6.3. Circuit breakers and bulkheads

A **circuit breaker** temporarily stops calling a dependency when error rate or timeout rate exceeds a threshold, then retries controllably in the half-open state. It prevents callers from continuing to spend resources on a failing dependency.

A **bulkhead** partitions connection pools, workers, or concurrency limits by dependency/workflow. When one dependency is slow, it is not permitted to exhaust resources belonging to other functions.

Both mechanisms must be tested across all three states: normal, open/blocking calls, and recovery. Verify state transition thresholds, open duration, half-open probe request count, and circuit closing after the dependency stabilizes.

### 6.4. Backpressure and fallback

Backpressure slows down or rejects incoming work when the system cannot process as fast as it ingests. Queues need bounded capacity, rejection policies, and backlog observability.

Fallback may be cached data, latest available data, or an alternative function. Fallback must clearly reflect data freshness and limits. Do not use stale data for operations where the business requires the latest state, and do not fabricate success confirmation for uncommitted write operations.

## 7. Designing fault injection by failure model

Fault injection introduces an intentional fault into a controlled test environment. Each scenario must specify hypothesis, scope, background load, duration, metrics, stop conditions, and recovery procedure. Examples:

| Model | Simulation method | Observations | Suggested pass criteria |
|---|---|---|---|
| Complete crash | Stop an instance or a worker | Detection time, request errors, failover capability | Function recovers within RTO, no false success confirmation |
| Omission | Drop a percentage of messages or pause consumer | Sent/received/completed event counts, backlog, missing sequences | Missing messages detected; reprocessing neither loses nor duplicates |
| Network partition | Block connectivity between two zones or replicas in test environment | Quorum, write authority, latency, replica state | No split-brain; data converges or has reconciliation process |
| Partial failure | Cause one replica or request group to fail | Error rate by zone/instance/endpoint | Failure isolated; healthy portion continues serving within limits |
| Slow dependency | Add latency and jitter to dependency | p95/p99, timeouts, pools, retries, queue depth | Deadlines and backpressure take effect; no overload amplification |
| Invalid payload | Return missing fields or invalid values | Validation errors, rejected data, alerts | Invalid data not persisted; errors detected and traced |

Do not run fault injection in production without an approved process, scope limits, and emergency stop mechanisms. Before starting, clearly identify test targets, maximum load levels, test data, owners, and recovery steps.

### 7.1. Example: slow dependency response

Suppose the order service calls the inventory check service. Design the test as follows:

1. Run representative background load and record baseline for p50/p95/p99, throughput, timeouts, and queue depth.
2. Increase dependency latency in steps, e.g., 300 ms, 1 second, and 3 seconds; keep a small error rate if testing mixed errors.
3. Observe timeouts, deadlines, retries, circuit breakers, connection pools, and busy workers.
4. Check that flows not depending on inventory continue operating, if architecture supports isolation.
5. Remove the fault and track backlog drain rate, latency returning to baseline, and order states.
6. Reconcile timed-out operations to detect duplicate orders, missing orders, or wrong confirmations.

Pass criteria are not merely that the API responds again. The system must keep resource bounds, avoid creating a retry storm, avoid recording wrong inventory states, and recover within agreed SLO/RTO limits.

## 8. Metrics and evidence to collect

No single metric adequately describes a failure model. Combine the following groups:

| Measurement group | Metrics or evidence | Purpose |
|---|---|---|
| Availability | Probe success rate, valid request success rate, unavailable duration | Determine whether functionality can be served |
| Latency | p50/p95/p99, timeout rate, deadline exceeded | Identify slow components and tail latency |
| Capacity | Throughput, concurrent requests, pool utilization, queue depth | Detect bottlenecks and resource exhaustion |
| Dependency | Error rate by dependency, connection time, circuit breaker state | Pinpoint the impacting component |
| Messaging | Sent/received/acked message counts, backlog age, dead-letter count, sequence gaps | Detect omissions and delayed processing |
| Data correctness | Missing/duplicate record counts, idempotency conflicts, checksums, reconciliation results | Verify data is not corrupted |
| Recovery | Detection/recovery timestamps, RTO, RPO, backlog drain time | Prove recovery capability |

For each measurement, store synchronized timestamps, application version, zone/instance, and request correlation ID or operation ID. This links a dependency fault to final business flow outcomes.

### 8.1. Relationship to SLI/SLO

An availability SLI must define success functionally. For request-based SLIs, define valid requests and explicitly handle 429s, timeouts, retries, and late-committed operations. For time-based SLIs, probes must verify representative journeys rather than merely checking process liveness.

Latency and correctness/consistency SLIs should be added. A request returning 2xx slower than the deadline or returning wrong data should not count as full success. SLO targets must derive from business requirements; thresholds in test examples do not automatically become production commitments.

### 8.2. Post-incident RTO and RPO

- **RTO (Recovery Time Objective):** the maximum time the business accepts for functionality to be restored.
- **RPO (Recovery Point Objective):** the maximum data time window that can be lost, measured by recoverable data point.

Measure RTO from the agreed incident start milestone until end-to-end transactions operate stably. Measure RPO by the last timestamp or sequence completely and validly recovered compared against a reference point. After a crash, omission, or partition, reconcile confirmed transactions, backlogs, missing/duplicate records, and state across replicas.

## 9. Failure analysis workflow

When a test detects a failure, analyze in this sequence:

1. **Determine scope:** affected functions, endpoints, zones, tenants, and request groups.
2. **Classify manifestation:** complete failure, partial failure, slow response, message omission, or incorrect result.
3. **Find initiating fault:** crash, network partition, overload, configuration, data, or dependency.
4. **Trace propagation chain:** which internal errors appeared and which failures reached callers/users?
5. **Inspect protection mechanisms:** timeouts, retries, circuit breakers, bulkheads, backpressure, fallbacks, and failover.
6. **Evaluate data:** which operations committed, which have indeterminate results, is any data lost or duplicated?
7. **Measure recovery:** detection time, functional recovery, backlog drain, RTO, and RPO.
8. **Record evidence and residual risk:** metrics, logs, traces, operation IDs, reconciliation results, and corrective actions.

Recording template:

```text
Function and scope:
Failure model: complete | partial | slow | omission | partition | incorrect result
Injected fault or suspected cause:
Observed symptoms:
Percentage of affected requests:
p95/p99 latency and queue depth:
Timeout/retry/circuit breaker/fallback behavior:
Data impact and reconciliation results:
Detection time:
Recovery time / RTO:
Recovery data point / RPO:
Pass or fail criteria:
Residual risk and next actions:
```

## 10. Common mistakes

- **Testing only crashes:** missing partial failures and components that stay running while responding slowly.
- **Looking only at overall metrics:** hiding a failing zone, tenant, or replica.
- **Treating timeout as proof the operation did not execute:** the server may have committed before the caller timed out.
- **Retrying all errors:** amplifying overload and creating duplicate operations.
- **Checking only health checks:** failing to detect broken business logic or dependencies.
- **Verifying only failover region switchover:** ignoring split-brain, backlogs, and unconverged data.
- **Ending the test right when the dependency recovers:** missing backlog drain time and residual errors.
- **Equating RTO with process startup time:** skipping end-to-end transaction and data checks.

## 11. Completion checklist

- [ ] Distinguished complete failure, partial failure, and slow components.
- [ ] Identified crash, omission, network partition, and incorrect results appropriate to the architecture.
- [ ] Described impact scope by function, zone, replica, and request type.
- [ ] Tested timeouts, deadlines, bounded retries, and idempotency.
- [ ] Verified circuit breakers, bulkheads, backpressure, or fallbacks where applicable.
- [ ] Monitored latency percentiles, throughput, queue depth, and per-dependency errors.
- [ ] Reconciled data and messages after fault removal.
- [ ] Measured detection time, recovery, RTO, and RPO against clear milestones.
- [ ] Stored sufficient logs, metrics, traces, timestamps, and correlation IDs for retesting.

Complete failures are usually obvious, partial failures are easily hidden in aggregate numbers, and slow components can silently consume resources and trigger cascading failures. Properly distinguishing the three models helps the team select appropriate tests and protections while proving the system recovers without losing or duplicating data.
