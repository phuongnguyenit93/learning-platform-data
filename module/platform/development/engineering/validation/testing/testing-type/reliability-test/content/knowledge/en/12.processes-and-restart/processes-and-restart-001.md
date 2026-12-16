# Graceful Shutdown, Abrupt Termination, and Cleanup Differences

A process can terminate in an orderly manner or stop unexpectedly. When asked to perform a graceful shutdown, the application has the opportunity to stop accepting new work, complete or hand off in-flight work, persist necessary state, and close resources. When killed abruptly, crashed, or terminated by the operating system, application-level cleanup steps may not run.

This difference directly affects reliability. A process that restarts automatically may help a service return to operation quickly, but it does not automatically guarantee that in-flight requests have completed, messages were not lost, transactions were not duplicated, or data is consistent. Testing must verify both how the process exits, how the supervisor restarts it, and the business state after it returns.

This lesson belongs to the **Processes and Restart** chapter of the **Reliability Testing** module. The objective is to distinguish graceful shutdown from abrupt termination, understand what cleanup can and cannot be relied upon, verify automatic restart policies, and then verify recovery using SLIs/SLOs, data consistency, and operational evidence.

## 1. Lifecycle of a Process

A service typically has one or more processes that serve requests, process messages, run schedulers, or perform background tasks. A process can terminate because:

- The application actively finishes its work and invokes exit.
- The operating system or process supervisor sends a termination signal.
- An operator or automation requests a restart.
- The process encounters an unhandled exception, assertion failure, or runtime error.
- The process exceeds resource limits and is terminated by the OOM killer or the platform.
- The host, container runtime, or virtual machine stops abruptly.
- The process is forcibly terminated after the shutdown grace period expires.

When a process terminates, the operating system reclaims process-owned resources such as memory and handles; sockets or file descriptors are also closed by OS mechanisms. However, OS resource reclamation is not equivalent to business cleanup. A transaction may remain uncommitted, a message may remain unacknowledged, a temporary file may be left behind, a lease may still be considered held until it expires, or an external request may have produced a side effect that the process did not have time to record.

Therefore, three layers must be distinguished:

1. **Process lifecycle:** how the process receives a stop request, terminates, and is replaced.
2. **Resource cleanup:** how connections, files, sockets, locks, buffers, threads, and temporary resources are closed or released.
3. **Business recovery:** how requests, transactions, messages, data, and business state are completed, retried, or reconciled.

A test that only proves a new process starts successfully verifies only a portion of the lifecycle.

## 2. Graceful Shutdown

Graceful shutdown is the procedure of requesting a process to terminate in an orderly way within a bounded time window. The application receives a signal or stop command, then executes designed shutdown steps before exiting.

A typical sequence:

1. **Stop accepting new work:** mark the instance as no longer ready, stop accepting new requests, or stop polling new messages.
2. **Drain traffic:** give the load balancer, service discovery, or ingress time to stop routing to the instance.
3. **Handle in-flight work:** complete requests within a time limit, or cancel them under a controlled policy.
4. **Finalize durable state:** commit valid transactions, write checkpoints, or hand off work.
5. **Acknowledge messages at the right time:** confirm a message only after processing has reached the durable condition defined by system semantics.
6. **Close resources:** close connection pools, clients, files, threads, timers, and application-owned resources.
7. **Flush observability data:** write buffered logs, metrics, or traces if possible.
8. **Exit the process:** return an appropriate exit code for the supervisor to record.

The exact order depends on the application type. An HTTP API must stop accepting new requests before draining in-flight requests. A queue worker must stop polling new messages, then complete or return in-flight messages. A scheduler must prevent new jobs from starting and ensure the current job is not executed twice after restart.

### 2.1. Readiness and Liveness Are Not the Same

