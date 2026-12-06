# Evaluating Per-Request vs. Per-Connection Backend Selection

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, traffic routing determines which instance receives a user's request or connection. A critical distinction is whether a load balancer selects a backend at the connection layer (L4) or the application layer (L7). These two modes behave differently when systems use HTTP keep-alive, HTTP/2, gRPC, WebSockets, connection pooling, or sticky sessions.

If a load balancer picks a backend once when establishing a TCP connection, many requests over that same connection can keep hitting the same backend. If a proxy understands HTTP and selects an upstream per request, consecutive requests over the same client connection may go to different backends depending on policies and session state. Consequently, the ratio of connections hitting a version does not necessarily equal the ratio of requests processed by that version.

Understanding backend selection enables more accurate Canary and Blue-Green designs, fairer load distribution, tighter blast radius control, and fewer false conclusions when reading metrics. This lesson examines L4/L7 behavior, protocol and long-lived connection impacts, load balancing algorithms, health checks, draining, and verification on Kubernetes or cloud platforms.

Across the four strategies in this module, Recreate replaces workloads after stopping the old version; Rolling Update replaces instances in batches; Blue-Green switches routes between two environments; and Canary adjusts the traffic share sent to the new version. Backend selection determines how traffic actually flows across instances in these strategies, especially when multiple versions run simultaneously or traffic must be capped per request.

## 1. Distinguishing Per-Connection and Per-Request Backend Selection

### 1.1. Per-Connection Backend Selection (Connection-Level)

With Layer 4 load balancing, the device typically does not inspect HTTP payloads. When a TCP flow is established, the load balancer selects a backend using an algorithm such as round-robin, least-connections, or a hash of IP/port. Subsequent packets belonging to that flow continue going to the chosen backend until the connection closes or the flow state expires.

For example, a client opens one TCP connection to a load balancer, which picks Pod A. If the client sends 100 sequential HTTP/1.1 requests over that keep-alive connection, all 100 requests can be served by Pod A. L4 cannot see individual HTTP request boundaries to pick a different Pod per request.

Key characteristics:

- Backend selection occurs when creating the flow or connection.
- The backend normally remains fixed for the lifetime of the connection.
- Low processing overhead; suitable for TCP/UDP or protocols that do not require application-layer inspection.
- Long-lived connections can skew load distribution even if connection counts appear balanced across backends.
- Changing backends requires waiting for old connections to finish, draining, or enforcing appropriate timeouts/termination.

### 1.2. Per-Request Backend Selection (Request-Level)

With Layer 7 load balancing, a proxy terminates or parses an application protocol such as HTTP. Upon receiving a request, the proxy can apply routes, headers, cookies, paths, methods, weights, or other policies to choose an upstream. That decision can be re-evaluated for the next request even when multiple requests arrive over the same client connection.

For example, a client keeps an HTTP/1.1 keep-alive connection open to an ingress. The first request goes to Pod A, and the next request can go to Pod B if the proxy picks a fresh upstream per request without binding affinity. This enables routing by request percentage, version, or business attributes.

Key characteristics:

- The proxy understands requests and can route based on content or application metadata.
- Supports weighted routing, header-based routing, cookie affinity, and path-based routing.
- Fits Canary, A/B testing, Blue-Green, and complex routing policies.
- Consumes extra proxy resources and can add latency due to application-layer parsing, TLS, or policy evaluation.
- Observed request shares can still diverge from configured weights due to sticky sessions, retries, long requests, small samples, or upstream connection pool behavior.

### 1.3. Processing Flow Diagram

```mermaid
flowchart TD
    C[Client] --> L[Load Balancer / Proxy]
    L --> Q{Which layer selects backend?}
    Q -->|L4 - connection| F[Select backend when opening TCP flow]
    F --> A[Backend A]
    Q -->|L7 - request| H[Parse HTTP request]
    H --> P[Apply route / weight / header / cookie]
    P --> B[Backend B or C]
```

L4 and L7 are not always separate products. A single cloud load balancer may offer both L4 and L7 listeners; an ingress or service mesh may perform L7 routing behind an L4 load balancer. Always identify exactly which component makes the backend choice along the actual request path.

## 2. How HTTP Keep-Alive and Connection Reuse Alter Distribution Ratios

HTTP keep-alive lets clients reuse a single TCP connection across multiple requests rather than opening a new connection each time. This reduces TCP/TLS handshake overhead and usually improves performance. However, it also means new connection count no longer equals request count.

