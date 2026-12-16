# Restarting a Process While Requests or Work Are Still In Progress

In a system serving users, a process may need to restart due to deploying a new version, changing configuration, self-healing after an error, scaling, replacing a node, or scheduled maintenance. At the time of restart, the process may be handling HTTP requests, holding database transactions, sending commands to dependencies, or processing a message in a queue. If the process stops abruptly, clients may receive timeouts even though side effects already occurred; messages may be redelivered; data may remain in an intermediate state; or new requests may be routed to an unready instance.

Reliability testing must prove that the system handles these situations properly. For in-flight requests, define which requests are allowed to finish, which are canceled, and what outcome clients must receive. For background work, define acknowledgement timing, checkpoints, leases, and how processing resumes after restart. For the new process, verify startup, readiness, and the ability to receive traffic once dependencies and internal state are ready.

This lesson focuses on restarting a process while requests or work are still running. Topics include graceful shutdown, forced termination, traffic draining, transaction and message handling, post-restart readiness, fault scenario design, recovery time measurement, and data verification. The objective is to avoid losing work, avoid duplicate side effects, and keep SLIs/SLOs within committed limits.

## 1. Restart Types and Scope of Impact

A restart is the process of terminating one process and launching a new process to continue serving its role. Distinguish process restart from container replacement, Pod replacement, node migration, or failover to another instance. These events can have different blast radii and interruption durations.

| Scenario | What Happens | Risks to Test |
|---|---|---|
| Graceful restart | Process receives a stop signal and has time to complete work | Incomplete drain, shutdown hook timeout |
| Forced termination | Process stops immediately or does not run cleanup | Interrupted requests, message redelivery, unknown transaction outcomes |
| Rolling restart | Replaces instances one by one while others continue serving | Reduced capacity, traffic concentration, old/new versions running concurrently |
| Restart after crash | Process exits due to error or is terminated by runtime/OS | State recovery, replay, duplicates, and startup duration |
| Health-probe-triggered restart | Orchestrator restarts a process deemed unhealthy | Overly sensitive probes causing restart loops, or faulty probes masking errors |
| Node/container replacement | Execution environment of the process is replaced | Loss of local state, volume/network changes, traffic routing shifts |

Do not treat all restarts as equivalent. Graceful shutdown may finish in-flight requests; forced termination usually gives the application no chance to run cleanup. Restarting a process while preserving its volume behaves differently from replacing a node and losing local disk. Test scenarios must specify the stop mechanism, retained resources, and replacement scope.

## 2. Identifying Requests and Work That May Be In Progress

Before designing tests, list all types of work that may exist at restart time:

- Short requests that can complete within a few hundred milliseconds.
- Long requests, such as exports, aggregate queries, or uploads.
- Streaming requests or long-lived connections.
- Database transactions currently reading or writing.
- Requests that have called a dependency but not yet received a response.
- Messages received by a consumer but not yet acknowledged.
- Background jobs executing multi-step workflows.
- Batches writing checkpoints or updating multiple records.
- Tasks holding leases, locks, or reservations.

For each type, determine the start point, commit point, side effects, deadline, and allowed outcomes when the process stops. A request may have sent a payment call without receiving a reply; a worker may have written to the database without acknowledging the message. These are critical boundaries to avoid falsely concluding that work did not happen merely because the process has not returned a result.

### 2.1. Classifying by Resumability

| Work Type | Selectable Behavior | Prerequisites |
|---|---|---|
| Short request without side effects | Finish before shutdown or cancel and let client retry | Clear deadlines and responses |
| Write request | Complete transaction or roll back safely | Clear commit boundary and retry idempotency |
| Request calling external provider | Wait within deadline or transition to unknown state | Transaction ID, idempotency key, or lookup mechanism |
| Message consumer | Finish then ack, or stop processing so message is redelivered | Ack after commit, idempotent consumer |
| Multi-step job | Save checkpoint then resume after restart | Consistent checkpoint and repeatable steps |
| Streaming request | Close connection with notification or finish within limit | Client contract and resume mechanism if supported |

Not every request must be kept alive until completion. What matters is that shutdown behavior matches the API and business contract. A request may be canceled, provided the client knows the outcome is indeterminate and has a safe way to query state.

## 3. Graceful Shutdown Procedure

Graceful shutdown is the way to request a process to stop in a controlled manner. A typical sequence:

