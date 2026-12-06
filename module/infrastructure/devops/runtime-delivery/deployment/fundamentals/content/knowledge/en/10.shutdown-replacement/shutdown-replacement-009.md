# Verifying Behavior on Timeouts or Sudden Host Loss

A service may run smoothly under normal conditions yet misbehave when a request times out, a process stops mid-flight, or a server suddenly loses power. For instance, a client receives a timeout while creating an order and retries the request; the first request had already committed to the database before the response returned, causing the system to create two orders. Another worker might lose its host after pulling a message but before acknowledging completion. Without verifying these scenarios, teams cannot know if data is preserved, work is safely reprocessed, or the service recovers properly.

Failure testing must verify both **recoverability** and **post-recovery correctness**. Seeing a new instance created or a process restarted only proves the replacement mechanism ran to some extent. Teams must also inspect requests, transactions, messages, storage state, and business outcomes after the incident.

## 1. Distinguishing timeouts, process crashes, and host failures

These failures can produce similar symptoms on the client side, yet their scope and impact differ.

- **Timeout:** a component does not receive a result within the specified deadline. The request may be canceled at the client, proxy, application, or dependency. A timeout alone does not prove server-side execution stopped.
- **Process crash:** a process exits abnormally due to runtime faults, out-of-memory errors, signals, or application bugs. The host and other processes may continue running.
- **Forceful process termination:** a process is terminated without allowing its shutdown handler to run, such as SIGKILL. In-flight work may be abandoned.
- **Host failure:** a physical machine, VM, or node loses power, suffers a kernel panic, fails at the hypervisor, or becomes completely isolated. Multiple processes on the same host can vanish simultaneously.
- **Network partition:** processes and hosts keep running yet lose communication with certain components or the control plane. The system may not immediately distinguish a dead host from a disconnected one.
- **Storage failure:** storage devices, volumes, or paths encounter faults. Processes may stay alive while unable to durably read or write data.

| Scenario | What may keep running | Primary risk |
|---|---|---|
| Client timeout | Server or database continues processing | Client resends an already-completed operation |
| Process crash | Host, database, or broker outside the process | In-flight work is interrupted |
| Sudden host loss | Other hosts and services | Simultaneous loss of multiple replicas, failover, or capacity shortage |
| Network partition | Both sides of the partition may keep running | Both sides claim to be the valid owner |
| Storage failure | Processes and network may remain active | Non-durable writes, inconsistent data, or inaccessible data |

Do not use a single test to represent every failure mode. For example, killing a process with SIGKILL tests sudden application loss, but does not fully simulate host failure, network partition, or storage disconnection.

## 2. Timeout does not mean the operation was canceled

A timeout usually means the caller stopped waiting for a result. It does not automatically cancel work at every downstream layer.

Suppose a client sends an order-creation request:

1. The API receives the request and starts a transaction.
2. The database writes the order and commits.
3. The API prepares to return the response.
4. The network drops or the client's deadline expires.
5. The client sees a timeout and does not know whether the transaction committed.

At this point, the operation may already have succeeded even though the client never received confirmation. If the client resends it as a brand-new operation, the system may create duplicate records.

Distinguish between:

- **Request timeout:** caller did not receive a response within the deadline.
- **Execution timeout:** application or dependency actively limits execution duration.
- **Cancellation:** a component receives a cancel signal and attempts to halt work.
- **Deadline propagation:** remaining time budget is passed across services so requests do not keep running endlessly downstream.

Cancellation can also arrive too late. Once a transaction has committed or an external provider has executed a command, dropping the connection cannot undo that side effect. Therefore, design operations so status can be queried after timeouts and retries can be handled safely.

### Propagating deadlines across layers

A request may traverse client, API gateway, service, database, and external services. Each layer needs timeouts aligned with the overall deadline. If downstream components run longer than the request's remaining budget, work consumes resources after the caller has already given up.

Best practices:

- Set an end-to-end deadline for the journey.
- Propagate deadlines or cancellation contexts across internal calls.
- Allocate reasonable budgets to dependencies within remaining deadline time.
- Configure timeouts for connections, reads/writes, queries, and background work.
- Log which layer timed out and whether the operation committed.
- Never retry endlessly; enforce retry budgets and backoff with jitter.

Timeouts must reflect latency profiles and service goals. Timeouts set too short increase false failures; timeouts set too long tie up resources and delay failure detection. Measure p95/p99, normal processing times, and dependency recovery times before picking thresholds.

## 3. Designing safe retries with idempotency

Retries are needed for transient failures, yet retrying a non-idempotent operation can cause repeated side effects.

An **idempotent** operation produces the same observable result when executed multiple times with the same identifier or intent. For example, "set order status to Canceled" can be designed to be idempotent. "Create a new payment transaction" is not inherently idempotent if each call creates a distinct transaction.

