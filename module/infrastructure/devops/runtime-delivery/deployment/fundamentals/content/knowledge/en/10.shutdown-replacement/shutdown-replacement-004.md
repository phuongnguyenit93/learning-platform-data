# Timeouts Across the Load Balancer, Application, and Runtime Platform

When replacing an application version, the system must stop old instances while bringing new instances into service. If the platform stops the old process too early, the load balancer may still route requests to an already-stopped instance. If the application closes connections immediately upon receiving a stop signal, in-flight requests may be cut off mid-flight. If the platform waits too long without a limit, rollouts and resource reclamation can hang.

Therefore, shutdown timing must be coordinated across three parties: the load balancer stops sending new requests, the application completes in-flight work, and the runtime platform grants enough time before forcing process termination. Within the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this is part of a safe replacement procedure: new instances must be ready before old instances leave the serving pool, and old instances need a controlled exit window.

## 1. Why does application shutdown require sequencing?

A request may traverse multiple layers before reaching the application:

~~~text
Client
  |
  v
Load balancer / Ingress
  |
  v
Service endpoint
  |
  v
Application instance
  |
  +---- Database
  +---- Message broker
  +---- External services
~~~

During instance replacement, each layer may learn about the shutdown at different times. The orchestrator may start removing the instance from endpoints, the load balancer needs time to update targets, the application needs to process the termination signal, and the platform has a deadline to reclaim the process.

If the order is wrong, several issues can occur:

- The load balancer still sends requests to an instance that has stopped listening.
- In-flight requests are severed when the process receives the termination signal.
- Long-lived connections like WebSockets close abruptly.
- Workers stop before acknowledging in-flight messages, causing messages to be redelivered or processed twice.
- The application waits indefinitely because it is unaware of the platform deadline.
- The platform times out and sends a force-stop signal before the application finishes.

Graceful shutdown is the procedure that allows an application to stop accepting new work, complete or hand off ongoing work, release resources, and exit within a bounded time window. It must coordinate with routing and the platform lifecycle.

## 2. Three timeout groups that must be coordinated

Three components typically maintain independent timers:

| Component | Time window | Purpose |
|---|---|---|
| Load balancer / ingress | Deregistration delay, connection draining, or target update propagation | Stop sending new requests and allow existing connections to complete per policy |
| Application | Graceful shutdown timeout or drain timeout | Stop accepting new work, wait for in-flight requests/jobs, and close resources |
| Runtime platform | Termination grace period or stop timeout | Give the application time to exit before forcing process termination |

Exact names vary by platform. A load balancer may use deregistration delay; a Kubernetes Pod has `terminationGracePeriodSeconds`; Docker has a stop timeout; the application may configure its own shutdown timeout.

These values cannot be set independently. For example, if the platform only waits 30 seconds while the application needs 45 seconds to complete in-flight requests, the platform may force-stop the application before it finishes. If the load balancer needs 25 seconds to stop sending traffic while the application closes its listener immediately, new requests will fail during the transition window.

## 3. Safe shutdown and replacement sequence

A common workflow can be broken into phases:

1. **Prepare new instance:** start the new version, validate configuration and dependencies, and wait for readiness to pass.
2. **Begin removing old instance:** mark the old instance as not accepting new traffic or ask the load balancer to deregister the target.
3. **Wait for routing updates:** allow control plane, service discovery, and load balancer to propagate the new state to request-handling points.
4. **Start graceful shutdown:** the application stops accepting new work and finishes in-flight requests or jobs.
5. **Close resources:** close listeners, connection pools, consumers, and resources in proper order.
6. **Exit process:** the application exits before the deadline; the platform force-stops only if the allowed time expires.
7. **Confirm replacement:** verify the new instance continues serving and the old instance has left the pool.

Preparing new instances before stopping old instances maintains capacity during a rollout. If the platform or deployment strategy cannot run two versions simultaneously, clearly identify the potential downtime window and how to communicate or mitigate impact.

Do not treat readiness false, deregistration, and process termination as the same action. Readiness signals that an instance should not receive traffic via orchestration; deregistration instructs the load balancer to remove the target per its policy; termination ends the process. These layers must be coordinated and verified separately.

## 4. Load balancers need time to stop sending new requests

When a target is deregistered or removed from a pool, the load balancer may take time to update state across nodes, gateways, or points of presence. During that interval, some new requests may still reach the old target depending on the platform and routing mechanism.