- **Readiness** indicates whether the instance should receive new traffic or work. When shutdown begins, readiness usually needs to transition to false so routing removes the instance from new traffic flows.
- **Liveness** indicates whether the process is alive and capable of continuing to run. Liveness failure can cause the orchestrator to restart the process.
- **Startup probe** or an equivalent mechanism indicates whether the application has completed initialization and is ready to be checked for readiness/liveness.

Do not use a single health check for all three purposes. If a temporarily slow dependency causes liveness to fail across all replicas, the orchestrator may restart them en masse and worsen the situation. If readiness remains true while the process is shutting down, new traffic may continue arriving at an instance that is about to exit.

### 2.2. Request Draining and Wait Times

Graceful shutdown requires a deadline. Waiting indefinitely can hang deployments or failovers. Setting the deadline too short can cut off valid requests mid-flight.

Define:

- Time to stop accepting new requests.
- Wait time for routing/load balancer updates.
- Maximum duration for in-flight requests.
- How requests exceeding the deadline are handled.
- Whether new requests are allowed to continue on existing connections.
- How streaming, WebSockets, long polling, and long-running tasks are handled.
- Conditions for marking shutdown as complete.

A client-side request timeout does not mean the server did not execute a side effect. If the client retries while the old request is still running, duplicate transactions may be created. Use idempotency keys, end-to-end deadlines, and explicit transaction states to control this scenario.

## 3. Abrupt Termination

Abrupt termination occurs when a process ends without completing or without any guarantee of running the application's full shutdown sequence. Causes may include:

- Crash due to a program or runtime error.
- Process being forcibly killed.
- OOM killer terminating the process.
- Sudden loss of a container or host.
- Virtual machine preemption or power loss.
- Kernel panic or platform failure.
- Process being forcibly terminated after the grace period expires.
- An administrative action that terminates the process immediately.

On Unix-like operating systems, SIGTERM is typically the signal requesting a process to terminate, which the application can handle to shut down in an orderly manner. SIGINT typically originates from an interactive interrupt and can also be handled by the application. SIGKILL forces the kernel to terminate the process and cannot be caught, blocked, or ignored by the process. Crashes or OOM kills can also prevent application cleanup handlers from running. On Windows, service or console control mechanisms have their own rules; forced termination likewise does not guarantee that application cleanup callbacks are executed.

Signal names and detailed behavior depend on the platform. In reports, clearly record the termination method used: sending a shutdown request, sending SIGTERM, sending SIGKILL, killing a container, simulating OOM, or shutting down the host. Do not refer to all of these cases simply as "restart," because their cleanup levels and failure scopes differ.

### 3.1. What May Not Be Cleaned Up?

When a process terminates abruptly, the following may remain incomplete:

- In-flight requests that have not returned a response.
- Uncommitted transactions, or commit results not yet received by the client.
- Messages received but not yet acknowledged.
- Messages acknowledged too early before data was durably persisted.
- Temporary files, lock files, or artifacts not yet deleted.
- Log buffers or telemetry data not yet flushed.
- Background jobs that have not saved a checkpoint.
- Leases or distributed locks not yet released according to protocol.
- Caches or local state not yet updated.
- Callbacks, webhooks, or compensating actions not yet sent.
- An external side effect that already occurred without the process recording the outcome.

Some resources are reclaimed automatically by the OS, but application state or state in other systems may persist. For example, closing a socket does not mean a transaction in an external service was rolled back.

### 3.2. A Crash Does Not Necessarily Mean Data Is Lost

If the database durably committed a transaction before the process crashed, the data may still exist even though the client never received a response. If the process died before commit, the database typically rolls back the uncommitted transaction according to its mechanism, but actual semantics and state must be verified. If a system already sent a payment request or a message to a broker before crashing, that side effect may still exist.

Therefore, distinguish:
- **Operation not started:** work has not been executed.
- **Operation in progress:** work is underway and the outcome may be unknown.
- **Operation committed:** changes have been durably persisted.
- **Response lost:** the result was committed, but the caller did not receive the response.
- **Acknowledgement lost:** the message broker or client does not know the operation completed.

