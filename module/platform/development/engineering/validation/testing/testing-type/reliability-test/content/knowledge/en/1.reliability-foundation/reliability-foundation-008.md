# Roadmap from Service Objectives to Fault-Tolerance and Recovery Evidence

Reliability testing verifies that a service continues meeting user commitments during long-term operation, high load, partial dependency loss, or switchover to standby systems. Results must answer three questions: what the service must maintain, how the system actually responds during incidents, and what evidence proves the service and data recovered within committed limits.

Within the scope of validation testing, reliability testing connects service objectives with scenarios that can degrade service. The work covers defining SLIs/SLOs, generating steady load over long durations, proactively inducing controlled faults, testing overload and failover, and verifying data consistency as well as recoverability against RTO/RPO.

## 1. Viewing Reliability Through Service Behavior

Reliability is a service's ability to perform its committed function accurately under specified operating conditions and over a required period of time. A service that still returns HTTP 200 yet writes wrong data, returns data stale beyond allowed bounds, or fails to process critical transactions cannot yet be considered reliable.

When planning tests, distinguish several related aspects:

- **Availability:** whether users can use the functionality over the required time interval.
- **Correctness:** whether results and data states satisfy business rules.
- **Durability:** whether confirmed writes still exist after process, server, or deployment-zone failures.
- **Resilience:** whether the service continues providing essential functions, contains impact, and recovers when components fail.
- **Recoverability:** whether the service and data can be returned to a usable state within target time and acceptable data-loss limits.

These aspects are related yet not interchangeable. For example, shifting traffic to a standby server can restore availability, while unsynchronized data on that server can still cause recently confirmed transactions to be lost. Therefore, every test must explicitly state both service behavior and data conditions to preserve.

## 2. Translating Service Objectives into SLIs and SLOs

An **SLI (Service Level Indicator)** is a metric measuring an aspect of service experience or outcomes. An **SLO (Service Level Objective)** is a quantitative target applied to an SLI over a time window. The SLI tells you what is being measured; the SLO tells you what level counts as passing.

Start from user journeys and critical functions, then select metrics measurable from the appropriate perspective. Examples:

| Aspect | Usable SLI | Interpretation |
|---|---|---|
| Availability | Valid successful requests / total valid requests | Reflects proportion of requests served successfully |
| Latency | Requests completing under threshold / total valid requests | Measures proportion of users receiving responses within deadline |
| Correctness | Transactions satisfying business invariants / total checked transactions | Detects successful responses with wrong outcomes |
| Durability | Confirmed records still intact after recovery / total confirmed records | Checks that committed data is not lost |
| Recoverability | Time from disruption until serving conditions are met again | Compares against RTO target |
| Data freshness | Replication lag or age of read data | Verifies stale-data limits acceptable to users |

An SLI needs a clear definition: measurement source, request scope, timeout handling, time-based vs. request-based measurement, and cases excluded from the denominator. For instance, exclude malformed input requests from availability measurements only when the service contract explicitly stipulates it. Otherwise, operations teams may inadvertently flatter metrics by filtering out errors users actually experience.

SLOs must accompany an evaluation window and concrete thresholds. Illustrative example: a 99.9% availability target over a 30-day window. For a time-based SLI, the corresponding allowable outage is 0.1%, or roughly 43.2 minutes in 30 days. This conversion applies to time-based SLIs; if an SLI is request-based, the error budget must be calculated over requests in the sample and cannot automatically be converted into minutes.

The difference between perfection and the SLO is called the **error budget**. It helps the team determine acceptable degradation within the chosen window. Reliability testing should verify that expected fault scenarios do not burn through the budget past limits, while not masking functional or data errors behind a healthy availability metric.

Before running tests, document:

1. Functions and user groups in measurement scope.
2. SLIs, formulas, data sources, and measurement windows.
3. SLOs and alert or stop thresholds.
4. Minimum behavior to maintain during an incident.
5. How to determine whether a transaction was accepted, completed, or can be safely retried.

## 3. Establishing Steady State and Baseline

A fault-tolerance test is meaningful only when you know how the system operates normally. Before inducing faults, generate representative load and observe the service long enough to establish a baseline.

Workload models should describe both traffic volume and work types: read/write ratio, request sizes, concurrent sessions, data key distribution, background jobs, load ramp timings, and critical business flows. Simple average loads can miss scenarios such as a large tenant, a hot key, or a query consuming abnormal resources.

During baseline capture, collect at minimum:

