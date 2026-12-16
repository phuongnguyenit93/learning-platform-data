# Distinguishing Reliability, Availability, Resilience, and Recoverability

In reliability testing, the four concepts **reliability**, **availability**, **resilience**, and **recoverability** frequently appear together yet answer different questions. If used interchangeably, a testing team may conclude a system is "reliable" merely because the service still responds, while data has been lost, outage duration exceeds targets, or the system cannot recover after a major incident.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO objectives, long-running testing, fault injection, failover, and verifying recoverability against RTO/RPO. The goal is to help testers choose the right signals, design the right failure scenarios, and collect sufficient evidence to evaluate each attribute.

## 1. Four Concepts Answering Four Questions

### Reliability

**Reliability** describes a system's ability to perform its committed functions correctly under specified conditions and over a specified period of time. The core question is: *When users or other systems call the service, does the functionality operate accurately and consistently as expected?*

A reliable system must do more than return HTTP success codes. It needs to return correct results, maintain accurate state, neither lose nor duplicate transactions, and meet published performance bounds. For example, an order-creation API returning `200 OK` while creating two orders for the same request may still be "available" in terms of connectivity, yet has violated functional reliability.

Reliability is evaluated against specific functions, operating conditions, and time intervals. Therefore, a conclusion such as "the system has high reliability" must be accompanied by its scope: which function, what load, what dependency conditions, and observed for how long.

### Availability

**Availability** indicates whether a service can be used when needed. The core question is: *During the measurement interval, can users access the service and complete valid requests?*

A common calculation is:

\[
Availability = \frac{\text{Time the service meets availability criteria}}{\text{Total measured time}} \times 100\%
\]

In practice, "meeting criteria" must be defined using an SLI. For instance, a request counts as successful only when it completes within latency limits and returns a valid result. Checking only whether a process is running or a TCP port is open will assess availability overly optimistically.

For a system model with Mean Time Between Failures (MTBF) and Mean Time To Repair (MTTR), steady-state availability can be estimated by:

\[
Availability \approx \frac{MTBF}{MTBF + MTTR}
\]

This formula is a simplified model for repairable systems; it does not replace the service's actual SLIs. Teams must agree on how the measurement window is calculated, whether maintenance windows are excluded, and what constitutes an outage.

For example, in a hypothetical 30-day month, a 99.9% availability SLO corresponds to an outage budget of about 43.2 minutes. This is a budget for the measurement window, not a promise that each individual incident will last at most 43.2 minutes.

### Resilience

**Resilience** is the ability of a system to absorb the impact of an incident, continue providing functionality at an acceptable level, adapt or fail over to fallback mechanisms, and then return to normal operating state. The core question is: *When a component fails or load exceeds expectations, how does the system contain the impact?*

Resilience is typically demonstrated through behaviors such as:

- Isolating a fault to one component so errors do not spread to other services.
- **Graceful degradation**, for example temporarily hiding product recommendations while still allowing checkout.
- Using timeouts, bounded retries, circuit breakers, and backpressure to avoid making incidents worse.
- Shifting traffic to standby instances or zones when the primary component can no longer serve.
- Restoring normal operation after the root cause is removed.

A system can maintain availability through failover even if a node crashes frequently. Maintaining service while a node is down is evidence of resilience; the node's failure frequency remains a reliability issue to investigate. Therefore, both the service level experienced by users and the state of underlying components must be measured.

### Recoverability

**Recoverability** is the ability to restore a service and its data to a usable state after a severe incident, such as loss of a data node, widespread deployment failure, deployment zone failure, or data loss. The core question is: *After an incident, can the team restore the service and data within committed bounds?*

Two objectives commonly used to evaluate recoverability are:

- **RTO (Recovery Time Objective):** the maximum outage duration the organization accepts before the service must be restored. RTO is measured from the incident start timestamp as defined by the recovery plan until the service meets defined recovery criteria.
- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, expressed as a time interval of data. For example, a 5-minute RPO means the recovery data point must fall within no more than 5 minutes prior to the incident timestamp, according to the agreed measurement method.

For example, a service sets an RTO of 60 minutes and an RPO of 5 minutes. Testing must prove the service is operational again within at most 60 minutes and restored data is missing no more than 5 minutes of transactions relative to the reference timestamp. A server rebooting successfully is insufficient to prove these two objectives are met.

## 2. Comparison and Relationships Among Them

