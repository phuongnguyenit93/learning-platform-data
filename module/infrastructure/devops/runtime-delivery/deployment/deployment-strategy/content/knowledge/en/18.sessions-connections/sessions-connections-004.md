# Configuring Drain Time, Timeouts, and Handling Incomplete Requests

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, deploying a new version often requires gradually removing old instances from the system while continuing to serve in-flight requests. This process is called **connection draining** or **graceful shutdown**: stop accepting new requests/connections, let currently executing requests complete within a bounded period, then close connections and stop the process.

If draining is too short, users may encounter connection resets, 502/503 errors, timed-out requests, or half-finished transactions. If draining is too long, rollouts slow down, old resources stay occupied, and autoscaling struggles to release instances. Therefore, multiple milestones must be coordinated: time to stop receiving traffic, time to wait for running requests, request deadlines, load balancer deregistration time, and orchestrator grace periods.

This lesson helps learners distinguish timeout types, build a timeout budget, choose drain durations based on workload characteristics, handle HTTP/1.1, HTTP/2, gRPC, and WebSockets, configure Kubernetes/cloud, and verify that incomplete requests are completed, canceled, or safely retried during deployments and rollbacks.

Draining applies across all four strategies in the module: **Recreate** needs to handle requests before stopping the entire old version; **Rolling Update** drains batches of instances; **Blue-Green** drains the old environment after traffic cutover; **Canary** drains canary instances when reducing weight or rolling back. Traffic shifting differs, yet every strategy needs a clear deadline for in-flight requests and a consistent connection-closing sequence.

## 1. What is draining and why must it be time-bounded?

When an instance is about to be replaced, the system must stop routing new work to it while giving already-started work a chance to finish. The process can be divided into four stages:

1. **Stop accepting:** mark the instance as not accepting new requests and begin removing it from the backend pool.
2. **Propagation:** wait for the load balancer, ingress, service discovery, or clients to stop sending new requests to the instance.
3. **Drain in-flight:** wait for running requests/streams to complete within the configured limit; overdue requests are canceled or handled per policy.
4. **Close and exit:** close listeners, connection pools, telemetry, and resources; exit the process before the forced deadline.

```mermaid
flowchart TD
    A[Instance serving traffic] --> B[Start drain]
    B --> C[Stop accepting new requests]
    C --> D[Wait for routing/LB update]
    D --> E{In-flight requests remaining?}
    E -- Yes, time left --> F[Wait for requests to finish]
    F --> E
    E -- No --> G[Close listener and connections]
    E -- Deadline expired --> H[Cancel or checkpoint remaining requests]
    H --> G
    G --> I[Exit process]
```

Drain duration must be finite. You cannot wait for every connection to close on its own if the application uses long polling, WebSockets, streaming, or has hung requests. Nor should you sever all connections the moment a deployment starts, since running requests may have already caused side effects or be nearly finished.

## 2. Distinguishing timeout types

A system typically has multiple timeouts across different layers. They solve different problems and should not share a single arbitrary value.

| Parameter | Meaning | On expiration |
|---|---|---|
| Request deadline / request timeout | Limits the total time a request is allowed to process | Server or client cancels the request; outcome may be ambiguous if side effects occurred |
| Connect timeout | Maximum time to establish a connection to an upstream | Connection fails before the request is fully processed |
| Read/response timeout | Limits wait time for response data or silence interval depending on implementation | Client/proxy may close the connection or mark the upstream failed |
| Idle timeout | Time a connection remains inactive before being closed | Idle connection is closed; does not necessarily limit active requests |
| Keep-alive timeout | Time a connection is kept open for reuse between requests | Persistent connection closes after sitting idle |
| Deregistration / connection draining delay | Time a load balancer keeps a backend in draining state for current requests/connections to finish | Remaining connections may be closed or the backend removed from the pool |
| Application drain timeout | Time the application waits for running requests/streams to finish after stopping new work | Remaining requests are canceled or handled via fallback |
| Termination grace period | Time the orchestrator gives a process to exit before forced kill | Once expired, the process may receive SIGKILL or be forcibly terminated |

Notably, an idle timeout is not a request timeout. A request continuously streaming data can live longer than an idle timeout; conversely, an idle keep-alive connection can be closed even when no request is running.

## 3. Building an ordered timeout budget

