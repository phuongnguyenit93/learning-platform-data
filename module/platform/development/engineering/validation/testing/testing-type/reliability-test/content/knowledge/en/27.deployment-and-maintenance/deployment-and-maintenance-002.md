# Graceful Shutdown and Handling In-Flight Requests

Graceful shutdown is the orderly way a process or instance stops operating so that in-flight requests have an opportunity to complete while new requests are routed to other instances or rejected in a controlled manner. This mechanism is especially important during new version deployments, scale-in, node replacement, maintenance, or incident recovery. If a process stops abruptly, requests may be cut off mid-flight, transactions may have ambiguous outcomes, messages may be processed repeatedly, and users have to retry.

In reliability testing, the entire shutdown lifecycle must be verified: the instance is removed from traffic, stops accepting new work, finishes in-flight requests, completes or hands off background tasks, closes connections, and exits before the allowed deadline. A process exiting with a success code is not sufficient proof that the service stopped safely; end-to-end outcomes and post-shutdown data must be verified.

## 1. Why Is Graceful Shutdown Needed?

A serving instance may simultaneously hold several types of work:

- HTTP requests reading or writing data.
- RPCs or internal calls waiting on a dependent service.
- Database transactions started but not yet committed or rolled back.
- Messages received from a queue but not yet acknowledged as complete.
- Background tasks processing batches, generating reports, or writing files.
- Long-lived connections such as WebSockets, streaming responses, or server-sent events.

If the process is terminated immediately, these workloads can be interrupted. For example, a client sends an order creation request, but the connection closes before a response is received. The server may have committed the transaction while the client does not know the outcome and resends. If the operation is not idempotent, duplicate orders may be created.

Graceful shutdown reduces errors caused by deployments and maintenance, protects data integrity, limits disruption, and makes instance stop times predictable. It does not guarantee every request completes: requests may exceed the shutdown deadline, dependencies may be unresponsive, or the operating system may force-terminate the process. Therefore, applications still require deadlines, timeouts, idempotency, and recovery mechanisms.

## 2. Stages of an Orderly Shutdown

A common workflow consists of the following stages:

1. **Receive stop signal:** the process receives a shutdown request from the orchestrator, operating system, or operator.
2. **Stop accepting new traffic:** the instance transitions to not ready so the load balancer or orchestrator stops routing new requests to it.
3. **Stop accepting new internal work:** close intake gates or reject new work from queues, schedulers, and consumers.
4. **Drain in-flight requests:** allow already accepted requests to complete within a bounded time window.
5. **Complete or hand off background tasks:** finish processing, save checkpoints, or release leases/visibility so another worker can safely continue.
6. **Close connections and resources:** complete responses, close listeners, connection pools, dependency clients, files, and telemetry exporters in order.
7. **Exit process:** terminate before the shutdown deadline; if the deadline is exceeded, the manager may force termination per policy.

The exact order depends on the architecture. For instance, a queue consumer may need to stop fetching messages before marking the whole instance not ready; an API may need to mark not ready first, wait for load balancer propagation, and then close listeners. What matters is clearly defining what confirmation signal each step has and ensuring subsequent steps start only when prerequisites are met.

## 3. Stopping New Requests and Removing the Instance from Traffic

When shutdown begins, the instance must be removed from the routing path. This can be done via readiness probes, service registries, load balancer draining, or equivalent orchestration mechanisms. Readiness indicates whether an instance should receive traffic; liveness indicates whether the process is still alive or needs to be restarted. Liveness must not be used in place of readiness during the drain workflow.

Readiness updates do not take effect instantaneously everywhere. Load balancers, DNS caches, service meshes, proxies, or clients may still hold stale routing info. Thus, propagation delay must be accounted for, and listeners may need to remain open briefly to handle established connections or late-arriving requests.

Behaviors to verify:

- Readiness flips to not ready as soon as drain starts.
- Orchestrator or load balancer stops sending new requests after the expected propagation delay.
- Late-arriving requests are handled per policy: completed if already accepted or returned a retryable error if not accepted.
- Listeners do not close before accepted requests have been triaged.
- Remaining instances have enough capacity to absorb shifted traffic; otherwise, rollout or scale-in can overload the rest.