An "outcome unknown" state must be handled via idempotency, state querying, reconciliation, or deduplication mechanisms; never assume a retry is safe by default.

## 4. Cleanup Differences Between Graceful Shutdown and Abrupt Termination

| Activity | Graceful Shutdown | Abrupt Termination |
|---|---|---|
| Stop accepting new requests | Can be performed proactively | May only occur after the process is already gone |
| Drain in-flight requests | Can wait up to the deadline | Requests may be cut off mid-flight |
| Stop fetching new messages | Worker can stop polling | Broker/consumer may detect disconnection later |
| Complete transactions | Can complete according to policy | Transactions may roll back or have unknown outcomes |
| Acknowledge messages | Can ack after durable processing | Unacked messages may be redelivered; early ack can lose work |
| Close connections | Application can close in order | OS reclaims handles; peers may observe reset/close |
| Flush logs/buffers | Has an opportunity to flush within deadline | In-memory buffers may be lost |
| Delete temporary files | Can perform intentional cleanup | Files may be left behind |
| Release locks/leases | Can release proactively | Lease/timeout or fencing mechanisms must handle it |
| Send compensation/webhooks | Can execute if the workflow supports it | May not be sent or send outcome may be unknown |
| Data verification | Can check before exiting | Often requires reconciliation after restart |
| Restart | May be performed by supervisor after normal exit | Supervisor typically detects process death and applies restart policy |

This table describes possible behaviors, not guarantees for every runtime. Verify against the actual OS, framework, broker, database, and supervisor.

## 5. Automatic Restart

A process supervisor or orchestrator can monitor a process and restart it when it exits, crashes, or is marked unhealthy. Examples include an OS service manager, container runtime, orchestrator, or worker management system.

A restart policy must specify:

- Which cases trigger a restart: any exit, non-zero exit codes only, crash, or health check failure.
- Number of restarts and limits within a time window.
- Backoff between restarts.
- Maximum startup duration.
- Readiness conditions before receiving traffic.
- How to handle persistent configuration or dependency failures.
- How to alert on repeated restarts.
- Whether an orchestration-level circuit breaker is needed to prevent a restart storm.

### 5.1. Restart Policy and Backoff

Continuous restarts can destabilize the system further. For example, an application crashes because the database is not ready; the supervisor restarts it immediately, the application crashes again, logs grow rapidly, and the database gets hit with repeated connection attempts. Exponential backoff and attempt limits can dampen this loop.

Monitor:
- Restart count.
- Exit code and termination reason.
- Time from process exit to new process start.
- Startup duration and readiness duration.
- Consecutive crash count.
- Duration in unhealthy state.
- Share of traffic served by remaining replicas.
- Alerts when restarts exceed thresholds or repeat cyclically.

A process that restarts successfully but crashes again after a few seconds is still a failure. Do not only check the "container started" event; verify that the process stays healthy and serves business journeys throughout a stability window.

### 5.2. Readiness Before Receiving Traffic

After a restart, a process may need to load configuration, connect to databases, restore caches, load models, or synchronize state. If the load balancer sends traffic before the application is ready, users will experience startup errors.

Readiness should reflect the ability to handle critical work. However, do not make readiness depend on every auxiliary service if that would cause a non-essential dependency to remove the entire service from routing. Define degraded mode and which dependencies are truly mandatory.

## 6. Cleanup at Application, OS, and Business Levels

### 6.1. In-Process Cleanup

These are actions actively performed by the application:
- Stop accepting new work.
- Wait for in-flight requests or tasks.
- Close database pools and clients.
- Stop threads, timers, and background loops.
- Flush buffers and write checkpoints.
- Delete temporary files.
- Release locks/leases if the protocol allows.
- Record shutdown reason and outcome.

These operations must sit inside a shutdown path with a deadline. Cleanup should be idempotent because it may be invoked multiple times or run partially before the process is forcibly terminated.

### 6.2. OS or Platform Cleanup