**Connection draining** is the process of stopping new connections or requests to a departing target while allowing existing connections to finish over a period of time. **Deregistration delay** is typically the limit a load balancer allocates for this phase; exact behavior depends on the product and protocol.

Teams need to verify:

- When is a target considered to no longer receive new requests?
- Are updates propagated synchronously to all nodes or gateways?
- Can existing keep-alive connections continue to be reused?
- How are HTTP/2 multiplexing, WebSockets, streaming, or long-lived TCP connections handled?
- When drain time expires, does the load balancer close, reset, or keep connections according to policy?
- Is target draining state observable?

An already-established connection can carry multiple requests. Stopping new requests to a target does not mean all connections have closed. With HTTP/2 or WebSockets, connection lifetimes can far exceed normal requests. The application and load balancer need dedicated policies for these connections, such as sending controlled close signals, stopping new streams, or prompting clients to reconnect.

Do not assume the load balancer will wait forever. If drain time ends before the application finishes, remaining connections may be closed. Configure limits based on actual request and long-lived connection durations.

## 5. Applications must stop accepting new work themselves

Applications usually receive a termination signal from the operating system or runtime, such as SIGTERM on Linux. Upon receiving the signal, the graceful shutdown handler should transition the application to draining state.

An application-side sequence typically includes:

1. Mark internal state as stopping.
2. Reject or stop accepting new requests or work per application policy.
3. If using a readiness endpoint, return not ready so the orchestrator removes the instance from the serving pool.
4. Allow in-flight requests to finish within limits.
5. Stop pulling new messages from brokers or queues.
6. Complete, acknowledge, or hand off in-flight jobs per message contract.
7. Close server listeners, connection pools, telemetry exporters, and other resources.
8. Exit the process before the deadline.

Marking readiness does not replace stopping request acceptance inside the application. Routing can take time to update; during the transition window, the instance may still receive some requests. The application should handle that intentionally, such as rejecting new requests with an appropriate response or keeping the listener open during deregistration waiting depending on architecture.

The application should handle termination signals idempotently. If multiple stop signals or shutdown callbacks arrive, resource-closing logic must not overlap and cause errors. A second signal may be used as a faster-exit request per policy, but behavior must be predictable.

## 6. Distinguishing in-flight requests from new requests

A server may hold multiple kinds of work concurrently:

- HTTP requests currently executing.
- Requests already accepted and waiting in an internal queue.
- Keep-alive connections that have not sent their next request yet.
- Open WebSockets or streams.
- Background tasks triggered by requests.
- Scheduled jobs or consumers processing messages.

Graceful shutdown needs to define clearly which work is allowed to complete, which must be canceled, and which can be handed off.

For HTTP requests, the application can stop accepting new connections, while accounting for already-open connections and queued requests. If maximum request execution time is unbounded, draining can also drag on indefinitely. Set request or shutdown deadlines and define cancellation policies on timeout.

For WebSockets or streaming, the server can notify clients that the connection is about to close so clients reconnect. For background tasks, define checkpoints or state-saving mechanisms to avoid losing progress. Do not simply kill a running worker without knowing whether messages will be acknowledged or redelivered.

## 7. Workers and message brokers must stop per processing contract

For workers, stopping new message intake is usually the first step. Afterward, the worker needs to handle in-flight messages under one of these policies:

- Complete and ACK before the deadline.
- Save a checkpoint and then ACK or hand off if protocol-supported.
- NACK or omit ACK so the broker redelivers after the consumer disappears.
- Route to dead-letter or error state per business policy.

If a worker ACKs before work is durably persisted, stopping the process can lose work. If a worker does not ACK after the operation completes, the broker may redeliver and cause duplicate effects. Thus, handlers must be idempotent or use deduplication locks when business logic requires it.

A consumer may need longer than an HTTP server to finish a job. Have a separate shutdown deadline for workers and cap per-message processing duration. If a job cannot finish before the deadline, establish a clear handoff or retry mechanism.

## 8. How does the runtime platform grant exit time?

The runtime platform manages process lifecycles and decides when to force-stop. Upon receiving a request to delete or replace a workload, the platform typically starts a termination timer. The application must finish before the timer expires.

Some examples:

- **Kubernetes:** Pods have a termination grace period. During termination, kubelet runs lifecycle `preStop` hooks if declared, then sends the termination signal to container processes. Grace time starts before `preStop` runs, so time spent by hooks reduces remaining time for the application. When the grace period expires, remaining processes may receive SIGKILL.
- **Docker:** the stop command sends a termination signal to the main process and waits up to the stop timeout; when time expires, the runtime may send SIGKILL. Default values and configuration depend on version or container runtime mode.
- **systemd or process supervisors:** may send a termination signal, wait per `TimeoutStopSec` or equivalent setting, and then force-kill the process if it has not exited.

Platforms may differ in signals, hook ordering, and timer accounting. Read the exact behavior of the runtime in use and verify via testing; do not assume all platforms follow the same sequence.

### Specifically for Kubernetes

When a Pod is deleted, the termination grace timer begins. If a `preStop` hook exists, the hook runs before kubelet sends the termination signal to processes in the container. In parallel, endpoint state is updated so routing components stop sending traffic to the terminating Pod; this propagation can be asynchronous.

This creates a design consideration: a `preStop` hook can be used to trigger draining or wait a period for routing updates, but that duration counts inside the termination grace period. If the hook waits too long, the application has less time left to finish requests after receiving SIGTERM.

Readiness probes can help remove a Pod from serving endpoints before or during termination, but do not rely on an assumption that all external load balancers update instantaneously. When using an ingress controller or cloud load balancer, verify the endpoint sync and target deregistration behavior of that specific component.

## 9. Calculating the time budget for the whole chain

To choose timeouts, first measure or define:

- \(T_{route}\): time for readiness, service discovery, and load balancer to stop sending new requests.
- \(T_{app}\): time the application needs to finish in-flight requests, streams, or jobs after draining begins.
- \(T_{hook}\): time for `preStop` or waiting steps before the application receives the termination signal, if any.
- \(T_{margin}\): buffer for variance, scheduler delays, network, and resource closing operations.
- \(T_{platform}\): total time the platform allows before forcing termination.

If `preStop` is used to wait for routing updates before sending SIGTERM, a simple budget relationship is:

\[
T_{platform} \geq T_{hook} + T_{app} + T_{margin}
\]

Where \(T_{hook}\) must be enough for routing to complete per verified policy. If the application begins draining concurrently with target removal, account for the window during which the application still receives requests while routing propagates; do not mechanically sum timeouts blindly.

Illustrative example:

| Phase | Estimated budget |
|---|---|
| Routing and target deregistration | 20 seconds |
| Application completing in-flight requests | 30 seconds |
| Closing connection pools and resources | 5 seconds |
| Buffer margin | 10 seconds |
| Total time platform must grant | At least 65 seconds |

If using `preStop` to wait 20 seconds for routing, and then the application needs 35 seconds to drain and close resources, plus 10 seconds buffer, termination grace should be greater than or equal to 65 seconds. Actual numbers should be based on application metrics and platform behavior rather than taking this example literally as a default.

Measure p95 or p99 of in-flight request/job duration rather than relying solely on averages. If requests can run longer than the shutdown limit, set explicit timeouts or cancellation mechanisms. Do not raise termination grace indefinitely to hide unbounded requests.

## 10. Illustrative Kubernetes configuration example

A Pod can declare a `preStop` hook and a termination grace period:

~~~yaml
spec:
  terminationGracePeriodSeconds: 70
  containers:
    - name: order-api
      image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/begin-drain"]
~~~

In this example, the **begin-drain** command is an application-provided program or script to activate drain mode or execute a routing wait step as designed. It does not automatically guarantee the load balancer has stopped traffic; teams must verify the actual routing components and update timings.

Because `preStop` runs within the termination grace period, hook duration must be included in the budget. After the hook, the application receives SIGTERM and must finish work within the remaining time. If a hook simply runs a fixed sleep without checking routing state, it may wait too long or finish too early.

In practice, combine:

- Readiness transitioning to not ready when termination begins.
- `preStop` or a controller coordinating draining if the platform needs a propagation window.
- Application handling SIGTERM with a shutdown timeout shorter than the remaining grace time.
- Load balancer configured with a deregistration delay matching request and connection durations.
- Monitoring to confirm targets are draining, track in-flight requests, and record process exit times.

## 11. Common configuration mistakes

### Platform force-stops before the application finishes

If termination grace is shorter than total hook plus drain time, the process gets SIGKILL while work remains. Users may see connection resets; workers may have to reprocess messages. Measure actual durations, increase the budget appropriately, and set deadlines inside the application.

### Application closes listener before routing updates