1. Receive a stop signal or instance replacement request.
2. Mark the instance as no longer ready to receive new requests.
3. Stop accepting new work from listeners, schedulers, or queue consumers.
4. Wait for in-flight requests and tasks to complete within a bounded period.
5. Commit or roll back transactions according to actual state.
6. Acknowledge messages only after side effects have committed; if unfinished, leave messages redeliverable per contract.
7. Close connections, pools, telemetry exporters, and background resources.
8. Exit before the hosting environment's shutdown deadline.

~~~mermaid
flowchart TD
    A[Receive shutdown request] --> B[Mark Not Ready]
    B --> C[Stop accepting new requests and jobs]
    C --> D[Drain in-flight work]
    D --> E{Completed within deadline?}
    E -->|Yes| F[Commit/ack and close resources]
    E -->|No| G[Cancel safely or save checkpoint]
    G --> H[Leave work retryable]
    F --> I[Exit process]
    H --> I
~~~

Exact sequencing depends on the framework and platform. Verify that listeners, queue consumers, and schedulers all stop accepting new work; marking only an HTTP endpoint unready is insufficient if background workers keep pulling messages.

### 3.1. Stopping Acceptance of New Requests

When shutdown begins, the instance should be removed from new traffic routing paths. Verify that load balancers or service discovery stop sending new requests after an appropriate propagation delay. With keep-alive, HTTP/2, or streaming connections, new requests may still arrive over already-open connections; the application must handle them properly per protocol.

Do not close the listener before readiness and routing have had a chance to update if doing so causes new requests to repeatedly hit connection resets. Conversely, continuing to accept requests while nearing the shutdown deadline can prevent draining from finishing. Measure the actual transition window.

### 3.2. Draining In-Flight Requests

Draining is the window allocated for already-received requests to finish. Define an overall cap and a policy for requests exceeding the deadline:

- Read requests can be canceled if clients can safely retry.
- Write requests must determine whether the transaction committed.
- Requests calling providers must handle lost responses or timeouts after side effects.
- Long requests may need to return an accepted status and offload work to background processing if the API supports it.

When drain time expires, the process must transition remaining work to a safe state. Do not let shutdown hooks wait indefinitely, as the platform will eventually force-terminate the process anyway.

### 3.3. Draining Workers and Consumers

Workers must stop fetching new messages, then finish in-flight messages or stop in a way that allows redelivery. If a consumer receives a message and acks it before committing the side effect, a crash can lose work. If the side effect commits without an ack, the message may be redelivered; the consumer needs idempotency to avoid duplicate side effects.

For long jobs, save checkpoints and release leases. A checkpoint must indicate the last committed step, not merely the step started. After restart, the worker resumes from a valid checkpoint or safely reruns a step.

## 4. Shutdown Deadlines and Drain Limits

Management environments typically enforce a maximum duration for a process to terminate. If the application does not exit within that limit, the runtime or orchestrator may send a forced termination signal. Therefore, total time for readiness propagation, stopping work intake, draining, committing, and closing resources must fit within the shutdown budget.

An illustrative allocation:

| Phase | Example Budget |
|---|---:|
| Update readiness and stop accepting work | 5 seconds |
| Drain short requests | 20 seconds |
| Finish or checkpoint background jobs | 25 seconds |
| Close pools and exporters | 5 seconds |
| Buffer | 5 seconds |
| **Total** | **60 seconds** |

These numbers are illustrative. Choose deadlines based on processing time distributions, client deadlines, provider timeouts, job characteristics, and platform limits. Do not set a drain timeout longer than the orchestrator's shutdown grace period.

If a valid request can legitimately run longer than the shutdown deadline, design a separate contract: offload work to a queue, persist progress, return a job ID, or allow clients to poll status. Do not assume every request can complete within the shutdown window.

## 5. Forced Termination and Indeterminate Commit Points

Forced termination simulates scenarios where the process cannot run shutdown hooks, such as process crashes, OOM kills, host restarts, or termination after grace period expiration. These tests often expose bugs that graceful shutdown masks.

Stop points to test include:

- After receiving the request but before calling a dependency.
- After the dependency performs a side effect but before the response arrives.
- After database commit but before the client receives the response.
- After the consumer performs a side effect but before ack.
- After ack but before internal state is updated, if the design permits such a gap.
- After writing a temporary file but before marking the job complete.
- Between two steps of a multi-stage workflow.

For each point, determine valid post-restart outcomes. A timeout does not prove a transaction failed. If the response is lost after commit, the client may retry and create duplicate records or payments unless idempotency is enforced.

### 5.1. Idempotency and Status Queries