Timeouts must be designed along the request path. For example, a request travels from client through CDN, global load balancer, ingress, service, and database. Each layer may enforce its own timeout. If an outer layer expires before the processing layer, the client receives an error while the downstream service keeps working.

A practical principle:

- The application processing deadline must fit inside the overall request budget.
- Dependency/downstream timeouts must be shorter than the remaining upstream request time.
- Proxies/load balancers need enough time to wait for valid upstream responses, accounting for network overhead.
- Client timeouts are typically reasonably longer than the server processing deadline to receive a controlled response or error.
- The drain window must suffice for permitted continuing requests without exceeding how long the process is allowed to live during shutdown.

Illustrative example for an API with a 30-second total deadline:

| Component | Example budget |
|---|---:|
| Client timeout | 35 seconds |
| Gateway upstream timeout | 32 seconds |
| Application request deadline | 28 seconds |
| Database statement timeout | 8 seconds |
| External API timeout | 6 seconds |

These values only illustrate relationships between layers. If the application calls multiple dependencies sequentially, sum their durations; if in parallel, account for the longest branch plus overhead. Do not set every dependency timeout to 28 seconds and expect a 28-second overall request deadline to hold.

### 3.1. Drain budget and termination budget

During shutdown, sum stages that run sequentially. For example:

\[
T_{grace} \geq T_{propagation} + T_{drain} + T_{cleanup} + T_{safety}
\]

Where:

- `T_propagation`: time for routing/LB/service discovery to stop sending new requests.
- `T_drain`: time waiting for running requests/streams.
- `T_cleanup`: time to close listeners, pools, and resources.
- `T_safety`: buffer for scheduler, network jitter, and shutdown handling.
- `T_grace`: time the orchestrator allows the process to exit.

If a `preStop` hook waits for propagation before SIGTERM is sent, hook time still consumes the termination grace period. Never add `preStop` outside the grace period budget.

For example, with Kubernetes `terminationGracePeriodSeconds = 90`: drain/propagation hook uses at most 10 seconds, the app waits for in-flight work up to 65 seconds, cleanup takes 10 seconds, and 5 seconds remain as buffer. Total is 90 seconds. If real drain time can reach 5 minutes, this configuration is insufficient; shorten requests, support checkpoint/cancel, or deliberately increase the grace period.

## 4. Choosing drain duration by workload

No single drain duration fits every service. Analyze the processing time distribution, not just the mean.

| Workload | Characteristics | How to choose drain |
|---|---|---|
| Short API | Most requests finish in hundreds of ms to a few seconds | Drain by p99/p99.9 and enforce request deadlines |
| Upload/download | Long data-transfer requests exist | Allow completion within bounds; support resume where possible |
| Long polling | Requests wait for events over long periods | Cap maximum wait, instruct clients to reconnect, or close cleanly |
| HTTP/2/gRPC | Multiple streams share one connection | Stop accepting new streams, let current streams finish in the grace window |
| WebSocket | Bidirectional connections lasting hours | Send reconnect/close signal or drain within an explicit deadline |
| Batch/worker | Tasks may run for many minutes | Use checkpoints, leases, or split tasks into resumable steps |

If p99 request time is 8 seconds while a few requests take 10 minutes, draining every instance for 10 minutes slows rollouts excessively. Set reasonable request deadlines, separate long workloads from short APIs, or design resumable operations rather than stretching all drains for outliers.

### 4.1. Use percentiles instead of averages

Averages hide tail latency. For instance, processing times follow: 95% under 1 second, 4% under 8 seconds, and 1% taking 40 seconds. A 5-second drain cuts off valid requests; a 45-second drain may work if SLAs permit, though it lengthens instance replacement time.

Inspect p95/p99/p99.9, max duration, deadline-exceeded counts, and per-route distributions. Set a hard upper bound so a stuck request does not pin an instance indefinitely.

## 5. Handling incomplete requests

When drain starts, every running request should follow a clear policy:

1. **Complete:** continue until the response finishes and side effects are committed.
2. **Cancel:** send a cancellation signal to stop work safely when time runs out or the client disconnects.
3. **Checkpoint/resume:** persist progress durably so the request/task can continue on another instance.
4. **Retry:** permit retries only when the operation is safe or backed by an idempotency key; prevent duplicate side effects.
5. **Reject new work:** return a retryable error for new requests arriving at the wrong instance while routing converges.

