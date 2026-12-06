# Handling HTTP, gRPC, WebSockets, and Long-Lived Connections

## 1. Why Must Traffic Routing Understand Protocols?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. When implementing these strategies, a key question is how active requests or connections passing through the system are handled if backends change during a release.

Short HTTP requests, gRPC unary calls, gRPC streams, and WebSockets have different lifecycles. A proxy may select a backend when opening a TCP connection, when receiving each HTTP request, or when opening each stream. If a team only updates Pod lists without understanding the backend selection point, old connections can keep hitting the old version after cutover; new connections can fail while backends drain; and retries can dispatch an operation to another backend, causing duplicate side effects.

This lesson focuses on routing and lifecycle management for:

- HTTP/1.1 with connection reuse and keep-alive.
- HTTP/2 with multiple streams over one connection.
- gRPC unary and streaming built on HTTP/2.
- WebSockets after HTTP Upgrade or an equivalent supported mechanism.
- TCP connection pools and long-running tasks.

After this lesson, learners can:

1. Distinguish routing at Layer 4 and Layer 7.
2. Explain the differences among TCP keepalive, HTTP persistent connections, and HTTP/2 multiplexing.
3. Identify when load balancing occurs per connection, per request, or per stream.
4. Design timeouts, connection pools, retries, and session affinity suited to each protocol.
5. Safely drain HTTP, gRPC, and WebSockets during rollout or rollback.
6. Observe actual backend/version traffic via logs, metrics, and traces.
7. Test open-connection behavior when traffic shifts from stable to candidate.

## 2. Layer 4 vs. Layer 7 Routing

### 2.1. Layer 4: Routing by Network Connection

Layer 4 routing operates on transport-layer information such as IP address, port, and TCP/UDP protocol. A Layer 4 load balancer normally picks a backend when establishing the connection flow. Once the connection is bound to a backend, subsequent bytes on that connection keep flowing to that backend until the connection closes or is dropped.

For example, a Kubernetes `ClusterIP` Service provides a virtual IP and forwards connections to a matching Pod endpoint. The underlying mechanism may be kube-proxy iptables, IPVS, or an alternative data plane. For standard TCP flows, Pod selection happens at the connection level; the Service does not inspect individual HTTP requests inside a keep-alive connection.

Layer 4 fits when:

- Forwarding TCP/UDP without inspecting HTTP payloads.
- Preserving TLS passthrough so backends terminate TLS themselves.
- Applications speak custom TCP-based protocols.
- Reducing proxy processing overhead or avoiding TLS decryption at the entry point.

The limitation is that Layer 4 cannot route by HTTP path, method, header, cookie, or gRPC payload. Nor can it distribute individual HTTP requests on the same TCP connection across different backends.

### 2.2. Layer 7: Selecting Backends by Application Semantics

A Layer 7 proxy understands application protocols. For HTTP, it can inspect host, path, method, headers, cookies, and other attributes to select a backend. By terminating TLS at the proxy, it can parse HTTP and open separate upstream connections to the application.

Examples:

- `/api/catalog` to the catalog group.
- `/api/payment` to the payment group.
- Requests carrying `X-Release: canary` or a cohort cookie to the candidate.
- A percentage of requests split between stable and canary.
- gRPC routed by authority or service/method when the proxy understands gRPC.

Layer 7 can decide per request or per stream, depending on the protocol and proxy configuration. With HTTP/2, the proxy can accept multiple streams on one client connection and route each stream to an upstream. However, a proxy operating purely in TCP pass-through mode still selects backends per connection.

| Feature | Layer 4 | Layer 7 |
| --- | --- | --- |
| Typical backend selection unit | TCP/UDP connection | HTTP request, HTTP/2 stream, or connection depending on proxy |
| Understands HTTP path/header | No | Yes, when the proxy terminates and parses HTTP |
| TLS passthrough | Yes | Cannot inspect encrypted HTTP content without terminating TLS |
| Per-request traffic splitting | Not directly | Supported where implemented |
| Cookie-based sticky sessions | No | Supported where implemented |
| WebSocket | Forwards TCP stream once connected | Handles HTTP Upgrade and then maintains tunnel |
| gRPC | Forwards TCP; typically selects backend per connection | Can route per HTTP/2 stream if supported |

