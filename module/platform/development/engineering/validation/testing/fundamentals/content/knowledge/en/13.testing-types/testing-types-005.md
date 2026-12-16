# Reliability, Resilience, and Recoverability Testing

## 1. Is a "Running" System Truly Reliable?

A meeting room booking application may pass functional tests: users log in, find rooms, create bookings, and receive confirmations. Yet on a critical meeting day, an API instance crashes, the database fails over across zones, the network flakes, or the notification queue backs up. Can users still book rooms? Are confirmed bookings preserved without loss? How long does service take to recover? Once back up, is the data consistent?

These are questions about **reliability** and **resilience / recoverability**. Testing does not just verify whether an operation works under normal conditions; it evaluates how a system sustains service, responds to faults, limits blast radius, and returns to a usable state.

Within the **Test Types** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson focuses on reliability and recoverability testing. Learners will understand how to identify failure modes, define recovery targets, design fault scenarios, test backup/restore and failover, gather operational evidence, and evaluate residual risks.

After this lesson, you can:

1. Distinguish reliability, availability, resilience, fault tolerance, recoverability, and durability.
2. Explain MTTF, MTBF, MTTR, RTO, and RPO metrics, along with the limitations of each.
3. Convert availability and recovery requirements into measurable or observable criteria.
4. Identify failure modes and design tests by impact, likelihood, and detectability.
5. Execute or plan soak/endurance, failover, recovery, backup/restore, and fault-injection tests in authorized environments.
6. Verify data integrity, retry behavior, in-flight transactions, and post-recovery state.
7. Report outage duration, affected data, test limitations, and residual risks.

**Running Scenario (learning hypothetical):** an internal meeting room booking system consisting of a web UI, Booking API, database, message broker, Calendar Provider, and Notification Worker. Time targets, loads, and figures in this lesson are illustrative examples; real projects must confirm numbers with business and operations owners.

## 2. Understanding the Related Attributes Properly

### 2.1. Reliability

**Reliability** is the ability of a system to perform required functions under defined conditions over a defined period. In other words, we care whether the system continues delivering accurate and steady results during operation.

Examples:

- Booking API accurately processes room booking requests under reference load.
- Confirmed booking data is not lost when the application process restarts.
- Workers do not send duplicate notifications when the broker redelivers an event.
- The system does not steadily degrade after running for hours.

Reliability does not mean the system never encounters errors. What must be tested is **failure frequency, impact, detectability, service continuity, and recovery** against agreed targets.

### 2.2. Availability

**Availability** describes the degree to which a system is ready to deliver service when needed. A service may have a running process yet remain unavailable if users cannot complete critical operations.

For instance, an API returns HTTP 200 on its health endpoint while the database cannot persist bookings. If availability criteria are defined by successful room bookings, a health endpoint alone is insufficient to conclude the service is available.

Define clearly:

- Which service is measured?
- Which operations must users complete?
- What is the measurement period and window?
- Which failures count as downtime?
- Are planned maintenance windows counted or excluded?
- Is measurement per user, request, transaction, or service minute?

### 2.3. Resilience

**Resilience** is a system's ability to withstand disruptions or adverse conditions, maintain essential functions at an acceptable level, and then adapt or recover.

Examples:

- Calendar Provider temporarily stops responding, yet Booking API saves internal bookings and records a pending sync status.
- One worker crashes while remaining workers keep draining the queue.
- An API instance fails and the load balancer routes traffic to healthy instances.
- The service sheds non-essential features to protect the core booking flow.

Resilience typically involves multiple mechanisms: redundancy, failover, bounded retries, circuit breakers, queue buffering, graceful degradation, backups, and recovery.

### 2.4. Recoverability

**Recoverability** is the ability to restore a system or data to an appropriate operational state after an incident. Recoverability testing examines:

- Can processes restart or fail over to standby components?
- Can data be restored to an acceptable point?
- How are in-flight transactions resolved?
- Can users resume work without creating duplicate or corrupted records?
- Does recovery time meet RTO?
- Does data loss stay within RPO?

### 2.5. Fault Tolerance and Durability

- **Fault tolerance:** the system continues providing defined services or functions even when certain faults occur.
- **Durability:** committed data remains preserved as promised, even across faults or restarts.

For example, if the API returns a Confirmed status, users expect the booking to be durably saved. If the process crashes immediately after returning the response and the booking vanishes, that is a durability and operational contract failure.

### 2.6. Maintainability Differs from Recoverability

**Maintainability** refers to how easily a system can be analyzed, modified, tested, and upgraded. **Recoverability** focuses on restoring operations or data after a fault.

The two are related: a system that is easy to diagnose and patch can shorten recovery time. However, they are not synonymous. An easily modifiable application might still lack usable backups; a system with automated failover might still be hard to maintain.

### 2.7. Comparison Table