When a process terminates, the OS reclaims process-bound resources such as address space, handles, and file descriptors. The container runtime or orchestrator can reclaim containers and lifecycle-managed resources.

However, the OS does not understand the business meaning of temporary files, messages, payments, orders, or checkpoints. It cannot decide on its own whether a transaction needs a retry, a message should be acknowledged, or a record requires reconciliation. These responsibilities belong to the application and the associated storage/broker systems.

### 6.3. Business Cleanup and Reconciliation

After a crash, the application or recovery job must determine the final state of the work:
- Was the transaction committed?
- Was the message durably processed?
- Did the request create a side effect in a dependency?
- Are there records pending past their deadline?
- Is there duplicate or missing data?
- Are there stale leases requiring fencing or waiting for expiration?
- Are there temporary files that need reconciliation before deletion?

Reconciliation is the process of comparing state across systems and repairing or bringing inconsistent transactions into a valid state. Do not use simplistic cleanup to delete all pending states if they may represent transactions already executed in external systems.

## 7. Handling In-Flight Requests During Process Shutdown

For HTTP APIs, establish a clear policy for in-flight requests:

- Stop accepting new requests via readiness or deregistration.
- Give existing requests a bounded drain window.
- Propagate deadlines to dependencies to prevent child requests from outliving parent requests.
- If a client cancels a request, handle cancellation according to business semantics.
- Use idempotency keys for operations with side effects.
- Record transaction state so requests can be queried after connection loss.

For example, a client sends an order creation request and the process commits the order successfully, but crashes before returning the response. The client sees a timeout and retries. If the endpoint is not idempotent, the system may create two orders. If an idempotency key is used and the result is stored by key, the duplicate request can return the same result without creating a second side effect.

For streaming or WebSocket requests, shutdown must send connection close notifications, give clients an opportunity to reconnect, and support resuming via cursor or sequence number if the protocol requires it. Do not hold connections open indefinitely waiting for all clients.

## 8. Handling Messages and Background Jobs

Workers must pay special attention to the timing of receiving, processing, committing, and acknowledging messages.

A common safe sequence:
1. Receive the message and persist delivery/lease metadata.
2. Process with an idempotency key or appropriate transaction boundary.
3. Durably persist the result.
4. Acknowledge only after completion conditions are satisfied.
5. If the process dies before ack, the broker may redeliver; the handler must tolerate duplicates.

If ack happens before durable persistence, a crash can cause the message to be lost from the processing pipeline while work remains incomplete. If the result is persisted but the process crashes before ack, the message may be redelivered and the handler must avoid executing the side effect a second time.

Long-running background jobs need checkpoints or work chunking. During graceful shutdown, the worker can complete the current unit of work or save a checkpoint. When killed abruptly, the job must be able to resume or rerun safely.

### 8.1. Leases, Locks, and Fencing Tokens

A worker may hold a lease for exclusive processing of a task. When the process crashes, the lease expires after a configured duration. However, an old worker may be paused and later resume running after the lease has been granted to a new worker. Without a fencing token or ownership check at the write target, two workers can both update state.

Testing should verify:
- The lease expires after the expected duration.
- A new worker can take over.
- The old worker cannot write after losing ownership.
- Retries do not create duplicate side effects.
- Checkpoints and job state are persisted durably.

## 9. Process Crash and Automatic Restart in Container/Orchestrator Environments

In container environments, an orderly shutdown cycle typically involves the workload being requested to terminate, the platform stopping routing or marking the instance unready, sending a shutdown signal, and waiting for a grace period. If the process does not exit before the deadline, the runtime may forcibly terminate it.

Points to verify:
- When the workload is marked terminating.
- Whether readiness and endpoint routing change in the proper order.
- Whether pre-stop hooks complete within the time limit.
- Whether the process receives the shutdown signal and logs it.
- Whether the grace period is sufficient for draining without being excessive.
- After the deadline, whether forced termination behavior is recorded.
- Whether replacement replicas are scheduled in appropriate failure domains.
- Whether readiness of the new replica succeeds only after necessary initialization.
- Whether restarts avoid losing or duplicating work.

