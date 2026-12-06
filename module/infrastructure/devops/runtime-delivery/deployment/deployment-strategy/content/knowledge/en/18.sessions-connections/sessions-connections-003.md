# Designing Graceful Shutdown and Request Admission Stop Ordering

> **Chapter:** Sessions and Connections  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practicing traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud.

When a Pod or instance needs to stop for a deployment, scale-down, or maintenance, terminating the process immediately can sever in-flight requests, drop WebSockets, fail active RPCs, or cause connection errors for clients. Graceful shutdown allows an instance to signal in advance that it is leaving the system, stop accepting new work, intentionally finish or close existing requests and connections, and only then close dependencies and exit.

Ordering is decisive. If you close the listener before the load balancer and service discovery stop sending traffic, new requests can still be routed to the shutting-down instance. If you close the database pool before in-flight requests finish, handlers can fail mid-execution. If you wait indefinitely for WebSockets, a rollout may never complete and the Pod will eventually be killed when the termination grace period expires.

After this lesson, learners will be able to:

- Distinguish stopping new request admission, draining in-flight requests, and closing long-lived sessions.
- Design a time-bounded state machine for shutdown.
- Choose the coordination order across readiness, endpoint removal, load balancers, and application listeners.
- Drain HTTP/1.1 keep-alive, HTTP/2, gRPC, WebSockets, and Server-Sent Events.
- Calculate a shutdown budget and handle sessions that cannot finish naturally within the deadline.
- Configure Kubernetes `preStop`, `SIGTERM`, `terminationGracePeriodSeconds`, readiness, and PDBs.
- Close outbound connection pools after handlers complete.
- Measure, test, and handle incomplete shutdown scenarios.

## 1. What does graceful shutdown protect?

A service runs multiple types of concurrent activity:

- Short requests such as HTTP GET/POST.
- Long requests such as report exports, uploads, or streaming.
- Keep-alive connections reused across multiple requests.
- HTTP/2 or gRPC connections carrying multiple concurrent streams/RPCs.
- WebSockets/SSE holding long-lived connections for continuous data delivery.
- Outbound connections to databases, caches, brokers, or other services.

Graceful shutdown must handle each type separately. Marking a Pod NotReady does not automatically close open connections. Closing the listener does not automatically finish in-flight requests. Sending `SIGTERM` does not guarantee a framework drains every protocol automatically.

### 1.1. Three goals to achieve

1. **Prevent new work admission:** the orchestration/routing layer stops selecting this instance for new requests or connections.
2. **Finish existing work:** short requests/RPCs complete within the deadline; long sessions are notified and closed or transitioned according to policy.
3. **Close dependencies safely:** close database pools, broker clients, and outbound connections only after handlers no longer need them.

### 1.2. Graceful shutdown vs. restarts and crashes

| Scenario | Characteristics | Desired outcome |
|---|---|---|
| Graceful shutdown | Receives signal and time to drain | Requests complete or are closed intentionally |
| Forced restart | Process stops abruptly or grace period expires | Clients may have to retry; server must tolerate reprocessing |
| Node/host crash | No opportunity to run shutdown hooks | Clients reconnect; critical state must live outside the process |
| Rolling Update | Old Pods are replaced gradually | New Pods become Ready before old Pods leave traffic |
| Scale down | Replicas are reduced | Selected Pods still drain under the same policy |

Graceful shutdown reduces errors during planned stops, but it does not eliminate the need for idempotency, retries, and recovery when a process dies unexpectedly.

## 2. Ordering for stopping request admission

A common sequence is: mark draining -> readiness becomes NotReady -> wait for endpoints/load balancers to update -> stop accepting new connections/requests -> drain open requests and sessions -> close outbound dependencies -> exit process.

Do not treat this as an identical absolute timeline across all platforms. Endpoint controllers, ingress, cloud load balancers, and application hooks may act asynchronously. Designs must measure actual propagation and include verification rather than merely sleeping for an arbitrary interval.

### 2.1. Suggested state machine