| Attribute | Core Question | Example Evidence |
| --- | --- | --- |
| Reliability | Does the system perform functions accurately and steadily over a defined time? | Failure rate, long-running tests, transaction outcomes |
| Availability | Can users use the service when needed? | Successful transaction rate, uptime/downtime |
| Resilience | When a component fails, does the system sustain essential functions? | Fault injection, degraded-mode tests |
| Recoverability | After an incident, do service and data recover within targets? | Recovery timeline, restore verification |
| Fault tolerance | Does a single fault halt critical functions? | Failover, redundancy tests |
| Durability | Is confirmed data retained? | Data reconciliation before/after restarts or restores |
| Maintainability | Can the system be analyzed and changed effectively? | Reviews, diagnosis/fix time, test quality |

## 3. Metrics and Recovery Targets

### 3.1. MTTF, MTBF, and MTTR

| Metric | Interpretation | Understanding |
| --- | --- | --- |
| **MTTF — Mean Time To Failure** | Average operating time until a failure occurs | Typically used for components or units treated as non-repairable in the measurement model |
| **MTBF — Mean Time Between Failures** | Average time between failures for a repairable system | Must define how operating time and failures are counted |
| **MTTR — Mean Time To Repair / Recover** | Average time to repair or recover | Organization must specify start/end timestamps; Repair and Recovery may be defined differently |

Do not use these metrics without agreeing on measurement rules. For example, MTTR might start when the failure happens, when monitoring alerts, or when operations declares an incident. Different definitions yield different numbers.

### 3.2. Availability Under a Simplified Model

In a simplified model for repairable systems:

\[
Availability \approx \frac{MTBF}{MTBF + MTTR}
\]

Hypothetical example: MTBF is 1,000 hours and MTTR is 1 hour; availability is approximately:

\[
\frac{1000}{1000+1} \approx 99.90\%
\]

This is an illustrative calculation assuming a valid model and consistent measurements. Real availability is also shaped by maintenance, dependencies, partial outages, measurement windows, redundancy, and how service readiness is defined.

### 3.3. RTO — Recovery Time Objective

**RTO** is the maximum target time to restore service after disruption according to agreed definitions.

Example: after the Booking API or primary database suffers a severe outage, the booking workflow must operate again within 30 minutes. RTO must define:

- Start timestamp: when the incident occurs, is detected, or is declared?
- End timestamp: process started, health check green, or a user transaction succeeds?
- Which services must recover?
- Which functions are essential?
- Does it include detection, decision, and failover time?

A green dashboard is insufficient if users still cannot book rooms.

### 3.4. RPO — Recovery Point Objective

**RPO** is the maximum acceptable data loss, usually expressed as the time interval of data that may be lost counting back from the incident timestamp.

Example: an RPO of 5 minutes means after recovery, data may lack at most updates corresponding to roughly 5 minutes before the incident per the agreed measurement method.

RPO is not system recovery time. RTO answers **"how soon does the service operate again?"**; RPO answers **"how much recent data time window can be lost?"**.

### 3.5. SLO, SLI, and Error Budget

- **SLI (Service Level Indicator):** measured service metric, e.g., successful room booking transaction ratio.
- **SLO (Service Level Objective):** internal target for an SLI over a window, e.g., 99.9% successful room bookings over 30 days.
- **SLA (Service Level Agreement):** contractual service commitment with customers or stakeholders, potentially carrying remedies if missed.
- **Error budget:** allowable errors/unavailability within the SLO limit before the target is breached.

Do not confuse internal SLOs with contractual SLAs. Tests must use the exact definitions and measurement windows.

### 3.6. Turning Targets into Test Criteria

Hypothetical target examples:

| Target | Verification Criterion |
| --- | --- |
| RTO ≤ 30 minutes | From agreed incident start to first successful test booking takes no more than 30 minutes |
| RPO ≤ 5 minutes | After restore/failover, reconcile bookings committed prior to incident; data loss stays within the 5-minute window per approved measurement |
| Availability SLO 99.9% | Compute successful transaction availability over the window per SLI definition |
| No lost Confirmed bookings | All bookings confirmed before the incident remain present or hold defined recovery state |
| Queue retains confirmed events | Events acknowledged by broker per contract can be processed or reconciled post-recovery |

Thresholds must be approved by business, architecture, and operations owners. Testers do not invent RTO/RPO or SLOs and enforce them unilaterally.

## 4. Identifying Failure Modes Before Designing Tests

### 4.1. What Is a Failure Mode?

A **failure mode** describes how a component or flow can fail. Examples:

- Process crash or termination.
- Database connection loss or switch to read-only.
- Network partition or latency spike.
- External provider timeout or invalid payload.
- Queue backlog growth, consumer crash, or duplicate message delivery.
- Disk full, CPU/memory exhaustion, or connection pool saturation.
- Expired certificates, expired tokens, or DNS resolution failure.
- Data corruption, failed migration, or unusable backup.
- Availability zone outage.