In Kubernetes, for example, Pod deletion typically creates a grace period and the container process receives a termination signal; if it has not stopped when the timer expires, the runtime may send a forced kill signal. Hooks and readiness propagation also affect drain time. Inspect actual cluster configuration rather than assuming all platforms behave identically.

## 10. Designing Test Scenarios

Test each termination mode individually before combining them with high load or dependency failures.

| Scenario | Trigger | Main Objective | Required Evidence |
|---|---|---|---|
| Graceful shutdown | Send graceful stop command or catchable signal | Verify orderly drain, cleanup, and exit | Shutdown timeline, in-flight requests, resource close |
| Abrupt kill | Forcibly terminate process | Verify behavior when application cleanup does not run | Exit reason, request/message recovery, reconciliation |
| Application crash | Inject runtime error in test environment | Verify supervisor detection and restart | Stack trace, exit code, restart count, readiness |
| OOM termination | Drive workload to controlled memory limit | Verify resource limit, termination, and recovery | Memory metrics, OOM event, process replacement |
| Restart loop | Config/dependency causes repeated process failure | Verify backoff, alerting, and restart limits | Restart history, backoff, alert, service availability |
| Kill during transaction | Stop process mid-way through a side-effect operation | Verify idempotency and transaction state | Transaction audit, duplicate/missing records, reconciliation |
| Kill during message processing | Stop worker after receive but before/after commit or ack | Verify redelivery and duplicate handling | Delivery count, ack time, job state, DLQ |
| Kill during cleanup | Force stop while closing resources | Verify partial cleanup and recovery | Temporary resources, leases, files, connections, and state |

Fault injection must target only the intended process/run in an authorized environment. For OOM or kill scenarios, set blast-radius limits and stop conditions before execution; never let an experiment accidentally wipe out all replicas or affect other workloads.

## 11. Example: Comparing Graceful Shutdown and Abrupt Kill of a Worker

Suppose a worker processes order creation messages. Each message contains an order ID and an idempotency key. The worker writes the order state to the database, then acknowledges the message.

### 11.1. Hypothesis for Graceful Shutdown

When the worker receives a graceful stop request:
- The worker stops polling new messages.
- In-flight messages complete within the drain window.
- Results are committed before acknowledgement.
- Connection pools are closed.
- The process exits before the shutdown deadline.
- A replacement worker starts and continues processing the queue without creating duplicate orders.

### 11.2. Hypothesis for Abrupt Kill

When the worker is killed mid-processing:
- The supervisor detects process loss and starts a replacement worker.
- Unacknowledged messages are redelivered by the broker according to visibility timeout or delivery policy.
- The handler uses the idempotency key to prevent repeated side effects.
- Order state is queried or reconciled to determine whether the transaction committed.
- Queue backlog is processed and no messages are lost outside policy.

### 11.3. Comparing Results

| Observation | Graceful Shutdown | Abrupt Kill |
|---|---|---|
| New messages | Stops receiving before exit | Process may die while receiving |
| In-flight messages | Has opportunity to complete or hand off | May be redelivered or have unknown state |
| Application cleanup | Can run within deadline | Not guaranteed |
| Connections | Can close in order | Reclaimed by OS; transactions require verification |
| Files/checkpoints | Can flush/save before exit | May be unwritten or partially written |
| Duplicate handling | Still needs idempotency for timeouts/retries | Especially critical when messages are redelivered |
| Recovery evidence | Shutdown events and completion state | Exit reason, redelivery, transaction audit |
| Pass criteria | Drains and exits within deadline, data accurate | Restarts, safe redelivery, no lost/duplicate business work |

The two tests verify two different operational contracts. Graceful shutdown verifies the orderly shutdown path; abrupt kill verifies that the system tolerates incomplete cleanup.