For operations with side effects, use stable logical IDs or idempotency keys to identify retries of the same operation. APIs should allow querying status by transaction ID when outcomes are unclear.

Testing must verify:

- Same idempotency key and same payload do not create a second side effect.
- Same key with a different payload is handled per contract, typically returning a conflict error.
- A new key represents a new operation.
- Retrying after a timeout yields a consistent result.
- Indeterminate transactions enter a reconciliation workflow rather than being assumed failed.

### 5.2. Transactions and Rollback

When a process stops during a database transaction, the database usually rolls back uncommitted transactions when the connection closes or times out. However, side effects in other systems do not automatically roll back with the local transaction. If a workflow calls a provider, writes to the database, and emits a message, use sagas, outbox, idempotency, or appropriate compensating processes.

Do not inspect only final record counts. Check business status, corresponding events, external side effects, and audit records.

## 6. Message Queues, Acknowledgements, and Redelivery on Restart

For consumers, the boundary between processing and acknowledgement determines whether messages can be lost or redelivered.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    B->>W: Deliver message M
    W->>D: Commit side effect
    D-->>W: Commit OK
    W->>B: Ack M
    B-->>W: Ack confirmed
~~~

If the worker stops after commit but before ack, the broker may redeliver M. This is common behavior under at-least-once delivery. The consumer must recognize already-processed messages using an event ID, inbox, or idempotent update.

If the worker acks before commit, the message may vanish from the queue even though the side effect was not saved. Testing must inject faults on both sides of the commit/ack boundary.

### 6.1. Stopping New Message Intake

During shutdown, the consumer should stop polling or reduce concurrency to 0 before exiting. Verify that messages received but not yet processed are not accidentally acknowledged. For brokers using visibility timeouts or leases, check lease durations, expiration times, and redelivery behavior.

### 6.2. In-Flight Messages

Choose one of two approaches:

- Finish the current message within the shutdown deadline, commit the side effect, then ack.
- Stop processing safely, do not ack, release the lease, or allow visibility timeout expiration so the broker redelivers.

The choice depends on processing duration, idempotency capabilities, and broker characteristics. Do not abort mid-way through a non-repeatable side effect unless lookup or compensation mechanisms exist.

### 6.3. Poison Messages and Retry Storms

Repeated restarts can cause the same message to be redelivered multiple times. If the error stems from invalid data, restarting will not fix the root cause. Configure retry limits, backoff, dead-letter queues, and alerts. Track delivery counts, wait times, and side-effect counts to distinguish normal redelivery from failure loops.

## 7. Long-Running Jobs, Checkpoints, and Leases

Long jobs often span multiple steps and cannot finish within the shutdown deadline. The design must persist progress so a new worker can continue.

A checkpoint should describe:

- Job ID and workflow version.
- Last committed step.
- Processed cursor, offset, or sequence.
- Resources or leases currently held.
- Intermediate outputs needed for subsequent steps.
- Update timestamp and current owner.

Never mark a checkpoint complete before the corresponding step's side effect has committed. If the checkpoint is written before the side effect, a restart may skip unfinished work. If the side effect commits before the checkpoint, the step may rerun; idempotency is required.

### 7.1. Leases and Stale Workers

A lease grants a worker exclusive processing rights for a bounded period. When the worker dies, the lease expires so another worker can take over. Prevent scenarios where an old worker resumes and keeps writing after the lease has already been granted to a new worker.

Use fencing tokens or monotonically increasing versions so storage rejects writes from workers with stale authority. Testing should simulate a paused worker, lease expiration, takeover by a new worker, and the old worker resuming execution.

### 7.2. Repeatable Jobs

A job step should be designed to be idempotent or have explicit transition states. If a step sends notifications, records invoices, or updates inventory, control duplicates. After restart, compare job state, checkpoints, event IDs, and actual side effects.

## 8. Readiness, Startup, and Liveness After Restart

After a new process starts, process existence does not mean it is ready to serve traffic. The application may still be loading configuration, rebuilding connection pools, running compatible migrations, warming initial caches, or checking dependencies.

Three probe types serve distinct objectives:

| Probe | Objective | When It Should Pass |
|---|---|---|
| Startup probe | Give the application initialization time and confirm startup completed | After essential startup steps finish |
| Readiness probe | Decide whether the instance can receive new traffic | When required serving functions are ready per contract |
| Liveness probe | Detect a hung or unrecoverable process | When state indicates the process must be restarted |

Do not use liveness to check all external dependencies if a temporary dependency outage would cause all instances to restart continuously. Readiness can remove an instance from traffic while liveness stays healthy. Startup probes prevent liveness from marking a slow-starting process as hung before startup completes.