### 4.2. Component and Impact Analysis

| Component | Failure Mode | Potential Impact | Detection Method |
| --- | --- | --- | --- |
| Booking API | Process crash | Cannot accept new requests | Health checks, request failures |
| Database | Primary unavailable | Cannot read/write bookings | DB health, connection errors |
| Message broker | Queue unavailable | Events not delivered | Publish errors, queue metrics |
| Notification Worker | Consumer crash | Delayed notifications | Consumer lag, processing age |
| Calendar Provider | Timeout | External calendar unsynced | Timeout/error rate, sync status |
| Network | Packet loss / partition | Unstable communication | Network telemetry, timeouts |
| Storage | Disk full | Cannot write logs or data | Disk utilization, write errors |
| Identity Provider | Outage | Users cannot log in | Authentication error rate |

Not all failure modes carry equal probability or impact. Prioritize by risk, architecture, and incident history.

### 4.3. Failure, Fault, and Error

In reliability analysis, distinguish:

- **Fault:** underlying cause or defect capable of producing deviation, e.g., a failing disk.
- **Error:** incorrect internal state, e.g., inconsistent in-memory data.
- **Failure:** observable departure from required service behavior, e.g., users unable to retrieve bookings.

A fault may exist without causing an error; an error may be detected and corrected before causing a failure. Fault-injection testing intentionally induces specific fault conditions to evaluate whether the system detects, isolates, and recovers properly.

### 4.4. FMEA and Risk Prioritization

FMEA (Failure Mode and Effects Analysis) systematically analyzes failure modes, effects, and controls. Teams can record:

- Failure mode.
- Effect.
- Possible cause.
- Existing controls.
- Severity.
- Occurrence.
- Detection.
- Action / owner.

Some processes calculate an RPN (Risk Priority Number) from rating scales. These scores only support relative prioritization, not exact scientific probabilities. Risks with catastrophic consequences still warrant dedicated attention even when occurrence is rated low.

## 5. Types of Reliability and Recovery Testing

### 5.1. Reliability / Stability Testing

Verifies the system performs functions under defined operational conditions without failures exceeding criteria.

May include:

- Running a representative workload over a period of time.
- Tracking error rates and successful transaction rates.
- Checking final data and invariants.
- Observing restarts, connection pools, queues, and resources.
- Assessing degradation over time.

### 5.2. Soak / Endurance Testing

**Soak testing** or **endurance testing** runs the system for an extended duration under steady or scripted varying load.

Common goals include finding:

- Memory leaks or uncontrolled resource growth.
- Unreleased connections.
- Steadily growing queue backlogs.
- Bloating logs or storage.
- Tokens, sessions, or certificates expiring mid-run.
- Rare periodic or time-dependent bugs.

Soak testing is not merely running a load test longer. Define workload, data, duration, warm-up, time-series metrics, and stop criteria.

### 5.3. Failover Testing

**Failover testing** verifies that the system shifts from a primary component to a standby component upon fault or loss of capacity.

Examples:

- Primary database disconnects; replica is promoted.
- An API instance stops; load balancer reroutes traffic.
- A broker node drops; cluster continues processing.

Check:

- Does failover occur within target time?
- How are in-flight requests handled?
- Is any data lost or duplicated?
- Do clients retry safely?
- Do DNS, connection pools, and caches refresh?
- When the primary returns, is failback safe?

### 5.4. Recovery Testing

**Recovery testing** verifies the system recovers after an incident and returns to a compliant operational state.

Can test:

- Restarting processes.
- Restoring databases from backups.
- Replaying backlogged messages.
- Reconciling transactions stuck in Pending.
- Restoring configuration or secrets.
- Restarting workers to finish incomplete jobs.

The completion point must be a verifiable user or business criterion, not just "the process is running".

### 5.5. Backup and Restore Testing

Backup/restore testing verifies that backups can restore data and systems under target conditions.

Key questions:

- Are backups completing and integrity-checked?
- Are all required full, incremental, and log backups present?
- Can required encryption keys and configurations be restored?
- Does restore target the right point in time and environment?
- Is restored data consistent?
- Are RTO/RPO met?
- Can operators execute the procedure following the runbook?

**Having backups does not equal having recoverability.** Only a verified restore provides evidence that the procedure and backup actually work under tested conditions.

### 5.6. Disaster Recovery Testing

**Disaster recovery (DR) testing** evaluates service recovery after wide-scale disruptions, such as losing a deployment region or primary infrastructure.

DR tests can include:

- Failing over to a backup region.
- Restoring data at an alternate site.
- Restoring DNS, secrets, networking, and permissions.
- Verifying integrations with dependencies.
- Executing critical verification transactions.
- Measuring recovery time and data loss.

DR tests typically require cross-team coordination and approved plans. Never simulate a region outage in production unilaterally.