## 12. Metrics and Timestamps to Collect

Track the following signals:

**Process lifecycle**
- Process start/exit timestamps.
- Exit code, signal, or termination reason.
- Restart count and restart backoff.
- Startup duration and readiness duration.
- Shutdown duration and grace-period usage.

**Traffic and work**
- In-flight requests at shutdown time.
- Canceled, timed-out, or retried requests.
- Messages received, processed, committed, and acknowledged.
- Redelivery count, queue depth, consumer lag, and oldest message age.
- Background job state and checkpoints.

**Resources**
- Connection pool active/idle/wait.
- Thread/worker count.
- Memory before/after restart and OOM events.
- File handles, temporary files, and disk usage.
- Lease/lock age and ownership state.

**Business and data**
- Transaction success/failure/pending.
- Idempotency conflicts or duplicate suppression.
- Missing/duplicate record counts.
- Reconciliation results.
- Timestamp when business journeys stabilize.

Useful milestones:
- shutdown_requested_at
- readiness_false_at
- stop_accepting_work_at
- drain_completed_at
- cleanup_started_at
- process_exited_at
- process_restarted_at
- readiness_true_at
- first_successful_transaction_at
- reconciliation_completed_at

Record UTC timestamps, Run ID, process/container ID, and transaction/message IDs to correlate evidence sources. When measuring durations inside a process, use a monotonic clock; cross-host timelines require synchronized wall-clock timestamps.

## 13. Pass Criteria and Stop Conditions

Pass criteria must be defined per shutdown type and service requirements. For example:

### Graceful Shutdown
- Instance stops accepting new work before the process exits.
- In-flight requests or jobs complete, cancel, or hand off according to policy.
- Messages are acknowledged only after results reach durable state.
- Cleanup completes before the deadline or timeout outcomes are recorded.
- No duplicate transactions or lost data.
- Replacement replica becomes ready within target and user journeys do not violate SLOs.

### Abrupt Kill
- Supervisor detects process loss and applies restart policy.
- Messages or requests with unknown outcomes are safely retried/queried/reconciled.
- No duplicate side effects outside policy.
- Temporary resources, leases, and connections recover or expire properly.
- Queue/backlog returns to target.
- Business journeys recover within RTO if required by the scenario.

### Stop Conditions
- Critical SLIs breach defined safety thresholds.
- Evidence of lost data, duplicate data, or invariant violations.
- All service replicas become unhealthy simultaneously.
- Fault injection impacts outside designated processes/tenants.
- Restart loop creates dangerous load on dependencies.
- Loss of observability or inability to stop the fault per procedure.

Never use "process restarted" as the sole pass criterion. A system is considered recovered only when functionality and data satisfy defined conditions.

## 14. Experiment Specification Template

The following template describes both graceful shutdown and abrupt kill branches for a worker. Timing values are illustrative and must be replaced with approved configurations and targets.

~~~yaml
experiment_id: REL-PROCESS-RESTART-001
scenario: worker-shutdown-and-restart
objective: Verify cleanup and business recovery for graceful and abrupt termination

preconditions:
  - Two or more workers are healthy
  - Queue contains representative test messages
  - Every message has a unique idempotency key
  - Baseline queue depth and processing latency are recorded
  - Test tenant and worker targets are isolated

graceful_shutdown:
  trigger: termination-request
  expected:
    - Stop polling new messages
    - Drain in-flight work within the configured deadline
    - Commit durable result before acknowledging message
    - Close owned connections and flush required telemetry
    - Exit before shutdown grace period expires
  observations:
    - shutdown_requested_at
    - readiness_false_at
    - in_flight_count
    - drain_completed_at
    - process_exited_at

abrupt_kill:
  trigger: forced-process-termination
  expected:
    - Supervisor detects process exit
    - Replacement worker becomes ready
    - Unacknowledged message is redelivered according to broker policy
    - Idempotency prevents duplicate business side effects
    - Pending state is reconciled
  observations:
    - process_exit_reason
    - restart_count
    - process_restarted_at
    - redelivery_count
    - duplicate_order_count
    - reconciliation_result