### 8.1. Post-Restart Readiness

Readiness must reflect the ability to accept new work, not merely whether a TCP port is open. Depending on the application, conditions may include:

- Configuration and secrets loaded successfully.
- Required listeners and routes initialized.
- Database connection pool active and schema compatible.
- Queue consumer or publisher ready according to role.
- Cache in a servable state per freshness policy.
- Mandatory dependencies reachable or application in a valid degraded mode.
- Required local recovery and state reconciliation steps completed.

Not every optional dependency must be healthy before allowing an instance to receive traffic. Readiness conditions must align with critical paths and degraded modes. For example, an unavailable recommendation engine may not block checkout; an inability to safely write to the primary database usually must block order creation.

### 8.2. Startup Should Not Report Ready Too Early

If readiness turns healthy before connection pools or state stores are ready, initial requests may fail. Conversely, if readiness waits indefinitely on an optional dependency, the instance may never accept traffic even though core functionality works.

Testing must measure time from process start to startup success, readiness success, and first successful request. Record errors during warm-up, when traffic arrives, and request failure rates during state transitions.

### 8.3. Overly Sensitive Probes and Restart Loops

Probes with overly short timeouts or dependencies on flaky endpoints can trigger repeated process restarts. Every restart reduces capacity, creates more errors, and increases startup load on dependencies. Testing must exercise slow dependencies, CPU pressure, and GC pauses to verify probes do not create self-amplifying loops.

## 9. Rolling Restarts and Capacity During Replacement

During a rolling restart, only a subset of instances stops at a time. However, if remaining instances lack sufficient capacity, latency and error rates can still spike.

Before a rolling restart, determine:

- Minimum instances needed to sustain load.
- Maximum instances allowed unavailable concurrently.
- Replacement rate and startup duration.
- Readiness gates before proceeding to replace the next instance.
- Behavior when a new instance never becomes ready.
- Whether old and new versions share compatible schemas, messages, and sessions.

Do not verify only that deployment completed. Monitor end-to-end SLIs, in-flight requests, connection resets, queue consumers, capacity, and recovery time per instance. If a new instance reports ready too early, traffic may flood it before warm-up completes.

### 9.1. Version Compatibility

During a rolling restart, an old producer may emit messages read by a new consumer; an old consumer may process messages created by a new producer. Database schemas may also be accessed concurrently by both versions.

Design for backward and forward compatibility, using phased migrations when needed. Restart testing must verify that unprocessed messages, sessions, cache keys, and data are not misinterpreted by the new version.

### 9.2. Capacity Headroom

When an instance stops, load shifts to remaining instances. If the system already runs near saturation, a rolling restart can push CPU, connection pools, or queues on surviving instances into saturation. Measure headroom before and during restarts; test under both representative load and controlled high load.

## 10. Designing Restart Test Scenarios

A scenario must state the hypothesis, restart type, fault injection timing, active workload, stop points, and recovery criteria.

| Scenario | Execution Method | What to Verify |
|---|---|---|
| Graceful restart during in-flight read requests | Send long-running read requests then request shutdown | Requests complete or cancel per contract; clients get clear outcomes |
| Graceful restart during in-flight write requests | Issue write transactions and restart across different phases | No half-baked state; retries create no duplicates |
| Restart during provider call | Slow down provider and stop process after sending request | Indeterminate transactions queried; no duplicate side effects |
| Restart consumer after side effect | Stop worker after commit but before ack | Safe redelivery, side effect occurs exact number of times |
| Restart mid-way through multi-step job | Stop worker after checkpoint and before checkpoint | Job resumes from correct milestone or reruns safely |
| Forced kill | Force-stop process while work is in flight | State recovers, messages retry, no data loss |
| Slow startup dependency | Delay database or cache readiness | Startup/readiness/liveness behave properly |
| Rolling restart under load | Replace instances incrementally under continuous workload | Capacity, SLIs, routing, and version compatibility |

### 10.1. Choosing Controlled Stop Points

For multi-step requests or jobs, define stop points before execution:

1. Before accepting work.
2. After accepting work.
3. After reading data.
4. After calling a dependency.
5. After side effect but before commit/checkpoint.
6. After commit/checkpoint but before ack/response.
7. During cleanup.

Inject faults only in isolated test environments. Use test markers or hooks to pinpoint exact stop points; avoid relying on arbitrary sleeps that make results hard to reproduce.

### 10.2. Workload During Restart