Suppose an L4 load balancer evenly distributes 100 connections across two backends. If every connection sends one request, each backend handles roughly 50 requests. But if half the connections send 100 requests each while the other half send just one request, the backend holding the long-lived connections handles almost all requests even though connection counts remain equal.

Example:

| Backend | Connections | Avg Requests per Connection | Total Requests |
| --- | ---: | ---: | ---: |
| A | 50 | 100 | 5,000 |
| B | 50 | 1 | 50 |
| Total | 100 | — | 5,050 |

Each backend gets 50% of connections, yet A handles roughly 99% of requests. That is why connection counts cannot serve as a proxy for request share in workloads with long-lived connections or uneven traffic.

At L7, a proxy can pick an upstream for each incoming client request, though you must distinguish client-to-proxy connections from proxy-to-backend connections. A proxy may maintain an upstream keep-alive pool to each backend. If the proxy selects a backend per request and dispatches over an existing upstream connection in that pool, request-level routing still holds. If the proxy pins the entire client session or stream to one upstream, behavior resembles connection-level routing.

## 3. HTTP/1.1, HTTP/2, gRPC, and WebSockets

Different protocols and connection types create different routing boundaries.

| Protocol / Connection Type | Characteristics | Backend Selection Consequences |
| --- | --- | --- |
| HTTP/1.1 without keep-alive | Each request typically uses a separate connection | L4 can approximate per-request distribution when each connection carries one request |
| HTTP/1.1 keep-alive | Multiple sequential requests on one TCP connection | L4 usually keeps all requests on the same backend; L7 can pick an upstream per request |
| HTTP/2 | Multiple concurrent streams multiplexed on one TCP connection | L4 picks a backend for the whole connection; L7 proxies can route per stream/request if supported |
| gRPC | Typically uses HTTP/2 with long-lived streams or many RPCs on one connection | L4 can pin many RPCs to one backend; L7 proxies can balance per RPC, though active streams stay on the chosen backend |
| WebSocket | Upgraded from HTTP to a long-lived bidirectional connection | Backend is typically selected at handshake; the entire WebSocket session stays on that backend |
| TCP database protocol | Long-lived connections carrying many commands | Usually selected per connection; requires a protocol-aware proxy for deeper routing |

With HTTP/2, one TCP connection carries many streams. L4 does not inspect HTTP-layer streams, so the entire connection goes to one backend. An L7 proxy can terminate HTTP/2 and select an upstream per stream, though exact behavior depends on how the proxy handles multiplexing and connection pools.

With gRPC, determine whether balancing occurs per RPC or per stream. Short unary RPCs can be routed independently if supported by the proxy. Long-running server-streaming or bidirectional streams remain pinned to the backend that accepted the stream until completion. Hence, distributing 10% of RPCs does not automatically equal 10% of connections or 10% of CPU time.

WebSockets are normally routed during the initial HTTP handshake. After upgrading, the connection is a persistent two-way channel and messages cannot normally be split across different backends. When deploying a new version, use connection draining, graceful close notices, or reconnect policies to minimize disruption.

## 4. Backend Selection Algorithms

The routing layer determines the unit being distributed; the algorithm determines which backend is chosen for that unit.

| Algorithm | How It Works | Fit / Limitations |
| --- | --- | --- |
| Round Robin | Cycles through backends sequentially | Simple; assumes equal backend capacity and similar request costs |
| Weighted Round Robin | Selects backends according to configured weights | Useful for heterogeneous backends or proportional splits; weight meaning depends on the routing layer |
| Least Connections | Prefers the backend with fewest active connections | Helpful for long connections; connection count does not directly reflect CPU or request cost |
| Least Requests | Prefers the backend with fewest in-flight requests | Fits L7 proxies with reliable in-flight request counts |
| Random / Power of Two Choices | Picks randomly or compares two random backends and takes the less loaded one | Reduces state complexity; effectiveness depends on distribution and load metrics |
| Consistent Hash / IP Hash | Uses a key like client IP, cookie, or user ID for stable backend selection | Aids affinity and cache locality; can create hotspots if keys are skewed |
| Weighted Random | Selects backends probabilistically by weight | Common for weighted traffic splits; converges given enough independent requests |

No single algorithm guarantees CPU load, request count, connection count, and latency are balanced simultaneously. Choose based on workload traits and monitor live metrics. Least Connections fits long WebSockets without guaranteeing equal request counts. Request-level Round Robin can become unbalanced if one request takes 2 ms while another takes 30 seconds.