Do not assume every Ingress or load balancer offers full Layer 7 capabilities. Verify the exact controller type, TLS mode, upstream protocol, timeout settings, and draining behavior.

### 2.3. How TLS Termination Affects Routing

If TLS terminates at the load balancer or gateway, that component can read HTTP and route by path or header. If TLS passes through intact to the backend, intermediate proxies see only network metadata or partial handshake metadata like SNI—not encrypted HTTP content.

Some systems use TLS passthrough to preserve end-to-end authentication; in return, HTTP-path or gRPC-method routing at intermediate hops is unavailable without another decryption layer.

Document where TLS terminates along the path:

1. Client → cloud load balancer.
2. Cloud load balancer → ingress/gateway.
3. Ingress/gateway → Pod.
4. Pod → internal dependency.

Each hop can use separate TLS. When configuring HTTP/2 or gRPC, ensure ALPN, TLS, and HTTP versions are consistently supported at every hop.

## 3. HTTP/1.1: Short Requests and Persistent Connections

### 3.1. One TCP Connection Can Serve Many Requests

HTTP/1.1 typically uses persistent connections to reuse one TCP connection across multiple sequential requests. Clients avoid repeating TCP and TLS handshakes for every request, lowering latency and server load.

A browser or HTTP client can open a connection to a gateway; the gateway opens an upstream connection to a Pod. Subsequent requests can reuse that pair of connections. If the gateway routes at the upstream connection level, requests on that connection may keep hitting the same Pod even after backend ratios change.

This creates an important distinction:

- **Switching backends for new connections:** affects connections opened after the new route takes effect.
- **Switching backends for new requests:** requires a proxy capable of choosing an upstream per request or closing/draining old connections per policy.
- **Connections actively processing a request:** should not be severed mid-flight if possible, letting requests finish within timeout bounds.

An explicit `Connection: keep-alive` header is normally unnecessary in HTTP/1.1 because persistent connections are the default. `Connection: close` can request closing the connection after the response. Proxies manage their own connection pools and do not necessarily preserve every hop-by-hop connection header.

### 3.2. Distinguishing HTTP Keep-Alive and TCP Keepalive

These two concepts are often confused:

| Mechanism | Purpose | Operating Layer |
| --- | --- | --- |
| HTTP persistent connection / keep-alive | Reuse one connection for multiple HTTP requests | HTTP |
| TCP keepalive probes | Probe an idle TCP connection to check whether it is still alive | TCP / OS |

TCP keepalive does not mean sending periodic HTTP requests and does not guarantee the application is healthy. A TCP connection can stay alive while the server process is deadlocked or failing requests. Conversely, an HTTP client can close a persistent connection even if TCP keepalive was never used.

Therefore, application health checks, HTTP idle timeouts, and TCP keepalive must each be designed for their distinct purposes.

### 3.3. Timeouts for HTTP Requests

A single request can be governed by multiple timeout types:

- **Connect timeout:** maximum time to establish an upstream connection.
- **TLS handshake timeout:** maximum time allowed for the TLS handshake.
- **Request/header timeout:** time waiting for the client to send the full request or headers.
- **Response/header timeout:** time waiting for the backend to start returning response headers.
- **Request timeout:** cap on total request processing time.
- **Idle timeout:** time a connection can sit idle before being closed.
- **Keep-alive timeout:** time a connection is kept open waiting for the next request.

Timeouts exist across layers: client, gateway, load balancer, service mesh, server, and dependencies. If a proxy timeout is shorter than legitimate application processing time, requests get cut off while the backend is still working. If timeouts are too long, hung connections tie up sockets and resources.

Build a timeout budget from the outside in. Client timeouts must be long enough for valid responses, gateway timeouts must align with allowed processing durations, and dependency timeouts should stay shorter than remaining request deadlines. Setting one uniform timeout for all request types is rarely appropriate.