Not every request can finish. If the client has already closed the connection, continuing computation wastes resources. If an operation wrote data but the response never reached the client, blind retries create duplicate records. Distinguish "not started", "in execution", "committed but unacknowledged", and "completed".

### 5.1. Cancellation must be cooperative

Never forcibly kill a thread or task mid-write. Instead, propagate a cancellation token or deadline into handler layers so they stop at safe points:

- Stop starting new business steps.
- Cancel queries or HTTP calls if no irreversible side effect has occurred.
- Commit the transaction or roll back an uncommitted transaction.
- Write checkpoints after persisting progress state.
- Close streams and release resources.

If a dependency does not support cancellation, enforce client-side timeouts and verify outcome state before retrying.

### 5.2. Idempotency and ambiguous outcomes

A request may succeed on the server while the response is lost when the connection closes. The client sees a timeout, yet the server/database committed. For order creation, payment, or command submission, use an idempotency key or operation ID so retries do not duplicate actions.

Example:

```http
POST /payments
Idempotency-Key: payment-attempt-8f31
Content-Type: application/json
```

The server stores results keyed by that identifier and returns the stored outcome when receiving the same operation again. Keys must be scoped to the right user/tenant and payload; never reuse one key across different business actions.

## 6. Connection draining by protocol

### 6.1. HTTP/1.1 keep-alive

In HTTP/1.1, one TCP connection can carry multiple sequential requests. When draining:

- Stop accepting new connections at the listener or load balancer.
- On open connections, return `Connection: close` in the final response so the client does not reuse the connection.
- Let the current request finish within its deadline.
- After the response finishes, close the connection gracefully.

The `Connection: close` header applies only to the corresponding HTTP/1.x hop; proxies may manage client and upstream connections separately. Do not assume this header automatically closes connections across all tiers.

### 6.2. HTTP/2

HTTP/2 multiplexes multiple streams onto one TCP connection. Closing TCP immediately resets many streams at once. Servers/proxies can send `GOAWAY` to announce no new streams will be accepted while allowing accepted streams to finish. Understand `last-stream-id`, retry behavior, and your HTTP/2 stack's implementation.

During drain, do not keep accepting new streams indefinitely merely because the connection was previously established. Close the connection once running streams finish or the grace window expires.

### 6.3. gRPC

gRPC typically runs over HTTP/2. With graceful stop, the server stops accepting new RPCs and lets running RPCs finish within a time limit. Streaming RPCs can be long-lived; clients must support reconnect or resume if required by business logic.

If clients have retry policies, bound retry budgets and retry only safe RPCs. Do not let retries generate a continuous stream of new requests to a draining instance or cause duplicate side effects.

### 6.4. WebSockets and server-sent events

WebSockets are long-lived bidirectional connections; servers cannot move an open session to another instance via ordinary routing changes. Send an application message asking clients to reconnect, close with an appropriate close code, and introduce jitter so all clients do not reconnect simultaneously.

For Server-Sent Events or long polling, the server can end the stream cleanly after sending the final event/checkpoint. Clients reconnect with a cursor or `Last-Event-ID` to avoid missing data. Ensure clear event delivery semantics, since clients may receive duplicates or miss events at the reconnect boundary.

## 7. Kubernetes termination lifecycle

When a Pod is deleted or replaced, Kubernetes begins termination. `terminationGracePeriodSeconds` defines the window for termination; the `preStop` hook runs within this period, and SIGTERM is sent to the process after the hook completes. If the process has not exited when the grace period expires, it can be forcibly terminated.