- Request success rates, timeouts, and errors by type.
- Percentile latencies (e.g., p50, p95, p99) and rate of requests exceeding thresholds.
- Throughput, pending requests, and queue depth.
- CPU, memory, heap memory, disk space, I/O, and network connections.
- Active connections, queued connections, threads, workers, and connection pools.
- Dependency latency, dependency call errors, replication lag, and queue status.
- Business metrics such as completed transactions, duplicate transactions, and rejected records.

Use dashboards, logs, and traces sharing synchronized timestamps for correlation. If clocks drift across machines, it becomes very hard to prove event ordering across faults, region switchovers, and data recovery. Synchronize clocks and attach correlation IDs to selected transaction flows.

## 4. Long-Running Testing (Soak Tests)

Soak tests hold the system at a defined load level for a long duration to uncover faults that emerge only after many operational cycles. The goal is not merely confirming the service handles load at one point in time, but also detecting creeping resource growth, accumulating jobs, or degrading behavior over time.

Common issue patterns include:

- Memory leaks or unreleased objects.
- Connection pools, thread pools, or file descriptors growing to limits.
- Background queues accumulating faster than processing speed.
- Logs, temporary files, caches, or intermediate data gradually consuming storage.
- Scheduled jobs, compaction, rotation, or maintenance tasks causing spikes.
- Tokens, sessions, certificates, or caches expiring after some time.
- Deadlocks, lock contention, or performance degradation as data grows.
- Prolonged replication lag despite constant input traffic.

A soak test scenario should specify target load, duration, test data, system warm-up method, background job cycles, and metrics to monitor. Runtime can be divided into phases: warm-up, steady load, periodic job cycles, and load-drain phase to observe resource release.

Pass criteria should not simply be "no process crashed." For instance, a system may pass when request rates and latency stay within SLO, queues do not grow uncontrollably, post-GC memory does not trend steadily upward over time, disk usage stays within bounds, and no transactions are lost or duplicated outside rules.

If resource usage rises, distinguish legitimate data-driven growth from leaks. Compare multiple windows at equal load, inspect counts of open objects or connections, and observe whether resources return to steady levels after load drops.

## 5. Fault Injection: Testing Fault-Tolerance Hypotheses

Fault injection is proactively introducing a controlled fault into a component or dependency path to observe system response. A good test starts with a testable hypothesis, such as:

> When a dependent service responds slower than the configured timeout, the main service must bound wait times, preserve essential functionality, and avoid generating retries that further overload the dependent system.

Each experiment should state the affected component, preconditions, impacted user or traffic scope, observation signals, expected behavior, stop conditions, and environment recovery procedure. Increase only one fault factor per step when root-cause isolation is required; combine multiple faults afterward only if objectives call for it.

| Simulated Fault | What to Observe | Expected Behavior |
|---|---|---|
| Dependency stops responding | Timeouts, waiting connections, error rate | Wait ends within bounds; returns controlled error or uses fallback functionality |
| Dependency increases latency | p95/p99, held threads, queues | Timeouts and concurrency limits prevent wait propagation |
| Connection loss or resets | Reconnect counts, transaction errors | Connections re-establish; write operations have outcome-determination mechanisms |
| DNS or service discovery failure | Detection time, address caches, routing errors | Service handles resolution errors and recovers resolution |
| Loss of one node | Health checks, traffic distribution, in-flight data | Failed node is removed from service; remaining nodes continue within bounds |
| Loss of a zone or network path | Failover, replication lag, in-flight transactions | Switches to standby path per policy and preserves data within RPO |

Do not assume all failures are total outages. In distributed systems, partial failures are often harder to detect: a service still replies yet very slowly, some partitions are unreachable, or a write completes server-side while the response is lost in transit. Scenarios must test cases where the client does not know for sure whether the operation succeeded.

Experiments must have impact limits. Start in a test environment with representative data and load; use canaries or narrow scopes if processes permit testing on live serving systems. Set stop thresholds such as error rate exceeding limits, loss of observability, data discrepancies, or impact exceeding expected scope. Define beforehand how to disable fault injection and verify every component returns to normal state.

## 6. Overload and Degradation-Limiting Mechanisms

Overload testing determines what happens when demand exceeds processing capacity or when a dependency's capacity drops. The goal is to find saturation points and verify the system degrades in a controlled manner, rather than letting queues, retries, or connection counts grow unboundedly.

Scenarios should step load up, create brief spikes, hold high load, and then drop load. Test individual resources such as CPU, memory, I/O, database connections, thread pools, or dependent service capacity. Also test skewed load, such as many requests hitting one hot key, since aggregate throughput may not reflect localized bottlenecks.

Observe the following mechanisms:

- **Timeouts:** bound how long a request can hold resources while waiting on a dependency.
- **Bounded retries:** retry only appropriate errors, with retry limits, backoff, and jitter.
- **Circuit breakers:** temporarily pause calls to a failing dependency, letting the system recover and probe under control.
- **Bulkheads:** isolate pools or resources so one workload does not exhaust capacity for others.
- **Backpressure:** signal senders to slow down when receivers cannot keep pace.
- **Admission control and rate limiting:** reject or delay requests in a controlled way once safety limits are reached.
- **Graceful degradation:** preserve core functions while temporarily shedding features dependent on scarce resources.

Retries can worsen incidents if multiple layers retry simultaneously. For example, a client retrying three times, an API gateway retrying three times, and a service retrying three times can multiply calls to a dependency for a single original request. Testing must measure total call counts, queue depth, and post-load recovery time to catch retry amplification.

An overload test passes when the system has clear rejection or throttling points, priority functions keep operating to target, resources do not grow unboundedly, and the service returns to steady state after load is removed. Inspect rejected requests too: responses must be clear, create no half-finished transactions, and permit safe retries when contracts allow.

## 7. Failover and Standby Switchover

Failover is the process of shifting functionality or traffic from a failing component to a standby component. You may encounter active-passive, active-active, multi-replica, or cross-region models. Structures differ, yet tests must verify failure detection, switchover decision, rerouting, data preservation, and return to normal state.

A failover scenario should include these steps:

1. Record baseline, replica state, and active transactions.
2. Induce failure on the selected node, process, connection, or zone.
3. Record fault start time, system detection time, and switchover start time.
4. Verify traffic shifts to healthy components and critical functions continue responding.
5. Inspect in-flight transactions, transactions confirmed right before failure, and retried client operations.
6. Measure time to reach serving criteria again, check data, and monitor post-failover stability.
7. If failback is in scope, verify returning to the original cluster does not create split-brain or lose newer updates.

Watch for subtle bugs: health checks reporting healthy even though business functions are broken; two nodes both thinking they are leader; a promoted replica lacking the latest data; DNS or routing caches holding stale addresses; clients continuing to send to the failed node; or failback overwriting newer data.

**Split-brain** occurs when multiple nodes assume leader processing authority when the system expects only one. Verify quorum, fencing, or lease mechanisms suited to the architecture. For writes, verify only one authority accepts updates at a time and updates reconcile per designed rules.

Do not evaluate failover solely by whether the standby node came up. Measure from the user's perspective: how long until requests begin succeeding again, error rate during switchover, which data can be read and written, and how in-flight transactions were resolved.

## 8. Data Consistency and Durability

A system can recover processes yet still leave behind wrong data. Therefore, before testing, define business invariants and states considered committed.

Examples of invariants:

- Each transaction ID produces only one recorded outcome, even if the client resends requests.
- Total balance across source and destination accounts changes strictly per transfer transaction rules.
- An order cannot be both canceled and confirmed complete.
- Every event confirmed processed must have a corresponding record in the data store or event log.
- Referential relationships between parent and child records remain valid after recovery.

Create test datasets with unique identifiers, record sent operations and client-observed outcomes, and reconcile against actual state once the system stabilizes. Classify outcomes into: confirmed success, confirmed failure, indeterminate due to lost response, and retried. This classification helps uncover cases where clients resend a transaction the server already executed.

For replicated data systems, measure replication lag and check read behavior during lag. Clarify committed consistency levels: read-your-writes must see updates immediately, stale data is acceptable for a window, or strong consistency is guaranteed only for certain operations. Do not conclude data is wrong merely because a replica lags if the architecture permits eventual consistency; instead, verify lag stays within bounds and data eventually converges accurately.

Useful fault injection points include: after server write but before sending response; between two steps of a transaction; while a replica is receiving data; right after write confirmation; and during leader transition. At each point, check protection against duplicate writes, lost updates, out-of-order updates, and incomplete transaction states.

## 9. RTO, RPO, and Post-Incident Recovery Testing

**RTO (Recovery Time Objective)** is the maximum target time to restore a service to a usable level after an incident. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as the time interval between the incident timestamp and the newest consistent recoverable data point.

The two metrics answer different questions. Restoring the application in 10 minutes does not prove data meets RPO; restoring data up to a moment near the incident does not prove the service was returned to use within RTO.

Illustrative example: a service sets an RTO target of 30 minutes and RPO target of 5 minutes. After an incident, operations must prove the service meets serving criteria again within at most 30 minutes, while the consistent recovered data point is no older than 5 minutes before the incident. These are hypothetical targets to illustrate measurement; real targets must come from service requirements and data classification.