### 5.7. Fault Tolerance and Graceful Degradation Testing

Verifies whether the system continues providing essential functions when a dependency fails.

Examples:

- Notification Service goes down, yet bookings still persist with notification status pending.
- Calendar Provider times out, yet the system does not falsely confirm external sync.
- One worker stops, yet the queue buffers events for other workers.
- Auxiliary search slows down, yet viewing existing bookings continues working.

Graceful degradation does not mean ignoring errors. The system must clearly reflect degraded status and avoid corrupting data.

### 5.8. Fault Injection and Chaos Engineering

**Fault injection** deliberately introduces controlled faults to observe system reactions: delays, packet loss, process termination, dependency failures, or disk pressure in authorized environments.

**Chaos engineering** is a hypothesis-driven approach that observes steady state and runs controlled experiments to uncover weaknesses in distributed systems. It is not random, unbounded disruption.

An experiment requires:

- Clear hypothesis.
- Bounded scope and blast radius.
- Metrics and stop conditions.
- Rollback/recovery methods.
- Supervisors and approval.
- Recorded outcomes and lessons learned.

## 6. Designing Targets and Oracles for Recovery Testing

### 6.1. Defining Normal State (Steady State)

Before injecting faults, know how the system operates normally:

- Successful booking rate.
- Latency and error rates.
- Queue depth / consumer lag.
- Database replication lag.
- Confirmed booking counts and invariants.
- CPU, memory, disk, connection pools.
- Health of external dependencies.

This serves as the baseline for comparison when faults hit. Without knowing steady state, it is hard to determine whether the system degraded or recovered.

### 6.2. Defining Failure Injection

Each test should specify:

- Target component.
- Fault type: stop, delay, reject, partition, resource pressure.
- Scope and duration of fault.
- Active load and data during injection.
- Observation points.
- Expected behavior during the fault.
- Expected recovery once the fault ends.
- Stop conditions and rollback.

### 6.3. Defining Pass/Fail Criteria

Database failover test example:

- **Pass:** within the agreed RTO, test room bookings succeed again; data committed before the incident is preserved within RPO limits; zero duplicate Confirmed bookings.
- **Fail:** recovery exceeds RTO, confirmed data loss exceeds RPO, or final state violates invariants.
- **Blocked:** unable to run due to missing environment, backups, permissions, or safety readiness.
- **Not Run:** not executed within reporting scope.

Never mark Pass simply because the process restarted if user features still fail or data remains unverified.

### 6.4. Checking Business Invariants Post-Recovery

Booking System invariant examples:

- Every booking has a unique ID.
- No two overlapping Confirmed bookings exist for the same single-capacity room slot.
- Bookings confirmed prior to the incident are never lost.
- Cancelled bookings do not revert to Confirmed.
- Each confirmation event triggers side effects only once per idempotency rules.
- Calendar events link to the right bookings, or sync status clearly shows Pending/Failed.
- Data from one tenant never leaks into another tenant.

Post-recovery, reconcile data and state—do not just measure elapsed time.

## 7. Restart, Failover, and Failback Testing

### 7.1. Restart Testing

Restart tests verify behavior when a process or service restarts.

Scenarios:

- Restart while idle (no in-flight requests).
- Restart while requests are executing.
- Restart while workers are processing messages.
- Restart after database commit but before the client receives a response.
- Restart when caches hold stale data.
- Repeated scheduled restarts or restarts during soak runs.

Expected behavior must state whether in-flight requests complete, retry, roll back, or move to reconciliation. Do not assume every request can safely auto-retry.

### 7.2. Failover Testing

A failover scenario might include:

1. Record baseline and initial data state.
2. Send periodic probe transactions.
3. Inject approved fault on the primary.
4. Observe detection and switchover.
5. Continue sending transactions during failover.
6. Check data and invariants.
7. Restore the primary or keep running on standby per runbook.
8. Evaluate outage duration, RTO, and RPO.

### 7.3. Failback Testing

**Failback** shifts operations back to the primary component or region once the incident resolves. It is a distinct step with its own risks:

- Does the old primary hold newer or stale data?
- Could split-brain occur, with both sides accepting writes?
- Has the replica caught up?
- Is synchronization or reconciliation needed before switching back?
- How do client connections and caches update?
- Are active transactions interrupted or duplicated?

A system with working failover but broken failback can still suffer data loss or a second outage.

### 7.4. Checking Split-Brain and Replication Lag

In distributed systems, two nodes might both assume primary role or a replica may lag behind.

Tests must verify:

- Leader/primary election mechanism.
- Quorum or write-ownership rules.
- Behavior during network partitions.
- Replication lag prior to promotion/failback.
- Fencing mechanisms preventing concurrent writes on both sides.
- Data reconciliation after connectivity returns.

Do not just verify the standby node came up; verify **write ownership and consistency**.

## 8. Backup and Restore Testing

