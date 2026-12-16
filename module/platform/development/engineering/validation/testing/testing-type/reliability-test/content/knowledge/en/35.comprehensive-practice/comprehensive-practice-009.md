# Testing Graceful Shutdown While Work Is Still In Progress

A service actively processing requests or background tasks cannot always exit the instant it receives a shutdown signal. If the process terminates immediately, in-flight requests can be severed, transactions can be left in unknown states, received messages can remain unacknowledged, or jobs can be re-executed. **Graceful shutdown** is the process of stopping new work intake, granting in-flight work a window to finish or hand off safely, releasing resources, and terminating the process within a bounded deadline.

Graceful shutdown testing must verify behavior while requests, transactions, messages, jobs, or streams are still active. The objective is ensuring the service stops cleanly, accepts zero additional work past the cutoff, neither loses work nor creates duplicate effects, and stays within its shutdown deadline. Tests must cover both normal drain paths and edge cases where work stalls, dependencies stop responding, or the runtime forces termination at deadline expiry.

## 1. Objectives and Phases of Graceful Shutdown

A controlled shutdown sequence typically comprises:

1. **Receiving the stop signal:** the process receives `SIGTERM` or an equivalent command from the runtime, orchestrator, or management interface.
2. **Marking unavailable for new traffic:** readiness flips to not ready; load balancers or service discovery stop routing new requests to the instance.
3. **Halting new work intake:** HTTP listeners, consumers, schedulers, or workers stop accepting new requests/jobs/messages.
4. **Draining active work:** active requests, transactions, message handlers, and jobs are allowed to finish within a bounded window.
5. **Handing off or saving state:** work unable to finish is checkpointed, releases its lease, returns messages to the queue, or transfers to another worker per contract.
6. **Closing resources:** flush necessary data and close connection pools, clients, executors, sockets, and files.
7. **Exiting the process:** the process exits before the deadline; otherwise, the runtime may send a forced kill signal.

Phases may overlap depending on architecture. What matters is clear ordering and state transition conditions. For example, closing database pools before active requests complete causes those requests to fail during shutdown. Stopping consumers after closing the broker client can make completing or returning messages impossible.

## 2. Distinguishing Readiness, Liveness, and Shutdown State

Readiness indicates whether an instance should receive new traffic. Liveness indicates whether the process is healthy or needs restarting. Once shutdown starts:

- Readiness should flip to not ready to drain incoming traffic.
- Liveness must not trigger orchestrator restarts while the process is intentionally draining.
- Shutdown status endpoints or metrics should report the instance as draining.
- Service discovery/load balancers need propagation time to update backends before listeners close completely.

A process can still be live while no longer ready. Sharing one endpoint or condition for both readiness and liveness can trick the orchestrator into restarting an instance mid-drain.

Tests must verify:

- Readiness flips at the expected moment upon receiving shutdown.
- New traffic drops to zero after the defined propagation window.
- Requests already routed prior to propagation have time to reach the instance.
- Liveness remains passing during drain while the process operates normally.
- The instance is not re-added to service discovery while shutting down.

Never assume returning 503 on readiness stops load balancers instantly. Account for health check intervals, endpoint caches, connection reuse, keep-alive, and propagation delays across every layer.

## 3. Identifying Active Work Types

Different work types follow distinct completion and handoff rules:

| Work Type | What Must Be Protected on Shutdown | Completion or Handoff Evidence |
| --- | --- | --- |
| Short HTTP requests | Complete responses per contract or controlled errors | Request count, statuses, latency, traces |
| Long/streaming requests | Terminate at deadline or send clean stream close notice | Stream close timestamp, bytes sent, client state |
| Database transactions | Deterministic commit/rollback; no unbounded open transactions | Commit/rollback logs, transaction IDs, reconciliation |
| Message consumers | Stop new fetches; ACK post-processing or yield for redelivery | Offsets/ACKs, queue state, delivery counts |
| Background jobs | Complete, checkpoint, or release leases for another worker | Job IDs, checkpoints, lease owners, statuses |
| Scheduled tasks | Do not start new runs; handle active run | Scheduler state, active task counts |
| WebSockets/sessions | Send close notice, drain, or reconnect per contract | Close codes, session counts, reconnect results |
| Batch/stream processors | Persist consistent checkpoints and hand off partitions | Checkpoints, offsets, watermarks, ownership |

A single generic timeout cannot fit without understanding work types. A brief read request drains in seconds; a batch job may need checkpointing to resume after process exit.