| Concept | Primary Question | Common Evidence |
|---|---|---|
| Reliability | Does functionality operate accurately and stably under stated conditions? | Correct transaction rate, functional errors, data integrity, latency, and results over time |
| Availability | Is the service usable when needed? | Availability SLI, request success rate, outage duration and frequency |
| Resilience | How does the system respond during faults or overload? | Degree of service degradation, blast radius, failover time, fault isolation and recovery |
| Recoverability | Within what bounds are the service and data restored? | Actual recovery time, recovery data point, backup/restore logs, and reconciliation results |

Availability can be viewed as a key attribute of the reliability experience, while resilience describes how the system withstands and handles disruptions. Recoverability focuses on restoring after an incident has degraded or removed serving capability. The four attributes are closely related but cannot be fully inferred from one another.

Example: a database cluster has two nodes. The primary node fails and the standby takes over after 20 seconds. If the application still meets SLOs within allowed bounds, this is good evidence of resilience and availability. If some confirmed transactions are lost after switchover, reliability and data integrity have not been met. If the cluster cannot be restored from backup within RTO, recoverability has also not been met.

## 3. Using SLIs and SLOs to Turn Objectives into Measurements

For testing to produce verifiable conclusions, the team must translate quality requirements into **SLIs** and **SLOs**:

- **SLI (Service Level Indicator):** a metric measuring an aspect of service that users care about, such as valid requests completing successfully, p95 latency, or rate of accurately recorded transactions.
- **SLO (Service Level Objective):** a quantitative target for an SLI over a specified time window, such as 99.9% of read requests completing successfully over 28 days.
- **SLA (Service Level Agreement):** a service commitment agreed with customers or stakeholders, which may carry accountability and penalties. SLOs are typically internal operational targets to help meet that commitment.

Useful SLIs in reliability testing:

| Aspect | Example SLI | What to Verify |
|---|---|---|
| Availability | Valid requests completing successfully / total valid requests | Are timeouts, dependency errors, and malformed responses counted? |
| Latency | Percentage of requests completing under threshold or p95/p99 | Does latency creep upward during sustained load or retries? |
| Correctness | Percentage of results matching expected outcomes | Do success codes accompany accurate data and accurate state? |
| Durability | Percentage of confirmed records still existing after failure and recovery | Is data lost, duplicated, or corrupted after failover/restore? |
| Recovery | Recovery time and age of the recovered data point | Do actual RTO/RPO fall within targets? |

An SLI must have a clear data source, request filtering rules, measurement window, and exception-handling rules. For example, if all timed-out requests are excluded from the denominator, the success rate may look very high even while users are experiencing errors. The testing team must agree on calculation rules before executing tests.

## 4. Designing Tests for Each Attribute

A reliability testing program should combine multiple test types. Each type provides different evidence; one successful load run cannot replace a data recovery test.

### 4.1. Long-Running Tests (Soak or Endurance Tests)

Long-running tests keep the system under steady or varying load long enough to expose cumulative issues. Duration should be based on usage cycles, risk, and environment capacity; no single fixed hour mark fits every system.

Monitor the following signals throughout the entire run:

- CPU, memory, garbage collection, threads, file handles, and connection pools.
- Queue length, consumer lag, retry counts, timeouts, and open circuit breakers.
- Disk space, log growth rate, cache hit rate, and data access latency.
- Error rate, p95/p99 latency, successful transaction count, and data accuracy.

What to look for is abnormal trends over time: memory growing steadily despite constant load, queues unable to drain, connection pools gradually exhausting, latency increasing after each cycle, or discrepant records accumulating. Reports should compare the start, middle, and end of the run, while recording any configuration or load changes.

Soak testing helps uncover resource leaks and gradual degradation, but does not prove the system will withstand every rare incident. It must be combined with fault injection, failover, and recovery testing.

### 4.2. Fault Injection — Proactively Creating Controlled Faults

Fault injection introduces an intentional fault into a component or path to observe system response. Before running, the team must state a clear hypothesis, such as: "When the identity service is delayed by 2 seconds, the order-creation API still returns results within SLO bounds or rejects in a controlled manner; queues do not grow unboundedly."

Simulatable faults include:

- Dependency returning 5xx errors, timeouts, slow responses, or dropping connections.
- DNS resolution failures, network packet loss, or connectivity disruption between two zones.
- Database rejecting connections, increasing query latency, or limiting connection count.
- Background processing service stopping message consumption, causing queues to grow.
- An instance stopping or no longer receiving traffic.

Evaluate both immediate response and cascading effects. Bounded retries with backoff can help a brief error self-recover; synchronized, unbounded retries can create a retry storm and overload the dependent service further. Circuit breakers, timeouts, and bulkheads must be verified via metrics, logs, and traces, not merely via configuration.