Illustrative configuration sample:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
```

In this example, `/internal/drain` instructs the application to enter drain state and return readiness false. The handler must be protected so only kubelet or internal components can invoke it. The application must trap SIGTERM to wait for in-flight requests and close resources.

### 7.1. Readiness does not replace draining

Readiness probes signal whether a Pod should receive new traffic through a Service. When readiness fails, the endpoint may be removed from ready endpoints, yet updates to EndpointSlice, kube-proxy, ingress, or load balancers have latency. Existing connections can also persist.

Therefore, the application must:

- Switch readiness to false when draining starts.
- Stop accepting new requests at the application listener or return retryable responses while routing converges.
- Support graceful close for existing connections/streams.
- Track the time from drain start until the last request arrives.

### 7.2. preStop and SIGTERM

`preStop` is commonly used to call a drain-initiation endpoint or wait a short propagation interval. Since hook time counts toward the grace period, avoid long `sleep` calls without deducting them from the remaining drain budget. If the application can update readiness and handle SIGTERM cleanly on its own, keep the hook simple to avoid two places managing inconsistent state.

### 7.3. PodDisruptionBudget and rollout strategy

A PodDisruptionBudget limits the number of Pods that can be disrupted during certain voluntary disruptions via the eviction API. It does not guarantee requests finish and does not replace `terminationGracePeriodSeconds`, readiness, or connection draining.

With Rolling Update, `maxUnavailable: 0` and `maxSurge: 1` help preserve capacity while new Pods start, provided sufficient node resources exist. This setting does not guarantee every request drains; application logic and grace periods must still be right.

## 8. Load balancers and cloud target draining

Cloud load balancers typically have a deregistering/draining state and a delay allowing current connections to finish. Parameter names and behavior vary by provider, load balancer type, and protocol.

When configuring:

- Determine when the target is marked draining relative to when the application receives SIGTERM.
- Ensure no new requests route to the target after deregistration converges.
- Set deregistration delay to match the maximum supported request/stream duration.
- Check persistent connections, HTTP/2, WebSockets, and client retries.
- Verify health checks do not return a draining target to traffic-receiving state.
- Monitor active connections, target state, and the last request reaching the target.

If both a cloud load balancer and a Kubernetes ingress manage routing, determine drain ordering. Both layers may have different propagation times; configuring timeouts at only one layer is insufficient to guarantee the entire path has stopped sending new requests.

## 9. Ordering timeouts across layers

A good configuration creates increasing deadlines moving from dependencies out toward the client, alongside a dedicated drain window for shutdown. API example:

```text
Database statement timeout       5s
External dependency timeout      8s
Application request deadline    20s
Ingress upstream timeout        23s
Client timeout                  25s
```

Values are illustrative. If the application calls multiple dependencies sequentially, their total time must fit inside the application deadline. For streaming requests, response timeout may behave as an idle timeout rather than total duration; configure the proxy's timeout type accurately.

Once an instance starts draining, new requests should not start a new deadline longer than the instance's remaining lifetime. You can reject new requests on a draining instance so the client/proxy picks another backend. Already-accepted requests need finite deadlines that do not exceed the drain deadline.

### 9.1. Shutdown budget calculation example

Suppose:

- The load balancer needs at most 8 seconds to stop sending new requests.
- The application allows in-flight requests up to 45 more seconds.
- Closing connection pools and telemetry requires 7 seconds.
- Safety margin is 10 seconds.

Then:

\[
T_{grace} \geq 8 + 45 + 7 + 10 = 70\text{ seconds}
\]

You might configure an 80-second grace period for extra safety margin if resources permit. After deployment, measure actual p99 drain duration and cut requests; tune with data rather than merely bumping timeouts when errors happen.

## 10. Rollouts, rollbacks, and incomplete requests

Draining must work consistently during both deployments and rollbacks. On rollback, the old version starts back up, yet requests still running on the new version must still be handled under the same rules.

| Scenario | Recommended action |
|---|---|
| Short running request | Wait for completion and return response before closing connection |
| Request exceeding drain deadline | Controlled cancellation; ensure safe client retry if needed |
| Transaction committed but response unsent | Query by operation/idempotency key; do not blindly re-execute |
| Incomplete upload | Use resumable upload or instruct client to continue from saved offset |
| Open gRPC stream | Stop accepting new streams; let current streams finish or send reconnect signal |
| Long-lived WebSocket | Send reconnect notice, close cleanly, and support session resume |
| Request depending on new schema | Verify old version compatibility before rollback; do not let requests run against unsupported schemas |

Do not treat HTTP 499/502/503 or client timeouts as proof a request produced no side effects. Reconcile operation IDs and data state before retrying or rolling back business logic.

## 11. Observing drains and tuning timeouts

Metrics should be segmented by service, version, instance, and route:

| Metric | Meaning |
|---|---|
| `drain_started_total` | Number of times instances entered drain |
| `drain_duration_seconds` | Time from drain start until exit |
| `in_flight_requests` | Count of currently running requests/streams at any moment |
| `requests_completed_during_drain` | Requests completed within the drain window |
| `requests_cancelled_on_shutdown` | Requests canceled due to shutdown |
| `new_requests_after_drain` | New requests still arriving after the instance entered drain |
| `connection_close_reason` | Reason a connection was closed/reset |
| `termination_grace_exceeded_total` | Number of times processes exceeded the grace period |
| `upstream_reset` / `gateway_timeout` | Errors from connection resets or timeouts at the proxy layer |
| `client_retry_total` | Number of client retries after connection closure |

Observe drain duration and request duration by percentile. If drains frequently hit the exact cap, timeouts may be too short, requests may lack deadlines, or long connections may lack a reconnect policy.

Build a timeline dashboard showing: drain start, readiness false, target deregistered, last request, in-flight reaching 0, cleanup completion, and process exit. A timeline pinpoints which layer holds instances open or keeps sending new requests.

## 12. Practical example: Rolling Update of a checkout service

Suppose `checkout-api` has four Pods, p99 request duration is 6 seconds, maximum permitted request duration is 20 seconds, and some HTTP/2 connections carry active streams. The team chooses a 50-second grace period.

**Step 1 — Start drain.** A Pod receives a drain request, flips readiness to false, and signals the load balancer/ingress to stop sending new requests. The app keeps the listener open just long enough to finish current connections while rejecting new requests if routing has not converged.

**Step 2 — Wait for propagation.** The team measures the time from readiness false until new requests stop reaching the Pod. In this example, p99 is 4 seconds; a 6-second budget is configured for margin.

**Step 3 — Handle in-flight work.** Started requests continue within the 20-second limit. The server sends HTTP/2 GOAWAY to block new streams while letting existing streams finish. Clients have a retry policy using idempotency keys for writes.

**Step 4 — Close resources.** Once in-flight hits 0 or the drain deadline expires, the app closes its listener, connection pools, and telemetry. Expected budget: 6s propagation + 20s drain + 7s cleanup + 5s margin = 38 seconds, below the 50-second grace period.

**Step 5 — Verify.** Check new requests after drain, reset counts, client retries, 5xx errors, termination grace exceeded, and new Pods Ready. Only advance the rollout to the next batch when metrics stay within thresholds.

If a stream still runs past 20 seconds, the server performs protocol close/reconnect; it does not hold the Pod indefinitely. If a write committed before the response dropped, the client retries with the same idempotency key to retrieve the stored result.

## 13. Pre-deploy checklist

### Timeouts and deadlines

- [ ] Distinguished request deadlines, connect/read timeouts, idle/keep-alive timeouts, drain delays, and termination grace periods.
- [ ] Requests have finite deadlines; downstream timeouts fit inside remaining budgets.
- [ ] Drain duration is based on p95/p99/p99.9 and route/stream characteristics.
- [ ] Grace period covers propagation, drain, cleanup, and safety margin.
- [ ] `preStop` is accounted for inside the termination grace period.

### Connections and in-flight requests

- [ ] Instances stop accepting new requests/streams before closing listeners.
- [ ] HTTP/1.1 keep-alive connections close after appropriate responses.
- [ ] HTTP/2/gRPC use GOAWAY/graceful stop or equivalent mechanisms.
- [ ] WebSockets/long polling have reconnect, close, and resume policies.
- [ ] Incomplete requests have policies for completion, cancellation, checkpointing, or retry.
- [ ] Side effects use idempotency keys or operation IDs; no blind retries.

### Orchestrator and routing

- [ ] Readiness, EndpointSlice, ingress, and load balancers are coordinated.
- [ ] Actual propagation/deregistration delays have been measured.
- [ ] Kubernetes `terminationGracePeriodSeconds`, `preStop`, and SIGTERM handlers are tested.
- [ ] Rolling Updates do not replace too many instances simultaneously.
- [ ] Metrics exist for drain duration, in-flight work, resets, retries, and grace period exceeded.
- [ ] Rehearsed deployments and rollbacks with in-flight requests running.

Properly configured draining and timeouts allow old instances to leave the system without abruptly cutting valid requests. Explicitly define when new work stops, bound wait times, decide how incomplete requests are handled, and budget cleanup; then measure actual behavior across every routing and application layer before rolling out broadly to production.