## 4. HTTP/2: Multiple Streams on One Connection

### 4.1. Multiplexing Changes Load Balancing Assumptions

HTTP/2 allows multiple concurrent streams over a single TCP connection. Each stream can represent an independent request/response exchange. Clients can send many parallel requests without opening a separate TCP connection for each.

When a client connects to a Layer 7 proxy, the proxy can accept multiple streams and route each stream to a backend. However, if a Layer 4 load balancer binds the TCP connection to one Pod before HTTP/2 is parsed, every stream on that connection hits the same backend.

This matters especially for gRPC because a channel can hold a long-lived HTTP/2 connection and send many RPCs over it. Scaling up replicas does not guarantee even request distribution if most clients hold only a few long-lived connections.

### 4.2. HTTP/2 Connection Coalescing and Connection Reuse

Clients can reuse connections under HTTP/2 and TLS rules. Thus, TCP connection counts do not necessarily match request, user, or RPC counts. A metric counting only connections can mask actual request load.

When evaluating traffic splitting, track at least:

- Open connection counts.
- Active stream counts.
- Requests/RPCs per backend.
- Stream processing durations.
- Reset or errored streams.
- Breakdown by release/version.

### 4.3. GOAWAY and Graceful Connection Drain

When an HTTP/2 server needs to stop accepting new work, `GOAWAY` lets the server notify the peer that the connection is shutting down cleanly. The client can stop opening new streams on that connection and establish a new connection if needed.

`GOAWAY` does not automatically complete in-flight RPCs or guarantee clients retry every request. Active streams must still be handled within deadlines. Retries depend on client policy, RPC type, and operation safety.

With proxies, verify drain behavior on both sides:

- Client connections to the proxy.
- Proxy upstream connections to backends.
- Active streams at each hop.
- Maximum timeout before the proxy forcefully closes connections.

Not all load balancers emit `GOAWAY` or drain HTTP/2 identically. Check documentation and logs for your actual proxy/controller.

## 5. gRPC: Unary, Server Streaming, Client Streaming, and Bidirectional Streaming

gRPC normally runs over HTTP/2. Each RPC travels inside an HTTP/2 stream with its own metadata. Four communication patterns are common:

| RPC Type | Description | Routing Characteristics |
| --- | --- | --- |
| Unary | One request, one response | Typically short-lived; retryable if the contract permits |
| Server streaming | Client sends one request, server sends multiple messages | Stream can be long-lived and pinned to one backend |
| Client streaming | Client sends multiple messages, server returns one response | Backend must retain stream state until completion |
| Bidirectional streaming | Both sides send messages independently within one RPC | Connections and streams can last long; requires controlled draining |

### 5.1. Why Can gRPC Traffic Pile Onto a Few Pods?

A gRPC client typically creates a channel managing one or more HTTP/2 connections. If a Layer 4 load balancer selects a backend at connection creation, every RPC on that connection hits the same Pod. Some clients create multiple subchannels or connections; actual distribution depends on the resolver, load balancing policy, and client configuration.

If a few clients generate heavy traffic, one Pod can receive far more RPCs than others. Mitigations include:

- Using an L7 proxy that understands HTTP/2 and balances per stream/RPC.
- Configuring client-side load balancing if the architecture permits.
- Tuning connection/channel counts sensibly.
- Tracking request/RPC counts and execution time rather than TCP connection counts alone.
- Avoiding opening excessive connections indiscriminately, which increases sockets, TLS handshakes, and proxy load.

### 5.2. Deadlines, Cancellation, and Retries

gRPC clients can attach deadlines to RPCs. Deadlines bound how long clients wait for results; once expired, clients receive deadline-exceeded errors. Servers should watch for cancellation/deadlines and halt unnecessary work when possible.

Handle retries carefully:

- Retry only on retryable errors while sufficient deadline budget remains.
- Never auto-retry operations with side effects lacking idempotency keys or deduplication.
- Retrying repeatedly at client, proxy, and service layers can amplify load against a failing backend.
- Streaming RPCs generally cannot be transparently retried end-to-end once messages have been exchanged; applications must implement resume or checkpointing if business logic requires it.