## 4. Stopping New Work Before Draining

The standard order is halting new intake first, then waiting for active work. If workers continue accepting jobs during shutdown, drainable work can grow indefinitely or breach deadlines.

For HTTP services:

- Readiness switches to not ready.
- Server stops accepting new connections per policy.
- In-flight requests on existing connections are allowed to complete.
- Keep-alive connections must prevent clients from sending new requests to draining instances.
- Requests arriving post-cutoff must be rejected or rerouted with appropriate responses.

For message consumers:

- Pause fetching/polling or stop accepting new messages.
- Wait for running handlers to finish within bounds.
- ACK messages only after business effects have committed.
- Incomplete messages must redeliver or resume from checkpoints.
- Release partitions/leases cleanly so other consumers can take over.

For schedulers:

- Do not schedule new executions post-cutoff.
- Wait for or checkpoint the current execution.
- Ensure two instances never run the same job simultaneously if leases/locks enforce exclusivity.

## 5. Draining In-Flight HTTP Requests

HTTP servers typically provide built-in graceful shutdown mechanisms, stopping new connections while waiting on active requests. However, behavior varies across HTTP/1.1 keep-alive, HTTP/2 multiplexing, streaming, and queued requests.

Checkpoints to verify:

- Do requests entering handlers pre-cutoff drain cleanly?
- Are requests queued in thread pools executed or rejected?
- Are new post-cutoff connections closed or redirected properly?
- Do keep-alive connections reject new requests once draining begins?
- Are HTTP/2 `GOAWAY` frames or equivalents sent promptly?
- Do clients receive complete responses or identifiable connection errors?
- Are requests exceeding the shutdown deadline canceled per policy and logged?

Do not assume every open request can finish. A request may stall on a dependency or a client that stops reading responses. Enforce deadlines at request, query, and network layers so draining never hangs indefinitely.

### Spring Boot Example

Spring Boot supports graceful shutdown for embedded web servers via version-appropriate configuration. Illustrative configuration example:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

The 20-second value is illustrative only; coordinate it with container/orchestrator grace periods and load balancer drain times. Verify exact behavior for your Spring Boot and web server versions, as implementation details vary.

## 6. Shutdown Deadlines and Time Budgets

Shutdown requires an overall deadline. If the orchestrator gives the process 30 seconds before sending `SIGKILL`, the application cannot grant 30 seconds independently to each phase.

Illustrative budget:

| Phase | Example Budget |
| --- | ---: |
| Readiness propagation and traffic stop | 5 seconds |
| Drain active requests/jobs | 15 seconds |
| Flush/checkpoint and close clients | 5 seconds |
| Buffer and process exit | 5 seconds |
| **Total** | **30 seconds** |

This is an illustrative budget only. Real values depend on request/job durations, load balancer propagation, flush times, dependency behavior, and platform grace periods.

Sub-timeouts must fit inside the overall deadline:

- Request deadlines must not exceed remaining shutdown time.
- Database query/transaction timeouts must leave room for rollback or completion.
- Executor termination timeouts must be finite.
- Flush/close timeouts must be finite.
- Each step must track remaining time and handle expiration cleanly.

If components apply independent timeouts without a shared deadline, total duration can exceed the grace period and trigger a hard kill mid-write.

## 7. Handling Work That Cannot Finish Within Drain Time

Some work cannot finish before the shutdown deadline. Define an explicit policy:

- **Checkpoint:** persist consistent progress so another worker resumes.
- **Release lease:** yield job/partition ownership for another instance to claim.
- **Requeue:** return messages to queues or let brokers redeliver after disconnect.
- **Safe cancellation:** abort pre-commit operations and roll back transactions.
- **Controlled rejection:** return errors/retryable responses for new requests.
- **Wait until deadline:** allow remaining work to complete if within budget.

Never mark work complete before durable effects confirm. For messages, ACKing pre-commit loses work if the process dies immediately afterward. Conversely, committing then dying before ACK triggers redelivery; handlers must be idempotent or use deduplication.

For long jobs, checkpoints must persist both progress data and state needed to resume. Non-atomic or unversioned checkpoints can leave replacement workers resuming from inconsistent states.

## 8. Transactions and Indeterminate Outcomes

Shutdown can strike at any moment during a transaction:

| Timing | Risk | Behavior to Verify |
| --- | --- | --- |
| Before transaction starts | Request made no changes | New requests rejected or retried safely |
| Mid-transaction pre-commit | Locks and uncommitted changes | Explicit rollback or connection close triggers DB rollback |
| During commit | Client unsure whether commit succeeded | Look up state via operation ID/idempotency key |
| Post-commit, pre-response | Data persisted, client missed confirmation | Retries create no duplicate transactions |
| Post-message send, pre-ACK | Message may redeliver | Idempotent consumer or deduplication |

Do not infer a transaction rolled back merely because the client saw a connection error. If commit succeeded while the response dropped, retries can duplicate effects. Tests must reconcile the source of truth via transaction ID or business key.

During shutdown, connection pools should stay active long enough for draining requests to finish. Close pools only after servers/workers have no remaining database work, or when the deadline demands controlled cancellation.

## 9. Message Consumers and Preventing Loss or Duplication

For brokers, graceful shutdown typically involves pausing consumers, waiting for active handlers, committing offsets/ACKs after processing, and releasing partitions or connections.

Scenarios:

- Consumer receives a message but has not begun processing when shutdown arrives.
- Handler is running and completes before the deadline.
- Handler is running when the deadline expires.
- Business effect committed, ACK not yet sent.
- ACK sent, process has not recorded outcome.
- Consumer rebalances mid-processing.
- Replacement worker receives message after old instance stops.

Verify invariants:

- Never ACK a message before business effects commit.
- Incomplete messages remain eligible for redelivery.
- Redelivery produces zero duplicate business effects.
- Offsets/checkpoints never advance past unprocessed messages if ordering is required.
- New consumers take over only after old ownership releases or leases expire.
- Shutdown never drops messages sitting in internal buffers.

With Kafka, pay attention to consumer poll loops, partition assignments, offset commits, and rebalances. With other brokers, ACK/requeue semantics differ; tests must match actual protocol and configuration.

## 10. Background Workers, Schedulers, and Leases

Workers typically run tasks longer than HTTP requests. On shutdown, workers must stop claiming new jobs, finish or checkpoint active jobs, and release leases.

Verification flow:

1. Create a uniquely identified job long enough to observe.
2. Confirm worker A claims and starts the job.
3. Send shutdown signal to worker A mid-job.
4. Verify worker A claims no new jobs.
5. If finished before deadline, verify `DONE` state and single execution effect.
6. If unfinished, verify checkpoints/leases are saved or expire safely.
7. Start worker B and verify it resumes from a valid point.
8. Reconcile results for lost, duplicate, or skipped steps.

Leases require expirations and fencing tokens if old workers can keep running after losing ownership. Relying solely on lease timeouts allows a paused worker A to wake up and write after worker B took over. Fencing tokens or owner/version checks at write targets reject stale worker writes.

Schedulers must prevent starting new runs during drain. For cron-scheduled jobs, verify the next run is skipped, delayed, or transferred per policy without executing twice for the same period.

## 11. WebSockets, Streaming, and Long-Lived Connections

Long-lived connections hold sessions, buffers, and resources during shutdown. Define how clients are notified:

- Send close frames or events announcing server shutdown.
- Stop accepting new incoming messages per contract.
- Allow in-flight messages to finish within bounded windows.
- Clients reconnect to other instances with backoff and jitter.
- Persist or restore session state if required by the product.
- Avoid replaying already-confirmed events if semantics forbid it.

For streaming responses, servers can emit completion markers or cut streams at deadlines. Tests must verify clients distinguish normal closures from connection resets and resume from cursors/checkpoints if supported.

Never let an idle connection hold shutdown open indefinitely. Enforce session closure deadlines aligned with user contracts and reconnect policies.

## 12. Orchestrator and Load Balancer Integration

In Kubernetes or similar orchestrators, pod termination spans multiple components: termination signal starts, readiness probes update, load balancers refresh backend lists, lifecycle hooks may run, the process receives `SIGTERM`, and after the grace period `SIGKILL` may follow.

Verify:

- Readiness flips to not ready and endpoints drop from service targets.
- `preStop` hooks, if used, do not burn through the grace period before the process starts draining.
- The application receives `SIGTERM` and initiates shutdown promptly.
- `terminationGracePeriodSeconds` accommodates propagation, drain, and cleanup.
- Load balancers send zero new requests after the propagation window.
- Process exits before deadline; otherwise, evidence identifies which step stalled.
- Replacement pods become ready so capacity stays above thresholds.