| State | Actions | Transition condition |
|---|---|---|
| `RUNNING` | Accept new requests and connections normally | Shutdown signal received |
| `DRAINING` | Record drain mode, readiness returns NotReady | Endpoints/service discovery begin removing the instance |
| `DEREGISTERING` | Wait for routing layer to stop selecting instance for new connections | Propagation/ack achieved or propagation budget reached |
| `STOP_ACCEPTING` | Close listener or reject new connections; emit protocol-appropriate signals | No more valid new connections/requests |
| `DRAINING_ACTIVE` | Finish in-flight requests/RPCs; notify and close long-lived sessions | Active work hits 0 or drain deadline reached |
| `CLOSING_DEPENDENCIES` | Close outbound pools and clients in order | Dependencies closed or close timeout reached |
| `EXITED` | Process exits with appropriate exit code | Completed |
| `FORCED_EXIT` | Grace period expired or unrecoverable error | Runtime forces termination |

`DRAINING` and `STOP_ACCEPTING` are two distinct milestones. Initially, the application can keep its listener open so requests already routed to it can finish handshakes or receive controlled responses. Only after the routing layer stops sending new connections should the application close its listener or start rejecting new connections.

### 2.2. Sequence diagram

```mermaid
flowchart TD
    A[Receive SIGTERM or drain command] --> B[Set state to DRAINING]
    B --> C[Readiness returns NotReady]
    C --> D[Endpoint / ingress / load balancer updates]
    D --> E[Wait for propagation and confirm deregistration]
    E --> F[Stop accepting new connections]
    F --> G[Drain in-flight requests and RPCs]
    F --> H[Notify and close long-lived sessions]
    G --> I{Active work left at deadline?}
    H --> I
    I -->|Yes| J[Force close per policy, record metrics]
    I -->|No| K[Close DB/cache/broker outbound pools]
    J --> K
    K --> L[Exit process]
```

In practice, short requests and long sessions can drain in parallel after new admission stops. However, outbound dependencies should only close once handlers and sessions requiring them have completed or moved to a state that no longer uses them.

### 2.3. Why must readiness change first?

Readiness indicates whether an instance should receive new traffic. When draining begins, the endpoint should be marked not ready before the listener closes. This gives the routing layer time to update its backend list.

Readiness is not a connection-closing mechanism. An already-established HTTP keep-alive or HTTP/2 connection can continue sending requests/streams to the old instance. Therefore, protocol-level draining and connection age limits are also needed.

### 2.4. Do not rely on fixed sleeps

A `sleep 10` in a shutdown hook does not prove every load balancer has updated. Propagation time depends on EndpointSlice, ingress controllers, cloud LBs, health check intervals, connection draining, and networking.

Prefer:

- Observing endpoint state or deregistration acknowledgements if the platform provides them.
- Measuring the time from readiness false until the last new request arrives at the instance.
- Choosing a propagation budget based on measured p99/p99.9 plus margin.
- Setting explicit timeouts so shutdown does not wait indefinitely.
- If acknowledgements are unavailable, keeping an evidence-based wait window and continuing to monitor connection errors.

## 3. Stopping new requests while keeping in-flight requests

### 3.1. Application drain mode

Applications should have a one-way drain mode flag that never reverts to `RUNNING` within the same process lifecycle. When enabled:

- The readiness endpoint returns not ready.
- Admission middleware rejects new requests arriving after the stop-accepting milestone.
- Already-admitted requests continue running within time limits.
- Metrics record active request counts and drain duration.
- Admin endpoints only permit drain operations from trusted sources.

Example pseudocode:

```text
on_shutdown_signal():
    if compare_and_set(state, RUNNING, DRAINING):
        stop_advertising_readiness()
        notify_routing_layer_if_supported()
        wait_until_endpoint_propagation_or_deadline()
        state = STOP_ACCEPTING
        stop_accepting_new_connections()
        state = DRAINING_ACTIVE
        wait_for_active_requests_until(request_deadline)
        notify_and_close_long_lived_sessions()
        close_outbound_dependencies()
        exit_process()
```

This is a conceptual sequence. In real implementations, request draining and session closing may run concurrently with separate deadlines. Avoid running shutdown handlers multiple times and repeating side effects; repeated signals should be idempotent.

