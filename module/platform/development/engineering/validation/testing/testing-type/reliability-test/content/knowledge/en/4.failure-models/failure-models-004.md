# Fail-Stop, Fail-Slow, and Returning Invalid Data

## Objectives

A component in a distributed system can fail in multiple ways. Some components stop completely and process no further requests; some continue responding but abnormally slowly; some return wrong, stale, incomplete, or inconsistent data even though the status code reports success. If testing only checks whether a process is running or an endpoint returns HTTP 200, many critical failure modes will be missed.

The three behavior groups to distinguish in this lesson are:

- **Fail-stop:** a component stops operating and stops producing further results. In an idealized model, that stop can be detected reliably.
- **Fail-slow:** a component remains partially operational, but latency, throughput, or stability degrades sharply; it may be slow only for certain requests, times, or zones.
- **Returning invalid data:** a component still responds, but the content or semantics of the result are wrong, incomplete, stale, corrupted, or violate business invariants.

This lesson belongs to the **Failure Models** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The goal is to recognize these failure types, predict their impact on requests, tasks, and user journeys, and design tests that verify detection, isolation, recovery, and data preservation.

## 1. Why model failure behaviors?

When a dependent service experiences an issue, the calling application typically observes only a limited set of signals: responses, connection errors, wait times, returned data, and connection states. These signals do not always reveal the true cause.

For example, when a request receives no response, several situations can occur:

- The target process has stopped.
- The process is still running but hung on a thread.
- The network is partitioned, packets are dropped, or the link is congested.
- The service finished processing, but the response was lost on the return path.
- The service is overloaded, so the response arrives after the deadline.
- The service returns a successful response, but data comes from an out-of-sync replica.

These cases require different reactions. Retries may help when an instance is temporarily unavailable, but can worsen overload if the service is fail-slow. A successful response should not be accepted if data violates invariants. A node suspected of stopping is not necessarily dead; it may merely be network-isolated.

A failure model helps the testing team answer four questions:

1. How can a component manifest failure?
2. Which signals allow dependent systems to observe and classify the failure?
3. Is the expected behavior retry, reroute, fallback, controlled rejection, isolation, or reconciliation?
4. What evidence proves users and data are protected?

Not every system must tolerate every failure mode. Fault-tolerance scope must be determined based on journey criticality, architecture, cost, and SLI/SLO targets.

## 2. Fail-stop: component stops operating

### Concept

Fail-stop describes behavior where a component halts execution and stops sending messages or producing results. In an idealized model, other components can reliably recognize that the component has stopped.

Examples:

- A worker process is terminated and does not restart.
- An instance is stopped by the hypervisor or container runtime.
- A storage node loses power.
- A process crashes before completing an in-flight request.

In practice, detecting fail-stop is usually imperfect. A client receiving no response cannot conclude on its own that the target process has stopped, because the same symptom can result from a slow network or network partition. Therefore, real systems use timeouts, heartbeats, health checks, and monitoring to infer that a node may no longer be serving.

### Observable behavior

| Signal | Possible manifestation | What to verify |
|---|---|---|
| Connection | Connection refused, reset, or closed socket | Did the component stop or did the endpoint change? |
| In-flight request | Timeout or dropped connection | Was the transaction processed on the target side? |
| Health check | No response received | Is the probe affected by network or load? |
| Heartbeat | Consecutive missed heartbeats | Is the detection threshold appropriate and does it trigger false failovers? |
| Queue | Consumer disappears, backlog grows | Are unprocessed messages safely redelivered? |

Do not assume that a timed-out request means the operation did not happen. For example, a payment service may have recorded the transaction, but the response was lost when the process stopped. If the client resends with a new request lacking idempotency, the system may charge twice.

### Key risks

- Loss of availability if no replacement instance exists.
- In-flight requests are interrupted and outcomes become uncertain.
- Messages are left incomplete or reprocessed after worker restart.
- Failover is too slow, breaching SLO.
- False failover when a node is only temporarily unreachable.
- Two nodes both assume write authority if role transition lacks fencing or ownership checks.

