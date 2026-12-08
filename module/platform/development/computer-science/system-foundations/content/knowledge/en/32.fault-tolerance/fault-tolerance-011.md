# Fault Testing, Recovery Drills, and Validating Operational Assumptions

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, learners connect operating systems, networking, storage, and distributed systems to explain how systems keep delivering service when components fail. This lesson belongs to the **Fault Tolerance** chapter and focuses on testing those mechanisms under controlled conditions: intentionally injecting faults, observing system responses, rehearsing recovery, and verifying the assumptions the design rests upon.

An architecture having replicas, backups, timeouts, or failover does not automatically tolerate faults well. Replicas might share the same failure domain; backups might fail to restore; timeouts might duplicate requests; failover might leave two nodes both believing they are primary. Only by testing both during failure and during recovery can operations teams know whether mechanisms actually work as intended.

## 1. From component faults to service incidents

Three concepts are commonly used in reliability analysis:

- **Fault:** an underlying cause capable of making a system misbehave, such as a failed disk, killed process, dropped network packet, or misconfiguration.
- **Error:** an internal system state that deviated from correctness, such as inconsistent in-memory data or a lagging replica.
- **Failure:** a service failing to deliver promised behavior, such as timed-out requests, unreadable data, or wrong outputs returned.

A fault does not always lead to a failure. If one drive in a RAID array fails while the system keeps reading/writing from remaining drives, a fault occurred yet the service continues. Conversely, a minor DNS or certificate misconfiguration can prevent healthy components from connecting and trigger a widespread failure.

**Fault tolerance** is the ability to keep delivering service at an acceptable level when faults occur. **Recoverability** is the ability to return the system and its data to proper operating state after an incident. Testing must validate both: how the system degrades while faults persist and whether it returns to a correct state once faults are cleared.

## 2. Identifying assumptions to verify

Every system design rests on assumptions: a node can fail independently of peers; networks between zones can sever; timeouts are short enough to detect unresponsive nodes; retries do not duplicate transactions; backups restore within target windows.

Before injecting faults, turn each critical assumption into an observable, testable statement:

| Assumption | Verification method |
|---|---|
| A process can stop while the service keeps running | Kill one instance; verify traffic shifts to surviving instances and requests succeed |
| A replica can take over when the primary disconnects | Isolate the primary; observe election conditions, failover duration, and write authority |
| Retries do not create duplicate transactions | Drop a response after the server commits; let the client retry and verify only one business effect occurs |
| Backups suffice for restoration | Restore into an isolated environment; inspect data, application startup, and completion time |
| Alerts detect incidents promptly | Inject a defined fault; measure elapsed time from fault start to alert delivery and on-call acknowledgment |
| Dependent systems can slow down or stop | Inject latency or sever connections to a dependency; verify timeouts, retry bounds, and degraded responses |

Assumptions must specify operating conditions. "We have replicas" is not enough; verify whether replicas sit on separate hosts, racks, zones, or administrative accounts. "We run daily backups" is not enough; verify which data is backed up, whether snapshots are consistent, and who last tested restoration.

## 3. Types of faults worth testing

Do not test only killing a process. Real systems face hardware faults, software bugs, network faults, overload, bad data, and human operational errors.

| Fault category | Injection examples | Behaviors to verify |
|---|---|---|
| Process and node | Kill process, reboot machine, terminate container | Supervisor restarts; traffic rebalances; no committed state lost |
| Network | Packet loss, added latency, connection resets, node partitions | Bounded timeouts; no infinite waits; quorum/failover behaves properly |
| Resources | CPU saturation, out-of-memory, file descriptor exhaustion, nearly full disk | Backpressure, resource caps, alerts, controlled error handling |
| Storage | Temporarily unreachable volume, read/write errors, out of space | No false write confirmations; data recoverable; errors observable |
| Dependencies | Unresponsive DB, cache, DNS, auth service, or external API | Timeouts, circuit breakers, fallbacks, and retry budgets work properly |
| Data and messages | Duplicate messages, out-of-order arrival, malformed payloads, partial processing | Input validation, idempotency, dead-letter handling, and replay capability |
| Config and certs | Misconfiguration, expired secrets, invalid certificates | Pre-deploy validation, rollback, pre-expiration alerts |
| Operations | Bad release deployed, accidental command, accidental data deletion | Approval gates, rollbacks, restoration, and effective access controls |