Distinguish transport errors, HTTP errors, and gRPC statuses. A proxy can return HTTP 503 before a request reaches the app; an app can return a non-OK gRPC status inside an otherwise valid HTTP response. Dashboards looking only at HTTP status codes can miss RPC failures.

### 5.3. Draining a gRPC Server

When a gRPC Pod prepares to exit, the server should stop accepting new RPCs and let active RPCs finish within a deadline. Many gRPC libraries expose graceful shutdown/stop APIs to start this; exact API names and behaviors depend on language and runtime.

A sound sequence:

1. Mark the Pod ineligible for new traffic via readiness/drain state.
2. Give EndpointSlice and proxies time to converge.
3. Invoke the gRPC server's graceful stop mechanism to reject new RPCs on the listener.
4. Wait for active RPCs to finish within a deadline.
5. Once timed out, terminate remaining RPCs per policy.
6. Exit the process before the termination grace period expires.

Do not rely on readiness alone. Readiness removes the endpoint from new routing selections, but clients or proxies may still hold existing HTTP/2 connections. Protocol-level graceful stop and `GOAWAY` handle active connections and streams.

## 6. WebSockets: HTTP Upgrade to Long-Lived Bidirectional Connections

### 6.1. Handshake and Connection Lifecycle

In traditional WebSockets over HTTP/1.1, the client sends an Upgrade request. The server accepts with `101 Switching Protocols`, turning the connection into a persistent bidirectional channel. Subsequent messages are no longer discrete HTTP requests in the usual sense.

This means the backend selected during handshake normally holds the WebSocket until the connection closes. Changing routing rules after handshake does not move an already-open WebSocket to another Pod.

A WebSocket can live for minutes or hours. If a backend is deleted during a rollout, clients can receive unexpected close frames or connection resets. Applications need appropriate reconnect and state recovery strategies.

HTTP/2 defines an extension to run WebSockets over extended CONNECT, though support varies across clients, proxies, and servers. Never assume an ingress or load balancer supports WebSockets over HTTP/2 just because it supports HTTP/2 for standard requests.

### 6.2. Idle Timeouts and Heartbeats

An idle connection carrying no traffic for long periods can be closed by proxies, NATs, firewalls, or load balancers, each potentially enforcing different idle timeouts.

Applications can send WebSocket Ping/Pong frames or application-level heartbeats to detect dead connections and keep connections alive where infrastructure permits. Heartbeat intervals must be shorter than the smallest idle timeout along the path with a safety margin, without firing so frequently that they create unnecessary load.

Distinguish:

- WebSocket Ping/Pong: WebSocket protocol control frames.
- TCP keepalive: OS-managed TCP-layer probes.
- Application heartbeat: app-defined messages that may include state or sequence numbers.

A successful heartbeat proves the connection can pass bytes, not necessarily that the backend can complete all business operations.

### 6.3. Draining and Reconnecting WebSockets

A safe approach notifies clients ahead of time that the server is entering maintenance or closing connections. Clients can disconnect cleanly, back off with jitter, and reconnect. Backends must support session resumption or state resynchronization if users cannot lose messages.

A drain procedure can include:

1. Marking the backend ineligible for new WebSockets.
2. Sending an application notice telling clients when to reconnect.
3. Letting clients close cleanly with proper close frames.
4. Monitoring remaining connection counts and connection ages.
5. Closing remaining connections after the deadline.
6. Having clients reconnect to the current endpoint and backend.
7. Verifying sessions, subscriptions, and message state recover.

Do not rely on changing a Service selector to migrate active WebSockets. Design reconnect flows or a shared session/broker layer so clients can resume seamlessly on another backend.

## 7. Connection Pools, Session Affinity, and Load Distribution

### 7.1. Client-Side and Proxy Connection Pools

Connection pools reduce connection setup costs but also prolong backend stickiness. A pool can hold connections to old Pods and keep using them after routing rules change.

Consider:

- Max connections: maximum connections per upstream.
- Max requests per connection: cap on requests sent over a single connection.
- Max connection age: maximum lifetime before proactively cycling a connection.
- Idle timeout: idle period before closing a connection.
- Connection drain: stop dispatching new requests and wait for current ones to finish.
- Pool warm-up: opening new connections without causing load spikes.

Setting max connection age too short triggers excessive TLS handshakes and connection churn. Setting it too long pins traffic to one backend indefinitely. Pick values based on traffic patterns, proxy limits, and cutover requirements.

### 7.2. Session Affinity vs. Connection Stickiness

Session affinity binds a user or session to a backend using cookies, source IP, or keys. Connection stickiness keeps requests on the same connection hitting the same backend. Both can coexist, yet they are not identical.

| Mechanism | Identifier Key | Impact |
| --- | --- | --- |
| Source IP affinity | Client IP | Multiple users behind NAT collapse onto the same backend |
| Cookie affinity | Gateway/server-issued cookie | Can keep one session on a backend across multiple connections |
| Header/token routing | Header or request attribute | Can pick cohorts or tenants when configured safely |
| Connection stickiness | TCP/HTTP2 connection | Requests/streams on that connection share the same backend |

Sticky sessions help in-memory stateful apps work, at the cost of uneven load distribution and users lingering on old versions after cutover. When version transitions are required, decide whether affinity should be cleared, expired, or overridden during release windows.

### 7.3. Retries and Duplicate Load

Retries help requests survive transient backend failures, yet you must separate unprocessed requests from requests that committed side effects before their response was lost. For example, a client sends a create-order command; the server creates the order and then the connection resets before responding. A client retry creates a second order unless an idempotency key is used.

Principles:

- Retry only errors and methods explicitly defined as safe.
- Enforce retry budgets and maximum attempt caps.
- Use exponential backoff with jitter.
- Never retry infinitely or across multiple layers simultaneously without a total budget.
- Use idempotency keys/deduplication for state-changing or transactional operations.
- Log attempt numbers and request IDs to distinguish original requests from retries.

During rollouts, retry storms can overload either the candidate or stable. Monitor retry rates and upstream connection errors as guardrails.

## 8. Managing Long-Lived Connections in Kubernetes

### 8.1. Services Do Not Automatically Migrate Open Connections

A Kubernetes Service provides a stable address and selects endpoints for traffic. For TCP, backend choice typically binds to the connection. When a selector changes or a Pod leaves EndpointSlice, new connections gradually move to eligible endpoints per the data plane; already-established connections do not automatically migrate to another Pod.

Consequences:

- New HTTP requests over old connections can still reach old Pods.
- gRPC streams and WebSockets can keep running on old Pods.
- Deleting Pods forcibly resets those connections.
- Checking only new endpoint counts does not reveal how many old connections remain open.

### 8.2. Readiness, EndpointSlice, and Termination

Readiness probes control whether a Pod is eligible for new traffic. When a Pod is deleted or fails readiness, EndpointSlice updates endpoint conditions; proxies and nodes take time to observe the update. During termination, the `ready`, `serving`, and `terminating` fields have distinct meanings; how they are consumed depends on the consumer and Kubernetes version.

Readiness does not close open sockets. Combine:

- Readiness to stop routing new traffic to the endpoint.
- Application/proxy draining to finish active connections.
- `terminationGracePeriodSeconds` to grant enough time for clean exit.
- Shutdown handlers to stop accepting new work and complete in-flight work.
- Observability to verify remaining requests, streams, and connections.

### 8.3. Deployment Example with Graceful Termination

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: realtime-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: realtime-api
  template:
    metadata:
      labels:
        app: realtime-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: app
          image: registry.example.com/realtime-api@sha256:REPLACE_WITH_FULL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
~~~

This example sets a 90-second grace period to illustrate a service with long-lived connections. Choose this value based on p95/p99 drain times and infrastructure limits. The application must implement a shutdown handler that flips readiness to false, stops accepting new connections/requests, and waits for active work. This manifest alone does not create draining logic; that logic must live in the application or proxy.