### 8.1. Backup Types

Depending on the platform, backups may include:

- Full backups.
- Incremental/differential backups.
- Snapshots.
- Transaction logs or point-in-time recovery.
- Configuration backups, secret metadata, and infrastructure definitions.

Know which types are used, schedules, retention, encryption, and dependencies. A snapshot or replica does not automatically replace an independent backup recoverable after source corruption or deletion.

### 8.2. Restore Test Procedure

1. Select a backup per policy and note its timestamp.
2. Confirm an isolated target environment, access rights, and authorized data.
3. Restore database and required components per runbook.
4. Start services with appropriate configuration.
5. Run health checks and verification business transactions.
6. Reconcile record counts, keys, relationships, and data invariants.
7. Measure actual elapsed time and recovery data point.
8. Log defects, manual steps, and unautomated actions.
9. Clean up the test environment per procedure.

### 8.3. Measuring RPO Using Timestamped Data

Suppose each test booking has a `createdAt` timestamp and sequential ID or verifiable marker. After restore:

- Identify the incident timestamp per test plan.
- Identify the newest surviving record.
- Identify records confirmed before the incident that are missing after restore.
- Calculate the data loss window per the RPO definition.
- Verify no duplicate records or inverted states appeared.

Never rely solely on unsynchronized client timestamps. Use a reference clock and reliable IDs/markers.

### 8.4. Measuring RTO Using Real Transactions

Establish clear start and end markers:

- Start: incident fault or declaration time defined in the test plan.
- End: a representative transaction completes successfully, final data is accurate, and users can continue.
- Record detection, decision, switchover, restore, and validation durations separately if helpful.

Measuring only how fast the database process starts is not the RTO of the booking service.

## 9. Dependency Failures and Graceful Degradation Testing

### 9.1. External Dependency Unavailable

When Calendar Provider or Identity Provider goes down, verify:

- SUT detects the failure within an appropriate timeframe.
- Timeouts do not leak/hold threads or connections indefinitely.
- Retries are bounded and avoid cascading load.
- Circuit breakers/fallbacks engage if designed.
- Users receive accurate status, never false success.
- Internal records and external sync reconcile after the provider recovers.

### 9.2. Queue Backlog

When Notification Worker stops:

- Do events remain in the queue per retention policy?
- Does backlog grow without dropping messages?
- When the worker restarts, are messages processed in required order?
- Does duplicate delivery send duplicate notifications?
- Does a dead-letter queue capture unprocessable messages?
- Do alerts trigger when age/lag breaches thresholds?

### 9.3. Graceful Degradation

For instance, when Notification Service is unavailable:

- Bookings still persist if business rules permit.
- Notification status reads Pending.
- Users can still view their bookings.
- UI does not display "Email sent" without confirmation.
- When the service returns, workers process pending notifications per policy.

Expected behavior must be confirmed by the product owner. In another system, notifications might be mandatory and bookings must not transition to Confirmed if notifications fail.

## 10. Environment Preparation and Safety Controls

### 10.1. Pre-Run Conditions

- Approved plan and named owner for fault injection or DR exercises.
- Isolated environment, test data, and test accounts ready.
- Backup/restore point confirmed.
- Monitoring, alerts, and logging active.
- Assigned observer with authority to halt the test.
- Rollback/recovery runbook prepared.
- Defined stop conditions.
- External dependencies mocked or sandboxed per scope.
- No real user data accessed outside authorization.

### 10.2. Blast Radius and Stop Conditions

**Blast radius** is the scope of systems/users potentially affected by an injected fault. Limit it by:

- Targeting only designated instances or environments.
- Never impacting tenants or users outside the experiment.
- Setting maximum fault duration.
- Ensuring immediate kill/abort capability.
- Halting if error rates, data integrity, or latency breach safety thresholds.
- Halting if monitoring loses visibility or rollback certainty diminishes.

Never stop production services, fill disks, generate heavy load, delete data, or simulate zone outages without authorization and a runbook.

### 10.3. Test Data and Cleanup

Test data should enable before/after verification:

- Distinct booking IDs and external references.
- Reference-clock timestamps.
- Pre-fault states.
- Record counts and relational checks.
- Markers for published/consumed events.
- Identifiable backup/restore test data.

Cleanup must avoid deleting non-test records. Log created records and cleanup methods.

## 11. Observability: Seeing Inside the System During Faults

### 11.1. Metrics

Useful metrics:

| Category | Metrics |
| --- | --- |
| Service | Successful transaction rate, error rate, latency percentiles |
| Infrastructure | CPU, memory, disk, network, connection pools |
| Database | Replication lag, connection errors, transaction rollbacks, recovery progress |
| Queue | Queue depth, oldest message age, consumer lag, retry count, DLQ count |
| Recovery | Time to detect, time to failover, time to restore, time to validate |
| Data | Booking count, duplicate count, missing record count, invariant violations |