For resource creation or payment operations, use idempotency keys:

1. Client generates a unique key for a single business intent.
2. Client sends the key with the request.
3. Server persists the key and processing state in a consistent data store.
4. Upon receiving the same key again, the server returns the stored result or in-progress status instead of producing a new side effect.
5. If the key is reused with a different payload, the server rejects or handles it per explicit policy.

Illustrative example:

~~~http
POST /orders
Idempotency-Key: 9b8f2c1e-7a44-4d6b-a6c2-41f4f1c5a001
Content-Type: application/json
~~~

Keys must remain stable across retries of the same intent, have an appropriate retention period, and be collision-resistant. Persisting the key and result must coordinate with the business transaction; if the key commits without the order, or vice versa, the system remains in an ambiguous state.

For external services like payment gateways, use provider-supported idempotency features when available and store transaction reference IDs for reconciliation. Never assume a client timeout means the provider never received the request.

Apply retries only to failures classified as retryable. Validation, authorization, or malformed-request errors are generally not solved by retrying. Use exponential backoff, jitter, attempt caps, and total retry duration limits to prevent retry storms when a dependency degrades.

## 4. Verifying transaction and data consistency

A process can lose connectivity right while a transaction is running. The client-side outcome may be unclear: the transaction never started, rolled back, committed, or committed successfully while the response was lost.

Tests must determine how the system handles each case:

- Failure happens before the transaction begins.
- Process stops while the transaction is uncommitted.
- Database commits, but the application loses connection before receiving confirmation.
- Application receives commit confirmation, yet dies before emitting the next event.
- A multi-step workflow across multiple services completes partially.

ACID database transactions guarantee atomicity within their own transaction scope. That does not automatically ensure atomicity for workflows spanning multiple services, databases, or external providers.

For multi-step operations, design suitable recovery mechanisms:

- **Transactional outbox:** write business changes and outbound events in the same transaction; a publisher delivers events afterward and can safely resend.
- **Inbox/deduplication:** consumers store processed message identifiers to detect redelivery.
- **Saga/compensating actions:** define compensating steps for completed stages when a later stage fails.
- **Reconciliation:** compare state across systems to catch missing, duplicate, or ambiguous transactions.
- **Checkpointing:** persist progress for long jobs so execution resumes after process or host loss.

Tests must verify final data using controlled queries or reconciliation. An API returning HTTP 500 after a failure does not prove the transaction rolled back; likewise, returning HTTP 200 does not prove all downstream side effects completed.

## 5. Verifying workers and messages when processes or hosts vanish

Message brokers typically offer delivery guarantees via acknowledgements, visibility timeouts, or consumer leases. When a worker disappears suddenly, the broker can redeliver messages once it detects the consumer is gone.

Two orderings commonly cause bugs:

- **Ack before durable persistence:** the worker acknowledges the message and dies before saving results; the message may not be redelivered and work is lost.
- **Persist results before ack:** the worker saves results and dies before acknowledging; the message may be redelivered and cause duplicate side effects if the handler is not idempotent.

The common pattern is at-least-once processing paired with idempotent consumers or deduplication. Teams must verify actual broker semantics, because ack timing, visibility timeouts, and redelivery rules vary across platforms.

A worker test should:

1. Send messages with test identifiers into an isolated queue or topic.
2. Confirm the worker received and began processing them.
3. Inject a failure at a defined checkpoint, such as right after reading the message or right after writing data.
4. Let the broker detect consumer disconnection and perform redelivery per configuration.
5. Verify the message eventually completes or routes to the dead-letter queue per policy.
6. Reconcile data to ensure no lost or duplicated side effects.
7. Check queue lag, delivery counts, and recovery duration.

Do not send test messages into production queues if handlers trigger payments, emails, webhooks, or irreversible actions. Use isolated environments, synthetic data, and sandbox endpoints.

## 6. Distinguishing process loss from host loss and network partitions

These three scenarios require distinct tests.

### Process loss

Only the process terminates; the host stays up. Use fault injection in a test environment to kill a process handling active requests or jobs. Check whether the process supervisor restarts properly, logs record the exit, and interrupted work is reprocessed.

### Host loss

A host or node stops operating. Processes on that host disappear together. The orchestrator must detect the unhealthy node, exclude workloads from traffic routing, and schedule replacements on other hosts if capacity permits.

Verify:

- Detection time for host loss and provisioning time for replacements.
- Remaining capacity while waiting for replacements.
- Safe reattachment of volumes or storage.
- No two writers simultaneously accessing a volume if storage does not allow concurrent access.
- Durably acknowledged writes remain intact after failover.
- Replicas and quorum continue meeting consistency policies.

### Network partition