### 3.2. New requests arriving after drain begins

Races can occur between endpoint removal and routing caches. If a new request still reaches the instance:

- If the listener remains open during the propagation phase, the server can return `503 Service Unavailable` or an appropriate retryable response for requests not yet admitted.
- For HTTP/1.1, return `Connection: close` on the final response during drain so clients do not reuse the connection.
- Do not fail requests that already started processing just because drain mode was enabled.
- Clients must retry with backoff/jitter and use idempotency keys for write operations.

Never automatically retry a POST with side effects if the client does not know whether the request committed. For critical operations, use an idempotency key or query operation status before resending.

### 3.3. Bounding request duration

Requests can outlive the termination grace period. Each request type needs its own deadline:

- Standard API requests: short deadline matching the SLO.
- Exports/reports: persist a job and return a job ID instead of holding an HTTP connection.
- Uploads: support resume/chunking or reject new parts while draining.
- Streaming: send an end notice and let clients reconnect.
- Critical transactions: complete atomic transactions or roll back uncommitted ones.

Do not let unbounded requests keep a process alive forever. When a deadline expires, return an error/close intentionally and record status cleanly for client handling.

## 4. Draining by connection protocol

Each protocol has a way to signal to peers that the server is stopping service. Abruptly closing TCP sockets is a last resort because clients can see resets or timeouts.

### 4.1. HTTP/1.1 keep-alive

HTTP/1.1 can reuse a TCP connection across multiple requests. Once the instance enters drain:

- Stop accepting new connections after the stop-accepting point.
- Finish in-flight requests.
- On the final response over a draining connection, send `Connection: close` where appropriate to tell the client not to reuse the connection.
- Close the socket after the response flushes.
- Set idle timeouts and maximum connection age so connections do not live forever.

The `Connection: close` header does not immediately close all connections; it tells the peer to close after the current response. Proxies may manage separate connection pools, so verify both client->proxy and proxy->backend connections.

### 4.2. HTTP/2

HTTP/2 multiplexes multiple concurrent streams over one connection. Closing TCP immediately can disrupt many active streams.

Graceful drain typically uses a `GOAWAY` frame to announce that the endpoint will accept no new streams on that connection. Already-accepted streams can finish within their deadlines. Clients can open new connections to other endpoints.

Verify:

- Does the server/proxy send `GOAWAY` on shutdown?
- Which streams were accepted and which need retrying?
- Do clients retry safely and preserve request IDs/idempotency keys?
- Is the connection closed once active streams hit 0 or timeout expires?

### 4.3. gRPC

gRPC typically runs over HTTP/2 and supports unary RPCs, client/server streaming, or bidirectional streaming. Use the server library's graceful stop API to stop accepting new RPCs and wait for active RPCs within limits.

For long streams, use deadlines or protocol-level signals so clients reconnect. Some libraries accept a timeout on graceful stop before forcing a stop. Verify the exact behavior of your runtime/language and gRPC version.

### 4.4. WebSocket

WebSockets are long-lived connections. When draining:

1. Mark the instance as rejecting new handshakes.
2. Send a close frame with an appropriate code, commonly `1001 Going Away`, with a brief reason if specified by application convention.
3. Give the client time to complete the close handshake and save required state.
4. Close the socket before the drain deadline.
5. Clients reconnect to a new endpoint with backoff and jitter.

If sessions must continue across reconnects, store state in a shared store or provide resume tokens/cursors. Sticky sessions only route to the same backend while the connection is alive; they do not keep sessions alive across Pod termination.

### 4.5. Server-Sent Events (SSE)

SSE keeps an HTTP response open for unidirectional server events. When draining:

- Send an event notifying of impending server shutdown if the client protocol supports it.
- Flush the final event and close the response intentionally.
- Clients reconnect and send `Last-Event-ID` if event IDs are implemented.
- New servers resume from the saved cursor, avoiding uncontrolled drops or duplicates.

### 4.6. Databases and outbound connection pools

After requests/streams end, close pools in order:

1. Stop accepting new requests/handlers that could issue queries.
2. Wait for running handlers and transactions to finish.
3. Stop internal schedulers/producers that could open new connections under their own policies.
4. Flush required telemetry/logs.
5. Close broker, cache, and database pools in dependency order.
6. Exit the process.

Do not close database pools immediately upon receiving SIGTERM while HTTP handlers are still running. Conversely, do not leave pools open long after all handlers have stopped; idle connections consume quotas and prolong shutdown.

## 5. Long-lived sessions and state to preserve

### 5.1. Session does not equal connection

A user session can outlive a TCP connection. For instance, a browser user logs in, their WebSocket closes and reopens, and the authentication session remains valid as long as the token/cookie and server-side state remain valid.

Distinguish:

- **Transport connection:** TCP/TLS/QUIC connection.
- **Protocol stream:** HTTP/2 stream, gRPC RPC, or SSE response.
- **Application session:** login state, cart, workflow, or interaction session.
- **Server-local state:** data held only in a single instance's memory.

Graceful shutdown can close the transport without losing the application session if state is durably persisted or recoverable by the client. Critical state must not reside solely in Pod memory if it must survive deployments.

### 5.2. Session migration or reconnect

Options:

- **Reconnect:** client reconnects to another instance and loads the session from a shared store.
- **Resume token/cursor:** client sends a token/cursor to resume a stream or workflow.
- **Session handoff:** server writes a checkpoint and issues continuation info for the new instance.
- **Close and restart:** close the session intentionally and ask the user to restart the flow.

Not every session needs migration. Pick the option matching business needs and synchronization cost.

### 5.3. Handling sessions that cannot close immediately

If a WebSocket or stream cannot finish within the deadline:

- Send a notice and close frame before the deadline.
- Save a cursor/checkpoint or minimal state.
- Enforce a maximum lifetime so sessions periodically reconnect.
- Have a force-close policy when the grace period expires.
- Record metrics on force-closed sessions and reasons.

Do not let an unbounded session block a rollout. For critical connections, design reconnect/resume as part of the application protocol.

## 6. Calculating a shutdown budget

Kubernetes or a process supervisor grants an application only a bounded window before forced termination. The shutdown plan must fit inside that budget.

### 6.1. Time components

Let:

- $T_{prop}$: readiness/endpoint/load balancer propagation time not already consumed before the process begins its post-SIGTERM drain phase.
- $T_{req}$: wait time for in-flight requests/RPCs.
- $T_{session}$: time to notify and close long-lived sessions.
- $T_{deps}$: time to close outbound dependencies and flush data.
- $T_{hook}$: runtime of `preStop` or pre-signal hooks.
- $T_{margin}$: buffer for scheduling, jitter, and measurement variance.

If propagation wait, request drain, and session drain execute after the hook, a conservative estimate is:

\[
T_{grace} \geq T_{hook} + T_{prop} + \max(T_{req}, T_{session}) + T_{deps} + T_{margin}
\]

If request drain and session drain run sequentially, use the sum of both phases instead of `max`. If `preStop` already waits out the full propagation window, do not double-count that same interval in $T_{prop}$; count each duration once. Calculate based on actual implementation rather than using a formula to hide an unbounded wait step.

### 6.2. Example

Suppose staging measurements show:

| Component | Budget |
|---|---:|
| Hook enables drain mode and returns | 3 seconds |
| Remaining endpoint/LB propagation after hook | 8 seconds |
| In-flight requests/RPCs | 20 seconds |
| WebSocket close/reconnect notice | 15 seconds |
| Closing outbound pools and flushing | 5 seconds |
| Margin | 10 seconds |

If request and session drains run in parallel, the estimated total is 3 + 8 + max(20, 15) + 5 + 10 = 46 seconds. If sequential, 61 seconds are needed. You might configure a 75–90 second grace period after testing and checking platform limits. This is only an example; use measured p99/p99.9 and manageable worst-case bounds.

### 6.3. Nested deadlines

Timeouts must decrease across layers:

- Client request timeout must not exceed the server's ability to finish requests.
- Application drain deadline must be shorter than the process grace period.
- `preStop` hooks must fit within the total termination grace period; they are not free extra time.
- Load balancer deregistration delay and idle timeout must align with application drain.
- Session max lifetime/close timeouts must end before the process is killed.

If a load balancer waits 60 seconds while a Pod only has a 30-second grace period, the Pod can be killed before the LB stops sending traffic. If the app waits 120 seconds for requests while the grace period is 60 seconds, long requests can be cut at second 60.

## 7. Graceful shutdown on Kubernetes

### 7.1. How does Pod termination work?

When a Pod is deleted or a Deployment replaces a Pod, Kubernetes begins termination. The control plane starts updating EndpointSlices to mark the endpoint terminating/not-ready, while kubelet runs the `preStop` hook if present; these two actions can occur concurrently. After the hook completes, the container receives a stop signal (usually `SIGTERM`); once `terminationGracePeriodSeconds` expires, the runtime can send `SIGKILL`.

Activities such as endpoint propagation and `preStop` can happen asynchronously. Do not assume every proxy has dropped the endpoint before the hook starts. The application needs readiness false, drain mode, and monitoring of requests still arriving during propagation.

`terminationGracePeriodSeconds` is the total time for termination, including `preStop` execution. If a hook waits 20 seconds within a 60-second grace period, the application only has roughly 40 seconds left after SIGTERM for everything else.