Do not inspect only the application's readiness status. Send requests through the actual access path to verify that traffic has actually left the stopping instance.

## 4. Draining In-Flight Requests

Draining is the process of allowing already accepted requests to continue to a safe termination point. The application must track in-flight request counts, processing duration, cancellation state, and remaining deadline.

For each request, determine:

- Has the request been accepted and started business processing?
- Can it finish within the remaining shutdown time?
- Is it waiting on a dependency or holding a transaction/lock?
- If it cannot finish, can it be safely cancelled, rolled back, or have state saved to resume?
- Will the client receive a response, a retryable error, or an unknown outcome?

Short requests can usually finish within the drain window. Long requests, streaming, or dependency waits require dedicated policies. Never hold the process indefinitely just because one request is hung. Each request needs a finite timeout/deadline, and total drain time must stay within the shutdown budget.

### HTTP Keep-Alive and HTTP/2

With HTTP/1.1 keep-alive, clients may reuse connections for subsequent requests. When draining, the server must stop accepting new requests on the connection appropriately while letting in-flight responses complete. Connections can be closed after the final response or signaled via connection close per protocol and framework.

With HTTP/2, one connection can carry multiple concurrent streams. The server can send GOAWAY to indicate it will not accept new streams while letting already accepted streams finish within bounds. Check proxy and client behavior because stream retries depend on error codes, processing state, and libraries.

For WebSockets or long-lived streaming connections, send a protocol-level close notice, allow time for clients to reconnect, and define how checkpoints or processed positions are saved. Closing abruptly without a convention can cause clients to drop events or duplicate processing.

## 5. Shutdown Deadlines and Handling Expiration

Shutdown needs an overall limit. Let:

- T_propagation be the time for readiness and routing changes to take effect.
- T_drain be the time allocated for in-flight requests to finish.
- T_background be the time to finish or checkpoint background tasks.
- T_close be the time to close resources and telemetry.
- T_margin be buffer time for scheduler, runtime, and timing skew.

The shutdown budget must satisfy:

T_shutdown >= T_propagation + max(T_drain, T_background) + T_close + T_margin

If request draining and background tasks run sequentially, add their durations instead of taking the maximum. This is a planning model; actual times must be measured in the deployment environment.

Per-request deadlines must be shorter than or aligned with remaining shutdown time. When nearing expiration:

1. Stop accepting additional requests and background work.
2. Let work that can finish quickly complete.
3. Cancel pending dependency calls per deadline.
4. Roll back uncommitted transactions or save checkpoints as designed.
5. Release leases or leave incomplete messages unacknowledged so another worker can reprocess them.
6. Close resources and exit before the manager forces termination.

Do not extend deadlines indefinitely when a dependency hangs. If the time limit expires while a request is still running, clearly record whether the request was cancelled or had an unknown outcome and rely on idempotency/reconciliation to handle it afterward.

## 6. Handling Background Tasks and Message Queues

Workers must stop accepting new work before exiting. For queues, the workflow typically stops polling or consuming, waits for in-flight messages to finish, and then acknowledges successful messages. Incomplete messages must be nacked/requeued, allowed to expire via lease or visibility timeout, or checkpointed per system contract.

Rules to check:

- Acknowledge messages only after business effects are committed per contract.
- If the process stops after commit but before ack, the message may be redelivered; handlers must be idempotent or have deduplication.
- If the process acks before commit, shutdown can lose work.
- When checkpointing, save offsets or cursors in an order consistent with committed data.
- Do not let new and old consumers process the same partition/lease simultaneously unless orchestration allows it.
- Queue backlog and message age must be monitored after the instance stops.

For long batch jobs, split work into small units and save checkpoints after each completed unit. If checkpointing is not possible, choose between waiting within bounds, safely cancelling and rerunning, or handing work off to another worker.

