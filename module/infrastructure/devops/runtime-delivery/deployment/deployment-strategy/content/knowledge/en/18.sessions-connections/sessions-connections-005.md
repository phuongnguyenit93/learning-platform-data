# Coordinating Timeouts Across Applications, Proxies, Load Balancers, and Platforms

**Chapter: Sessions and Connections**

This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, focusing on safely deploying application versions on Kubernetes or cloud. A request can traverse a client, load balancer, ingress/reverse proxy, service mesh, application, and multiple dependencies before completing. Each layer can set its own timeout. If these limits are not designed together, requests can be cut off at a proxy before the application finishes, the application can keep processing after the client has given up, or a Pod can be terminated while requests and connections remain active.

The goal is to build an end-to-end timeout budget, distinguish overall timeouts from per-operation timeouts, propagate deadlines across services, and coordinate connection draining with Pod/instance lifecycles. Timeout values must reflect SLOs, real processing times, protocol characteristics, and platform limits.

## 1. A request traverses multiple timeout layers

A typical request flow:

~~~mermaid
flowchart LR
    C["Client"] --> LB["Load balancer"]
    LB --> P["Ingress / Proxy / Mesh"]
    P --> A["Application"]
    A --> D["Database"]
    A --> S["Downstream service"]
~~~

Each layer can terminate a request for a different reason:

- The client times out waiting and closes the connection.
- The load balancer receives no data within its idle timeout.
- The proxy hits its upstream response timeout.
- The application hits its request deadline or handler timeout.
- A database query exceeds its statement timeout.
- The platform reaches its request duration or execution cap.
- The Pod terminates while the request is still in progress.

Outer-layer timeouts generally need to be longer than inner-layer processing deadlines so inner layers have a chance to return controlled errors. However, you cannot simply compare raw numbers, because connect timeouts, idle timeouts, and overall deadlines measure different things.

Example for a synchronous API:

| Layer | Illustrative limit | Role |
|---|---:|---|
| Database statement | 8 seconds | Caps a single query |
| Downstream API attempt | 10 seconds | Caps one dependency call |
| Application request deadline | 15 seconds | Total processing budget for the handler |
| Internal proxy upstream timeout | 18 seconds | Waits for the app to finish or return an error |
| External request timeout (if present) | 25 seconds | Caps edge requests |
| Client deadline | 30 seconds | Total time the caller agrees to wait |
| Platform hard cap | 60 seconds | Hard limit enforced by runtime/hosting platform |

These values are only design examples. Some load balancers only offer an idle timeout rather than an overall request timeout; some platforms impose fixed hard caps. Always read the product's exact semantics and verify the live configuration.

## 2. Distinguishing timeout types

Names vary across frameworks and providers, but timeouts can be classified by purpose.

| Timeout type | Measurement start/end | What it controls |
|---|---|---|
| Overall request timeout / deadline | From request start until completion | Total permitted processing time |
| Connect timeout | While establishing TCP/TLS or connecting upstream | Avoids waiting too long when an endpoint is unreachable |
| TLS handshake timeout | During the TLS handshake | Caps authentication and encrypted session setup time |
| Request/header timeout | Time waiting for client headers or body start | Protects against slow-sending clients |
| Body/read timeout | Time waiting for subsequent request or response data | Detects stalled upstreams/clients |
| Write timeout | Time waiting to write data to a socket | Prevents stalling when a peer stops reading |
| Idle timeout | Duration a connection has no data transfer | Reclaims idle connections |
| Keep-alive timeout | Time keeping an open connection for reuse | Balances connection reuse and resource usage |
| Connection max age | Maximum age of a connection | Rotates old connections, assisting rollouts |
| Shutdown/drain timeout | Time allowed for running connections/requests to finish | Stops instances safely during deployments |
| Platform execution cap | Limit imposed by runtime or platform | Blocks tasks exceeding service limits |

A "30-second timeout" is meaningless without knowing whether it means 30 seconds with zero bytes transferred, 30 seconds per read call, or 30 seconds for the entire request.

## 3. Overall deadlines vs. per-hop timeouts

A **deadline** is the absolute point in time by which all work must finish. It differs from a timeout for a single isolated operation.

Suppose a request has a 15-second budget. The application spends 4 seconds authenticating and reading cache, leaving 11 seconds. When calling a downstream service, it should not grant a fresh 15 seconds; it must pass the remaining budget.

Model:

~~~text
Remaining budget = Absolute deadline - Current time