Experiments must have bounded scope, stop conditions, and rollback procedures. Start in a test environment similar to production; if testing in a live environment, approved impact controls and continuous monitoring are required.

### 4.3. Overload and Controlled Degradation Testing

Increase load in multiple shapes to observe system limits:

1. **Ramp-up load:** identify the point where latency, error rate, or queues begin exceeding thresholds.
2. **Spike load:** test the ability to absorb a rapid surge of requests.
3. **Sustained load above normal levels:** observe backpressure, resource limits, and recovery capability when load drops.
4. **Skewed load:** generate high traffic for one tenant, endpoint, or dependency to test impact isolation.

A resilient system typically limits degradation: rejecting requests beyond capacity with appropriate responses, prioritizing core functions, keeping queues bounded, and avoiding data corruption. Testing must also verify that when load returns to normal, queues drain, latency recovers, and resources return to steady levels.

### 4.4. Failover Testing

Failover verifies that the system switches to a standby component when an active component fails. Common scenarios include losing an application instance, primary database node, broker, or deployment zone.

Measure timestamps: when the fault starts, when it is detected, when switchover begins, when the standby component receives traffic, and when the service meets SLI criteria again. Also verify:

- Does traffic actually shift to the standby destination and avoid routing loops?
- Is there an outage interval or error spike exceeding SLO?
- How are active sessions, in-flight transactions, and unacknowledged messages handled?
- Is there any risk of split-brain, two nodes accepting writes simultaneously, or unsynchronized replica data?
- When the old node returns, does it rejoin the cluster safely and synchronize before accepting writes?

Successful failover proves a specific switchover path works under the tested conditions. It does not automatically prove that backup restoration or full-region disaster recovery meets RTO/RPO.

### 4.5. Data Consistency and Durability Testing

For write operations, generate test data with unique identifiers and store expected outcomes in an independent reference source. After causing a fault, failover, or recovery, reconcile to check for:

- Confirmed records that were lost.
- Records duplicated due to client retries or replayed messages.
- Inconsistent transaction states across services.
- Stale data read from replicas after the system confirmed a newer write.
- Messages out of order or skipped during switchover.

Do not merely count rows or check response codes. For non-idempotent-by-default operations such as payments or order creation, verify idempotency keys, transaction IDs, total amounts, and final states. For asynchronous systems, clearly define expected consistency levels and acceptable replica lag durations.

### 4.6. Recoverability Testing via Backup and Restore

Execute recovery procedures closely matching actual operational runbooks: select a backup, restore into the target environment, apply logs or incremental data if applicable, bring up the service, and verify data. Record time taken at each step to identify bottlenecks.

Measure RTO from the agreed start timestamp until critical business flows meet recovery criteria. Measure RPO by comparing the newest recoverable data point against the incident timestamp or authoritative data source. Include detection, decision-making, infrastructure provisioning, data restoration, integrity verification, and traffic reopening times if these steps fall within the organization's RTO scope.

A successfully created backup is not yet proof of recoverability. Evidence is complete only when the backup is restored, data is verified, and the application can re-execute the required business flows.

## 5. Scenario Matrix and Required Evidence

| Scenario | Focus Attributes | Observations and Criteria to Verify |
|---|---|---|
| Dependency slow or returning errors | Resilience, reliability, availability | Bounded timeouts/retries; errors do not cascade; SLIs and latency stay within bounds or degrade per defined rules |
| Spike or sustained overload | Reliability, availability, resilience | Saturation point, backpressure, error rate, latency, queues, and recovery after load drops |
| Loss of primary node | Resilience, availability | Detection and failover time; traffic moves to standby; no split-brain; transactions handled properly |
| Replica slow or disconnected | Reliability, resilience, durability | Replica lag, stale reads, lost or duplicate records, behavior when shifting write authority |
| Restore from backup after incident | Recoverability, reliability | Actual RTO/RPO; restore logs; data reconciliation; business flows working again |
| Service running continuously over long period | Reliability, availability | Resource trends, cumulative errors, latency, queue lag, and data accuracy |

For each run, save at minimum: relevant objectives and SLOs, software/configuration versions, data and load profile, timestamps, fault-injection action, SLI dashboards, logs/traces, alerts, reconciliation results, and pass/fail conclusion. If results depend on an assumption or environmental constraint, state that constraint explicitly.

## 6. Process for Executing a Reliability Test

