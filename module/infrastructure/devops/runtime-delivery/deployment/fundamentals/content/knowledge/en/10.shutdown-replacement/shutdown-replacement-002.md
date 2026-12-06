# Stopping New Requests Before Process Termination

When an instance needs to be replaced, updated, or stopped, terminating the process immediately can drop in-flight requests, disconnect users, or leave queued work half-finished. A safe shutdown procedure needs to notify the orchestration system that the instance is no longer accepting new traffic, give ongoing operations time to finish, and close resources only after no work depends on them.

This procedure is commonly called **graceful shutdown**. It is a critical part of deployment because rolling updates, scale-in, node migrations, and instance replacements may all require a process to stop while the service must continue serving. The goal is to remove the instance from service in a controlled way, preserve request and data integrity, and exit the process within the time limit allowed by the platform.

## 1. Why shouldn't a process be stopped immediately?

A running process may simultaneously hold multiple types of work:

- HTTP requests currently reading or writing data.
- Long-lived connections such as WebSockets, streaming responses, or HTTP/2 sessions.
- Jobs pulled from a queue that have not yet completed.
- Background tasks writing files, updating state, or calling external services.
- Log, metric, or data buffers that need flushing before exit.
- Open connection pools and active transactions.

If a process is terminated abruptly, clients may only receive connection errors without knowing whether their operation committed. A worker may have executed part of a task without acknowledging the message; when the queue redelivers the message, the work may run again. A transaction may roll back, while a call to an external system has already produced a side effect that cannot be automatically undone.

Graceful shutdown creates a transition window between serving and terminated states. During this window, the instance stops accepting new work, finishes or hands off ongoing work, and releases resources in order.

## 2. Distinguishing readiness, liveness, and draining states

To orchestrate traffic properly, health signals must be distinguished:

| State or probe | Question answered | Meaning during shutdown |
|---|---|---|
| Liveness | Is the process still alive according to check conditions? | Should not be marked failed just because the instance is actively draining |
| Readiness | Can the instance accept new requests? | Transitions to not ready to stop routing new traffic to the instance |
| Draining | Is the instance finishing accepted work and withdrawing from service? | Accepts no new work; continues processing or hands off in-flight work |
| Terminated | Has the process exited? | Instance is no longer processing requests or jobs |

Readiness and liveness serve two different purposes. During a controlled shutdown, an instance typically needs to become not ready while remaining alive to finish in-flight requests. If liveness is marked failed during draining, the platform may restart or kill the process before it finishes its work.

Draining is a transition state implemented by the application or orchestration platform. It can be represented by an internal flag, a status endpoint, or endpoint registration state. Regardless of the mechanism, the application must behave consistently: once draining starts, accept no more new requests or jobs.

## 3. Graceful shutdown sequence

A general sequence for a request-serving service can be described as follows:

```mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Enter draining state]
    B --> C[Mark readiness false]
    C --> D[Wait for routing and endpoint propagation]
    D --> E[Stop accepting new requests]
    E --> F[Finish in-flight requests]
    F --> G[Stop background work and flush state]
    G --> H[Close connections and dependencies]
    H --> I[Exit process before deadline]
```

The steps may be ordered differently depending on the platform and server framework. What matters is having a clear point marking when the instance begins draining, allowing time for load balancers or discovery systems to stop routing new requests, and having a mechanism to prevent new requests from slipping through during state propagation.

### Receiving the termination signal

The platform usually sends a termination signal such as `SIGTERM` or invokes a lifecycle hook. The application must register a shutdown handler to initiate the stop sequence. The handler should be safe to invoke multiple times: the first invocation initiates draining, and subsequent invocations must not cause additional side effects or reopen listeners.

Receiving the signal should not be treated as the moment the process must exit immediately. It is a request to begin controlled termination. If the application ignores the signal, the platform may force-kill the process when the termination grace period expires.

### Transitioning readiness to not ready

As soon as draining starts, the application updates readiness so load balancers, service discovery, or the orchestrator know the instance is no longer a target for new traffic. This signal must be published quickly and consistently.

Updating readiness does not mean every router immediately stops sending requests. Endpoint lists, DNS caches, connection pools, and proxies may need time to pick up the change. Therefore, the application needs an appropriate propagation/drain period and must reject new requests on its own if they still arrive after the drain state is enabled.

### Stopping new requests and draining connections

After the not-ready signal, the server stops accepting new connections or stops dispatching new requests to handlers. With HTTP keep-alive and HTTP/2, an already established connection can continue carrying new requests. The server needs a mechanism to close or mark connections as draining, send appropriate signals to clients, and avoid accepting unnecessary new streams.