### 7.2. Deployment example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-service
  namespace: prod
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: api-service
  template:
    metadata:
      labels:
        app: api-service
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
            - name: admin
              containerPort: 8081
          readinessProbe:
            httpGet:
              path: /ready
              port: admin
            periodSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /live
              port: admin
            periodSeconds: 10
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: admin
```

This example assumes the application exposes an admin endpoint `/internal/drain` to enable drain mode, flip readiness to NotReady, and return. Then the `SIGTERM` handler waits out the propagation budget before closing the listener. This endpoint must be protected and never exposed publicly. Replace the image digest with a verified artifact. Actual configurations must be tested against your ingress, service mesh, and load balancer.

### 7.3. Readiness and liveness have different purposes

- Readiness: whether the instance should receive new traffic. When drain starts, return NotReady.
- Liveness: whether the process is alive and can continue running. Never fail liveness just to pull an instance from traffic; kubelet can restart the process and sever in-flight requests.
- Startup probe: for slow-starting applications, preventing liveness from checking too early.

Do not use liveness failures as a drain signal. Use readiness and application drain state.

### 7.4. `preStop` and `SIGTERM`

`preStop` runs before the container receives `SIGTERM`. The hook can invoke an internal endpoint so the application:

1. Enters drain mode.
2. Marks readiness false.
3. Waits for bounded routing propagation.
4. Returns to the hook; kubelet then sends SIGTERM.

The application still needs an idempotent SIGTERM handler because Pods can stop via other paths or hooks may not run as expected. Do not put all shutdown logic inside `preStop` and assume the process will always receive complete signals.

### 7.5. PodDisruptionBudget

A PDB limits how many ready Pods can be disrupted concurrently by voluntary disruptions such as Eviction API evictions. PDBs help protect capacity during node drains or maintenance, but they do not replace graceful shutdown and do not guarantee an individual connection completes.

PDBs also do not govern every Pod deletion caused by controller rollouts; Deployment rollouts are governed by `maxUnavailable`/`maxSurge`. Configure rollout strategy, PDB, readiness, and termination grace period together according to actual capacity.

### 7.6. Impact of autoscaling and node drains

Scale-downs triggered by HPA or cluster autoscalers can also terminate Pods. Graceful shutdown must work for all termination causes, not just deployments. During node drains, PDBs may cause evictions to wait; on sudden node loss, hooks have no chance to run.

## 8. Load balancers, ingress, and service mesh

### 8.1. Endpoint removal may not close connections

Service/EndpointSlice removal typically affects backend selection for new connections. Existing connections in load balancers, ingress, or sidecars can continue sending requests to old backends.

Check each hop individually:

- Client -> external load balancer.
- Load balancer -> ingress/gateway.
- Ingress -> Pod.
- Sidecar/proxy -> upstream service.
- Service mesh endpoint discovery and connection pools.

Each hop has its own health checks, endpoint caches, and connection-drain policies.

### 8.2. Deregistration delay

Some cloud load balancers support configuring a deregistration/draining delay. During this window, the LB stops opening new connections to the target while allowing active connections to finish according to provider policy.

Do not set the delay too short if long requests exist; do not set it too long if the target is already out of service or capacity needs reclaiming. Compare the delay with the app drain deadline and termination grace period.

### 8.3. Service mesh

Sidecars can maintain their own connection pools and retries. When a Pod drains:

- The proxy must recognize the endpoint is terminating.
- Upstream connection pools must stop opening new connections to that endpoint.
- Active requests/streams drain per timeout.
- The proxy and application must coordinate shutdown order; the sidecar must not exit before the app finishes if traffic still passes through the sidecar.

Some meshes have specific lifecycle coordination between the proxy and application container. Check the behavior of your mesh version, especially container termination ordering and proxy shutdown.

## 9. Applying to Rolling Update, Blue-Green, Canary, and Recreate

### 9.1. Rolling Update

Rolling Update replaces Pods in waves. To avoid capacity loss:

- New Pods must be Ready before old Pods are removed per strategy.
- Old Pods flip to NotReady before closing listeners.
- Keep drain duration aligned with long requests/sessions.
- `maxUnavailable: 0` preserves capacity but requires resources for surge replicas.
- Check PDB, HPA, and node capacity so rollouts do not stall.

### 9.2. Blue-Green

Blue-Green shifts traffic from blue to green. After cutover:

- Stop sending new connections to blue.
- Let existing requests and sessions on blue drain.
- Keep blue alive during the rollback window if rollback may be needed.
- On rollback, ensure green and blue do not process the same session or transaction in a way that causes duplicates.

Do not scale down blue immediately when DNS/load balancers switch routes; old connections may still be active.

### 9.3. Canary

Canary gradually decreases traffic to stable and increases traffic to candidate. When stopping a canary:

- Stop opening new connections to candidate.
- Keep or close active streams per deadline.
- Measure actual connection distribution; request ratio does not necessarily equal connection ratio, especially with HTTP/2 and WebSockets.
- If aborting, route new requests back to stable and drain active work on candidate.

### 9.4. Recreate

Recreate stops old versions before creating new versions, which can cause downtime. Graceful shutdown is still needed to finish requests, persist session state, and close dependencies. If downtime is acceptable, notify clients and use maintenance responses/retry policies to reduce errors.

### 9.5. Comparison

| Strategy | Role of graceful shutdown | Session/connection risk |
|---|---|---|
| Recreate | Drain before stopping all old replicas | Clear downtime; long sessions need reconnect/resume |
| Rolling Update | Drain each Pod as new Pods become Ready | Connections split across old/new Pods; requires readiness and grace budget |
| Blue-Green | Drain all of blue after traffic shifts to green | Old connections may stick to blue during rollback window |
| Canary | Drain candidate on abort or wave completion | HTTP/2/WebSocket can skew request distribution vs. configured traffic weights |

## 10. Observing and measuring graceful shutdown

You cannot prove shutdown works merely by seeing Pods disappear from `kubectl get pods`. Measure from drain start to the last request/connection and confirm no abnormal error spikes occur.

### 10.1. Essential metrics

| Metric | Meaning |
|---|---|
| `shutdown_phase` | Current shutdown phase |
| `shutdown_duration_seconds` | Total shutdown duration |
| `shutdown_forced_total` | Count of forced closes or grace period expirations |
| `active_requests` | In-flight requests |
| `active_http2_streams` | Active HTTP/2 streams |
| `active_grpc_rpcs` | Running RPCs |
| `active_websocket_sessions` | Open WebSockets |
| `active_sse_streams` | Open SSE streams |
| `connection_drain_duration_seconds` | Time from drain start to last connection close |
| `requests_after_not_ready_total` | New requests still arriving after readiness goes false |
| `shutdown_dependency_close_seconds` | Time to close DB/cache/broker pools |
| `termination_grace_remaining_seconds` | Remaining shutdown budget |

Metric names depend on the application. Avoid labeling by raw user ID, session ID, or connection ID due to high cardinality and potential sensitive data exposure.

### 10.2. Logs and traces

Log these milestones:

- Shutdown signal received.
- Drain mode enabled and readiness changed.
- Endpoint/LB deregistration requested/acknowledged.
- Stop accepting new connections.
- Active request/session counts by type.
- Last request/stream completed.
- Outbound pool close started/completed.
- Grace deadline reached or forced close.
- Process exit code and termination reason.

Attach Pod UID, release version, node/zone, and trace ID if available. Do not log cookies, tokens, private payloads, or session contents.

### 10.3. Guardrails

Example guardrails to define per SLO:

- No connection reset spike exceeding thresholds during rollout.
- Requests arriving at a Pod after deregistration drop to 0 within the propagation budget.
- Forced shutdown rate stays below threshold.
- p95/p99 latency does not spike abnormally while draining replicas.
- WebSocket reconnects and gRPC errors stay within acceptable limits.
- New Pods become Ready before old Pods leave needed capacity.

## 11. Handling failures and edge cases

### 11.1. Grace period expiration

When the grace period expires, containers can receive `SIGKILL`. Any remaining requests/connections are severed. You should:

- Choose grace periods based on measurements and real deadlines.
- Bound requests/streams so they do not exceed the shutdown budget.
- Force-close long sessions with notice and reconnect/resume.
- Record metrics and alert when shutdowns frequently hit the deadline.
- Never increase the grace period indefinitely to mask a hung handler.

### 11.2. Pod killed before receiving SIGTERM

Node crashes, OOM kills, or runtime failures can bypass graceful hooks. Clients must support reconnect/retry; servers need durable state, idempotency, and transactions to recover. Graceful shutdown is the optimal path for planned terminations, not the sole reliability guarantee.

### 11.3. Load balancer still sends traffic after app closed its listener

This is usually a race or insufficient propagation budget. Inspect timestamped logs, endpoint state, LB health checks, and connection pools. You can keep the listener returning retryable errors during a transition window, while avoiding side effects once you declare admission stopped.

### 11.4. Write request committed but client missed the response

The server may commit to the database and then the connection closes before the response reaches the client. Client retries can create duplicates. Use idempotency keys, unique constraints, or queryable operation status to make retries safe.

### 11.5. Sticky sessions not leaving the Pod

Sticky sessions can keep routing clients to an old Pod even after NotReady if proxies hold connections or affinity cookies. Check stickiness policy, connection pools, and affinity lifetimes. You may need to reduce maximum connection age or send close/reconnect signals.

### 11.6. Repeated shutdowns or multiple signals

SIGTERM can be delivered repeatedly or the drain endpoint called multiple times. Use atomic state transitions; subsequent invocations read the current state and return or continue without spawning a duplicate racy shutdown flow.

## 12. Pod shutdown runbook

When a Pod is about to be replaced:

1. Receive termination signal or drain request.
2. Log release version, Pod UID, and timestamp.
3. Enable drain mode; readiness returns NotReady.
4. Confirm endpoints/service discovery and load balancers begin removing the Pod.
5. During the propagation window, observe any new requests arriving; handle per policy.
6. Stop accepting new connections; emit protocol-appropriate GOAWAY/close signals.
7. Wait for active requests/RPCs to complete within the deadline.
8. Notify WebSockets/SSE and close sessions or persist resume cursors.
9. Verify no handlers are still using database/cache/broker pools.
10. Flush telemetry and close outbound dependencies.
11. Exit before the termination grace period expires.
12. If the deadline is reached, record counts of force-closed requests/sessions and investigate.

If a rollout is paused mid-drain, do not flip a Pod back to Ready if it has already closed its listener or begun shutting down. Only resume serving if the application has a state machine supporting safe drain cancellation and all dependencies/listeners remain healthy; otherwise, let the Pod terminate and maintain capacity via new replicas.

## 13. Lab exercise: verifying graceful shutdown ordering

Execute on a Kubernetes staging cluster or local environment with a load balancer/proxy. Use simulated requests; never test on production.

1. **Create a sample service.** Include `/ready`, `/live`, `/internal/drain`, API requests with processing duration, and an active request metric.
2. **Open multiple connection types.** Create HTTP/1.1 keep-alive, HTTP/2/gRPC streams, and WebSocket/SSE if supported.
3. **Record baseline.** Measure request rate, active connections, latency, and session count before rollout.
4. **Start drain.** Call the internal drain endpoint or delete a Pod; record the readiness-false timestamp.
5. **Measure propagation.** Observe EndpointSlice, ingress/LB, and the last new request reaching the Pod.
6. **Verify protocols.** Confirm HTTP responses finish, HTTP/2 GOAWAY/gRPC graceful stop, WebSocket close frames, and SSE reconnects behave as designed.
7. **Verify dependencies.** Hold a request querying the database; confirm the DB pool closes only after the request finishes or its deadline is handled.
8. **Test long sessions.** Hold a WebSocket longer than the drain deadline; verify the server notifies, performs a controlled force-close, and the client reconnects/resumes.
9. **Test timeouts.** Configure a short grace period in staging; confirm metrics report forced shutdown and do not falsely claim a clean drain.
10. **Test rollout.** Update the Deployment with appropriate `maxSurge`/`maxUnavailable`; verify new Pods become Ready before old Pods leave capacity.
11. **Test failures.** Simulate Pod OOM/kill to confirm client retries and idempotency protect write operations.
12. **Report.** Compare p50/p95/p99 drain duration, connection resets, reconnects, requests arriving after readiness false, and grace deadline hits.

Results table:

| Metric | Result |
|---|---|
| `terminationGracePeriodSeconds` | ... |
| `preStop` duration | ... |
| Readiness false -> endpoint removed | ... |
| Endpoint removed -> last new request | ... |
| Active request drain duration p50/p95/p99 | ... |
| Last HTTP/2 active stream completed | ... |
| Last gRPC active RPC completed | ... |
| WebSocket/SSE close and reconnect result | ... |
| Outbound pool close duration | ... |
| Force-closed requests/connections | ... |
| Request resets/5xx during rollout | ... |
| New Pod Ready before old Pod termination | ... |
| Shutdown hit grace deadline | ... |

**Completion criteria:** learners demonstrate that readiness and endpoint removal happen before the listener closes; in-flight requests finish within deadlines; long sessions are notified/closed or resumed; dependencies close after handlers; and shutdown completes within the grace budget with confirming metrics.

## 14. Pre-enablement checklist for graceful shutdown

- [ ] Application has an idempotent shutdown state machine.
- [ ] Readiness switches to NotReady as soon as drain begins.
- [ ] Liveness is not misused to pull traffic.
- [ ] Measured endpoint/LB/service mesh propagation.
- [ ] Listener stops accepting new connections only after the routing layer has time to update.
- [ ] HTTP/1.1 keep-alive connections close after the appropriate final response.
- [ ] HTTP/2/gRPC use library graceful drain/GOAWAY.
- [ ] WebSockets/SSE have close/reconnect/resume policies.
- [ ] Requests/RPCs have deadlines and appropriate retry/idempotency.
- [ ] Active handlers complete before DB/cache/broker pools close.
- [ ] `preStop` and `SIGTERM` coordinate properly; hook time is included in the grace period.
- [ ] `terminationGracePeriodSeconds` exceeds the shutdown budget with margin.
- [ ] PDB, `maxSurge`, `maxUnavailable`, HPA, and node drains are tested together.
- [ ] Metrics exist for active connections/requests, drain duration, and forced shutdowns.
- [ ] Rehearsed sudden Pod kills and client reconnect/retry.
- [ ] Runbook identifies owners and handling when drain does not finish.

**Operational principle:** tell the routing system to stop selecting the instance first; then stop accepting new connections, drain current requests/sessions, and only then close outbound dependencies and the process. Measure each interval, set deadlines with margin, and design reconnect/idempotency for connections that cannot be guaranteed to finish before the instance stops.