`preStop` hook execution typically counts against the total grace period, so do not add hook budgets on top of the deadline. Avoid hooks that sleep excessively before signaling the app, shrinking actual drain time.

For rolling deployments, verify surge/unavailable settings and remaining capacity while one or more instances drain. One instance shutting down cleanly can still cause capacity shortages if too many instances drain concurrently.

## 13. Testing Multiple Instances and Rolling Shutdowns

Services often run multiple replicas. During rollouts or scale-ins, multiple instances may shut down in close succession. Tests must verify:

- Remaining ready instances suffice for incoming load.
- Load balancers distribute traffic across surviving ready instances.
- Draining instances accept no new work.
- Consumer groups/partitions/leases transfer cleanly.
- Zero two workers simultaneously hold an exclusive job.
- Cache/session state behaves properly as instances leave the cluster.
- Shutting down an instance preserves quorum and dependency capacity.

Run a continuous workload, sequentially shut down instances, and watch SLIs/SLOs. Then accelerate rollout pace to find the concurrency limit for draining instances. Never use a test that kills all replicas simultaneously to represent a controlled rolling shutdown.

## 14. Designing a Graceful Shutdown Test

General scenario:

### Preparation

1. Identify active work types: requests, transactions, messages, jobs, streams, or combinations.
2. Define shutdown signal, new-work cutoff, and total deadline.
3. Determine active work count, expected duration, and how each unit is identified.
4. Record baseline SLIs/SLOs, capacity, queues, pools, and instance count.
5. Prepare reconciliation data, idempotency keys, checkpoints, or leases as needed.
6. Define safe stop conditions and environment recovery steps.

### Execution

1. Boot the service and dependencies in healthy state.
2. Apply workload to establish active requests/jobs/messages.
3. Confirm active work started and record IDs/timestamps.
4. Send shutdown signal while work remains active.
5. Monitor readiness, new traffic, active work, queues, transactions, and lifecycle logs.
6. Send additional requests post-cutoff to confirm new work is rejected.
7. Wait for drain or deadline expiry by work type.
8. Verify checkpoints, requeues, rollbacks, commits, or lease handoffs.
9. Verify process exits within deadline and resources close.
10. Boot replacement instances or workers; confirm work resumes safely.
11. Reconcile data, messages, responses, and SLIs/SLOs.

### Testing the Forced-Termination Path

Run a dedicated scenario where work cannot finish before deadline. Verify:

- The process does not wait indefinitely.
- Total timeout takes effect.
- Incomplete work follows crash/restart recovery policies.
- Nothing is ACKed or marked `DONE` before durable effects persist.
- New workers resume or retry safely.
- Alerts and evidence record the forced termination.

Never treat `SIGKILL` as the normal shutdown path. Use it solely to test grace-period exhaustion or unresponsive processes, verifying data durability and post-crash recovery.

## 15. Scenario Matrix to Test

| Scenario | How Created | Expected Outcome |
| --- | --- | --- |
| Active short requests | Send requests then shut down mid-response | Requests drain and return complete responses within deadline |
| New requests post-cutoff | Keep sending requests after readiness flips not ready | Instance rejects or stops receiving new requests per contract |
| Keep-alive/HTTP2 | Hold long connections and send new requests while draining | No additional streams/requests accepted past policy |
| Request hung on dependency | Make dependency slow or unresponsive | Requests time out; shutdown stays within deadline |
| Pre-commit transaction | Shut down mid-transaction | Explicit rollback or DB rollback on close; no hanging transactions |
| Response lost post-commit | Drop response after commit | Retries create zero duplicate transactions |
| Consumer processing | Shut down mid-handler | Handler completes or message redelivers safely |
| Long worker job | Shut down while job is incomplete | Accurate checkpoint/lease handoff; new worker resumes |
| Scheduler | Shut down near cron trigger | No duplicate runs or unpermitted skips |
| WebSocket/stream | Maintain long connections during shutdown | Clients receive clean close/reconnect behavior |
| Multi-replica rollout | Drain multiple instances sequentially | Capacity and SLIs/SLOs stay within bounds |
| Grace period exhausted | Hold work past deadline | Process exits per policy; data remains recoverable |
| Cleanup error | Fail a client close/flush | Errors logged; process still honors deadline |

Each scenario requires its fault profile, deadline, inputs, pass/fail criteria, and recovery method. Never conclude graceful shutdown passed solely from a "shutdown complete" log; reconcile work and data.

## 16. Metrics, Logs, and Evidence to Collect

Track:

- Shutdown signal received and shutdown reason.
- Time from signal to readiness false.
- Propagation time until incoming traffic stops.
- New requests arriving post-cutoff.
- Active requests, active jobs, in-flight transactions, and active handlers.
- Queue depth, in-flight messages, ACKs/requeues, and consumer lag.
- Checkpointed, completed, canceled, or handed-off job counts.
- Drain, flush, individual dependency close, and total shutdown durations.
- Lingering connections/sockets/threads at process exit.
- Exit code, termination reason, and whether `SIGKILL` occurred.
- Error rates, latency, and throughput during rolling shutdowns.

Logs should emit clear lifecycle events such as `shutdown_started`, `readiness_disabled`, `accepting_work_stopped`, `drain_started`, `drain_deadline_reached`, `checkpoint_saved`, `lease_released`, `resources_closed`, and `process_exit`. Event names are examples; systems may use different schemas, provided ordering remains traceable.

Tag logs or traces with Run ID, instance ID, release/config revision, and job/request ID. Keep unique IDs out of high-cardinality metric labels. Synchronize timestamps across components; measure intra-process durations with a monotonic clock.

## 17. Evaluation Criteria

A graceful shutdown test passes when relevant criteria are verified:

**Stopping intake**

- Readiness and routing update on time.
- Zero new work accepted post-cutoff beyond the propagation window.
- Consumers/schedulers stop claiming new work.

**Draining and handoff**

- Work finishes per contract or checkpoints/requeues/releases leases.
- Transactions reach deterministic or reconcilable states.
- Zero lost messages; redeliveries create zero duplicate effects.
- In-flight requests drain or terminate at explicit deadlines.

**Timing and resources**

- Total shutdown duration stays within grace period.
- Sub-timeouts stay within total deadline.
- Clients, pools, executors, sockets, and files close in order.
- Process exits cleanly, or forced termination recovers safely.

**Cluster-wide service**

- Surviving capacity suffices during rolling shutdowns.
- SLIs/SLOs stay within allowed error budgets.
- Replacement instances/workers take over and process remaining work.

If the process exits before deadline yet loses messages or duplicates transactions, the test fails. If data stays intact yet the process breaches grace period and gets killed, timing criteria fail. Evaluate each dimension independently.

## 18. Common Design and Testing Mistakes

- Closing database pools before in-flight requests complete.
- Flipping readiness too late, letting load balancers keep routing new traffic.
- Testing HTTP requests while ignoring messages, schedulers, and workers.
- Setting independent per-component timeouts that sum past the grace period.
- ACKing messages before committing business effects.
- Lacking idempotency when messages redeliver post-shutdown.
- Failing to checkpoint long jobs or release leases.
- Allowing old workers to keep writing after new workers take over.
- Treating process exit code 0 as proof all work completed.
- Failing to check new requests arriving over keep-alive or HTTP/2 during drain.
- Using `SIGKILL` as the routine shutdown mechanism.
- Rolling too many replicas concurrently, dropping capacity below thresholds.
- Losing logs/evidence before containers and volumes get cleaned up.

## 19. Graceful Shutdown Testing Checklist

- [ ] Shutdown signals and total grace period clearly defined.
- [ ] Readiness flips not ready before closing listeners per policy.
- [ ] Liveness does not trigger restarts during legitimate draining.
- [ ] HTTP servers, consumers, and schedulers halt new work intake.
- [ ] Active requests, streams, transactions, messages, and jobs accounted for.
- [ ] Completable work drains within deadline.
- [ ] Incomplete work checkpoints, requeues, rolls back, or hands off.
- [ ] ACK/commit and idempotency prevent lost or duplicate processing.
- [ ] Leases/fencing block old workers from writing post-handoff.
- [ ] Sub-timeouts stay inside total deadline without unbounded waits.
- [ ] Connection pools, clients, executors, and resources close in order.
- [ ] Process exits within grace period, or forced termination recovers safely.
- [ ] Rolling shutdown preserves capacity and SLIs/SLOs.
- [ ] Metrics, logs, timelines, and data reconciliations archived completely.

Reliable graceful shutdown must protect in-flight work from the instant new intake stops until process exit. Tests must span requests, transactions, messages, jobs, and long-lived connections; verify total deadlines, checkpoints, idempotency, lease handoffs, and forced-termination behavior. Reconciling both shutdown timings and post-handoff data proves deployments, scale-ins, or maintenance neither lose work nor create duplicate business effects.