Do not run only a single test request. Use a workload containing new requests, in-flight requests, and background work to observe both routing and draining. Record offered load, achieved load, in-flight request counts, and active jobs before restarting.

If the goal is testing a rolling restart, sustain load throughout replacement. If the goal is forced termination, you can use a separately identifiable batch of transactions for exact reconciliation.

## 11. Pass Criteria and Metrics to Measure

Evaluate restarts through user outcomes, work completion, and data accuracy—not just process status.

| Group | Metrics/Evidence | Criteria to Define |
|---|---|---|
| Requests | In-flight count, success/error/timeout, connection resets | Requests complete or fail per contract |
| Latency | p50/p95/p99 during and after restart | Does not exceed target or recovers within time limit |
| Drain | Time to stop accepting new requests and drain duration | Fits within shutdown deadline |
| Queue | Delivery count, ack, redelivery, lag, oldest age | No message loss; duplicates handled safely |
| Jobs | Checkpoints, leases, job state, and completion | Resumes at right step, no skipped or repeated side effects |
| Database | Commits, rollbacks, pending transactions, final records | No corrupt data or unhandled ambiguous state |
| Startup | Startup duration, readiness time, first successful request | No traffic received before ready |
| Capacity | CPU, memory, pools, ready instance count | Remaining instances sustain serving load |
| Recovery | Error rate, backlog drain, data reconciliation | Returns within SLI/SLO range and completes reconciliation |

### 11.1. Recovery Time

Measure separately:

- Time from shutdown start until the instance stops receiving new traffic.
- Time from process exit until new process start.
- Time from process start until startup success.
- Time from process start until readiness success.
- Time from readiness until first successful request.
- Time from restart until end-to-end SLIs stabilize.
- Time until backlog and data are reconciled.

Do not collapse everything into a single number if you need to identify which stage is the bottleneck. For RTO, clearly state the start and end milestones used; "service restored" may occur earlier than "full recovery" if backlogs or pending transactions remain.

### 11.2. Data Reconciliation

For transactions with distinct IDs, compare:

- Logical requests sent.
- Committed transactions.
- Events written to outbox/broker.
- Messages acknowledged or still pending.
- Side effects at the provider.
- Final entity states.

Classify outcomes clearly: completed, definitely failed, in progress, or indeterminate. Never delete suspected duplicate records before preserving evidence.

## 12. Observing and Timeline of a Restart

Record the following milestones with correlatable timestamps:

| Milestone | Meaning |
|---|---|
| T0 | Stable baseline workload |
| T_signal | Process receives shutdown request or fault |
| T_unready | Readiness transitions to false |
| T_stop_accept | Listener/consumer stops accepting new work |
| T_last_inflight | Last in-flight request or job finishes or cancels |
| T_exit | Old process exits |
| T_start | New process starts |
| T_startup | Startup probe succeeds |
| T_ready | Readiness transitions to true |
| T_first_success | First business request succeeds |
| T_stable | SLIs/SLOs remain stable within defined window |
| T_reconcile | Work and data reconciliation finishes |

Collect metrics, logs, and traces under the same experiment ID or correlation ID. Synchronize clocks and distinguish event time from ingestion time. If telemetry is lost while the process is down, supplement with evidence from load balancers, brokers, databases, or orchestrators.

Useful metrics:

- In-flight requests and active tasks.
- Shutdown duration and timed-out task count.
- Startup duration, readiness transitions, and restart count.
- HTTP errors, timeouts, connection resets, and latency.
- Active consumers, delivery counts, ack/nack, and lag.
- Job checkpoints, lease expirations, and retries.
- Database transaction commits/rollbacks and connection pool stats.
- End-to-end SLIs and backlog drain time.

## 13. Example: Restarting a Worker Processing Orders

Suppose the checkout API writes orders and outbox events in the same transaction. A worker consumes `OrderCreated` events, updates projections, and requests notifications. The worker may be restarted mid-processing.

### 13.1. Processing Design

1. Each event has a stable event ID.
2. The worker receives the event and checks the inbox/processed IDs.
3. The worker updates the projection in the same transaction as the processed marker if sharing the database.
4. If external providers must be called, use idempotency keys or persist pending state for reconciliation.
5. The worker acknowledges the message after local side effects commit.
6. On shutdown, the worker stops polling new messages and drains in-flight messages within the limit.

### 13.2. Graceful Restart Test