When a Pod terminates, Kubernetes runs any `preStop` lifecycle hook before sending the normal termination signal to the container. Hook execution time counts inside `terminationGracePeriodSeconds`, not as extra time on top. If the hook and graceful shutdown consume the entire grace period, the container can be killed before long connections finish.

Hooks can call an internal drain endpoint or allow proxies to converge, provided the endpoint/action actually exists, is idempotent, and has an explicit timeout. A fixed `sleep` does not replace measuring propagation and connection draining.

### 8.4. Recommended Shutdown Sequence

A shutdown handler for a service handling HTTP/gRPC/WebSockets can follow this order:

1. Transition readiness to not ready.
2. Stop accepting new connections on the listener or proxy as supported.
3. Allow EndpointSlice and routing layers time to drop the endpoint.
4. HTTP/1.1: stop accepting new requests on existing connections, finish active responses, and close connections.
5. HTTP/2/gRPC: send drain/`GOAWAY` signals, reject new streams, and wait for active RPCs.
6. WebSocket: notify clients, wait for clean close/reconnect or deadline.
7. Stop workers and flush necessary buffers/state.
8. Exit before the grace period expires.

Exact ordering depends on the framework and proxy. Closing listeners too early before readiness/routing converges causes resets on incoming requests. Keeping listeners open too long without marking drain allows proxies to keep sending requests to a terminating Pod.

## 9. Configuring End-to-End Timeouts

A request may traverse client, CDN, cloud load balancer, ingress/gateway, service mesh, Service, and Pod. Each layer enforces its own timeouts and connection limits.

| Parameter | What to Define | Misconfiguration Risk |
| --- | --- | --- |
| Connect timeout | Time to establish upstream connection | Too long hangs requests; too short causes spurious failures under load |
| Request/response timeout | Total or partial processing duration | Cuts off valid requests or holds resources too long |
| Idle timeout | Maximum idle duration | Drops WebSockets/gRPC streams if heartbeats do not align |
| Max connection age | Maximum connection lifetime | Too long pins backends; too short creates churn |
| Drain timeout | Time waiting for old connections/requests to finish | Too short drops requests; too long slows rollouts |
| Keepalive interval | Interval between probes/heartbeats | Too frequent adds load; too sparse misses dead connections |
| Max concurrent streams | Concurrent streams on an HTTP/2 connection | Too high overloads one backend; too low multiplies connections |
| Max requests per connection | Requests before closing a connection | Balance load distribution against connection setup cost |

Timeout guidelines:

- Outer-layer timeouts must give clients enough time to receive results without being unbounded.
- Request deadlines should propagate or tighten appropriately across downstream calls.
- Proxy idle timeouts must not be shorter than heartbeats required for long connections.
- Drain timeouts must cover the longest legitimate processing time or controlled cutoff policy.
- Pod grace periods must cover hooks, shutdown handlers, and draining—remembering they share one budget.
- Across multiple proxy layers, check the smallest timeout on the path because that layer can close connections before others.

No single timeout works for all HTTP, gRPC, and WebSocket endpoints. Group endpoints by workload profile: short interactive APIs, long uploads/downloads, server streams, real-time WebSockets, and background RPCs.

## 10. Protocol-Aware Traffic Observation and Diagnostics

### 10.1. Attach Version Info to Responses and Telemetry

In test environments, you can return headers or metadata identifying the backend:

~~~text
X-Service-Version: 2.1.0
X-Release-Track: canary
~~~

For gRPC, attach release/version in response metadata or server logs. For WebSockets, include version in the handshake response or initial greeting message if allowed by the application contract.

Never expose sensitive information in headers. Never put user IDs or tokens into high-cardinality metric labels.

### 10.2. Key Metrics to Monitor