Next operation timeout <= Remaining budget
~~~

If every service resets a fresh timeout from scratch, the call chain can exceed the original deadline:

~~~text
Client deadline: 15s
  API A timeout: 15s
    API B timeout: 15s
      API C timeout: 15s
~~~

In the worst case, total elapsed time approaches 45 seconds or more. Deadline propagation preserves a shared budget:

~~~text
Client deadline: 15s
  API A receives 15s left, uses 3s
    API B receives 12s left, uses 4s
      API C receives 8s left
~~~

Each hop must subtract elapsed time and reserve a small buffer for serialization, networking, and response delivery.

### 3.1. Timeout budget example

A request with a 15-second deadline:

| Stage | Max budget |
|---|---:|
| Auth and validation | 1 second |
| Cache read | 1 second |
| Database | 6 seconds |
| Downstream service | 4 seconds |
| Aggregation and response | 2 seconds |
| Buffer | 1 second |
| Total | 15 seconds |

This is a planned allocation, not a requirement that every stage exhaust its cap. If the database uses 5 seconds, the remainder can go to downstream calls under the live deadline as long as the total budget is respected.

### 3.2. Choosing timeouts from latency distributions

Never set timeouts based solely on average latency. Examine p50, p95, p99, tail latency, processing time under high load, and dependency failure times.

Too-short timeouts trigger false timeouts and unnecessary retries. Too-long timeouts hold connections, threads, memory, and request contexts, exhausting system resources when a dependency slows down.

Choose timeouts based on:

- Request SLOs and latency budgets.
- Latency distributions by route and dependency.
- Variance under peak load.
- Network distance and TLS handshakes.
- Retry policies and attempt counts.
- Impact of mid-flight request cancellation.
- Platform hard caps.

## 4. Coordinating timeouts across layers

For ordinary synchronous requests, a reference pattern narrows deadlines moving from caller deeper into the system: dependency operations have shorter timeouts than the application's remaining budget; the application can finish before the proxy; and the proxy can return a response before the client gives up.

Example:

~~~text
Client deadline                    30s
  External LB request cap          25s  (if applicable)
    Ingress upstream timeout       18s
      Application deadline         15s
        Downstream attempt          4s
        Database statement          6s
Platform hard cap                  60s
~~~

Do not simply sum dependency timeouts if calls execute in parallel. Calculate using the critical path and real execution times. Nor does this ordering apply to idle timeouts: idle timeouts must be sized against expected silent periods with no bytes flowing on the connection, not total processing duration.

If the proxy upstream timeout is shorter than the app deadline, the proxy may drop the connection before the app finishes. If the client deadline is shorter than all server-side timeouts, the client may abandon the call while the server keeps working. If a platform hard cap is shorter than configured layer timeouts, the platform will sever the request first.

## 5. Connect timeout, read timeout, and write timeout

### 5.1. Connect timeout

Connect timeout caps the time to establish a connection to an upstream. It does not bound how long the application processes a request after connecting.

Set it long enough to cover normal network/TLS handshakes, yet short enough to detect unreachable endpoints quickly. When using a connection pool, distinguish the wait time to borrow a connection from the pool from the time to establish a new TCP connection.

### 5.2. Read timeout

Read timeout typically limits how long to wait for the next chunk of data or for an upstream response. Some libraries define read timeout per individual read call; some proxies enforce an overall upstream response timeout. Always verify exact semantics.

For streaming responses, if the server sends data steadily, an idle read timeout may never fire even on a long-running stream. If no data arrives within the idle timeout, the connection may be closed.

### 5.3. Write timeout

Write timeout protects against a client or upstream not reading data fast enough. This matters for large uploads, streaming responses, and backpressured connections.

Avoid setting write timeouts too short for valid uploads/downloads. Combine rate limits, body size limits, idle timeouts, and overall deadlines depending on the API.

## 6. Idle timeout, keep-alive, and connection max age

These three concepts are easily confused:

- **Idle timeout:** closes a connection after a period with no data transfer.
- **Keep-alive timeout:** how long an idle connection with no active requests is retained for reuse, commonly for HTTP persistent connections.
- **Connection max age:** closes a connection after a maximum lifetime even if it is still actively reused.

For example, an HTTP/1.1 client maintains a connection pool. If the client keeps idle connections alive for 90 seconds while the load balancer closes idle connections after 60 seconds, the client can pick up a server-closed socket and hit reset or stale-connection errors.

