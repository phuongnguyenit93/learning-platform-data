# Traffic Draining and Handling In-Flight Requests

During a deployment, the platform typically creates new instances and then replaces old ones. If old instances are stopped as soon as new instances appear, in-flight requests, long-lived connections, or unfinished messages may be cut off. Users may receive errors, clients must retry, and some tasks may be processed twice.

**Traffic draining** is the process of stopping new work from being sent to an instance before terminating the process. **Graceful shutdown** is the process of allowing an instance to finish or hand off in-flight work, close resources, and exit within the allotted time. These two processes work together to replace instances while minimizing disruption.

The objective is to transition the instance to a state where it accepts no new work, give in-flight requests or messages time to complete, and then close connections and exit. Wait time must be bounded; if the process does not stop before the platform deadline, it may be forcefully terminated.

## 1. Instance replacement lifecycle

A replacement workflow typically goes through the following phases:

1. **Create new instance:** the platform launches the new version with the selected artifact and configuration.
2. **Readiness verification:** the new instance initializes and passes startup and readiness checks.
3. **Admit new instance to service:** the load balancer or service discovery begins routing new work to the new instance.
4. **Mark old instance for withdrawal:** the old instance transitions readiness to not ready or receives a drain command.
5. **Stop accepting new work:** the orchestrator and load balancer update endpoints; the application rejects or stops accepting new requests/messages per protocol.
6. **Complete in-flight work:** requests finish within the allowed time limit, messages are acknowledged or returned to the queue, and connections are closed cleanly.
7. **Close resources and exit:** the application closes listeners, connection pools, telemetry exporters, and other resources, then exits the process.
8. **Confirm replacement:** the platform verifies the new instance count is ready and old instances have terminated before completing the rollout.

```mermaid
flowchart TD
    A[Create new instance] --> B[Startup and readiness pass]
    B --> C[New instance receives traffic]
    C --> D[Old instance enters draining]
    D --> E[Stop accepting new work]
    E --> F[Complete or hand off in-flight work]
    F --> G[Close resources and exit]
    G --> H[Confirm rollout]
```

Phases may overlap depending on the platform. It is important not to assume a new instance is ready just because the process is running, or that an old instance stopped receiving traffic the instant readiness turned to failed.

## 2. Readiness and traffic draining are related, not synonymous

Readiness tells the orchestrator whether an instance should receive new work. When readiness fails, the endpoint is usually removed from the target pool serving new traffic. However, updates to EndpointSlice, service proxies, ingress, load balancers, and client caches can take time to propagate.

Readiness also does not automatically close established connections. An existing HTTP keep-alive, HTTP/2, WebSocket, TCP, or gRPC stream connection can continue operating after the instance is no longer chosen for new connections. The application must handle these connections according to protocol rules.

A drain procedure should include clear actions:

- Mark the instance as no longer accepting new requests or messages.
- Stop accepting new connections at the listener or instruct the load balancer to stop distributing to it.
- Allow in-flight requests to complete within the defined deadline.
- Close idle connections and notify long-lived connections that the instance is shutting down.
- Transfer or return unfinished work according to system semantics.

Do not simply flip readiness and immediately close sockets. Nor should readiness remain passing while the application rejects all new requests, as the load balancer may keep sending traffic and cause unnecessary errors.

## 3. Designing the drain initiation endpoint or signal

An application can begin draining upon receiving a shutdown signal, or via an internal management endpoint called before the process receives the termination signal. The drain endpoint should be protected and only callable by the platform or authorized operational agents.

When draining starts, the application should:

1. Transition internal state to `DRAINING`.
2. Make readiness return not ready.
3. Stop accepting new requests or return appropriate responses if requests still arrive during propagation.
4. Stop pulling new messages from brokers or schedulers.
5. Keep in-flight requests within timeout limits while tracking remaining work count.
6. After completion or timeout expiration, close resources and exit.

The drain endpoint must not be an unauthenticated public endpoint. If any client can call it, an unauthorized request could take the instance out of service. Restrict network access, caller identity, and permissions; also audit drain-initiation events.

## 4. Handling in-flight requests