Metrics must tie to targets and measurement methods. Low CPU does not prove service health; zero queue depth is not good news if producers cannot publish events.

### 11.2. Logs and Traces

Collect:

- Standardized timestamps and time zones.
- Correlation IDs / request IDs.
- Service, instance, region/zone.
- Error categories and dependencies.
- Retry attempts, event IDs, booking IDs.
- Failover states and recovery actions.
- Health check outcomes and verification transactions.

Never log tokens, passwords, secrets, or sensitive personal data. Enforce access controls and appropriate retention.

### 11.3. Synthetic Transactions

A synthetic transaction is a controlled probe transaction run periodically to check end-to-end completion of a representative journey.

For example, use a test account to create a dummy booking, verify status, and clean up per procedure. Synthetic tests catch outages early, yet must remain isolated from real data and avoid notifying real users.

## 12. Test Case Design and Practice Examples

### 12.1. Test Case: API Instance Stops

**TC-REL-API-FAILOVER-01 — Maintain transactions when an API instance stops**

- **Test basis:** hypothetical target: when one API instance fails, the system continues accepting bookings via remaining instances.
- **Preconditions:** resilience-test environment with at least two instances; monitoring and load balancer active; isolated test dataset.
- **Workload:** send periodic booking transactions at reference load.
- **Steps:** capture baseline → identify target instance → inject approved fault → continue transactions → observe traffic shift → restore instance → reconcile data.
- **Expected:** transactions succeed again within target; zero lost or duplicate Confirmed bookings; switchover errors stay within agreed criteria.
- **Evidence:** request IDs, timestamps, instance logs, load balancer events, booking records, latency/error metrics.
- **Initial status:** Not Run.

### 12.2. Test Case: Database Restore

**TC-RECOVERY-DB-RESTORE-01 — Restore bookings from backup**

- **Test basis:** RTO/RPO and requirement to preserve confirmed bookings.
- **Preconditions:** backup selected; isolated restore environment; data markers recorded.
- **Steps:** create test bookings → verify commit → run scheduled backup → simulate database loss in authorized environment → restore → start services → run probe transactions → reconcile data.
- **Expected:** surviving data matches RPO; booking flow recovers within RTO; no invariants violated.
- **Evidence:** backup ID, timestamps, restore logs, recovery timeline, record reconciliation, transaction outcomes.
- **Status:** Not Run prior to execution.

### 12.3. Test Case: Queue Worker Restart

**TC-REL-QUEUE-RESTART-01 — Worker resumes processing messages after restart**

- **Preconditions:** queue contains test messages; worker running; message IDs and states logged.
- **Steps:** send `BookingConfirmed` event → confirm broker acknowledgment → stop worker in test environment per script → restart worker → wait for processing → inspect Notification test sink.
- **Expected:** messages processed per delivery guarantee; zero lost broker-acknowledged events; duplicates do not generate extra notifications outside rules; queue backlog drains.
- **Evidence:** message IDs, delivery counts, worker logs, notification sink, queue metrics.
- **Status:** Not Run.

### 12.4. Scenario Summary Table

| ID | Failure Mode | Test Type | Primary Checkpoints |
| --- | --- | --- | --- |
| REL-01 | API process crash | Failover / recovery | Transactions and switchover time |
| REL-02 | DB primary unavailable | Failover | RTO, RPO, consistency |
| REL-03 | Worker crash | Restart / recovery | Message durability and duplicates |
| REL-04 | Queue backlog | Resilience / soak | Lag, drain rate, alerts |
| REL-05 | Calendar Provider timeout | Dependency resilience | Pending state, retries, reconciliation |
| REL-06 | Backup restore | Recovery | Data integrity, RTO/RPO |
| REL-07 | Network partition | Fault injection | Quorum, split-brain, degraded behavior |
| REL-08 | Long-running workload | Soak / endurance | Memory, connections, error trends |
| REL-09 | Zone outage | Disaster recovery | Service restoration, data loss |
| REL-10 | Failback | Recovery | Replication, write ownership, consistency |

## 13. Evaluating Results and Reporting Issues

### 13.1. Never Just Report "Recovered"

A recovery report must include:

- What failure was injected or observed?
- How were start and end timestamps defined?
- Which user transactions succeeded during the fault?
- Was any data lost, duplicated, or left in an invalid state?
- How did actual RTO/RPO compare against targets?
- Did operators need manual interventions?
- Did monitoring detect and alert properly?
- What untested risks or limitations remain?

### 13.2. Defect Report Example

**BUG-RECOVERY-001 — Confirmed booking disappears after database failover**