An operational rule of thumb is to set client idle keep-alive safely shorter than the upstream hop's idle timeout, or ensure the client handles stale connections with safe retries when no side effect has been sent. Exact values depend on connection reuse patterns and proxy behavior.

With connection max age, stagger reconnect times (jitter) so all clients do not reconnect simultaneously. Connection max age also helps during rollouts because old persistent connections can otherwise keep pinning requests to old Pods.

## 7. Retries must fit within the timeout budget

Retries improve resilience against transient faults, but they can amplify load when a system is already overloaded.

Suppose a request has a 10-second deadline, each downstream attempt times out after 4 seconds, and 2 retries are allowed. Even without backoff, total time can exceed the deadline.

Principles:

- Share a single deadline across hops.
- Retry only transient, recoverable errors.
- Retry only when sufficient time remains in the budget.
- Cap attempt counts and total retry budgets.
- Use exponential backoff with jitter where appropriate.
- Never retry non-idempotent operations without an idempotency key or deduplication.
- Avoid retrying simultaneously at every layer, as attempts multiply.
- Cancel downstream work when the deadline expires if possible.

For example: 3 client attempts x 2 proxy attempts x 2 application attempts can hit a dependency up to 12 times in the worst case. Clearly designate which layer owns retries and bound total calls.

### 7.1. Deadline propagation

With gRPC, callers can propagate deadlines; the server receives the remaining time and applies it to subsequent calls. With HTTP, use an internal deadline mechanism validated and normalized by the gateway. Never blindly trust arbitrary client-supplied headers that could extend processing time indefinitely.

When a request is canceled or its deadline expires, the application should propagate cancellation to database drivers, HTTP clients, and child tasks if supported. Otherwise, the server wastes resources computing results nobody is waiting for.

## 8. Streaming, WebSockets, and long-lived gRPC

Do not apply short-API request timeouts to long-lived connections.

### 8.1. Server-Sent Events and HTTP streaming

- Overall duration can far exceed ordinary requests.
- Idle timeout must exceed the heartbeat interval with safety margin.
- The server should send heartbeats or comment frames if the protocol allows.
- Clients must handle reconnect and resume if event IDs are used.
- Proxy buffering can delay heartbeats from reaching clients on time; check buffering settings.

### 8.2. WebSockets

After HTTP upgrade, the connection becomes a long-lived bidirectional channel. Key timeouts:

- LB/proxy idle timeouts.
- Ping/pong heartbeats.
- Connection max age.
- Per-instance connection limits.
- Reconnect backoff and session resumption.
- Graceful close on deployment.

The heartbeat interval should be shorter than the smallest idle timeout along the entire path, with buffer for jitter and scheduling. If a hop closes idle connections at 60 seconds, a 60-second heartbeat is too tight; choose a noticeably shorter interval and verify end-to-end.

### 8.3. gRPC and HTTP/2

HTTP/2 multiplexes multiple streams over one TCP connection. A proxy's upstream connection typically binds to a specific backend and can carry many streams to it. Consequently, co-located streams can be affected when that connection drains or closes during a rollout.

When draining:

- Stop accepting new streams on old connections.
- Send `GOAWAY` per HTTP/2/gRPC semantics if supported.
- Let running streams finish within limits.
- Clients reconnect with appropriate backoff and deadlines.
- Monitor stream duration and connection age.

Do not abruptly close HTTP/2 connections while long streams are active unless an incident policy demands immediate termination.

## 9. Platform timeouts and hard caps

Cloud platforms or runtimes may enforce limits that applications cannot override. Examples:

- Serverless request duration caps.
- Function execution timeouts.
- Load balancer idle timeouts.
- API gateway integration timeouts.
- Container termination grace periods.
- Job active deadlines or worker leases.
- Maximum connection lifetimes.

Distinguish hard caps from configurable timeouts. If a platform caps requests at 29 seconds, setting a client to wait 60 seconds does not keep the request alive longer; the client just waits after the server already closed.

Map each path:

| Path | Hard caps / limits to know | How to handle |
|---|---|---|
| Internet -> Cloud LB -> Ingress | Request/idle timeouts and deregistration delay | Configure to match requests and drains |
| API Gateway -> Serverless | Integration timeout and execution cap | Design async jobs if tasks exceed limits |
| Service mesh -> Pod | Route timeout, connect timeout, and retry policy | Propagate deadlines and prevent multiplicative retries |
| Kubernetes Pod termination | `terminationGracePeriodSeconds` | Stop new admission and drain active requests |
| Worker -> Queue | Visibility timeout/lease and job deadline | Extend leases or split jobs into steps |