1. **Define business scope:** select critical flows, dependencies, data, and user-acceptable degradation levels.
2. **Finalize measurement targets:** define SLIs/SLOs, measurement window, latency thresholds, data-correctness criteria, and RTO/RPO if applicable.
3. **Establish baseline:** run normal flows to record latency, throughput, error rate, resources, and data state.
4. **State hypothesis and design faults:** select a fault or justified fault combination; describe expected response, blast radius, and stop conditions.
5. **Execute with controls:** record timestamps, load, configuration, observation signals, and any changes during the run.
6. **Recover and reconcile:** remove the fault, verify system stabilization, and check transactions and data before concluding.
7. **Evaluate with evidence:** compare results against SLO/RTO/RPO, identifying gaps, root causes, and remaining risks.

Overall flow:

```mermaid
flowchart TD
    A[Select business flow and scope] --> B[Define SLI, SLO, RTO, RPO]
    B --> C[Measure baseline]
    C --> D[Design scenarios and stop conditions]
    D --> E[Run soak, load, fault injection, or failover]
    E --> F[Recover system and reconcile data]
    F --> G[Compare evidence against targets]
    G --> H[Pass: archive evidence / Fail: document gaps]
```

## 7. Practical Example: Testing an Ordering Service

Suppose an ordering service calls three dependencies: a payment service, a data store, and a message broker. The order-creation flow SLO requires 99.9% of valid requests to complete successfully within the measurement window; p95 latency under 800 ms. Data recovery sets RTO at 60 minutes and RPO at 5 minutes. These are hypothetical numbers for illustration; real projects must use targets approved by the service owner.

**Scenario A — slow payment service:** the team increases latency of the dependency. The system must time out within bounds, avoid unbounded retries, and return a state that can be safely retried. Verify that duplicate orders are not created when clients resend requests. Results indicate the resilience and reliability of the order-creation flow.

**Scenario B — broker stops consuming:** the team stops consumers while orders continue being created. Queues may grow temporarily but must have alert limits and proper backpressure. When consumers resume, messages must drain completely without losing or duplicating tasks. Results reflect dependency fault tolerance and data accuracy.

**Scenario C — primary data node fails:** the team triggers failover. Measure time from node failure until requests meet SLIs again, check write authority on the new node, and reconcile all orders confirmed before/after switchover. Results reflect resilience and availability; passing failover does not replace backup restore testing.

**Scenario D — recovery needed after data loss:** the team performs a restore per runbook in a test environment. Record completion time for each step, identify the latest recoverable transaction, and rerun business queries. Conclude pass only when time is within RTO, the data point is within RPO, and data passes reconciliation.

Across the four scenarios, the team can make separate conclusions: whether the business flow executes correctly (reliability), whether users can access it (availability), how the system responds to faults (resilience), and whether the service and data can be restored after a major incident (recoverability).

## 8. Common False Conclusions

- **"The server is still running, so the service has good availability."** A live process does not guarantee requests complete accurately or on time. Measure SLIs from the user's perspective.
- **"Failover succeeded, meaning disaster recovery is verified."** Failover switches to a standby component; disaster recovery may require restoring infrastructure and data from backups on a larger scale.
- **"No HTTP errors, so reliability passed."** Successful responses can still contain wrong results, duplicate transactions, or unpersisted data.
- **"Backup ran successfully, so RPO is met."** You must restore and verify the recoverable data point; a backup schedule does not prove backup quality.
- **"One passing test proves the system is always reliable."** Results are valid only for the tested conditions, load, version, duration, and fault scope. Document these limits in the report.

## 9. Exit Criteria and Reporting

Before concluding, verify the conditions applicable to the scenario:

- SLIs are measured accurately and results are compared against agreed SLOs.
- The service preserves core functions or degrades according to designed behavior during faults.
- Detection, switchover, and recovery times are recorded with verifiable timestamps.
- No confirmed transactions are lost, duplicated, or left in invalid states beyond acceptable bounds.
- Restore tests prove RTO/RPO with actual data and verification results.
- Logs, metrics, traces, configurations, reconciliation data, and execution steps are sufficient for others to reproduce or verify conclusions.

In the report, clearly state objectives, test conditions, measured results, evidence, deviations, and limitations. If failed, specify which SLI or RTO/RPO objective was violated, impact on users/data, and next steps to verify. Do not lump all results into a single "reliability pass" label: good availability can coexist with weak recoverability, and a fast-recovering system can still frequently produce wrong results.

When distinguishing the four concepts properly, the testing team can build a balanced test suite: measuring normal behavior over long durations, observing responses when dependencies fail or overload occurs, verifying failover, and finally proving that data and service recover within RTO/RPO limits. That is the foundation for evaluating reliability with re-verifiable operational evidence.