A host may keep running while unable to reach the control plane, database, or peer nodes. This is hazardous because the isolated host may keep writing data after the cluster has elected a new leader.

Systems using leases or leader election must prevent old writers from continuing after losing authority. **Fencing tokens** are one approach: each new grant issues an incrementing token, and storage or write targets reject operations carrying stale tokens. Leases need TTLs and renewal rules; relying purely on "missed heartbeats" can trigger split-brain.

## 7. Testing service manager and orchestrator recovery

Auto-restart and instance replacement mechanisms should be validated under controlled scenarios.

For a single-host service manager, test abnormal process exits, restart policies, restart limits, and logs. For a container orchestrator, test container crashes, Pod deletions, disconnected nodes, and workload rescheduling.

Distinguish between:

- **Restart process/container:** recreating the process within the same workload or runtime environment.
- **Replace instance:** provisioning a new instance to replace an old one.
- **Reschedule:** moving a workload to a different node.
- **Failover:** transferring serving roles or write authority to another replica.
- **Restore:** recovering data or state from backups, snapshots, or logs.

These operations are not equivalent. Restarting a stateless process can be fast, whereas database failover requires identifying an up-to-date replica, shifting write authority, and fencing old writers. Restarting a service does not recover lost data.

During testing, record timestamps from fault injection to detection, traffic rerouting, new instance creation, readiness achievement, and business verification completion. That provides empirical recovery measurements.

## 8. Test scenario matrix and expected results

Use the following matrix to design test cases. Pick exact thresholds based on service SLOs, architecture, and risk profile.

| Fault scenario | Behavior to verify | Evidence |
|---|---|---|
| Client timeout after sending request | Operation status is queryable; retries do not create duplicate side effects | Idempotency records, transaction state |
| Slow dependency responses | Deadlines enforced; resources released; retries bounded | Timeout logs, connection pool metrics, retry metrics |
| Process killed while handling request | Transactions remain valid; new instances serve properly | DB verification, restart events, smoke tests |
| Worker lost after receiving message | Message redelivered or handled per policy; no lost results | Broker delivery counts, dedupe records |
| Sudden host power-off | Workloads replaced; capacity and data preserved per targets | Node events, failover time, data reconciliation |
| Network partition between nodes | No two valid writers; leadership transfers safely | Leases, fencing tokens, write audits |
| Temporary storage unavailability | Application fails/retries per policy without false success | Storage errors, transaction logs |
| Shutdown exceeds grace period | Force stop recorded; interrupted work recovers | Termination events, replay logs, duplicate checks |
| New replica slow to start | Traffic arrives only after readiness passes | Readiness transitions, load balancer logs |
| Database failover | New replica meets RPO data; applications reconnect | Replication lag, commit audits, query checks |

Do not stop at verifying "the new instance is Running." For every scenario, verify data, messages, requests, and business outcomes are in valid states.

## 9. Designing safe fault injection and chaos experiments

Fault injection deliberately introduces controlled faults to observe system behavior. Chaos engineering extends this with bounded hypotheses and experiments to validate resilience under realistic conditions.

An experiment should define:

1. **Hypothesis:** describe expected behavior. For example: "If a worker dies mid-processing, the message is redelivered and the business result is written exactly once."
2. **Scope:** identify affected services, instances, nodes, tenants, or traffic slices.
3. **Baseline:** capture health, latency, error rate, queue lag, and data state before the test.
4. **Guardrails:** set abort thresholds if impact exceeds acceptable bounds.
5. **Fault injection:** inject a single fault type over a defined interval.
6. **Observation:** collect logs, metrics, traces, events, and data states.
7. **Recovery:** halt the experiment, restore infrastructure, and verify components return to normal.
8. **Reconciliation:** inspect data, messages, side effects, and recovery duration.
9. **Conclusion:** record whether the hypothesis held or failed, root causes, and follow-up actions.

Start in isolated or staging environments with synthetic data. When running in production, keep scope narrow, duration short, owners assigned, automated abort triggers configured, and a recovery plan approved. Avoid injecting multiple simultaneous faults, as doing so obscures root causes and may exceed intended recovery capacity.

Useful fault injection exercises:

- Add latency or packet loss to a dependency.
- Briefly sever database or broker connectivity.
- Terminate a worker process between checkpoints.
- Isolate a node from the network.
- Shut down a test VM or node.
- Controlledly fill a test filesystem to observe disk-full behavior.
- Slow down storage or throttle I/O to verify timeouts and backpressure.

Every experiment requires a rollback method and stop criteria before starting.

## 10. Measuring recovery time and data loss exposure

Two standard targets evaluate resilience:

- **RTO (Recovery Time Objective):** maximum downtime an organization tolerates for a service or process.
- **RPO (Recovery Point Objective):** maximum age of data loss tolerated during recovery.