A recovery test should verify:

- Backups are accessible, decryptable, and readable.
- Restoration works into a clean environment or standby region.
- Point-in-time recovery (PITR) procedures, if supported, select the exact timestamp.
- Dependent services, keys, secrets, configs, and schemas are compatible with restored data.
- Post-recovery data passes integrity checks and business invariants.
- Users or integrated systems can re-execute critical flows.
- Traffic shifting, verification, and status notification steps can run per operational runbooks.

To measure RPO, record timestamps or sequence IDs of transactions confirmed before the incident and identify the newest transaction surviving in the consistent restored copy. To measure RTO, record timestamps from incident start per test convention until service and business checks all pass. Do not stop the clock just because the server booted; the service must serve real requests.

Backup testing that confirms only backup creation succeeded is insufficient. Periodically perform actual restores, verify results, and record duration. A backup never successfully restored is not reliable evidence of recoverability.

## 10. Example of Building an End-to-End Test Scenario

Suppose an order-processing API depends on a database and a payment service. Illustrative goals are maintaining valid request success rate per chosen SLO, creating no duplicate orders, and recovering within the service's RTO/RPO.

| Phase | Action | Evidence to Collect |
|---|---|---|
| Preparation | Generate test data with unique order IDs; synchronize clocks; verify dashboards, logs, and traces | List of transaction IDs, load config, baseline |
| Baseline | Run order creation, status reads, and history queries at representative load | Availability, latency, throughput, errors, and data metrics |
| Long-running | Hold steady load through background job cycles | Trends for memory, connections, queues, storage, and replication lag |
| Dependency fault | Inject latency or disconnect payment service within test scope | Timeouts, retries, circuit breakers, API responses, and order states |
| Overload | Step up load until throttling mechanisms trigger | Saturation point, rejection rate, queues, and recovery time |
| Failover | Drop serving node per approved scenario | Detection time, switchover, requests succeeding again, and affected transactions |
| Data reconciliation | Read back all order IDs, compare states, and check duplicate orders | Reconciliation output, business invariants, and discrepancies |
| Recovery | Restore from chosen backup or recovery point | Recovery timestamps, RTO, RPO, and post-restore check results |

The scenario passes only when all predefined acceptance criteria are met. For example: core functionality returns within RTO; data stays within RPO bounds; no duplicate orders or invalid states exist; error rates and latency return to SLO after recovery; queues and resources return to steady trends. If one condition fails, record a test failure with evidence and blast radius, even if the system self-recovers afterward.

## 11. Evidence Collection and Reporting

Evidence must allow others to reconstruct what happened and verify conclusions. A report may include:

- Test objectives, SLIs/SLOs, RTO/RPO, and system scope.
- Application version, configuration, topology, data, and workload model.
- Hypothesis, injected fault types, start/end timestamps, and blast radius.
- Metric charts before, during, and after faults; related logs and traces.
- Timeline of detection, failover, recovery, and data verification.
- Test transaction list, reconciliation results, and checked invariants.
- Pass/fail outcomes per criterion, observed discrepancies, and test limitations.

Every key conclusion must link to concrete evidence. For instance, the conclusion "failover met RTO" must cite measurement start time, conditions considered as restored service, and end time. The conclusion "zero data loss" must specify the confirmed transaction set, reconciliation method, and scope of checked data. A single aggregate dashboard or standalone health check message is insufficient to prove these conclusions.

If an experiment fails to induce expected fault conditions, loses observability data, or must halt early, record the result as insufficient evidence. Do not equate "no errors seen" with "fault tolerance proven."

## 12. Exit Criteria for a Reliability Testing Cycle

Before closing a test cycle, confirm:

1. SLIs/SLOs and RTO/RPO targets have clear definitions, data sources, and evaluation windows.
2. Baselines and representative workload models have been recorded.
3. Soak tests cover duration and operational cycles suited to targeted risks.
4. Fault injection has hypotheses, impact limits, stop conditions, and recovery procedures.
5. Overload scenarios test both protection mechanisms and recovery after load removal.
6. Failover is evaluated from the user's perspective and inspects in-flight transactions.
7. Data is reconciled against business invariants, consistency, and durability.
8. Restores have been executed and RTO/RPO measured using timestamps and data evidence.
9. Discrepancies, test limitations, and remediation actions are traceably documented.

A complete testing cycle transforms reliability objectives into repeatable measurements and scenarios. SLIs/SLOs define what the service must preserve; soak tests, fault injection, and overload tests show how the system degrades; failover and recovery tests prove the service and data can return within committed bounds.