WebSocket, streaming, or long-polling connections need dedicated policies. Clients can be notified to reconnect, streams can be closed at safe boundaries, or drain time can be capped. Do not wait indefinitely just because a long-lived connection does not terminate.

### Completing in-flight requests

Requests already accepted must have a chance to finish within the allowed deadline. The server tracks the count of in-flight requests and closes listeners or exits only when this count reaches 0 or when the drain timeout expires.

For requests with side effects, ensure transactions are explicitly committed or rolled back. If a request cannot finish before the deadline, the application should return an understandable error if the protocol still permits, or let the client retry using an idempotency mechanism. Do not assume the client knows for sure whether the operation succeeded when the connection is dropped.

## 4. Stopping workers and handling in-flight messages

Queue-processing services need an extra step to stop pulling new work. Upon receiving a shutdown signal, a worker should:

1. Stop polling or receiving new messages from the queue.
2. Complete in-flight jobs within the allowed time limit.
3. Acknowledge messages only after work and necessary side effects have been confirmed successful.
4. If unable to complete, let messages be redelivered or actively return them to the queue per system semantics.
5. Close consumers and broker connections after no jobs remain running.

Do not acknowledge a message immediately upon receipt if the work is not yet complete. If the process is killed after acking but before writing data, the queue may not redeliver the message and the task is lost. Conversely, if work completes but the ack fails, the message may be redelivered; handlers must be idempotent or have deduplication to avoid creating duplicate side effects.

For long-running jobs, support checkpointing or split them into resumable steps. If remaining time is insufficient, the worker can stop at a safe boundary, save progress, and let another instance continue the job. Ensure queue visibility timeouts or leases match processing times and handoff procedures.

## 5. Closing resources in the right order

Only after stopping new work and completing in-flight work should the application close dependent resources. Closing order generally runs in reverse of initialization order, while accounting for actual relationships among components.

For example, a service might:

- Stop the scheduler so no new jobs are spawned.
- Stop consumers and wait for in-flight jobs to finish.
- Flush log, metric, or pending event buffers.
- Finish transactions and release active connections.
- Close database connection pools, broker clients, and HTTP clients.
- Remove temporary files or release locks per procedure.
- Exit the process.

Do not close the database connection pool before in-flight requests finish, because handlers may need to write transactions in their final step. Similarly, do not close the message broker connection while workers still need to ack or nack messages. Resources used for diagnostic logging also need to remain active long enough to record the reason for shutdown or any timeout.

## 6. Deadlines and termination grace period

Platforms typically grant a maximum time window for a process to stop after receiving a signal. This window may be called a termination grace period, shutdown timeout, or drain timeout. When time expires, the platform may send a stronger signal or forcefully terminate the process.

The application needs to allocate a time budget across each phase:

- Time for readiness to change and endpoints to update.
- Time to drain active requests or connections.
- Time to finish or hand off background jobs.
- Time to flush logs, metrics, and close connections.
- A buffer margin for the process to exit cleanly before the platform deadline.

Illustrative example: if the termination grace period is 60 seconds, a team might allocate a short portion for propagation, most of the budget for in-flight requests/jobs, and the final portion for flushing/closing. Specific numbers must be based on actual processing latency distributions, especially the longest allowed request/job.

Do not set the application timeout equal to the orchestrator timeout. The application needs to finish with a buffer ahead of time to close resources and exit the process. Nor should the grace period be increased indefinitely; hung requests or unbounded jobs will slow rollouts and hold old resources for too long.

When the deadline expires, there must be a clear policy: cancel remaining requests, stop jobs at checkpoints, return messages to the queue, or let the platform force-terminate. This behavior must be tested because it is a scenario prone to errors or duplicate processing.

## 7. Combining shutdown with instance replacement in rollouts

In a rolling deployment, the system usually creates or confirms new instances are ready before reducing old instances. New instances must pass readiness before receiving traffic; old instances transition to not ready and drain in-flight requests. This maintains capacity throughout the replacement process.

```mermaid
sequenceDiagram
    participant Orchestrator
    participant New as New instance
    participant LB as Load balancer
    participant Old as Old instance
    Orchestrator->>New: Start new version
    New->>New: Initialize and pass readiness
    Orchestrator->>LB: Add new endpoint
    Orchestrator->>Old: Begin shutdown
    Old->>Old: Mark not ready
    Orchestrator->>LB: Remove old endpoint
    LB->>New: Route new requests
    Old->>Old: Drain in-flight work
    Old->>Old: Close dependencies and exit
```

The exact sequence depends on the rollout strategy, orchestrator, and how the load balancer updates endpoints. Ensure the number of remaining ready instances does not drop below minimum serving thresholds, while also not exceeding capacity when old and new versions run side by side.