| Category | HTTP | gRPC | WebSocket / Long-Lived Connections |
| --- | --- | --- | --- |
| Traffic | Requests/s, status codes, bytes | RPCs/s, method, status | Connection count, messages/s |
| Latency | p50/p95/p99, TTFB | RPC duration, stream age | Connection age, message latency |
| Errors | 4xx/5xx, timeouts, resets | gRPC status, deadline exceeded, canceled | Abnormal closes, reconnects, heartbeat timeouts |
| Drain | In-flight requests, keep-alive connections | Active RPCs/streams, GOAWAY | Active sockets, close reasons |
| Resources | Sockets, workers, CPU/memory | Concurrent streams, queues, memory | Connection memory, file descriptors, buffers |
| Routing | Backend/version, route | Backend per RPC/stream | Backend selected at handshake |

### 10.3. Logs and Traces

Useful access logs should include:

- Timestamp and request/trace ID.
- Protocol and HTTP version.
- Route and upstream cluster/backend.
- Backend release ID or version.
- Response status or gRPC status.
- Duration, upstream connect time, and response time.
- Retry attempt, reset reason, or termination reason if any.

For long-lived connections, add a connection ID, stream ID, or suitably pseudonymized session ID to correlate handshake, messages, drain, and close events. A log entry recording only when a WebSocket opened cannot explain why the connection dropped minutes later.

### 10.4. Common Failure Symptoms

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| New HTTP requests still hit old Pods | Keep-alive or upstream pool reusing connections | Check backend per request and connection age |
| gRPC traffic skewed across Pods | Layer 4 balancing per connection; few long channels | Count RPCs per backend; inspect channels/subchannels and proxy mode |
| gRPC streams reset on rollout | Pods terminated before streams finish | Check GOAWAY, graceful stop, and drain timeout |
| Mass WebSocket drops | Pods deleted or an intermediate idle timeout is too short | Inspect close codes, resets, heartbeats, and termination timeline |
| 502/503 during rollout | Unready endpoints, unconverged proxies, or listener closed early | Correlate EndpointSlice, proxy logs, and readiness |
| Duplicate execution of requests | Retry after lost response when side effect already committed | Check idempotency keys and attempt logs |
| Clients reconnecting continuously | Mismatched timeouts or synchronized reconnect storms | Add backoff/jitter and align idle timeouts |
| One Pod overloaded despite enough replicas | Sticky sessions, connection pinning, or long streams | Analyze by connection, stream, and request |

## 11. Lab: Draining HTTP, gRPC, and WebSockets During a Rollout

### Objective

Stand up a test service exposing an HTTP endpoint, a gRPC method, and a WebSocket endpoint. Run stable and candidate on Kubernetes or an equivalent container environment. While clients hold connections open and send continuous traffic, run a rollout to observe how routing, draining, and graceful shutdown affect each protocol.

### Setup

- A service returning release/version in responses or metadata.
- An HTTP endpoint callable repeatedly.
- A gRPC unary method and a streaming method.
- A WebSocket endpoint supporting ping/pong or heartbeats.
- Two distinguishable versions, stable and candidate, with separate logs.
- A Service or gateway serving as a stable entry point.
- Tools to observe Pods, EndpointSlice, requests, streams, and connections.
- A timeout/grace-period policy documented before testing.

### Steps

1. Deploy stable with at least two replicas; verify readiness and send HTTP, gRPC, and WebSocket traffic.
2. Run an HTTP client using persistent connections; send sequential requests through the same client.
3. Open a gRPC channel and call unary RPCs continuously; open a long-lived streaming RPC as well.
4. Open a WebSocket and send periodic heartbeats; record the handshake backend/version.
5. Deploy candidate and confirm Pods become Ready.
6. Update routes or trigger a rollout via your chosen mechanism; record the config update timestamp.
7. Watch new HTTP requests, new RPCs, open streams, and active WebSockets.
8. Trigger shutdown on one stable Pod; observe readiness, EndpointSlice, `GOAWAY`/graceful stop, and connection closes.
9. Record which requests completed, which retried, which streams reset, and how WebSocket clients reconnected.
10. Test a timeout shorter than stream duration to observe the impact, then tune drain/grace periods.
11. Drill rolling back to stable and confirm clients reconnect or continue workflows.
12. Summarize observed drain times and recommend appropriate timeouts.

### Measurement Table