### Expected behavior

Depending on business requirements, the system can:

- Detect the failure within a defined time bound.
- Stop routing new requests to the node marked unhealthy.
- Shift traffic to standby instances or zones.
- Requeue unfinished work according to delivery semantics.
- Use idempotency keys to avoid duplicate effects when requests are resent.
- Return a handleable error or a pending-verification status if the transaction outcome is uncertain.
- Record the failover event and re-check state after the node recovers.

A passing health check after a node restarts is not sufficient to conclude the system has recovered. Write authority, dependency connections, backlogs, transaction states, and business journeys must be verified.

## 3. Fail-stop, crash-stop, and uncertain fault detection

In some literature, fail-stop and crash-stop are used closely together, yet when writing requirements, assumptions must be stated explicitly.

- **Crash-stop:** the process stops and never resumes within the model under consideration.
- **Crash-recovery:** the process can stop and then restart, potentially retaining or losing in-memory state.
- **Fail-stop:** an idealized model in which stopping can be reliably detected by other components.

Production systems are usually closer to crash-recovery: processes can restart, containers are replaced, or nodes return after an incident. In-memory state may be lost, while data committed to disk or other systems remains.

In asynchronous network environments, there is no guaranteed upper bound on message latency. Thus, a timeout only indicates "no response received within the allowed time," not proof that a node is dead. This is why failure detectors often produce a suspect state before deciding to evict a node from a cluster.

### Example of false detection

Suppose node A is processing requests during a garbage collection pause. Node B misses heartbeats for 5 seconds and marks A unhealthy. A resumes running after the pause and still believes it is leader. If B has been elected new leader without a fencing mechanism, both A and B can write data concurrently.

Test scenarios must verify:

- Are failure detection timeouts suited to the system's latency characteristics?
- Is a suspected node stripped of write authority?
- Does the new leader hold a new epoch, lease, or fencing token?
- Is the old node rejected from writing when it returns?
- Does the system reconcile data and detect split-brain?

Do not set timeouts overly short solely for fast failover. Overly short timeouts can increase false positives; overly long timeouts increase outage duration. Evaluate based on SLO and actual latency distributions.

## 4. Fail-slow: component still runs but degrades

### Concept

Fail-slow is a failure mode in which a component continues operating yet fails to meet expected performance or stability. It may be much slower, process only part of requests, or exhibit volatile latency.

This failure mode is hard to detect because simple health checks can still return success. A node may report healthy while p99 latency multiplies manyfold, queue wait times lengthen, or a group of requests hangs.

Examples:

- A database still answers queries, but query time rises from a few milliseconds to tens of seconds.
- An external service responds slowly, exhausting the application's thread pool.
- A storage node has a degraded disk, making some reads very slow.
- Frequent garbage collection pauses occur.
- Network packet loss forces requests to retransmit repeatedly.
- Workers still accept tasks, but process them slower than enqueue rate.
- One service zone is congested while other zones behave normally.

### Forms of fail-slow

| Form | Examples | Detection metrics |
|---|---|---|
| Increased latency | Slow query or API | p50, p95, p99, timeout rate |
| Reduced throughput | Workers process fewer tasks | Good events/second, queue drain rate |
| Partial degradation | One partition or tenant is slow | SLIs segmented by zone, shard, or transaction type |
| Volatility | Sometimes fast, sometimes very slow | Histograms, tail latency, windowed variance |
| Resource bottleneck | Exhausted connection pool or threads | Pool saturation, queue wait, active threads |
| Cascading slow dependency | One slow API ties up callers' workers | Dependency latency, timeouts, retry rate, concurrency |
| Cumulative degradation | Memory or backlog grows over time | Memory trend, connection count, backlog age |

### Why fail-slow can be more dangerous than a clean stop

A component that stops completely usually generates clear signals such as connection refused or process exit. A slow component can keep accepting more work, holding resources, and forcing other requests to wait.