With rolling updates, parameters like `maxUnavailable` and `maxSurge` affect service availability. If old instances are stopped before new instances are ready, serving capacity may drop. If too many new instances are created at once, the cluster may run out of CPU, memory, or database connections. Graceful shutdown must be coordinated with capacity planning and rollout policy.

## 8. Common shutdown mistakes

**Marking not ready only while still accepting requests:** endpoint removal has propagation delay or open connections continue sending requests. The application needs a draining flag and must reject new work at the handler layer.

**Closing the listener without draining current connections:** in-flight requests or HTTP/2 streams are cut off. Track in-flight work and enforce a reasonable time limit.

**Closing dependencies too early:** final requests fail to write to the database or workers fail to ack messages. Close dependencies only after all work requiring them has finished.

**Waiting indefinitely:** WebSockets, requests, or jobs that never finish prevent the process from exiting. Use deadlines, cancellation, and checkpoint or handoff mechanisms.

**Retries creating duplicate side effects:** clients resend requests after connection drops without knowing if the prior request committed. Write APIs need idempotency keys or an operation status lookup mechanism.

**Sharing one condition for readiness and liveness:** when draining begins, liveness fails and causes the platform to kill the process immediately. Separate traffic readiness signals from process liveness signals.

**Shutdown hooks doing too much work:** hooks running migrations, calling external services without timeouts, or performing non-idempotent operations. Shutdown handlers should orchestrate bounded stop steps, not become a second deployment pipeline.

## 9. Example: stopping an Orders API while processing requests

Suppose `orders-api` has three instances and one instance needs to be replaced by a new version. The old instance is processing one order-creation request, two read requests, and one open HTTP/2 connection.

The orchestrator requests the old instance to stop. The application turns on draining state and transitions readiness to not ready. While the load balancer updates endpoints, handlers check the draining flag and reject new requests. Already-accepted requests continue running; the order-creation transaction commits and read requests complete. The server sends appropriate connection-close signals so clients establish new connections to remaining instances.

If the instance has a background worker, the worker stops polling the queue but finishes the in-flight job and acks after the result is recorded. Once in-flight work reaches 0, the application flushes logs, closes the database and broker connection pools, and exits before the shutdown deadline.

If the order-creation request exceeds the deadline, the application must handle it according to the designed policy. The client can retry with the same idempotency key so two orders are not created. If the process is force-terminated before returning a response, the client can look up the operation status using that key instead of sending a brand-new unidentified request.

## 10. Observing and testing graceful shutdown

Shutdown should be tested as part of a release, rather than waiting for an incident to observe it. Useful metrics and logs include:

- Shutdown count by cause: rollout, scale-in, node drain, or error.
- Timestamps for signal receipt, transition to not ready, stopping new requests, and process exit.
- In-flight request count and drain duration until completion.
- Open connection count by protocol type.
- Count of in-flight jobs, completed jobs, requeued jobs, and canceled jobs.
- Time taken to flush logs/metrics and close dependencies.
- Count of shutdowns exceeding the deadline or force-terminated.
- Client error rates, request retries, and duplicate tasks after instance replacement.

Test scenarios should include short requests, long requests, keep-alive connections, HTTP/2, WebSockets or streams if present, running queue jobs, slow dependencies, and repeated stop signals. Verify that new instances become ready before old instances withdraw from service per rollout policy.

An important test is sending a request with side effects, initiating shutdown right while the transaction is running, and verifying the final outcome: the operation completes exactly once, rolls back cleanly, or can be safely retried. For queues, verify that messages are not lost and redelivery does not produce unintended side effects.

## 11. Checklist before enabling rollouts with graceful shutdown

Before using an instance replacement mechanism, confirm:

- The application receives and handles shutdown signals or lifecycle hooks.
- The shutdown handler is idempotent and clearly initiates draining.
- Readiness transitions to not ready while liveness still reflects process health.
- Propagation time is accounted for so load balancer/service discovery removes the old endpoint.
- Handlers and server reject new requests after draining begins.
- In-flight requests have deadlines and clear completion or cancellation mechanisms.
- Workers stop accepting new jobs, handle ack/nack at the right time, and checkpoint when needed.
- Dependencies close only after requests/jobs needing them have completed.
- Total shutdown time is shorter than the termination grace period with a safety margin.
- Write requests and jobs have idempotency or recovery mechanisms when clients/queues retry.
- Metrics and logs are sufficient to detect slow drains, timeouts, or forced process kills.
- Rollouts maintain sufficient capacity and new instances pass readiness before old instances scale down.

Stopping new requests before terminating the process makes instance replacement controlled. When readiness, traffic draining, in-flight request/job handling, and shutdown deadlines are coordinated, systems can update or scale down resources while reducing dropped requests, duplicate processing, and service disruption.