Fault scope should reflect real failure domains: process, host, rack, availability zone, region, network, cloud account, or provider. Two replicas on different hosts sharing the same power rack or zone can still fail together from a single shared outage.

## 4. Designing a controlled fault experiment

Good experiments begin with a hypothesis and success criteria, not by running a random fault generator.

### 4.1. Execution workflow

1. **Form a hypothesis:** specify the injected fault and expected behavior. Example: "When one API instance stops abruptly, new requests continue succeeding via remaining instances within 30 seconds; zero committed transactions are lost."
2. **Define blast radius:** specify environment, service, node, traffic percentage, and duration. State explicitly which components may be impacted.
3. **Record baseline:** measure success rate, latency, throughput, queue depth, errors, and replica state prior to injection.
4. **Set abort conditions:** define error rates, latency spikes, or availability drops that mandate immediate termination.
5. **Inject one deliberate fault:** change one primary variable per run to simplify causal analysis.
6. **Observe behavior:** inspect metrics, logs, traces, alerts, data state, and client behavior.
7. **Restore environment:** remove the fault, confirm nodes/dependencies return to health, and verify data synchronization.
8. **Evaluate hypothesis:** record passes, failures, detection time, recovery time, and user impact.
9. **Track remediation:** assign owners and deadlines for fixes, then re-run relevant experiments.

### 4.2. Choosing testing scope

Start small and escalate progressively:

- **Component testing:** simulate faults inside functions, modules, or adapters via mocks, fakes, or test-level fault injection.
- **Integration testing:** stop a dependency, slow down a database, or sever links between two components in staging/test environments.
- **System drills:** restore backups, shift regions, fail over databases, or recover lost nodes using real runbooks.
- **Chaos engineering:** run hypothesis-driven fault experiments on live systems to uncover unexpected behaviors. Chaos engineering demands explicit scope, control, observability, and abort switches; it never means breaking things recklessly.

Escalate scope only after understanding impacts at the previous tier. Production experiments require tight blast radius, designated owners, live monitoring, and verified kill/rollback switches. Never inject a fault capable of irreversible data loss in production just to prove backups work.

### 4.3. Sample experiment card

```text
Name: API continues serving when one instance stops
Hypothesis: Load balancer pulls the failed instance and requests keep succeeding.
Scope: One instance in staging; 10% synthetic load.
Fault: Terminate the API process on the selected instance.
Metrics: 2xx/5xx rates, p95 latency, healthy instance count, client retries.
Pass criteria: Success rate returns to target within 30 seconds;
               zero committed transactions lost.
Abort criteria: Error rate exceeds agreed threshold or impact leaks outside scope.
Recovery: Restart instance, verify health and state synchronization.
Outcome: Record metrics, deviations, root causes, and follow-up actions.
```

Thresholds above are illustrative. Each system must choose thresholds aligned with its SLOs, load profile, and real serving capacity.

## 5. Scenario-based recovery drills

Recovery drills exercise executing a recovery workflow under near-real incident conditions. A runbook is only valuable if an on-call engineer can follow it, holds the required permissions, and meets target timelines.

### 5.1. Recovering a process or node

Scenario: a process crashes or a host becomes unresponsive.

- Verify monitoring detects the failure via health checks, heartbeats, or timeouts.
- Confirm load balancers stop routing requests to the failed node.
- Verify supervisors or orchestrators restart the process per policy.
- Inspect local state, temp files, locks, and interrupted jobs.
- Verify the node rejoins traffic only after passing real health checks, not merely because the process exists.