## 5. Sticky Sessions and Affinity

Sticky sessions (session affinity) bind a client or session to a backend for a duration, using cookies, client IPs, headers, or proxy-generated keys.

Pros:

- Preserves in-memory state on a backend when an app has not externalized sessions to a shared store.
- Improves cache locality for clients repeatedly accessing the same data.
- Avoids bouncing users between instances with divergent local state.

Limitations:

- Request distribution skews if certain users generate heavier traffic.
- An overloaded backend continues receiving traffic for pinned sessions.
- If a backend dies or is removed, sessions may be lost or users forced to log in again.
- Weighted routing will not evenly split individual requests if cookie affinity pins users to one version.

If session affinity is needed, prefer storing session state in a shared system or properly designed stateless tokens. If sticky sessions are still required, measure per-user/session and per-backend load, and define affinity lifetimes, failure handling, and Canary impact.

## 6. Weighted Routing in Canary and Blue-Green

In Canary deployments, teams typically route a small fraction of requests—such as 5% or 10%—to the new version. L7 weighted routing can distribute requests across two Services or backend pools.

Example Gateway API `HTTPRoute`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout
spec:
  parentRefs:
    - name: public-gateway
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 80
          weight: 90
        - name: checkout-canary
          port: 80
          weight: 10
```

The two Services point to separate Pod groups. The Gateway implementation distributes matching requests according to weights. Verify that the Gateway API implementation supports the version and feature, and inspect route status alongside actual metrics. A 90/10 weight describes the expected ratio under the Gateway's algorithm; it does not guarantee every short window is strictly 90%/10%, especially with session affinity, long requests, or low sample counts.

In Blue-Green, teams typically shift most or all traffic from Blue to Green at a single control point. L7 routing supports 0/100, 10/90, or intermediate steps. When using DNS or L4 connection-level routing, cutovers are affected by DNS caching, open connections, and flow expiration times.

### 6.1. Configured Weight vs. Observed Share

Actual request share should be calculated from backend or proxy metrics:

\[
R_{canary}=\frac{Requests_{canary}}
{Requests_{canary}+Requests_{stable}}\times100\%
\]

If Canary receives 8,000 requests and Stable receives 92,000 over five minutes, the observed share is 8%. If weights are 90/10 yet measurements diverge significantly, check:

- Are metrics counting logical requests or upstream attempts including retries?
- Is the measurement window long enough and sample size large enough?
- Are sticky sessions, HTTP/2 multiplexing, or connection reuse skewing traffic?
- Is internal traffic or another route bypassing the Gateway?
- Are failed, timed-out, canceled, or cached requests included in the denominator?

Never infer request share from Pod counts, connection counts, or configured weights without verifying via telemetry.

## 7. Health Checks, Endpoints, and Connection Draining

Backend selection is safe only when the system knows which backends are eligible for traffic. Health checks can operate at multiple layers:

- **Application readiness:** whether the instance can process requests.
- **Load balancer health check:** whether the backend responds on the configured check endpoint and interval.
- **Active health check:** the balancer actively sends probes to backends.
- **Passive health check:** detects failures from live requests, timeouts, or error rates.

On Kubernetes, a Service selects Pods via label selectors, and EndpointSlice reflects eligible endpoints. A failing readiness probe removes a Pod as a ready Service endpoint. However, already-established connections may remain open for some time depending on the dataplane and protocol.

When removing a backend from a pool, connection draining lets active requests or sessions finish within a grace period. Closing connections immediately causes resets, RPC failures, or broken uploads/downloads. Holding them too long consumes resources on old backends and delays version transitions.

A draining procedure should:

1. Stop routing new connections or requests to the retiring backend.
2. Mark the backend unready or update routes/pools.
3. Let in-flight requests finish within a defined time limit.
4. For WebSockets or long streams, send a graceful close notice or ask clients to reconnect if the protocol supports it.
5. Terminate the backend after the drain deadline; record interrupted or timed-out requests.

Timeouts must align with request durations, load balancer limits, and Pod termination timers. Do not set drain timeouts too short for streaming workloads, nor infinite so rollouts fail to release old instances.

## 8. Retries, Timeouts, and Request Correctness

An L7 proxy can retry requests when a backend errors or times out. Retries improve availability but complicate traffic measurement and can trigger duplicate side effects.

For instance, suppose a logical request goes to canary, canary times out after committing data, the proxy retries on stable, and stable repeats the action. Backends may log two upstream attempts for one user action. If the API is not idempotent, retries can create duplicate orders or double charges.

Verify that:

- Retries apply only to safe methods and retryable errors.
- Write operations use idempotency keys or deduplication mechanisms.
- Overall request timeouts exceed retry plus processing durations while staying within SLOs.
- Retry counts are capped and use appropriate backoff.
- Metrics distinguish logical requests, upstream attempts, retries, timeouts, and final responses.
- Retries do not inadvertently send a request across versions with incompatible behaviors or schemas.

When measuring backend shares, clarify whether you are counting requests hitting the proxy, upstream attempts, or requests completed by the application. Those three metrics answer different questions.

## 9. Selecting a Mechanism by Operational Goal

| Goal | Suitable Mechanism | Notes |
| --- | --- | --- |
| Simple, high-throughput TCP connection balancing | L4 connection-level | Monitor per-connection load and connection duration |
| Splitting requests by version or Canary ratio | L7 request-level weighted routing | Verify request share, affinity, and retries |
| Keeping clients on the same backend | Cookie/IP/session affinity | Can create hotspots; prefer a shared session store |
| Distributing workloads with long requests | Least Connections or least requests at the proper layer | Measure concurrency and request duration, not just request count |
| Rapid Blue-Green cutover | L7 route/backend switch or target group switch | Verify connection draining and config convergence |
| WebSockets or long gRPC streams | Connection/stream-aware routing | Plan draining, reconnects, and old-backend retention |
| Canary by user cohort | Header/cookie/cohort routing | Measure unique users/sessions, not only request counts |

An architecture can combine layers: a cloud L4 load balancer distributes TCP connections to ingress replicas; an L7 ingress routes individual HTTP requests to stable or canary Services; and each Service picks Pod endpoints inside its group. When debugging traffic skew, locate the exact layer making the backend decision and measure at every hop.

## 10. Worked Example: Same Connection Ratio, Different Request Share

Suppose an L4 load balancer distributes 100 TCP connections evenly across two backends A and B. Each connection to A sends an average of 100 requests; each connection to B sends one request in the same window.

| Metric | Backend A | Backend B |
| --- | ---: | ---: |
| Connections | 50 | 50 |
| Connection share | 50% | 50% |
| Requests per connection | 100 | 1 |
| Total requests | 5,000 | 50 |
| Request share | 99.0% | 1.0% |

The load balancer balanced connection counts, not request counts. If A is the canary version, it is receiving nearly all requests despite holding only half the connections.

The team updates the architecture to terminate HTTP at an L7 proxy and apply per-request weighted routing. Stable and canary backends get separate Services, and the proxy measures requests dispatched to each upstream. After generating enough independent requests, the team compares configured weights against observed ratios while also checking HTTP/2, sticky sessions, and retries.

If the application uses WebSockets, the team cannot expect individual messages on one session to be load-balanced to another backend. WebSocket sessions are assigned at handshake; moving versions requires draining and having clients reconnect or using an appropriate session/broker layer.

## 11. Backend Selection Verification Checklist

- [ ] Identified which component selects the backend: L4 load balancer, ingress, Gateway, service mesh, or Service dataplane.
- [ ] Identified the selection unit: flow/connection, HTTP request, RPC, stream, or user/session.
- [ ] Checked behavior under HTTP keep-alive, HTTP/2 multiplexing, gRPC, and WebSockets if used.
- [ ] Understood connection pools between proxy and backend; verified whether the proxy picks upstreams per request or holds affinity.
- [ ] Load balancing algorithm matches request duration and cost.
- [ ] Sticky sessions are enabled intentionally with per-user/session metrics.
- [ ] Weighted routing is supported by the implementation and observed ratios are measured.
- [ ] Metrics distinguish connections, logical requests, upstream attempts, retries, bytes, and errors.
- [ ] Health checks and readiness remove unhealthy backends from the pool.
- [ ] Connection draining handles long requests, streams, and graceful shutdowns.
- [ ] Post-cutover verification and a rollback runbook back to a stable backend are in place.

Connection-level backend selection fits protocols and workloads managed at the transport layer. Request-level selection fits when you need application-layer control over versions, routes, or user ratios. Good designs define clear routing boundaries, account for real connection behavior, and verify outcomes with metrics at both proxy and backend.