If a task runs longer than a platform's request cap, switch to an asynchronous model: return a job ID, process in the background, store state, and let clients poll or receive callbacks.

## 10. Connection draining during Kubernetes deployments

When a Pod is deleted or replaced, the process must not exit immediately while requests remain in flight.

A graceful termination cycle typically includes:

1. Pod enters termination and receives a deletion timestamp.
2. Control plane updates EndpointSlice; terminating endpoints are generally marked unready for new traffic.
3. If configured, kubelet executes the `preStop` hook while the termination grace countdown is already running.
4. EndpointSlice controller, Ingress, service mesh, and cloud load balancers propagate changes; propagation time varies by implementation and may overlap with `preStop`.
5. After `preStop` finishes, kubelet sends SIGTERM to the container.
6. The application stops accepting new requests and lets in-flight requests/connections complete within drain time.
7. The application closes listeners, flushes required data, and exits before the grace period expires.
8. If exceeded, kubelet can send SIGKILL.

Endpoint updates, cloud LB deregistration, and `preStop` hooks can run concurrently or with controller-dependent delays. Never assume readiness false immediately stops all proxies from sending traffic.

### 10.1. Coordinating time milestones

Intervals to account for:

- Endpoint propagation delay.
- LB target deregistration delay.
- Connection draining time.
- Maximum duration of in-flight requests/streams.
- `preStop` hook duration.
- Application graceful shutdown duration.
- Final cleanup.

A conservative calculation:

~~~text
terminationGracePeriodSeconds >=
  preStop duration
  + application drain/shutdown duration
  + cleanup margin
~~~

Within `preStop`/drain, account for EndpointSlice and load balancer propagation, running requests, and time until proxies stop sending new requests. If steps overlap, calculate along the real critical path; measure in-cluster rather than mechanically adding or taking maxes.

Illustrative example:

| Component | Time |
|---|---:|
| Endpoint/LB propagation buffer | 5 seconds |
| Let in-flight requests complete | 25 seconds |
| Application flush and cleanup | 5 seconds |
| Buffer | 10 seconds |
| Target grace period | 45–60 seconds |

Real values must reflect request durations and LB deregistration behavior. If the system maintains WebSockets or gRPC streams lasting minutes, implement reconnect/maximum connection age policies; Pods cannot stay alive indefinitely waiting for every connection to close naturally.

### 10.2. Pod example with termination grace period

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          ports:
            - containerPort: 8080
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
~~~

This example only illustrates the grace period and hook. Sleeping does not guarantee an endpoint has been removed from every load balancer. The application should report not-ready, stop accepting new requests, and drain connections; `preStop` must coordinate with actual controllers/LBs. `preStop` execution time also counts against the termination grace period.

### 10.3. Application SIGTERM handling

Upon receiving SIGTERM, the application should:

- Switch readiness to false.
- Stop accepting new requests or close listeners gracefully.
- Keep in-flight requests running within the allowed drain window.
- Propagate cancellation when the deadline expires.
- Flush telemetry/logs and commit needed state.
- Close connection pools after handlers finish.
- Exit before the grace period expires.

Do not close database pools immediately on SIGTERM while running requests still need the database. Nor should listeners stay open indefinitely after readiness goes false if proxies can still send traffic during propagation.

## 11. Coordinating with load balancers and ingress

Load balancers typically have their own settings:

- Client-side idle timeout.
- Target-side idle timeout or response timeout.
- Health check interval and unhealthy threshold.
- Target deregistration delay / connection draining.
- Keep-alive timeout.
- Maximum request duration or stream duration if supported by the product.

Ingress/reverse proxies/service meshes may add:

- Connect timeout.
- Upstream response timeout.
- Retry attempts and per-try timeout.
- Request body timeout.
- Route timeout.
- Idle timeouts for upstream/downstream connections.
- Proxy graceful shutdown/drain timeout.

Map a table following actual hops. A timeout in an Ingress annotation may not affect an external LB or a service mesh sidecar. Some proxy timeouts are per-read rather than total-request.

During rollouts, inspect both directions:

- Client -> LB -> Ingress -> application.
- Application -> service mesh -> downstream service/database.

Excessively long downstream timeouts tie up worker threads and connection pools, starving capacity for new requests. Excessively long inbound timeouts hold connection resources when dependencies are broken.

## 12. NGINX configuration example and semantics notes