### 5.2. Regional failover and recovery

Scenario: a primary node or entire region becomes unreachable.

- Verify election or role-transfer criteria.
- Confirm only one node holds write authority if single-writer is required.
- Measure detection, election, traffic shift, and replication restoration times.
- Verify the returning old node cannot write stale data.
- Verify supporting dependencies—DNS, secrets, certificates, network routes, and permissions—are also ready in the standby region.

Failover succeeds only when the service truly operates and data satisfies consistency commitments. A dashboard showing a replica "healthy" means little if it lacks recent data or cannot assume primary authority.

### 5.3. Backup restoration

Scenario: data is deleted, corrupted, or inaccessible and must be restored from backup.

1. Select a backup and confirm its data point in time.
2. Restore into an isolated environment or designated target resource.
3. Replay transaction logs or incremental backups if required by the workflow.
4. Verify checksums, row counts, referential integrity, and business invariants.
5. Start the application against restored data and run representative read/write checks.
6. Record restoration duration, latest recoverable data point, and any manual steps needed.

Backups are trustworthy only once restored and verified against integrity checks. Existing backup files or "job succeeded" notifications do not prove restoration works.

### 5.4. Recovering from dependency failures

Scenario: a database or external API stops responding and later recovers.

- Verify waiting requests are bounded by timeouts and deadlines.
- Confirm circuit breakers open past thresholds and allow probes only during recovery windows.
- Confirm retries apply backoff, jitter, and attempt caps.
- Verify queues do not grow unbounded while the dependency is down.
- Once the dependency recovers, check that backlogs drain at a controlled pace without triggering retry storms.

## 6. Validating RTO and RPO

Two common objectives in business continuity and disaster recovery planning:

- **RTO (Recovery Time Objective):** the maximum acceptable outage duration before the service must recover to a defined operational level.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as the time gap between the incident and the latest recoverable consistent data point.

For example, an RTO of 2 hours and an RPO of 15 minutes. After an incident, the service must return to acceptable operation within 2 hours; recovered data may lack at most 15 minutes of changes preceding the incident, per agreed definitions and scope.

RTO and RPO are targets to verify via drills, not guarantees bought automatically by adding replicas or enabling backups. Measure real intervals:

| Milestone | Meaning |
|---|---|
| Incident starts | Time when service or data stops meeting commitments |
| Detected | Monitoring or users notice the incident |
| Mitigation starts | On-call acknowledges alert and begins executing runbook |
| Service restored | Representative requests succeed within target thresholds |
| Data verified | Data integrity checks finish and safe transactions resume |

Do not stop the RTO clock the moment a process starts or a node reports healthy. The service must handle critical user workflows. Likewise, base RPO on the verified consistent restored data point, not merely when a backup file was created.

## 7. Verifying data correctness during recovery

A service may come back online with corrupted data. Therefore, drills must check business invariants and how partial operations behave.

### 7.1. Retries and idempotency

Suppose a client requests order creation. The server records the order successfully, but the response drops on the network. Unaware of the result, the client retries. Treating the second call as a brand-new transaction creates two orders.

Mitigate this with request IDs or idempotency keys. The server stores keys alongside outcomes; upon receiving the same key again, it returns the stored result instead of executing again. Tests should simulate faults occurring right after commit but before the client receives the response.

### 7.2. Replay and duplicate message handling

After recovering consumers or message brokers, some messages may be redelivered. Consumers need defined handling for duplicates, out-of-order arrival, and poison messages—using deduplication keys, sequence numbers, transactional outbox/inbox, or idempotent operations depending on architecture.

Drills should verify:

- Do already-committed messages trigger duplicate side effects when reprocessed?
- Are uncommitted messages replayed properly?
- Do poison messages stall queues forever, blocking healthy messages?
- During replay, does the system preserve required ordering without overwhelming dependencies?