1. Create a batch of test orders with distinct IDs.
2. Begin event processing and verify several messages are in flight.
3. Send a graceful shutdown request.
4. Observe readiness, polling stop, and drain duration.
5. Start the replacement worker.
6. Verify committed events were acknowledged and unfinished events are redelivered.
7. Reconcile projections, notifications, and order states.

### 13.3. Forced Termination Test

1. Generate new events and block the worker after projection commit but before ack.
2. Force-terminate the process.
3. Start the new worker and wait for broker redelivery.
4. Verify inbox or idempotency prevents duplicate side effects.
5. Verify the event is eventually acknowledged and backlog returns within limits.

### 13.4. Illustrative Pass Criteria

- No committed event is lost due to premature ack.
- Redelivered events produce no duplicate business side effects.
- Unfinished jobs resume or rerun safely.
- Worker readiness passes only when configuration, connections, and required state are ready.
- Queue lag and oldest message age return within limits.
- End-to-end SLIs and recovery times meet targets.

## 14. Example: Restarting an API During an In-Flight Write Request

Suppose an API creates a refund request. The request sends a command to the payment provider, which processes it, but the response is delayed. While waiting, the API process restarts.

A safe design requires:

- A stable transaction ID or idempotency key.
- Transaction state supporting pending/unknown when unverified.
- A status lookup endpoint or reconciliation worker.
- Retries that do not create a new refund request for the same logical operation.
- Audit records for requests, attempts, and provider outcomes.

Test scenario:

1. Send a refund request with a unique idempotency key.
2. Have the provider stub record the side effect but delay the response.
3. Restart the API before the response arrives.
4. Client retries with the same key or queries status.
5. Verify the provider contains only one logical transaction and the API returns a consistent status.
6. Reconcile the database, provider stub, and audit logs.

If the API returns a generic error and the client retries with a new key, the system may create duplicate refunds. Therefore, testing must cover client retry behavior, not just post-restart server state.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing restarts only with zero traffic | Misses in-flight requests and queued work | Generate workload with identifiable requests/jobs |
| Testing only graceful shutdown | Misses bugs when process is killed abruptly | Test both graceful and forced termination |
| Marking unready while still pulling messages | Draining worker keeps picking up work during shutdown | Stop polling/consumers separately |
| Acknowledging before commit | Messages may be lost after crash | Ack after commit or use appropriate transactions |
| Committing then crashing before ack without idempotency | Duplicate side effects on redelivery | Use event IDs, inbox, or idempotent updates |
| Waiting indefinitely for drain | Process gets force-killed and deployments drag out | Enforce deadline and policy for remaining work |
| Readiness checking only open port | Traffic arrives before dependencies/state are ready | Check functional capability and critical dependencies |
| Liveness depending on all external services | Flaky dependencies trigger restart loops | Separate liveness, readiness, and degraded modes |
| Not testing version compatibility | Rolling restarts break messages/schemas | Verify compatibility and phased migrations |
| Checking only that new process runs | Misses backlogs, pending transactions, and corrupt data | Measure SLIs, reconcile, and confirm recovery completion |

## 16. Pre-Conclusion Checklist

- [ ] Identified restart type: graceful, forced, crash, rolling, or replacement.
- [ ] Workload includes active requests and jobs with distinct IDs/correlations.
- [ ] Defined policies for completing, canceling, or marking requests indeterminate.
- [ ] Readiness is lowered before stopping acceptance of new traffic.
- [ ] Listeners, schedulers, and queue consumers all have drain procedures.
- [ ] Shutdown deadline aligns with the environment's grace period.
- [ ] Clear boundaries exist for transactions, acks, checkpoints, leases, and side effects.
- [ ] Post-restart retries have idempotency or status lookup mechanisms.
- [ ] Forced termination tested at critical commit/ack boundaries.
- [ ] Startup, readiness, and liveness tested separately.
- [ ] New instances receive no traffic before being ready.
- [ ] Rolling restarts maintain sufficient capacity and version compatibility.
- [ ] Measured request errors, latency, drain, startup, and recovery times.
- [ ] Queues, jobs, transactions, and data reconciled after restart.
- [ ] Logs, metrics, traces, and timelines stored under experiment ID.

Restarting a process while requests or work are in flight is a normal operational event with many boundaries prone to losing or duplicating side effects. Graceful shutdown must stop new work intake and drain within deadlines; forced termination must rely on transactions, idempotency, acks, and checkpoints for safe recovery; new processes must complete startup and readiness properly before receiving traffic. Testing passes only when requests have clear outcomes, background work resumes or hands off safely, data is reconciled, and SLIs/SLOs return to target.