If clients have long timeouts and unbounded concurrency, waiting requests can pile up. When timeouts occur, clients retry; old requests may still be running on the server. Effective load increases, slowing the service down further. This feedback loop can turn localized degradation into a widespread outage.

### Expected behavior

- Configure per-dependency timeouts and overall journey deadlines.
- Bound concurrency and waiting request counts.
- Use bulkheads to isolate pools or resources across different dependencies.
- Use bounded retries with backoff and jitter; retry only safe operations.
- Use circuit breakers or admission control when a dependency persistently breaches thresholds.
- Shed load or fail fast controllably when approaching capacity exhaustion.
- Maintain minimal functionality or fallback when business rules permit.
- Detect recovery via latency, error rate, throughput, and backlog—not only health checks.

Retrying is not always right. If a dependency is overloaded, immediate retries can increase request counts and prolong the incident. Test timeouts, slow responses that eventually succeed, and responses slower than the caller's deadline.

## 5. Returning invalid data: responses arrive but results are wrong

### Concept

In this failure group, the component still returns responses, yet content fails to satisfy the contract or business invariants. HTTP 200, gRPC OK, or a message success status does not guarantee correct data.

Common forms:

- **Malformed:** improperly formatted data, unparseable, or missing required fields.
- **Incomplete:** result contains only part of required data without indicating partial status.
- **Stale:** data is older than permitted, e.g., reading from a lagging replica.
- **Incorrect:** wrong values, miscalculations, or referencing the wrong record.
- **Inconsistent:** fields or data sources contradict each other.
- **Out of order:** events or data versions arrive in the wrong order.
- **Duplicate:** a business side effect is applied multiple times.
- **Mis-scoped:** data belongs to another tenant, account, or entity.
- **Corrupted:** data is damaged in storage, transit, or processing.
- **Semantically invalid:** structurally valid yet violates business rules.

For example, an API returns an order with status PAID without a payment reference; a dashboard reads a stale replica and displays out-of-stock; a consumer processes the same event twice and deducts inventory twice. These responses may be completely valid syntactically yet wrong business-wise.

### Distinguishing syntax errors from semantic errors

| Check | Question | Example |
|---|---|---|
| Schema | Does data match the structure? | `order_id` field is missing |
| Type/range | Are types and value ranges valid? | Negative inventory quantity outside rules |
| Referential integrity | Do references point to existing, right records? | Payment references a nonexistent order |
| Business invariant | Are business relationships preserved? | Order is PAID but transaction total mismatches |
| Freshness | Is data sufficiently fresh? | Replica lag exceeds threshold |
| Ordering/version | Is event version or order valid? | Older event overwrites newer state |
| Authorization scope | Does data belong to the right user/tenant? | Response returns another tenant's data |

Schema validation catches only part of the issues. A valid JSON payload can still contain a wrong amount or an impossible business state. Therefore, tests must verify both data contracts and business invariants.

### Expected behavior

Depending on risk level, the system can:

- Reject responses failing schema or minimum conditions.
- Verify versions, checksums, sequence numbers, or signatures when appropriate.
- Check consistency across fields and data sources.
- Isolate suspicious messages or records into quarantine/dead-letter queues.
- Prevent older events from overwriting newer state.
- Place transactions into a pending-verification state rather than declaring success.
- Perform reconciliation to find and repair discrepancies under a controlled process.
- Record source, version, trace, and rejection reason for traceability.

Do not automatically replace invalid data with a default value if doing so can hide discrepancies or cause wrong business decisions. Fallback is safe only when governed by explicit business rules.

## 6. Comparing the three failure behavior groups