For example, a 10-minute RTO means targeting service restoration within 10 minutes after an in-scope incident. A 1-minute RPO means tolerating recovery to a data point up to roughly 1 minute prior to the incident, per agreed measurement rules.

RTO/RPO are targets, not proof the system achieves them automatically. Measure them through testing:

- Timestamp when the fault started.
- Timestamp when the system detected the fault.
- Timestamp when traffic shifted or replacement instances began serving.
- Timestamp when readiness passed.
- Timestamp when business journeys functioned again.
- Latest durably confirmed data point.
- Number of records, messages, or transactions needing replay/reconciliation.

Do not measure only Pod creation or process startup times. A service is recovered only when users can complete required tasks and data satisfies consistency conditions.

## 11. Observing and collecting evidence during tests

To interpret results accurately, correlate fault injection timestamps with system events. At minimum, retain:

- Fault injection start and end timestamps.
- Involved services, versions, artifact digests, instances, and nodes.
- Masked request IDs, correlation IDs, or idempotency keys.
- Process exit codes, restart counts, node conditions, and orchestrator events.
- Timeouts at client, gateway, service, and dependencies.
- Database transactions, replication lag, and failover status.
- Message delivery counts, ack/requeue events, dead-letter counts, and queue lag.
- Health/readiness transitions, error rates, latencies, and saturation.
- Recovery duration and data reconciliation results.

Combine logs, metrics, and traces to build a timeline. For instance, a trace may show a request reaching the database and waiting; database logs confirm commit; then the client times out before receiving the response. Without linked timestamps, teams can mistake a timeout for a rollback.

Avoid logging sensitive payloads, access tokens, passwords, or personal data in test reports. Use synthetic identifiers and controlled data.

## 12. Common mistakes when testing timeouts and host failures

| Symptom | Possible cause | Investigation path |
|---|---|---|
| Client retries create duplicate records | Missing idempotency key or non-atomic key storage | Check keys, transactions, and deduplication |
| Client times out while server runs long | Cancellation not propagated or dependency lacks cancel support | Check deadline propagation and per-layer timeouts |
| Worker loses messages after crash | Acked before durable result persistence | Check commit/ack order and redelivery |
| Worker creates duplicate side effects | Commit succeeded before crash prior to ack | Check idempotent handlers and inbox/dedup |
| Two nodes write concurrently | Network partition without fencing | Check leader leases, fencing tokens, and storage enforcement |
| Host replaced yet data is stale | Replication lag or persistence missed RPO | Check replication, durable commits, and failover policy |
| Failover takes too long | Detection timeout, insufficient capacity, or slow readiness | Measure detection, scheduling, and startup phases |
| Process-kill test passes yet host loss fails | Test scope did not simulate node, network, or storage loss | Add separate experiments per failure domain |
| Service Running yet business flow broken | Checked only process or simplistic health endpoint | Run synthetic journeys and data reconciliation |
| Retry storm after dependency recovery | Simultaneous retries lacking jitter or budgets | Check backoff, circuit breakers, and concurrency caps |

When a test fails, preserve evidence and identify the failing layer before changing configurations. Simply raising timeouts or retry counts can mask root causes while leaving data loss or duplicate side-effect risks intact.

## 13. Checklist for verifying timeouts and sudden host loss

Before concluding recovery mechanisms are reliable, confirm:

- [ ] Timeouts, process crashes, host failures, network partitions, and storage failures are tested distinctly.
- [ ] Deadlines propagate across layers and work does not continue indefinitely after callers give up.
- [ ] Operation outcomes can be queried when clients time out with uncertain commit status.
- [ ] Retries have limits, backoff, jitter, and idempotency for operations with side effects.
- [ ] Transactions and durable data are verified after mid-flight process termination.
- [ ] Workers implement appropriate ack/requeue, redelivery, and deduplication mechanisms.
- [ ] Host failure is tested separately from process crash; network partitions are tested separately.
- [ ] Leases, leader election, and fencing prevent old writers from writing after failover.
- [ ] Service managers/orchestrators detect failures, replace instances, and preserve capacity.
- [ ] Storage, volumes, and replicas recover per defined data policies.
- [ ] Synthetic tests verify business journeys after the system reports Ready.
- [ ] Actual RTO/RPO are measured from test outcomes and compared against targets.
- [ ] Fault injection defines scope, guardrails, abort conditions, and recovery plans.
- [ ] Logs, metrics, traces, and reconciliation evidence suffice to reconstruct timelines.

Verifying timeouts and sudden host loss reveals what the system actually does when operations cannot follow the happy path. A reliable recovery mechanism restores serving capability, preserves data within RPO, meets RTO, and reprocesses work without creating erroneous or duplicate side effects. Only by verifying both operational state and business outcomes after faults do teams have proof that shutdown and replacement withstand unexpected failures.