Load balancers or ingress may continue sending new requests while endpoint state propagates. These requests are rejected or reset. Coordinate readiness, deregistration, and when the application stops accepting; test the external path as well.

### Load balancer waits longer than the platform grants

A target may still be considered draining when the platform has already terminated the container. Remaining connections are severed. Align deregistration delay and termination grace under the same budget.

### Requests or jobs without time limits

A hung request or unbounded job can hold an instance forever. Enforce timeouts, cancellation, checkpoints, or handoff policies.

### Multiple instances stopping simultaneously

If rollouts or autoscaling remove multiple instances simultaneously, remaining capacity may be insufficient to handle traffic. Limit unavailable instances, maintain spare capacity, and monitor load during replacement.

### Using liveness to handle temporary dependency outages

If liveness depends directly on a database or broker, a dependency issue can cause many instances to restart simultaneously. Use readiness to stop receiving traffic when unable to serve and keep liveness focused on process health.

## 12. Combining shutdown with rolling replacement

In a rolling update, new versions are created in batches and old versions are phased out gradually. Each old instance must go through the same drain procedure, while the overall rollout must also preserve capacity.

Teams should consider:

- Number of new instances created in parallel.
- Number of old instances allowed to stop concurrently.
- Readiness conditions before withdrawing the next old instance.
- Load balancer drain duration.
- Request and job completion duration.
- Resource limits when both versions run concurrently.
- Compatibility between old and new versions with databases, messages, and APIs.

If old instances are stopped before new instances are ready, serving endpoints may drop below safe thresholds. Conversely, if old instances never exit because shutdown hooks hang, the rollout stalls and resources remain tied up.

For workers, replacement also needs to ensure active consumer counts do not drop too low and messages are handled per broker semantics. For APIs, track in-flight request counts and errors arising as targets transition states.

## 13. Measuring and testing the shutdown procedure

Reliable timeouts cannot be chosen by guesswork alone. Measure durations at each stage and test under conditions close to real environments.

Useful signals:

- Timestamp when termination begins and when the application receives SIGTERM.
- Duration of `preStop` hook execution.
- Timestamp when target starts draining and when new requests stop arriving.
- Count of in-flight requests or jobs when shutdown starts.
- p50, p95, and p99 drain durations.
- Count of reset, timed-out, or errored requests during replacement.
- Count of worker messages completed, retried, or handed off.
- Count of processes force-terminated after grace period expiration.

Scenarios to test:

1. Stop an instance with no traffic.
2. Stop an instance with short in-flight requests.
3. Stop an instance with requests near the timeout limit.
4. Stop an instance with open WebSockets or long streams.
5. Stop a worker mid-message processing.
6. Stop multiple instances at the rollout concurrency limit.
7. Simulate slow load balancer updates or slow dependencies.

Results should confirm that new requests route to healthy instances, in-flight work completes or hands off per policy, and no processes are unexpectedly force-killed. Testing must observe the client side, load balancer, application, and platform together.

## 14. Shutdown timeout coordination checklist

Before enabling rolling replacement or autoscaling, teams can review:

- [ ] New instances pass readiness before old instances are removed from the serving pool.
- [ ] Readiness, deregistration, and process termination are treated as separate steps.
- [ ] Load balancer has connection draining and appropriate deregistration delay.
- [ ] Application handles termination signals, stops accepting new work, and drains in-flight requests/jobs.
- [ ] Long-lived connections, WebSockets, streaming, and keep-alive have close or reconnect policies.
- [ ] Workers stop accepting new messages and handle ACK, NACK, or checkpoints per contract.
- [ ] Requests and jobs have timeouts or deadlines so shutdown does not wait indefinitely.
- [ ] preStop time, app drain, and buffer fit inside termination grace period.
- [ ] Liveness does not cause mass restarts simply due to temporary external dependency glitches.
- [ ] Rollouts maintain enough capacity while instances are replaced.
- [ ] Metrics and logs capture drain durations, connection errors, and force-kill counts.
- [ ] Procedures have been tested under load and with slow dependencies or routing.

Safe instance replacement requires three timers following a single coordinated sequence. The load balancer must stop sending new requests and handle existing connections; the application must complete or hand off work within its deadline; the platform must grant enough time for both hooks and shutdown before forcing termination. When these intervals are measured, coordinated, and tested together, rollouts can swap versions while minimizing dropped requests, lost work, or lingering resource locks.