| Attribute | Fail-stop | Fail-slow | Invalid data |
|---|---|---|---|
| Does component still respond? | Usually no | Yes, but slowly or erratically | Yes |
| Primary signals | Connection loss, process exit, lost heartbeats | Latency, timeouts, throughput, backlog | Schema, invariants, versions, reconciliation |
| Prominent risks | Loss of availability, uncertain request outcomes | Resource exhaustion, retry storms, cascading failures | Wrong data accepted and propagated |
| Detection mechanisms | Health checks, heartbeats, timeouts, node monitoring | Histograms, deadlines, saturation, backlog | Validation, consistency checks, reconciliation |
| Common reactions | Failover, restart, queue redelivery | Timeouts, bulkheads, rate limits, circuit breakers | Reject, quarantine, version checks, repair |
| Key evidence | Stop/switchover timeline, continued transactions | Latency/throughput SLIs, recovery time | Data and invariant check results |

An incident can combine multiple groups. For example, a fail-slow database causes client timeouts; clients retry, some writes succeed while responses are lost; consumers process duplicate messages and produce invalid data. When designing tests, start with a single fault to understand responses, then test likely combinations.

## 7. Designing failure models from business risk

Do not choose fault injection merely because a tool can generate a particular error. Start from the journey and determine what happens if a component stops working, slows down, or returns wrong results.

For each critical journey:

1. List components on the path: gateway, application, database, cache, queue, worker, external services.
2. Identify each component's role: read, write, authentication, orchestration, storage, or notification.
3. Document possible failure behaviors: stop, slow, disconnect, wrong response, stale data, duplicate or out-of-order messages.
4. Determine business consequences: incomplete request, stuck task, duplicate transaction, lost data, or uncertain state.
5. Define expected reactions and acceptable bounds.
6. Select SLIs, logs, traces, and reconciliations to prove outcomes.

### Sample failure model matrix

| Component | Failure type | Possible impact | Behavior to verify |
|---|---|---|---|
| API instance | Fail-stop | In-flight requests interrupted | Traffic shifts to healthy instances; in-flight writes can query status |
| Database | Fail-stop | Cannot read/write | Failover or controlled rejection; no false commit confirmation |
| Database | Fail-slow | Slow queries, exhausted pool | Deadlines, concurrency limits, and backpressure work |
| Cache | Stale data | Returns wrong inventory state | TTL/version or authoritative source check |
| Message broker | Fail-slow | Queue lag and overdue tasks | Backlog age alerted; controlled worker recovery |
| Consumer | Fail-stop after write | Message is redelivered | Idempotent processing, no repeated business side effects |
| Payment service | Slow or lost response | Transaction outcome uncertain | Look up status by idempotency key before resending |
| Profile service | Returns wrong tenant data | Data leakage or misprocessing | Authorization scope check, rejection, and audit logging |

The matrix must reflect actual architecture and criticality. Not every component can fail over; some external dependencies only support retries or pending verification flows. State assumptions explicitly so test executors do not improvise interpretations.

## 8. Translating failure models into test scenarios

A good test case must include preconditions, fault injection method, expected behavior, stop criteria, and evidence. The following structure can be used:

~~~text
ID: REL-FAIL-01
Objective: Verify API keeps serving when one instance stops.
Preconditions: At least two instances, health checks, and telemetry are active.
Fault: Stop one instance under representative load.
Expectations:
  - Instance is removed from the pool within defined detection limits.
  - New requests are handled by healthy instances.
  - In-flight write requests have deterministic outcomes or queryable status.
  - No duplicate transactions occur.
Measurements: success ratio, p95/p99, error rate, failover duration.
Evidence: timeline, health events, traces, and transaction reconciliation.
Recovery: Restart instance and confirm safe rejoin to pool.
~~~

### Scenario A: worker fail-stop

**Objective:** verify work is neither lost nor produces duplicate side effects when a worker stops abruptly.

- Create a set of tasks with unique IDs and record initial counts and states.
- Start processing and stop a worker at an observable point, such as after receiving a message or after writing business results.
- Observe queue redelivery, lease/visibility timeout, and task states.
- Start a replacement worker.
- Reconcile completed, failed, and pending task counts against actual business side effects.