## 7. Transactions, Idempotency, and Unknown Outcomes

A request can be interrupted at different points: before writing, inside a transaction, after commit but before response, or while calling an external dependency. Each point yields a different outcome.

| Shutdown Timing | Risk | Behavior to Verify |
| --- | --- | --- |
| Before business logic starts | Request has produced no effect | Return retryable error or reject request |
| Inside uncommitted transaction | Locks or unfinished changes | Roll back properly and release resources |
| After commit, before response | Client does not know operation succeeded | Query status or retry with idempotency key |
| After sending message, before saving send state | Potential duplicate or lost message | Use outbox/inbox or consistent delivery mechanism |
| Calling external service | Outcome from dependency may be unclear | Use deadlines, operation ID, and state reconciliation |

Graceful shutdown cannot guarantee the response reaches the client if the connection is lost. For critical writes, APIs should support idempotency keys or stable operation IDs so clients can query status and retry safely. Systems also need to store transaction state sufficiently to distinguish not started, in progress, committed, and unknown outcome.

## 8. Closing Resources in the Proper Order

After requests and background tasks have drained, the process must close resources in the appropriate order:

- Close listeners and prevent creation of new work.
- Wait for or cancel remaining dependency calls.
- Finish transactions and release connection pools.
- Flush logs, metrics, and traces within a time limit.
- Close files, sockets, thread pools, and clients.
- Terminate the process with an observable status.

Telemetry should be flushed before the exporter or network is closed. However, do not let log transmission hang and blow the entire deadline. Set a flush timeout and record if telemetry could not be fully sent. External logs or metrics should exist outside the process to show when the instance started shutdown, how many requests drained, and how it exited.

## 9. Testing Graceful Shutdown in Deployment and Maintenance

A test scenario must reproduce shutdown under live or representative load while recording which requests were accepted before and after the stop signal.

### Basic Scenario

1. Run at least two service instances and send continuous requests through the load balancer.
2. Generate a mix of short requests, long-running requests, and reconcilable write requests.
3. Trigger shutdown on one active instance.
4. Record timestamps for signal receipt, readiness change, load balancer stopping new traffic, last request start, and last request completion.
5. Verify new requests route to the remaining instance.
6. Verify in-flight requests on the stopping instance complete or follow timeout/cancel policy.
7. Verify the process exits before the deadline and no connections or workers still hold resources.
8. Reconcile data, messages, and write operations to detect losses or duplicates.

### Variants to Test

| Situation | Induced Impact | Expected Result |
| --- | --- | --- |
| Concurrent short and long requests | Shutdown while requests are processing | Short requests complete; long requests complete within deadline or follow defined policy |
| Client sends request near drain time | Request arrives during readiness propagation | Request is not silently dropped; accepted controllably or returns retryable error |
| Dependency responds slowly | Request waiting on database or external API | Deadline bounds wait time; resources are released |
| Queue has in-flight messages | Worker shuts down after receiving message | Ack only after commit; incomplete messages safely redelivered |
| WebSocket or streaming | Long-lived connections open | Close notice sent, client reconnects, no out-of-contract event loss/duplication |
| Shutdown exceeds deadline | Create hung request or non-terminating worker | System stops within limit; transactions and messages remain reconcilable |
| Repeated shutdown signals | Send multiple stop signals | Cleanup is safe, does not re-run actions that corrupt data |
| Rolling deployment | Multiple instances replaced sequentially | Remaining capacity handles load; no service gap outside SLO |

Do not test only when the service is healthy. Test shutdown when dependencies are slow or resources are partially constrained to verify the process stays time-bounded and does not get stuck in drain.

## 10. Rolling Update Deployment and Orchestration

In rolling updates, the orchestrator usually starts new instances and sequentially removes old ones. Readiness, pre-stop or lifecycle hooks, termination grace period, application stop signals, and load balancer configuration must be coordinated.

Some principles:

- New instances must be ready before reducing old instance capacity if the rollout strategy requires preserving capacity.
- Readiness must reflect actual serving capability, not merely process status.
- Propagation wait and drain time must fit within the termination grace period.
- The orchestrator's timeout must exceed the total time the application needs to drain and close resources, plus margin.
- If the orchestrator sends the termination signal after a lifecycle hook, know precisely whether the hook runs before or after readiness changes.
- Forced pod/instance deletion, node power loss, or kernel kills can bypass the graceful path; the system still needs to tolerate restarts and retries.

In Kubernetes environments, settings such as readiness probes, preStop hooks, and terminationGracePeriodSeconds may participate in the flow, but exact order and timing must be verified per cluster version, runtime, and configuration. Do not assume preStop automatically drains all connections or that applications natively understand stop signals. Applications must explicitly implement signal handling and exit behavior.

## 11. Metrics and Evidence to Collect

To prove safe shutdown, correlate orchestration signals with actual application behavior:

- Timestamp of shutdown signal receipt and its source.
- Timestamp when readiness flips not ready and propagation time.
- In-flight request count at drain start, requests completed, cancelled, or timed out.
- New requests arriving after drain starts and how they were handled.
- Drain duration p50/p95/p99, total shutdown duration, and grace period overrun count.
- In-flight message count, ack/nack/requeue, checkpoints, and post-shutdown queue backlog.
- Committed/rolled-back transaction counts, unknown-outcome operations, and reconciliation results.
- Timestamps for closing listeners, connection pools, telemetry exporters, and process exit.
- Service-wide error rate, latency, and throughput during rollout.

Metrics can include inflight_requests, shutdown_in_progress, drain_duration, shutdown_timeout_total, active_workers, unacked_messages, and termination_reason. Use bounded-cardinality labels such as service, instance pool, outcome, and request type; do not attach request ID or user ID as metric labels. Logs and traces can hold correlation IDs to investigate specific requests.

A report should clearly separate: when the instance stopped receiving traffic, when the last request finished, when the process exited, and whether the global service maintained SLI/SLO.

## 12. Common Errors

- Sending SIGTERM or stop signals without implementing a shutdown handler in the application.
- Closing listeners immediately before the load balancer stops routing.
- Switching readiness to not ready while letting workers continue pulling new messages.
- Waiting on requests indefinitely due to missing deadlines or uncancelled dependency calls.
- Force-killing before transactions roll back, messages are released, or data is checkpointed.
- Acking messages before business effects are committed.
- Closing connection pools or telemetry exporters too early while requests still use them.
- Assuming HTTP 200 from a health endpoint means end-to-end requests were handled.
- Failing to account for load balancer and service registry propagation delay.
- Not verifying remaining capacity when multiple instances shut down during one rollout.
- Lacking idempotency so client retries after lost responses create duplicate transactions.
- Testing shutdown only with zero traffic, ignoring long requests, streams, and background tasks.

## 13. Graceful Shutdown Verification Checklist

- [ ] Application receives and handles shutdown signals deterministically.
- [ ] Readiness flips not ready and new traffic leaves the instance after expected propagation delay.
- [ ] Listeners, HTTP keep-alive, and HTTP/2 streams drain per policy.
- [ ] In-flight requests have deadlines and complete, cancel, or record unknown outcomes properly.
- [ ] Workers stop taking new work; messages are acked only after successful processing.
- [ ] Transactions, checkpoints, leases, and idempotency protect data upon mid-flight stop.
- [ ] Connections, pools, files, and telemetry close within the time budget.
- [ ] Process exits before termination grace or overruns are clearly logged.
- [ ] Rolling updates maintain sufficient capacity and service-wide SLI/SLO.
- [ ] Data, queues, and transactions are reconciled post-shutdown.
- [ ] Metrics, logs, and timestamps are sufficient to reconstruct the full timeline.

Graceful shutdown is a coordinated process across the application, orchestrator, load balancer, and background workers. By halting new intake at the right time, draining requests with deadlines, handling messages and transactions safely, and reconciling data after stopping, teams can deploy and maintain services with minimal disruption while keeping uncompletable edge cases under control.