An illustrative NGINX configuration:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 18s;
    send_timeout 10s;

    proxy_pass http://catalog_api;
}
~~~

High-level meaning:

- `proxy_connect_timeout` limits time to connect to the upstream.
- `proxy_send_timeout` limits wait time while transmitting the request to the upstream.
- `proxy_read_timeout` typically limits the wait between successive reads from the upstream, not necessarily total response duration.
- `send_timeout` controls wait time while transmitting the response to the client.

Do not copy this configuration blindly across all APIs. Streaming endpoints may need different read timeouts/heartbeats; large uploads need different send timeouts; short routes may need tighter deadlines. Check official NGINX documentation for your exact version, as directive semantics matter.

## 13. Long-running requests should become asynchronous jobs

Tasks with unpredictable execution times—such as large data exports, report generation, video processing, or batch imports—rarely suit synchronous requests with long timeouts.

Asynchronous pattern:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Job Store
    C->>A: POST /exports
    A->>D: Create job
    A->>Q: Publish job ID
    A-->>C: 202 Accepted + job ID
    Q->>W: Deliver job
    W->>D: Update progress/status
    C->>A: GET /jobs/{id}
    A->>D: Read status
    A-->>C: Status/progress/result URL
~~~

Benefits:

- Initiation requests are short with clear timeouts.
- Workers can retry, checkpoint, and resume.
- Clients do not need to keep connections open for the entire processing duration.
- Concurrency and queue backlogs can be bounded.
- Platform request caps do not restrict job runtime the same way.

Jobs still require their own deadlines, leases/visibility timeouts, heartbeats, and idempotency. Do not offload tasks to a queue and ignore timeout management.

## 14. Observability for timeouts and connection lifecycles

Dashboards must distinguish request timeouts, connection timeouts, and shutdown interruptions.

| Metric/log | Meaning |
|---|---|
| Request duration by route | End-to-end processing time distribution at the application |
| Deadline exceeded count | Requests exhausting their budget |
| Upstream connect errors | Connection setup failures |
| Upstream response timeout | Proxy did not receive a timely response |
| Client disconnect/cancel | Caller closed connection before completion |
| DB statement timeout | Queries exceeding limits |
| Retry attempts | Retry counts and final attempt outcomes |
| Active requests/in-flight | Requests running during deployments |
| Active connections | Open connections by protocol |
| Connection age/idle age | Detects stale or idle connections |
| Drain duration | Time from drain start until instance closure |
| SIGTERM-to-exit duration | Time for the application to exit after SIGTERM |
| Forced kill count | Pods/processes terminated before drain finished |
| LB target deregistration | Time until a target stops receiving traffic |
| Platform timeout count | Tasks severed by platform hard caps |

Logs should include request ID/trace ID, route, timeout layer, elapsed time, remaining deadline, upstream, and release ID. Never log sensitive payloads or credentials.

When seeing timeouts, find the first layer terminating the request. For example, if application logs show a 20-second query while the ingress returns 504 at second 18, the proxy timeout is shorter than processing time or the app deadline is misconfigured. If a client disconnects at second 5 while the database query runs for 30 seconds, cancellation is not being propagated.

## 15. Runbook for designing and verifying timeouts

**Step 1 – Map the request path**

- List client, LB, gateway/Ingress, mesh, app, and dependencies.
- Record current timeouts and exact semantics of each setting.
- Distinguish overall, connect, read, write, idle, and keep-alive.

**Step 2 – Define SLOs and deadlines**

- Pick a latency budget per route.
- Inspect p95/p99 and processing times under high load.
- Set the application deadline and pass remaining time downstream.
- Reserve budget for networking, serialization, and response delivery.

**Step 3 – Configure timeouts in order**

- Set DB/downstream timeouts shorter than remaining budget.
- Set the application deadline so it can return controlled errors.
- Set proxy upstream timeout slightly longer than the app deadline.
- Set client deadline longer than the proxy timeout.
- Check platform hard caps and separate idle timeouts.

**Step 4 – Verify retries/cancellation**

- Bound attempts and backoff.
- Never blindly retry non-idempotent calls.
- Verify cancellation reaches HTTP clients/databases/child tasks.
- Confirm no useless work keeps running after the deadline.

**Step 5 – Verify connection draining**

- Set readiness false and stop accepting new requests.
- Check EndpointSlice and target deregistration.
- Send SIGTERM while requests/streams are running.
- Verify requests finish or cancel cleanly.
- Compare drain time against `terminationGracePeriodSeconds`.