**Pass when:** all tasks have traceable final or pending states; tasks are safely redelivered; no duplicate business side effects exist; recovery time stays within target.

**Note:** stopping a worker at different points can produce different outcomes. Test at least before write, after write but before ACK, and after ACK if the protocol allows.

### Scenario B: dependency fail-slow

**Objective:** verify timeouts, concurrency limits, and retries protect the journey when a dependency responds slowly.

- Measure baseline when the dependency behaves normally.
- Add controlled latency for a percentage or group of requests.
- Gradually increase slowness while maintaining representative load.
- Observe latency, timeouts, waiting requests, thread/connection pools, and retries.
- Remove latency and monitor how fast backlog and latency return to normal.

**Pass when:** total time does not breach deadlines beyond allowed bounds; resources do not grow unbounded; retries are bounded; failure is isolated; critical functions continue as required; the system recovers after removing the fault.

### Scenario C: wrong returned data with success status

**Objective:** verify the system does not accept wrong results merely because the status code indicates success.

- Prepare valid responses and a set of erroneous responses: missing fields, wrong types, wrong tenant, old version, bad checksum, or violated business invariants.
- Keep the success status code in some cases to test application-tier validation.
- Send requests or messages through the real flow.
- Check whether responses are rejected, quarantined, or moved to pending verification per rules.
- Reconcile written data and side effects.

**Pass when:** invalid data is not persisted as a valid outcome; the system emits traceable signals; valid data still processes; no valid data is lost or cascading invalid state created.

### Scenario D: post-fault recovery

- Remove the fault or restore the node/dependency.
- Verify health checks, write authority, connection pools, and consumers.
- Check that the backlog drains fast enough to catch up.
- Reconcile requests/tasks processed during the failure window.
- Verify no stale data or stuck states remain beyond thresholds.
- Measure time from fault removal until SLIs return to normal range.

Do not end the test immediately when the fault injection tool reports stopped. Steady-state stability after recovery must be verified.

## 9. Testing timeouts, retries, and deadlines

Fail-stop and fail-slow often produce timeouts on the caller side, yet retry policies must depend on operation type and whether the outcome can be determined.

### Layered timeouts

Multiple timeouts may exist:

- Connection (connect timeout).
- Reading response (read timeout).
- Single dependency call timeout.
- Overall request deadline.
- Task or journey deadline.

Total wait time must not exceed the deadline committed to the caller or business. If each layer sets independent timeouts without propagating remaining deadline, a request may keep running after the caller gave up, consuming resources and creating unneeded side effects.

### Controlled retries

A retry policy must define:

- Retryable error types.
- Maximum retry count.
- Backoff and jitter.
- Remaining deadline before retrying.
- Idempotency conditions.
- Behavior when the previous attempt outcome is unknown.
- Global concurrent retry limits across the system.

Do not retry infinitely and do not retry simultaneously immediately. For write operations, idempotency keys, transaction keys, or equivalent deduplication mechanisms are required. When a response is lost after server commit, the caller must query status using a transaction identifier before creating a new operation.

### Circuit breakers and bulkheads

Circuit breakers can temporarily halt calls to a dependency when error rate or latency crosses thresholds, then allow controlled retries. Bulkheads limit resources that a dependency or request group can consume, preventing one slow component from exhausting the entire pool.

These mechanisms also need testing:

- Does the circuit open when fault conditions occur?
- Does it transition to half-open and close again when the dependency recovers?
- Do rejected requests fail clearly and quickly?
- Does a slow dependency exhaust resources of other dependencies?
- Does it mistakenly throttle traffic of unaffected request groups?

Circuit breaker thresholds must be chosen from operational data and SLO targets. Overly sensitive thresholds can cause open/close flapping; overly loose thresholds slow down detection.

## 10. Testing incorrect, stale, and inconsistent data

Reliability is not just continuing to serve. The system must avoid confirming wrong results and be able to detect, isolate, and repair discrepancies.

### Explicitly written invariants

Examples for an e-commerce system:

- Order total must match the sum of line items, taxes, and fees according to rounding rules.
- Orders in PAID status must have a verified payment reference.
- One idempotency key must not create two orders or two charges.
- Inventory quantity must not be negative unless business rules permit.
- Older version events must not overwrite newer state.
- Returned data must belong to the right tenant and authorized entity.
- A task confirmed as completed must not revert to running without a valid state transition.

Invariants should be verifiable by data or deterministic rules. Avoid vague statements like "data is always accurate."

### Stale data and replica lag

Reading from replicas can return stale yet schema-valid data. Specify:

- Maximum acceptable synchronization lag.
- Which flows require read-your-writes or reading from an authoritative source.
- When replica lag crosses the threshold, will the system wait, route to primary, or return a status indicating data is not yet updated?
- Can data version or timestamp be identified?

Tests should introduce controlled replication lag, perform writes followed by reads across different read paths, and verify behavior matches commitments.

### Out-of-order and duplicate messages

For event-driven systems, messages can arrive duplicated or out of order. Sequence numbers, entity versions, event IDs, idempotent consumers, and stale-version rejection rules can be used.

Tests should replay the same message multiple times, reorder related events, and interrupt consumers between writing and ACKing. Then reconcile business side effects and final states.

### Quarantine and reconciliation

If data is invalid, the system can isolate it instead of continuing propagation. A quarantine workflow must record:

- Data identifier and source.
- Validation failure reason.
- Timestamp and schema version.
- Trace/correlation ID.
- Processing state and repair decision.

Reconciliation compares authoritative sources to detect discrepancies. Repair processes must have an audit trail and must never silently overwrite data. During testing, verify both detection and the ability to restore correct data.

## 11. Linking to SLIs/SLOs and reliability testing

Each failure model must map to one or more observable SLIs. Do not rely solely on an aggregate success rate if it masks an important failure mode.

| Failure model | SLIs to monitor | Example criteria |
|---|---|---|
| Fail-stop | Request/task success, failover duration, availability | Valid request success rate and switchover time meet targets |
| Fail-slow | p95/p99, timeout rate, throughput, queue age, saturation | Latency and backlog stay within limits when dependency is slow |
| Invalid data | Data validation failure, invariant violation, duplicate effect, stale-read age | Wrong data rejected; no duplicate effects |
| Combined failures | Journey success, task completion, recovery time | Critical journeys recover on time and data is reconciled |

**SLI (Service Level Indicator)** is the measured metric. **SLO (Service Level Objective)** is the target set for the metric within a scope and measurement window. When designing tests, explicitly specify:

- Eligible requests, tasks, or journeys.
- Criteria counted as good and bad.
- Thresholds for latency, error rate, or data staleness.
- Measurement window and how unfinished events are handled.
- Fault injection scope and load level.
- Evidence from metrics, logs, traces, and business data.

A short test does not prove a monthly SLO. It proves a hypothesis under a specific configuration, load, and timeframe. Reports must state tested scope and conclusion boundaries.

### RTO/RPO under fail-stop or wrong data

- **RTO (Recovery Time Objective):** target time to restore defined functionality after an incident.
- **RPO (Recovery Point Objective):** maximum data loss acceptable, usually expressed as a data time window.

For fail-stop, measure time from the defined incident milestone until minimal journeys operate again. For wrong data, recovery time may also include detection, isolation, reconciliation, and repair. A service should not be considered recovered if it still returns invalid data.

To verify RPO, record transactions confirmed before the incident and reconcile after recovery. To verify RTO, execute business check transactions after failover or restore; a single health check is insufficient.

## 12. Evidence and pass/fail criteria

A test result can be re-evaluated when sufficient evidence exists:

- Application version, configuration, topology, and test data.
- Exact fault description: type, scope, start/end times, and magnitude.
- Background load, request/task/journey counts, and distribution characteristics.
- Metrics before, during, and after failure: success ratio, p95/p99, throughput, timeouts, backlog, saturation.
- Logs and traces linked to affected requests or tasks.
- Timeline of detection, isolation, failover, and recovery.
- Results of data reconciliation, invariants, and business side effects.
- Deviations, assumptions, and untested conditions.