acceptance:
  - No message is lost outside the defined delivery contract
  - No duplicate order is created
  - Queue returns to the target depth
  - Replacement worker remains healthy through the stability window
  - Critical business journey recovers within the approved target

stop_conditions:
  - Data invariant violation
  - Critical SLI exceeds the safety threshold
  - All workers become unhealthy
  - Fault escapes the isolated test scope

evidence:
  - Process and orchestrator events
  - Application logs and traces
  - Queue delivery and acknowledgement records
  - Database transaction audit
  - Reconciliation report
  - Timeline with UTC timestamps
~~~

The manifest must reflect the actual application version, supervisor configuration, grace period, broker semantics, and topology. Do not apply the same conclusion to every process type if API servers, workers, and schedulers have different shutdown behaviors.

## 15. Common Mistakes

- **Assuming SIGTERM always guarantees graceful shutdown:** the application may not handle the signal, may hang, or may exceed the grace period.
- **Treating SIGKILL as a cleanup mode:** the process cannot run shutdown handlers after being forcibly terminated.
- **Assuming OS resource reclamation means business state is clean:** messages, transactions, temporary files, and external side effects may remain incomplete.
- **Acknowledging messages before commit:** crashes can lose work.
- **Committing then acking without idempotency:** a crash in between can cause redelivery and duplicate side effects.
- **Checking only restart count:** a process may restart repeatedly without ever becoming ready or serving stably.
- **Using liveness to check external dependencies:** a slow dependency can trigger unnecessary mass restarts.
- **Not draining traffic:** new requests keep arriving while the process is exiting.
- **Grace period too short or too long:** too short cuts off work; too long slows rollouts and failovers.
- **Not checking unknown states:** a client timeout does not prove a transaction did not commit.
- **Ignoring leases and locks:** an old process can keep writing after a new worker has taken over.
- **Not testing partial cleanup:** temporary files, buffers, or resources may persist after a crash.
- **Not verifying post-restart state:** the new process is alive, but data, queues, or user journeys have not recovered.

## 16. Process Shutdown and Restart Testing Checklist

- [ ] Identified processes, supervisor/orchestrator, and restart policies.
- [ ] Distinguished graceful requests, crashes, OOM termination, and forced kills.
- [ ] Readiness, liveness, and startup checks serve separate purposes.
- [ ] Procedures exist to stop accepting new work and drain requests/messages.
- [ ] Shutdown deadlines and grace periods are explicitly configured.
- [ ] Requests, transactions, messages, and background jobs have interruption policies.
- [ ] Commit/ack ordering and idempotency are verified.
- [ ] Application cleanup is distinguished from OS resource reclamation.
- [ ] Abrupt kill is tested at pre-commit, post-commit, and pre-ack points where applicable.
- [ ] Restarts/backoff do not create crash loops or retry storms.
- [ ] Readiness turns true only when the process can genuinely serve.
- [ ] Leases, locks, temporary files, connections, and checkpoints are checked after restart.
- [ ] Queues, data, and business journeys are reconciled.
- [ ] RTO/SLOs and stability windows are measured with timestamps.
- [ ] Evidence stores exit reasons, restart events, logs, traces, transactions, and Run IDs.

## 17. Key Takeaways

Graceful shutdown gives an application the chance to stop accepting work, drain requests, finish or hand off tasks, close resources, and exit in an orderly way. Abrupt termination can bypass application cleanup; the OS reclaims process resources but does not resolve business state or external side effects on its own.

Automatic restart only restores the process. Reliability also depends on readiness, restart policy, backoff, idempotency, message redelivery, transaction recovery, and reconciliation. Test both graceful shutdown and abrupt kill, record timestamps and evidence at each stage, and verify SLIs/SLOs, data, and user journeys after the new process is operating stably.