| Metric | HTTP | gRPC | WebSocket |
| --- | ---: | ---: | ---: |
| Connections open before rollout |  |  |  |
| In-flight requests/streams at drain start |  |  |  |
| Time from readiness false until route drops Pod |  |  |  |
| Time last request/stream finishes |  |  |  |
| Reset or timed-out requests/streams |  |  |  |
| Retry/reconnect counts |  |  |  |
| Backend/version after reconnect |  |  |  |

### Analysis Questions

- Did new HTTP requests keep hitting the old Pod over keep-alive connections?
- Under what conditions can a single gRPC channel concentrate many RPCs onto one Pod?
- How did `GOAWAY` affect existing streams vs. new RPCs?
- Can WebSockets switch backends immediately when a Service selector changes?
- What is the smallest idle timeout along the path?
- Was the grace period sufficient for both hooks and graceful shutdown?
- In what scenarios can retries create duplicate side effects?
- If a stream outlives the drain deadline, what should the handling policy be?
- After rollback, were sessions and application state recovered?

### Completion Criteria

- Distinguish connection-level routing from request/stream-level routing.
- Capture metrics for HTTP, gRPC, and WebSockets within the same rollout.
- Measure actual drain times and explain why connections closed.
- Correlate backend/version to individual requests/streams via logs or traces.
- Drill graceful shutdown, reconnects, and rollback without duplicate side effects.
- Propose timeouts and grace periods backed by measurements rather than defaults.

## 12. Operational Checklist

### Pre-Rollout

- [ ] Identified protocols and connection types for every endpoint.
- [ ] Identified whether load balancing occurs at Layer 4, Layer 7, request, or stream level.
- [ ] Identified TLS termination points and HTTP/2/gRPC support across every hop.
- [ ] Documented connect, request, idle, max-age, and drain timeouts.
- [ ] Checked session affinity and connection pools.
- [ ] Application implements appropriate readiness and shutdown handlers.
- [ ] gRPC servers implement runtime-appropriate graceful stop/`GOAWAY`.
- [ ] WebSockets have heartbeat, close, and reconnect strategies.
- [ ] Retries are bounded and side-effecting operations are idempotency-protected.
- [ ] `terminationGracePeriodSeconds` covers hooks and draining.

### During Rollout

- [ ] Monitor EndpointSlice and backend status.
- [ ] Watch new requests by version/backend.
- [ ] Track active HTTP requests, gRPC RPCs/streams, and WebSocket connections.
- [ ] Check resets, timeouts, retries, reconnects, and protocol statuses.
- [ ] Do not terminate Pods while critical work remains unfinished.
- [ ] If guardrails breach, pause or roll back per runbook.

### Post-Rollout

- [ ] New requests hit the target version.
- [ ] Old connections have drained or closed per policy.
- [ ] No retry storms or reconnect storms occurred.
- [ ] Sessions, messages, and side effects are intact.
- [ ] p95/p99 latency, error rates, and resources are stable.
- [ ] Logs/traces identify backend/version.
- [ ] Rollback window and data compatibility remain guaranteed.

## 13. Self-Assessment

Learners complete this lesson when they can explain why a new HTTP request can still hit an old Pod over a persistent connection, why a gRPC channel can pin multiple RPCs onto one HTTP/2 connection, and why WebSockets cannot migrate backends automatically after handshake. Learners should know how to use readiness to gate new traffic, graceful shutdown to finish active connections, and proper timeouts to avoid cutting off valid requests.

**Pitfalls to avoid:** equating TCP keepalive with HTTP keep-alive; assuming Kubernetes Services balance every HTTP request individually; evaluating gRPC distribution purely by TCP connection count; deleting Pods immediately upon selector changes; setting short idle timeouts for WebSockets; retrying non-idempotent writes without idempotency keys; or assuming `preStop` time is added on top of `terminationGracePeriodSeconds`.

The final outcome is a protocol-aware routing and draining plan with explicit timeouts, telemetry, retry/reconnect behaviors, and completion criteria. With these conditions controlled, teams can ship new versions while knowing exactly where requests, RPCs, and long-lived connections are handled and when old backends can safely shut down.