| Field | Hypothetical Content |
| --- | --- |
| Test ID | TC-REL-DB-FAILOVER-01 |
| Build / environment | booking-rc-X, resilience-test |
| Preconditions | Booking BK-900 confirmed and successfully read back |
| Steps | Create booking → record commit → trigger DB failover → wait for stabilization → query BK-900 |
| Expected | BK-900 still exists or holds recovery state per rules; within RPO |
| Actual | Query cannot find BK-900 post-failover |
| Evidence | Booking ID, commit timestamp, DB replication lag, failover logs, query result |
| Impact | Users could lose confirmed reservations |
| Suspected cause | Replica had not received transaction before promotion; needs verification |
| Severity / Priority | Suggested High/Urgent depending on project criteria |

This is a hypothetical example. Distinguish **actual observations** from root-cause hypotheses. A test can uncover a failure without yet confirming root cause.

### 13.3. Distinguishing Pass, Fail, Blocked, and Not Run

- **Pass:** recovery behavior and data/time criteria met under test conditions.
- **Fail:** RTO/RPO or invariants breached, or service fails to return to required functionality.
- **Blocked:** missing environment, backups, permissions, monitoring, or approvals for safe execution.
- **Not Run:** not executed within reporting scope.

Never mark Pass just because an instance booted or a health endpoint returned 200.

### 13.4. Example Test Summary

> On build `booking-rc-X` in `resilience-test`, the team tested single API instance restarts and Notification Worker restarts. New booking transactions continued succeeding after traffic rerouted; queued events drained after worker restart. Database restore and zone failover were not run because the backup environment is not yet confirmed. Current results support recoverability for the two tested scenarios, yet do not provide sufficient evidence for system-wide RTO/RPO. Complete restore testing, data reconciliation, and runbook review before making a release decision.

## 14. Risk-Based Test Selection and Exit Criteria

### 14.1. Prioritizing by Consequence and Likelihood

Questions guiding prioritization:

- If the database loses data, what is the impact?
- Can we recover from backups, and has it been tested?
- Which components are single points of failure?
- Does an external dependency outage halt the entire workflow?
- Could retries cause duplicates or load amplification?
- Which data cannot be recreated?
- Can the system sustain essential functions in degraded mode?
- Can incidents be detected before users report them?

### 14.2. Illustrative Risk Matrix

| Risk | Consequence | Priority Tests |
| --- | --- | --- |
| Loss of confirmed bookings | Business data loss, scheduling conflicts | Backup/restore, failover, data reconciliation |
| API instance stops | Booking disruption | Failover, restart, synthetic transactions |
| Worker stops | Delayed or lost notifications | Queue durability, restart, duplicate handling |
| External provider timeout | Calendar sync delayed or unclear state | Timeouts, retries, reconciliation |
| Queue backlog grows | Delayed events, system degradation | Soak, backpressure, alerts |
| Unusable restore | Unable to recover from disaster | Restore drills, runbook verification |
| Broken failback | Data loss or split-brain | Failback, replication, and consistency tests |

### 14.3. Exit Criteria

A reliability/recovery test cycle can conclude when:

- High-priority failure modes have corresponding tests or controls.
- RTO/RPO/SLOs have agreed sources and measurement methods.
- In-scope restart/failover/restore scenarios have been executed.
- Post-recovery data has been reconciled against invariants.
- Severe defects are resolved or have authorized risk sign-off.
- Blocked/Not Run tests and reasons are reported.
- Monitoring, alerts, runbooks, and owners have been reviewed.
- Environment limits and untested scenarios are clearly disclosed.

No fixed pass count replaces risk judgment. An unexecuted critical restore test matters far more than dozens of minor passing restart tests.

## 15. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Only checking process liveness | Misses services unable to complete transactions | Use synthetic transactions and verify final data |
| Having backups without test restores | Unknown whether backups actually work | Schedule restore drills and verify integrity |
| Confusing RTO with RPO | Sets wrong recovery targets | Track recovery duration and data-loss window separately |
| Only testing graceful restarts | Misses failover, network partitions, and data corruption | Analyze failure modes by risk |
| Only testing primary-to-replica failover | Misses failback and split-brain | Test both switchover and failback |
| Unlimited retries | Triggers cascading load or duplicates | Bound retries, add backoff, idempotency, and DLQs |
| Skipping data reconciliation post-recovery | Service runs with corrupted data | Check invariants, record counts, and states |
| Fault injection without stop conditions | Can cause out-of-scope damage | Approvals, blast radius caps, rollback, and monitoring |
| Treating sandbox as production proof | Overestimates reliability | State limitations and add appropriate checks |
| Reporting "recovered successfully" without timestamps | Cannot evaluate RTO/RPO | Record timeline, marker definitions, and probe transactions |

## 16. Practice Exercise: Testing Booking Service Recovery

### 16.1. Scenario

A release candidate has hypothetical targets:

- RTO for the booking flow ≤ 30 minutes after a primary database outage.
- RPO ≤ 5 minutes.
- Bookings returning Confirmed status must be preserved per data policy.
- If Notification Worker stops, broker-acknowledged events must not be lost.
- While the service is not fully recovered, UI must not display false booking success.