For HTTP APIs, graceful shutdown typically involves stopping new requests, waiting for in-flight requests to finish, and closing remaining connections before the deadline. A reasonable maximum duration for requests must be established; an unbounded request can keep an instance in the draining state indefinitely until the platform force-terminates it.

Design considerations:

- **Request timeout:** set deadlines at the application and gateway so requests do not run past allowed limits.
- **In-flight tracking:** track the number of active requests and exit only after the count reaches 0 or the drain deadline expires.
- **Idle keep-alive:** close idle connections so clients establish new connections to active instances.
- **HTTP/2 and gRPC:** send a GOAWAY signal or equivalent so clients do not open new streams on the old connection; allow active streams time to finish.
- **WebSocket:** notify clients that the server is undergoing maintenance/shutdown, let clients reconnect to another instance, and handle session state appropriately.
- **Requests unable to complete:** return retryable errors if protocol and business logic allow; use idempotency keys to avoid duplicate effects.

The application cannot guarantee every request finishes if a client disconnects, the network fails, or the deadline expires. Therefore, APIs and clients need bounded retry policies, backoff, and idempotency mechanisms for operations with side effects.

## 5. Handling messages and background tasks

Queue-consuming workers must drain according to message broker semantics. When stopping, the worker should stop polling or receiving new messages while safely handling messages already received.

A common sequence:

1. Pause receiving new messages or reduce consumer concurrency to 0.
2. Continue processing in-flight messages if they can complete before the deadline.
3. ACK only after results have been durably persisted.
4. If unable to finish, NACK/requeue or let the visibility timeout expire per broker configuration.
5. Close the consumer and connection once work state is safe.

Do not ACK a message before saving results just to prevent redelivery. If the process is killed after ACK but before data is written, work can be lost. Conversely, if results are written before ACK, the message may be redelivered; idempotent processing prevents duplicate effects.

For long-running jobs, checkpointing is needed to resume from completed progress. Record execution ID, attempt number, and per-part state. When replacing workers, do not assume every running task will automatically resume on a new instance.

## 6. OS signals and shutdown time limits

In Linux environments, container platforms typically send `SIGTERM` to request orderly process shutdown. The application must catch this signal, initiate draining, close resources, and exit. If the grace period expires while the process is still running, the platform may send `SIGKILL`; this signal cannot be caught or handled by the process.

Common mistakes:

- The main process does not receive `SIGTERM` because the container runs a shell wrapper that does not forward signals.
- The application catches the signal but only stops the listener without waiting for running requests or jobs.
- Threads or goroutines do not check cancellation and fail to exit.
- Connection pools, telemetry exporters, or file handles are not closed.
- Shutdown hooks hang waiting on a disconnected dependency.
- The grace period is shorter than the required drain time.

If using a shell script as an entrypoint, ensure the application process receives signals directly, for example by using `exec` to replace the shell with the main process. Shutdown duration must be finite and include an internal forced-exit step before the platform grace period expires.

## 7. Configuring graceful shutdown in Kubernetes

Kubernetes uses `terminationGracePeriodSeconds` to define the maximum time for Pod termination. When a Pod is deleted or replaced, kubelet starts the grace period timer, executes the `preStop` hook if configured, and then sends the termination signal to processes in the container. When time expires, remaining processes may be force-terminated.

Illustrative example:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: orders-api
      image: registry.example.com/orders-api:2.5.0
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /health/live
          port: 8080
        periodSeconds: 10