**Step 6 – Test long-lived protocols**

- Test WebSocket heartbeats/reconnects.
- Test gRPC GOAWAY and stream completion.
- Test SSE heartbeats and proxy buffering.
- Verify connection max age does not trigger a reconnect storm.

**Step 7 – Evaluate post-rollout**

- Compare timeout/error rates before and after deploy.
- Check forced kills, connection resets, and 502/503/504 errors.
- Check request duration and dependency latency.
- Tune timeouts with data, then document the policy.

## 16. Lab exercise: rolling out an API with in-flight requests

Run in a lab or staging environment using an API with a fast endpoint, a slow processing endpoint, and a streaming endpoint. Never use live production traffic to intentionally force timeouts or terminate instances.

**Step 1 – Measure baseline**

- Record p50/p95/p99 request duration.
- Measure connect times and dependency latency.
- Record client, proxy, LB, and application timeouts.
- Identify platform hard caps.

**Step 2 – Build a timeout budget**

- Pick a route with a 15-second deadline.
- Allocate budgets for DB, downstream, and application.
- Set proxy timeout above app deadline.
- Set client deadline above proxy timeout.
- Explicitly document separate connection idle timeouts.

**Step 3 – Test timeouts per layer**

- Slow a database query within lab limits.
- Trigger downstream connect timeouts and read timeouts.
- Confirm the app returns errors before the proxy times out.
- Confirm the client receives a controlled error before the platform hard cap.
- Verify canceling a request stops downstream work.

**Step 4 – Test graceful termination**

- Issue requests running for 10–20 seconds.
- Trigger a rolling update while requests are in flight.
- Observe readiness, EndpointSlice, LB deregistration, and SIGTERM.
- Confirm requests complete or cancel per policy.
- Verify Pods do not receive SIGKILL before draining completes.

**Step 5 – Test long-lived connections**

- Open WebSocket or gRPC streams.
- Verify heartbeats and idle timeouts.
- Start a rollout and observe reconnect/GOAWAY.
- Confirm clients reconnect with backoff without creating traffic spikes.

**Step 6 – Evaluate**

- Compare error rates, per-layer timeouts, and drain durations.
- Check remaining active connections after rollout.
- Adjust timeouts/grace periods if unwanted request cuts occur.
- Save configuration and evidence.

### Recording sheet

| Item | Result to record |
|---|---|
| Request path | Client, LB, proxy, app, and dependencies |
| Overall deadline | Client/app deadlines and platform hard cap |
| Connect/read/write | Per-operation timeouts and semantics |
| Idle/keep-alive | Per-hop timeouts and connection max age |
| Retries | Attempts, backoff, retry budget, and idempotency |
| Cancellation | Does downstream work stop when caller cancels? |
| Streaming | Heartbeat, idle timeout, reconnect/GOAWAY |
| Drain | Endpoint propagation, LB deregistration, and in-flight duration |
| Kubernetes | `preStop`, SIGTERM, and `terminationGracePeriodSeconds` |
| Results | First timeout layer, 502/503/504, forced kills |
| Conclusion | Pass / Fail / Inconclusive and required changes |

## 17. Completion criteria

A system coordinates timeouts and connection lifecycles well when the operations team can prove:

- Request paths and semantics of every timeout are mapped.
- Overall deadlines are distinguished from connect/read/write/idle/keep-alive timeouts.
- Deadlines propagate across services and shrink by elapsed time.
- Dependency timeouts fit inside the application's remaining budget.
- Proxies and clients have enough time to receive controlled errors from inner layers.
- Retries are bounded, do not multiply outside budget, and do not repeat unsafe side effects.
- Cancellation propagates to downstream work whenever possible.
- Streaming/WebSocket/gRPC have appropriate heartbeats, idle policies, and reconnect/drain handling.
- Platform hard caps are accounted for in design; long tasks move to asynchronous jobs when needed.
- Kubernetes readiness, endpoint removal, LB deregistration, `preStop`, SIGTERM, and grace periods are verified together.
- In-flight requests can finish or cancel cleanly during rollouts.
- Metrics and logs identify which layer caused a timeout or dropped a connection.

A timeout is not a single number pasted identically across every layer. It is a budget allocated along the request path, combining a shared deadline with specific bounds for each operation. When proxies, applications, load balancers, and platforms share one time model, requests can terminate cleanly; when Pods are replaced, active connections drain according to policy instead of being severed abruptly.