A hypothetical drill yields:

- Database failover completed in 12 minutes.
- API health endpoint returned 200 after 13 minutes.
- First test booking transaction succeeded after 19 minutes.
- One Confirmed booking prior to the incident did not appear post-failover.
- Reliable data is lacking to confirm commit timestamps and replication lag.
- Notification queue built a backlog, yet workers drained it after restarting.

**Tasks:**

1. Determine actual RTO based on the user transaction criterion rather than the health endpoint.
2. Evaluate whether RTO met the target.
3. Determine whether RPO compliance can be concluded and why.
4. Distinguish the observed failure from root-cause hypotheses.
5. List additional evidence needed to investigate the missing booking.
6. Design an independent restore test to verify backups.
7. Design a queue restart test checking message durability and duplicates.
8. Write a test summary for the decision maker.
9. State stop conditions if the drill continues impacting the environment.

### 16.2. Suggested Solutions

| Question | Guidance |
| --- | --- |
| Actual RTO | 19 minutes, assuming start is incident declaration and end is successful room booking transaction |
| RTO met? | 19 ≤ 30 minutes; met under hypothetical definition and timestamps |
| RPO met? | Inconclusive; a missing Confirmed booking signals potential breach, yet commit time, backup/replication point, and data scope need verification |
| Failure | Confirmed booking prior to incident is missing post-failover |
| Hypotheses | Replica lag or uncommitted/unreplicated transaction; needs logs/LSN/commit evidence |
| Queue | Verify broker-acknowledged messages, delivery counts, notification sink, and duplicates |
| Stop conditions | Stop if further data is lost, errors escape test scope, monitoring drops, or rollback loses certainty |

### 16.3. Example Conclusion

> During the database failover drill, the first booking transaction succeeded 19 minutes after the agreed incident start, within the 30-minute RTO. However, one booking Confirmed before the incident did not appear after failover; current evidence is insufficient to confirm RPO or data-loss root cause. The notification queue drained after worker restart, though event IDs require reconciliation to confirm zero drops or duplicates. Data recovery targets cannot yet be marked met; investigate commit/replication logs, execute a restore test, and re-evaluate before accepting risk.

### 16.4. Self-Assessment Criteria

A strong solution:

- Correctly distinguishes reliability, availability, resilience, and recoverability.
- Applies RTO/RPO by clear definitions.
- Measures recovery via real transactions and data states.
- Separates observations from root-cause hypotheses.
- Includes tests for restarts, failover, restores, or queue recovery by risk.
- Specifies safety prerequisites and stop conditions.
- Keeps conclusions within observed evidence.

## 17. Project Record Templates

### 17.1. Reliability Test Plan

~~~text
Test ID / Plan ID:
System / Build / Environment:
Reliability objective:
Failure mode:
Risk ID / Requirement:
Steady-state workload:
Fault injection / Trigger:
Expected behavior during failure:
Expected recovery behavior:
RTO / RPO / SLO:
Data integrity invariants:
Metrics / Logs / Traces:
Stop condition / Rollback:
Owner / Approver:
Evidence location:
Limitations / Residual risk:
~~~

### 17.2. Recovery Timeline

~~~text
Incident / Test run ID:
Fault start:
Detection time:
Declaration time:
Mitigation start:
Failover / Restore start:
Service health restored:
First successful user transaction:
Data validation complete:
Failback complete:
RTO calculation:
RPO calculation:
Missing / duplicate / inconsistent records:
Evidence and owner:
~~~

### 17.3. Backup Restore Record

~~~text
Backup ID / Type:
Backup timestamp:
Restore target:
Restore start / end:
Encryption key / configuration verified:
Database/service version:
Data validation method:
Record reconciliation:
Business invariant checks:
Measured RTO:
Measured RPO:
Issues / manual steps:
Result:
Approver / follow-up:
~~~

## 18. Summary: Reliability Must Be Proven Before, During, and After Incidents

Reliability and recoverability testing evaluate how a system **maintains functionality, tolerates faults, preserves data, and resumes operations** under defined conditions. A system cannot be deemed reliable merely because happy-path functional tests pass or processes can restart.

Connect these activities:

1. **Identify failure modes and risks:** what can fail, and what are the consequences?
2. **Lock down targets:** which reliability, availability, RTO, RPO, and data criteria apply?
3. **Design safe tests:** restarts, failover, backup/restore, dependency failures, queue recovery, or fault injection.
4. **Observe the entire flow:** metrics, logs, traces, user transactions, and final data.
5. **Reconcile post-recovery:** duration, data loss, duplicates, states, and invariants.
6. **Report limitations:** what was tested, what was skipped, and who owns residual risk.

The goal is not proving the system never fails. The goal is holding evidence that when faults happen, the system detects them, bounds the impact, preserves committed data, and recovers within agreed targets.