```

In this example, `preStop` calls an internal endpoint so the application enters draining state before kubelet sends the termination signal. The application still needs to handle `SIGTERM` to complete the procedure. The endpoint must be protected and respond promptly; do not use hooks to wait indefinitely.

`terminationGracePeriodSeconds` is a shared budget for both hooks and process shutdown, not separate time solely for the application after receiving `SIGTERM`. Therefore, account for `preStop` time, traffic withdrawal propagation time, remaining request/message processing time, and resource closing time. Steps may overlap, but total actual time must fit within the grace period.

Marking a Pod as terminating and updating endpoints does not mean all load balancers immediately stop sending requests. The application should still tolerate new requests arriving during propagation, such as returning retryable errors or closing connections per protocol.

## 8. Budgeting drain time

Shutdown duration should be based on operational data. A simple planning formula is:

\[
T_{grace} \geq T_{preStop} + T_{drain} + T_{cleanup} + T_{margin}
\]

Where:

- `T_preStop`: time for hooks or drain-initiation operations.
- `T_drain`: window allocated for active requests, streams, or messages to complete.
- `T_cleanup`: time to close connections, flush telemetry, and release resources.
- `T_margin`: buffer for scheduler delays, network, and load variance.

If a hook already performs part of the drain work, count that time once when budgeting. Do not set the grace period equal only to request p50; consider latency distributions, long requests, background tasks, and SLO constraints.

For example, an API has a max request timeout of 20 seconds, a 25-second drain window, 5 seconds for cleanup, and a 10-second margin. If preStop takes an extra 5 seconds, the reference budget is 45 seconds; a 60-second grace period can be chosen for a safety margin and then verified through testing. Numbers must reflect the application's actual characteristics.

If work can run longer than the grace period, change the design: checkpoint, move work to another worker, stop accepting new jobs earlier, or decouple long tasks from the service's request lifecycle.

## 9. Combining draining with rolling updates and capacity limits

During a rolling update, the platform replaces instances in waves. Rollout settings must ensure sufficient capacity remains while new instances start up and old instances drain.

Factors to consider:

- **Max unavailable:** maximum number of instances allowed to be unavailable during a rollout.
- **Max surge:** number of extra instances that can be created above the desired replica count.
- **Readiness gate:** admit new instances to traffic only when they are genuinely ready.
- **Drain time:** keep old instances long enough for active requests and connections to finish.
- **Capacity headroom:** whether the cluster has enough CPU, memory, and database connections to run old and new instances concurrently.
- **PodDisruptionBudget:** in Kubernetes, PDB limits certain voluntary disruptions via the Eviction API; it does not replace a Deployment rollout's `maxUnavailable` and does not protect against all types of disruptions.

If max surge is too low, rollouts can be slow due to waiting for old instances to drain. If max unavailable is too high, serving capacity may drop below required levels. Account for both new instance startup time and old instance shutdown time.

## 10. Long-lived connections, sessions, and local state

Long-lived connections behave differently from short HTTP requests. WebSockets, gRPC streams, TCP sessions, and database connections can outlast normal drain durations.

For safe replacement:

- Set maximum age limits for connections or streams where appropriate.
- Send shutdown/GOAWAY notices so clients stop opening new streams.
- Design clients to reconnect with backoff and jitter.
- Store critical sessions or state in shared/durable storage rather than solely in instance memory.
- If sticky sessions are needed, define behavior when an instance leaves the pool and when sessions expire.
- Do not delete an old instance while unique state remains untransferred or unpersisted.

If an application keeps shopping carts, workflows, or session state only in RAM, replacement can lose that state. Move state to a shared database/cache or implement proper serialization and recovery before exiting the process.

## 11. Stopping and replacing stateful workloads

Databases, queue brokers, StatefulSets, checkpointed workers, and leader-holding services often require dedicated stop procedures. Terminating a process does not guarantee roles or data have been safely handed off.

Examples requiring attention:

- **Leader-based service:** step down from leases or leadership before exiting to prevent two instances from thinking they are leader.
- **Database:** stop accepting new transactions, wait for active transactions, close sessions, and ensure replicas/failover are in an appropriate state.
- **Queue consumer:** stop polling, complete or return messages, and ACK only after results are durable.
- **Stateful workload:** check volume detach/attach, stable identity, and stop/start order required by the application.
- **Batch job:** save checkpoints and execution state so the replacement instance does not re-run everything unintentionally.

For mutable data, determine whether old and new versions can read/write concurrently during rollout. Graceful shutdown does not solve schema or message format incompatibilities; those changes require dedicated compatibility strategies.

## 12. Observing draining and verifying replacement

To know if draining works correctly, measure state rather than just watching a Pod disappear.

Signals to monitor:

- In-flight request count when draining begins and when the process exits.
- Time from readiness failure until new traffic stops arriving.
- Count of reset, timed-out, or errored requests during replacement.
- Count of open connections/streams and time to close the final connection.
- Counts of in-flight, requeued, redelivered, and ACKed messages.
- Shutdown duration, grace period expiration counts, and SIGKILL counts.
- Ready replicas compared to desired replicas during rollout.
- Business errors, duplicate operations, and backlog after replacement.

Logs should record `drain_started`, `readiness_disabled`, `stop_accepting`, `inflight_remaining`, `shutdown_complete` events, and termination reason, tagged with instance ID and deployment ID. Do not log sensitive payloads or tokens.

After replacement, verify new instances receive traffic, requests succeed, messages are processed, sessions can reconnect, and no work is dropped. If an old instance had to be force-killed, investigate why draining did not complete and assess potential duplicate processing or data loss.

## 13. Example: replacing an order-processing worker

Suppose `order-worker` continuously reads messages from a queue and each message can take 8 to 25 seconds to process. During rollout, the new worker starts first. The old worker must stop receiving new messages, finish in-flight messages, and exit.

The workflow could be:

1. New worker starts up, connects to the queue, and reports readiness when able to consume.
2. Old worker receives drain command and stops polling for new messages.
3. Old worker completes the current message and persists results durably.
4. Old worker ACKs the message after committing successfully.
5. If the drain deadline expires, the worker does not ACK incomplete messages; the broker can redeliver them per visibility timeout or requeue mechanism.
6. Old worker closes consumer and connections, then exits.
7. New worker continues processing the queue and metrics confirm backlog drops normally.

If the worker persists results but is killed before ACK, the message may be redelivered. Therefore, order processing needs idempotency keys or status checks so redelivery does not create a second order or charge twice.

## 14. Checklist before deploying shutdown mechanisms

Before releasing, confirm:

- [ ] The application has a clear drain state and a way to initiate draining.
- [ ] Readiness transitions to not ready before the instance stops accepting new work.
- [ ] Endpoint and load balancer propagation delays are accounted for.
- [ ] New requests arriving during the transition window are handled per an appropriate retry policy.
- [ ] In-flight requests/streams have deadlines and protocol-compliant closing mechanisms.
- [ ] Workers stop polling and handle ACK/NACK/requeue safely.
- [ ] Long tasks have checkpoints or resume mechanisms after instance replacement.
- [ ] The main process receives SIGTERM and has a shutdown handler.
- [ ] preStop hook, drain window, cleanup, and grace period are budgeted together.
- [ ] Sufficient capacity exists while new instances start up and old instances drain.
- [ ] Critical sessions/state do not reside solely in the memory of instances being stopped.
- [ ] Metrics/logs capture drain duration, in-flight work, forced kills, and rollout outcomes.
- [ ] Shutdown has been tested under load, long requests, and slow dependencies.

## 15. Common mistakes

- **Only deleting Pods or stopping processes:** in-flight requests and messages can be cut off mid-flight.
- **Assuming readiness failure immediately severs all connections:** endpoints and load balancers take time to update; existing connections can persist.
- **Setting the grace period too short:** the application receives SIGKILL before completing drain and cleanup.
- **Using preStop for a long wait without budgeting:** the hook consumes the same grace period meant for the entire shutdown process.
- **Not forwarding SIGTERM to the main process:** a shell wrapper traps the signal and the application never runs its shutdown handler.
- **ACKing messages before saving results:** the process can stop after ACK and lose work.
- **Retrying requests without idempotency:** clients resending operations already processed can create duplicate effects.
- **Only checking that the process exited:** failing to know whether traffic, streams, or messages were handled safely.
- **Not accounting for capacity during rolling updates:** remaining instances become overloaded while new instances are not yet ready.
- **Testing only with short requests:** bugs appear only with streams, uploads, or long-running jobs.

A safe replacement procedure requires synchronizing readiness, traffic routing, in-flight work handling, and shutdown deadlines. When an application knows how to stop accepting new work, complete or hand off remaining work, and exit before the deadline, the platform can replace instances in waves while reducing disruption errors and limiting lost or duplicated work.