### 7.3. Split-brain and write authority

In primary/replica setups, network partitions can make two nodes each think the other died. If both accept writes, the system creates two diverging histories. Quorums, leases, or fencing tokens help guarantee only the authorized node can write.

During partition drills, verify whether the disconnected node is actually blocked from writing. When the old node returns, its data must be reconciled, synced, or discarded per explicit procedures. Never check only that the standby promoted to primary.

## 8. Monitoring, logs, traces, and test evidence

Fault testing is valuable only when teams can observe what the system actually did. Combine multiple observability sources:

- **Metrics:** availability, error rate, p50/p95/p99 latency, throughput, queue depth, CPU, memory, disk, network, replica lag, and retry rate.
- **Logs:** fault start times, error detection, failover actions, runbook step results, and errors during recovery.
- **Distributed traces:** which services a request traversed, where it waited, which dependency timed out, and how many retries occurred.
- **Health checks:** distinguishing process liveness from readiness to take new work and dependency state.
- **Audit trail:** who made changes, which tool injected faults, what scope was impacted, and who verified test completion.

Metrics to measure directly in every drill:

| Metric | Interpretation |
|---|---|
| Detection time | Elapsed time from fault start until systems or on-call detect it |
| Failover time | Time to switch to alternate instance/node/region and resume serving |
| Recovery time | Time for service and data to return to acceptable levels |
| Data loss window | Unrecoverable data gap relative to incident timestamp |
| Error budget consumed | Impact of the experiment or incident on reliability targets |
| Retry amplification | Extra requests/tasks generated by retries relative to baseline load |
| Queue drain time | Time to clear accumulated backlog after dependency recovery |

Measurements must follow consistent definitions. For instance, detection time can stop when an alert fires or when an engineer acknowledges it—two very different numbers. Document definitions so drills remain comparable over time.

## 9. Runbooks and post-drill improvements

Runbooks must be detailed enough for an on-call engineer who did not design the system to execute. Every step should state entry conditions, exact commands or actions, expected output, verification checks, and rollback steps if that step fails.

After each drill:

1. Record the hypothesis, scope, fault, timestamps, and system version.
2. Compare outcomes against pass criteria and committed RTO/RPO.
3. Identify gaps between actual behavior and design assumptions.
4. Separate technical bugs, observability blind spots, missing permissions, and unclear runbook steps.
5. Create remediation actions with owners and deadlines.
6. Update documentation, dashboards, alerts, and runbooks.
7. Re-run the scenario after fixes to confirm resolution.

Never declare a drill successful just because nothing crashed during the run. If the injected fault failed to reproduce the condition required by the hypothesis, the test lacks evidence. If operators relied on undocumented tribal knowledge, the process remains fragile whenever that individual is unavailable.

## 10. Key takeaways

- A fault is the cause, an error is an incorrect internal state, and a failure is the service failing its commitments. Fault-tolerant mechanisms can absorb faults before they become failures.
- Every experiment should begin with a measurable hypothesis, clear blast radius, baseline metrics, abort conditions, and a recovery plan.
- Testing should cover process, node, network, resource, storage, dependency, data, configuration, and operational faults.
- Recovery drills must validate both service availability and data integrity. Backups are trustworthy only after successful restoration and integrity verification.
- RTO measures service recovery time; RPO bounds acceptable data loss. Both must be verified with real measurements.
- Retries, replays, and failovers can introduce duplicates or split-brain; test idempotency, write authority, and resynchronization procedures.
- Metrics, logs, traces, health checks, and audit trails supply evidence to evaluate system responses.
- Every drill should yield concrete improvements and be re-tested after fixes.

A truly fault-tolerant system does not merely display redundancy on an architecture diagram. Engineering and operations teams must prove through testing that faults are detected, impacts are contained, data is protected, and services recover within committed timelines.