### Sample pass criteria

A scenario passes when all relevant conditions hold:

1. The system detects or handles the failure mode properly within defined limits.
2. Fallback, failover, retry, or rejection behavior matches requirements.
3. Requests, tasks, and journeys reach clear terminal states; no lost or duplicated business side effects.
4. Latency, error rates, and backlogs do not exceed approved thresholds beyond allowed bounds.
5. Invalid data is rejected or isolated; valid data is preserved.
6. After fault removal, the system returns to a steady state within target time.
7. Evidence is sufficient for traceability and test repeatability.

If a condition is not measured or lacks evidence, the corresponding outcome must be marked unverified rather than assumed passing.

## 13. Safety principles during fault injection

Fault injection can affect users or corrupt data if executed without control. Before testing:

- Choose an environment and scope appropriate to the goal.
- Use identifiable and reconcilable test data.
- Define impact limits, stop thresholds, and operational owners.
- Have tested fault removal and recovery procedures ready.
- Monitor SLIs and alerts throughout the experiment.
- Start with a single fault, then increase complexity.
- Do not cause destructive data loss or widespread outage without a verified recovery plan.

A scenario should be expanded only once the team understands outcomes from the prior scope and knows how to stop if impact exceeds limits. Record faults that did not produce the expected impact as well; that may indicate the fault did not traverse the intended code path or telemetry failed to observe behavior.

## 14. Common mistakes

**Equating timeout with a dead process.** A timeout only indicates no response arrived within the limit. Consider slow networks, partitions, or long processing.

**Using only health checks to detect fail-slow.** Lightweight probes can succeed while real requests are slow. Track journey latency percentiles, throughput, and saturation.

**Retrying all errors.** Unbounded retries can amplify overload or create duplicate effects. Classify errors, limit attempts, and ensure idempotency.

**Accepting data because the response has a success code.** Check schema, version, freshness, authorization scope, and business invariants.

**Checking only that replacement nodes are up.** Verify write authority, backlogs, data, and business transactions after failover.

**Not testing fault timing between steps.** Workers stopping before write vs. after write but before ACK behave differently. Inject faults at state boundaries.

**Ignoring uncertain-outcome states.** When a response is lost after commit, the caller cannot know whether the operation happened. Use status queries and idempotency to handle it.

**Not checking recovery after removing the fault.** Services may still have backlogs, exhausted connection pools, or open circuit breakers. Monitor until SLIs stabilize again.

## 15. Checklist for building a failure-model test suite

- [ ] Critical components and dependencies of the journey are listed.
- [ ] Fail-stop, crash-recovery, and fault detection limits are distinguished.
- [ ] Fail-slow is described via latency, throughput, backlog, and saturation.
- [ ] Invalid data is classified by schema, freshness, version, scope, and business invariants.
- [ ] Each failure type has expected impacts and behaviors.
- [ ] Timeouts, deadlines, retries, idempotency, circuit breakers, and bulkheads are tested where relevant.
- [ ] Scenarios exist for stopping workers/nodes, slowing dependencies, and returning success codes with invalid data.
- [ ] In-flight requests/tasks, message redelivery, and duplicate business effects are checked.
- [ ] Failover, recovery, backlog drain, and reconciliation are tested.
- [ ] SLIs/SLOs, RTO/RPO, and pass/fail criteria are clearly defined.
- [ ] Metric, log, trace, and data reconciliation evidence is saved.
- [ ] Fault injection scope, stop thresholds, and recovery methods are defined.

Distinguishing fail-stop, fail-slow, and invalid data helps teams see degradation modes that simple process status checks cannot detect. When each failure model is tied to expected behavior, SLIs/SLOs, and concrete evidence, reliability testing can verify that the system both maintains service within committed bounds and protects data correctness when components fail.
