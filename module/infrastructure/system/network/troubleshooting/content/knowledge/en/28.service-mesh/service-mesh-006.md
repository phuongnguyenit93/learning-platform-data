# Comparing Timeouts, Retries, Connection Limits, and Circuit Breakers

## Learning Objectives

After this lesson, you can:

- Draw the **exact journey of a request** across client, ingress/egress gateway, sidecar or ambient dataplane, and upstream application, identifying at which hop a timeout/cancellation/retry occurs.
- Distinguish **logical downstream request**, **upstream attempt**, **TCP connection**, **HTTP/2 stream**, **pending request**, and **in-flight request** to explain why user-facing error counts differ from backend-recorded errors.
- Analyze timeout categories: **TCP connect timeout**, **route/request timeout**, **per-try timeout**, **stream/idle timeout**, **gRPC deadline**, gateway/app timeouts, and how retries affect total deadlines.
- Distinguish **automatic retries** from **connection pool/circuit-breaking thresholds**, **outlier detection**, and **health checking**; avoid assuming every HTTP 503 means an open circuit breaker.
- Read illustrative **Istio VirtualService and DestinationRule** configurations, compare them against **effective Envoy configuration**, and recognize differences with Linkerd, ambient mesh, or other versions/plugins.
- Analyze **retry storms**, multi-layer request amplification, idempotency-safe retries, queueing, and overload; map metrics, logs, and traces to each layer.
- Practice using `kubectl`, `istioctl`, Envoy metrics, application logs, `curl`/`grpcurl`, and properly placed packet captures to isolate faults without changing configs by guesswork.
- Write an incident report specifying **request ID, timestamp, hop, attempt count, response code/flags, queue/circuit breaker state, source/route, hypotheses, and verification steps**.

This lesson belongs to the **Service mesh** chapter of the **NETWORK_TROUBLESHOOTING** module: building a diagnostic workflow from symptoms and impact scope through DNS/IP/routing/TCP/TLS/HTTP using measurements, logs, and packets; prioritizing evidence over adjusting parameters by intuition.

> **Applicability Scope:** Examples use Kubernetes + Istio/Envoy to explain mechanisms because they are widespread; **do not assume every service mesh uses Envoy or the same API fields**. Linkerd, Consul, Kuma, Cilium service mesh, Istio ambient mode, different Envoy/Istio versions, and organizational policies can differ. All addresses like `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges; `api.shop.example.test` and `api.shop.svc.cluster.local` are illustrative names. Do not run config-modifying commands, generate heavy load, or disable mTLS in live environments without approval.

## 1. Real Path of a Request Across a Service Mesh

### 1.1. Two-Sided Proxy Sidecar Model

~~~text
User/Client
     |
     | A: TCP/TLS/HTTP client → gateway
     v
[Ingress gateway (if present)]
     |
     | B: gateway → service/frontend
     v
[Frontend Pod]
  App (downstream client logic)
     |
     | app HTTP/gRPC outbound
     v
  Outbound sidecar/Envoy ──► mesh connection ──► Inbound sidecar/Envoy
                                                      |
                                                      v
                                               [API upstream app]
                                                      |
                                                      v
                                                 DB/queue
~~~

Each segment can have **different DNS, TCP connection pools, mTLS, retry policies, timeouts, and circuit breakers**. A request to the API may succeed on segment A yet time out on segment B or between the frontend sidecar and the API. Simply saying "the service mesh connection returned 504" without identifying **which proxy generated the response and which upstream cluster failed** leaves the fault unisolated.

**Key points:**

- The client connects to a **proxy**, not necessarily directly to the backend app.
- A proxy receiving **one downstream request** can send **multiple upstream attempts** via retries.
- The destination (inbound) proxy can produce different codes than the source (outbound) proxy or the app.
- When sidecars use connection pooling, many HTTP requests/HTTP/2 streams can share one TCP connection.
- The control plane distributes config; the **data plane** processes individual packets/requests. Applied YAML does not guarantee the proxy is actively running that config.

### 1.2. Ambient Mesh, Sidecar, and Gateway Have Different Topologies

Istio sidecar mode usually places an Envoy in each injected Pod. Istio ambient mode can use **ztunnel for L4** and **waypoint proxies for L7** depending on workload/route. L7 retry/timeout/circuit-breaking policies require an appropriate **L7 enforcement component**; never claim a flow passing only through ztunnel has full Envoy sidecar HTTP/2/retry behavior.

Linkerd uses its own dataplane proxy and version/feature-specific retry/timeout/circuit-breaker configs; do not translate Istio `VirtualService`/`DestinationRule` directly to another mesh. During investigation, **identify mesh type, version, mode, and the actual receiving proxy**, rather than seeing an injection label and inferring the entire topology.

### 1.3. Service Discovery and Routing Precedes Timeouts

~~~text
Host/FQDN / URI / SNI
        |
    VirtualHost/Route
        |
      Cluster
        |
  Endpoints / load balancing
        |
   Pool / connect / mTLS
        |
      Request
        |
    Response
~~~

Distinguish:

- `No route`: no route/cluster matched; can return an error immediately with **no upstream attempt**.
- `No healthy upstream`: cluster has a route yet zero eligible endpoints.
- `Connect failure`: upstream endpoint exists yet TCP/TLS connection failed.
- `Request timeout`: an attempt was made yet did not complete within the corresponding deadline.
- `Overflow`: pool/circuit-breaker threshold reached; proxy rejects or queues/drops depending on limit.

Never conclude a circuit breaker tripped just because the client received HTTP 503: multiple mechanisms produce 503.

## 2. Diagnostic Vocabulary: One Request Involves Multiple Quantities

### 2.1. Definitions of Units

| Quantity | Meaning | Example |
| --- | --- | --- |
| **Logical request** | One request from the caller/user perspective | POST `/checkout` with request ID `abc-42` |
| **Downstream request** | One request received by a specific proxy from an upstream caller | Frontend sidecar receives 1 request |
| **Upstream attempt** | One proxy attempt to send a logical request upstream | Attempt 1 times out, attempt 2 succeeds |
| **TCP connection** | A transport connection to an endpoint/cluster | 1 TCP connection can carry many HTTP/2 streams |
| **HTTP/2 stream** | One request/response stream over an HTTP/2 connection | 20 concurrent streams on 1 TCP connection |
| **Pending request** | Request waiting for an available connection/execution slot | 10 requests queued in pool |
| **Active/in-flight request** | Request currently executing within proxy/app metric scope | 40 requests with active upstream attempts |
| **Retry** | Additional attempt after a retriable condition | Attempt 2 after upstream reset |
| **Hedge** | Parallel extra attempt before the first attempt finishes | Not equivalent to sequential retry; needs separate policy |
| **Outlier ejection** | Temporarily removing an endpoint from load balancing on health/error signals | Eject endpoint B for 30 s |
| **Circuit-breaker overflow** | Rejecting/limiting requests/connections exceeding pool/cluster thresholds | HTTP 503 with overflow flag in Envoy |

**Do not sum upstream retries and call them user requests.** One logical request can generate multiple upstream attempts recorded in access logs across different proxies. Meanwhile, a single TCP connection can be reused across thousands of requests.

### 2.2. Example of One Logical Request with Two Attempts

~~~text
T=0.000  Client ──logical request #abc42──► Frontend sidecar
T=0.005  Proxy → API endpoint A, attempt #1
T=0.805  Per-try timeout, attempt #1 cancelled/marked failed
T=0.830  Proxy → API endpoint B, attempt #2
T=1.070  Endpoint B returns 200
T=1.080  Proxy → Client: 200
~~~

In this example:

- The caller sees **1 logical request, HTTP 200, latency ~1.08 s**.
- The proxy sees **2 upstream attempts**, including one timeout.
- Endpoint A may have finished processing even though its response arrived too late; cancellation **does not guarantee** application/DB rollback.
- Endpoint B receives a second request; if the write method is not idempotent, this can cause **duplicate side effects**.

Therefore a dashboard watching only gateway HTTP 200 can **hide upstream errors** in earlier attempts. Observe final outcomes and per-attempt outcomes simultaneously.

### 2.3. Retries Do Not Always Open a New Connection

When a proxy retries to an endpoint/pool, it may use another TCP connection or **reuse an existing connection**, depending on protocol/pool/state. With HTTP/2, retries often open a new stream/attempt on an existing healthy connection. Thus:

> "Upstream attempts tripled" does not mean "TCP SYNs tripled".

Conversely, upstream connect failures can cause attempts to repeatedly open connections; measure `upstream_rq_*` and `upstream_cx_*`, sockets, and PCAPs separately.

## 3. Timeout Taxonomy: Name the Exact Timer and Hop

### 3.1. Timeout Taxonomy

| Category | Starts/counts | Scope and meaning |
| --- | --- | --- |
| **Connect timeout** | When establishing an upstream connection | Fails to complete TCP/TLS transport connect in time; exact workflow/metric depends on proxy |
| **Route/request timeout** | Across the proxy-coordinated request lifecycle | Budget to complete the request at that hop; Istio `VirtualService.http.timeout` typically governs HTTP routes |
| **Per-try timeout** | For each individual upstream attempt | Each attempt has its own cap, potentially triggering retries if policy/budget allow |
| **Stream idle timeout** | When a stream sees no activity for an interval | Distinct from total request deadline; critical for streaming/gRPC |
| **Connection idle timeout** | When a connection sits idle in the pool | Can close keepalive connections and force new connects; not an active-request timeout |
| **Application timeout** | Inside HTTP client/DB/SDK/app | Can be shorter or longer than mesh deadlines |
| **gRPC deadline** | Propagated by client/runtime via deadline metadata when applicable | Caller may cancel before mesh timeout; upstream can receive cancellation |
| **Gateway/LB timeout** | Between client–edge–mesh | Can terminate the request before sidecars finish |

Other timers include **max connection duration**, **request headers timeout**, **TCP idle timeout**, TLS handshake timeouts, **max stream duration**, or **per-route gRPC timeouts**. Never say "timeout" without specifying **the timer, start point, enforcing component, and threshold**.

### 3.2. Deadline Timeline: Total Budget Is Not Arbitrary Addition

~~~text
T0   Client sends request
|----- DNS / connect / mTLS, if needed -----|
|-------- Upstream attempt 1 ------------| timeout
                   | backoff |
                   |-------- Upstream attempt 2 -----| 200
Tend Client receives response

Client deadline:        1.0 s
Proxy route timeout:    2.0 s
Per-try timeout:        0.8 s
Backoff:                0.1 s
Backend app timeout:    3.0 s
~~~

If the **client deadline is only 1.0 s**, the proxy may finish retrying and log upstream success after the caller already cancelled; the client still returns a timeout. How deadlines are propagated/cancelled across the mesh and protocols varies by implementation—never assume all proxies automatically sync application deadlines.

Conversely, if the proxy route timeout is `0.9 s` while the client waits `4 s`, the proxy can return 504/timeout at 0.9 s even though the backend simply needed 1.1 s to respond.

### 3.3. Timeout Sizing Must Come from SLAs and Latency Distributions

Suppose a business p99 SLA is 1.5 s and the service has 3 sequential hops:

~~~text
Client → Gateway → Frontend → API → Database

Client overall deadline       1500 ms
Gateway/route budget          <=1500 ms, leaving room for network/serialization
Frontend upstream budget      <= remaining at call time
API DB/query timeout          <= remaining, leaving room for response return
~~~

There is no rule where "each hop gets 1.5 s so total is still 1.5 s". If each hop adds a full 1.5 s, the e2e deadline gets exceeded. Deadline propagation implementations vary; in practice allocate from **remaining budget** and reserve margin for jitter, queues, serialization, and TLS.

**Do not confuse p95/p99 latency with a timeout threshold.** Setting timeouts below normal tail latency converts normal variance into errors and retries, potentially triggering overload.

### 3.4. Connect Timeout Does Not Uniquely Identify an L3 Fault

A connect timeout can stem from:

- Missing route to endpoint, ACL/security group/SYN drop, or broken return path.
- Saturated endpoint SYN backlog, kernel/iptables drops, or proxy upstream network policies.
- Slow CNI/mesh mTLS/TLS handshake/tunnel setup depending on version/implementation.
- DNS/service discovery returning an unreachable endpoint.
- Connection pool queueing before connect, making user latency high even before `connectTimeout` itself fires.

Check logs for the **connect phase** and SYN/SYN-ACK/handshakes; do not blame "the router" from a single timeout flag.

### 3.5. Per-Try Timeout Differs from Route Timeout

Example:

~~~text
route timeout = 2500 ms
perTryTimeout = 800 ms
retry attempts configured = 2   (up to two additional retries after initial attempt,
                                  if retry conditions/budget allow)
~~~

Under this policy, theoretically up to **three upstream attempts** can occur, yet **there is no guarantee enough time remains for all three**: backoff, queueing, connect, headers, mesh overhead, and request deadline all consume time. Route timeout can cut off any attempt before all retries run.

Setting per-try timeout longer than route timeout usually makes the per-try budget **ineffective as a limiter**, because the route budget expires first. Check effective config, precedence, and zero/disabled timeout semantics in your exact version's docs rather than guessing.

### 3.6. Streaming/gRPC: Idle Is Not Total Duration

An active gRPC stream exchanging messages can outlive a default route timeout depending on protocol/mesh behavior and timeout config; an idle stream sending no data for an interval can hit **stream idle timeout** even when the overall e2e deadline is long. HTTP/2 ping/keepalive, gRPC deadlines, and Envoy stream-idle semantics **are not identical**.

When encountering `DEADLINE_EXCEEDED` or HTTP 504:

1. Determine whether it is a gRPC application deadline, proxy route timeout, per-try timeout, stream idle timeout, or upstream response timeout.
2. Record whether initial response headers/messages, streaming chunk activity, and trailers occurred.
3. Inspect client cancellation and service app logs.
4. Do not simply raise HTTP route timeouts to infinity to "fix" streaming.

## 4. Retries: Conditions, Scope, and Limits

### 4.1. Retries Are Not an Automatic Cure

Retries help on **transient failures**, when another healthy endpoint is available, or when a stale keepalive connection just closed. They cause harm when backends are overloaded or requests have non-idempotent side effects.

Conditions an HTTP proxy can retry on **depending on config and version** include:

- `connect-failure`, `refused-stream`, `reset`, `retriable-status-codes`.
- `5xx` or `gateway-error` per the specific policy definition.
- gRPC `UNAVAILABLE` or properly configured retry codes.
- Per-try timeout/attempt exhaustion, if policy allows retrying that type.
- Route matches, header conditions, retry budget/maxRetries, and idempotency/application semantics.

**Do not assume** all HTTP 500/503 or gRPC DEADLINE_EXCEEDED responses are retried. For instance, invalid credentials returning 401/403 are usually non-transient. DNS/route errors cannot be "fixed" by repeatedly retrying the same target.

### 4.2. Istio `retries.attempts` Is the Configured Retry Count

In an Istio `VirtualService` example:

~~~yaml
retries:
  attempts: 2
  perTryTimeout: 700ms
  retryOn: "connect-failure,refused-stream,gateway-error"
~~~

`attempts: 2` is normally interpreted as allowing **up to two retries in addition to the initial attempt**, when conditions and other limits allow—up to three upstream attempts per downstream request. Do not misread it as "two total attempts" under this API's semantics. Actual behavior still depends on effective Envoy config, request body replayability, route timeout, retry disable/budgets, and upstream state.

### 4.3. Safe Retries and Commit Ambiguity

| Operation | Should it auto-retry? | Caveats |
| --- | --- | --- |
| Idempotent/read-only GET | Possibly, if transient upstream error and deadline remains | Poorly implemented GETs can still mutate state; verify |
| Read-only HEAD/health | Possibly at bounded rate | Do not benchmark with unbounded requests |
| Truly idempotent PUT by resource ID | Possibly with identical payload/idempotency model | Versioning/concurrency, storage commits |
| POST creating orders/payments | High risk without deduplication | Idempotency keys, transaction state, duplicate side effects |
| gRPC unary "Read*" | Possibly if semantics are idempotent | gRPC status code alone does not prove safety |
| Bidirectional gRPC streaming | Usually hard to retry transparently after data flows | Stream replayability and sequence acknowledgment |
| Requests with unbufferable/unreplayable bodies | May fail to retry even when policy configures retries | Proxy buffering/limits |

**A timeout does not prove the first attempt failed to commit.** The backend may have written to the DB while the response timed out or reset. Retrying a POST without an idempotency key and server-side deduplication can create **two transactions** even though the caller saw one logical request.

### 4.4. Multi-Layer Retries Amplify Load

~~~text
Client SDK:           up to 2 attempts
Ingress gateway:      up to 3 attempts per request
Frontend sidecar:     up to 3 attempts per gateway attempt
API client library:   up to 2 attempts per sidecar attempt
---------------------------------------------------------------
Model worst case:     2 × 3 × 3 × 2 = 36 backend attempts
                      for 1 logical user action
~~~

The number 36 is a **conditional upper bound**, not guaranteed on every request: deadlines, retry conditions, policy caps, cancellations, and app behavior can cut it short. Still, it illustrates how each layer adding "just two small retries" causes **retry amplification**, exhausting CPU/DB connection pools and prolonging incidents.

Inspect **every layer that owns retries**: SDKs, browsers/clients, edge LBs/CDNs, gateways, sidecars/waypoints, app HTTP/gRPC clients, mesh policies, and database drivers—never read just one VirtualService.

### 4.5. Backoff, Jitter, and Retry Budgets

A sound policy generally includes:

- Retrying only failures **classified as transient**.
- Small **total attempt caps** bounded by end-to-end deadlines/budgets.
- **Exponential backoff with jitter** to prevent synchronized retry waves.
- Respecting `Retry-After`/server overload hints **when supported by the specific client/proxy and mandated by policy**.
- A **retry budget** or rate/percentage cap so retries never exceed a fraction of baseline load.
- Avoiding retries during upstream saturation, full queues, or totally unhealthy destinations.
- Idempotency keys and duplicate-side-effect protection on writes.

Default `backoff`/`jitter` mechanics and API fields vary across Envoy/Istio/Linkerd versions, so inspect **effective config** instead of asserting one universal formula.

### 4.6. Retries That Eventually Succeed Still Degrade Tail Latency

~~~text
Normal path:           120 ms -> HTTP 200
Retry path:         700 + 80 + 130 = 910 ms -> HTTP 200
Final 5xx rate:     near 0%
Upstream timeout:   15%
p99 latency:        spikes sharply
Backend CPU:        rises from repeated attempts
~~~

If dashboards watch only **downstream final success**, upstream failures stay hidden. Monitor request counts, upstream attempt counts, retry rates/successes, per-try timeouts/resets, p95/p99 latencies, and resource saturation together.

## 5. Connection and HTTP Request Limits: Not One Single Parameter

### 5.1. Connection Pools and HTTP/2 Multiplexing

~~~text
Envoy upstream cluster "outbound|8080||api..."
             |
   2 TCP connections (example)
             |
  ┌──────────┴──────────┐
  │                     │
TCP conn #1          TCP conn #2
  │                     │
20 HTTP/2 streams   15 HTTP/2 streams
  │                     │
Requests in flight: 35
~~~

**35 requests do not mean 35 TCP connections.** With HTTP/2, many streams share a TCP connection, bounded by peer `MAX_CONCURRENT_STREAMS`, pool thresholds, and implementation. With HTTP/1.1 keepalive, request concurrency and connection reuse behave differently. Istio/Envoy limits like `maxConnections`, `http2MaxRequests`, `http1MaxPendingRequests`, and `maxRetries` **are not aliases for the same counter**.

### 5.2. Common Limit Categories

| Limit/concept | Practical meaning to verify |
| --- | --- |
| **Max connections** | Number of upstream TCP connections the pool/cluster is allowed to open per config |
| **Max pending requests** | Requests waiting for an upstream connection/execution slot |
| **Max active requests** | Requests/streams currently executing upstream, including HTTP/2 |
| **Max concurrent retries** | Retries executing simultaneously; distinct from per-request retry count |
| **Max requests per connection** | Requests carried on one connection before draining/closing per policy |
| **Idle timeout** | Closes idle connections/requests/streams depending on type |
| **Max connection duration** | Connection age cap; can trigger reconnect/GOAWAY depending on protocol |
| **Backend concurrency limit** | App/worker thread/DB pool cap, possibly outside the proxy |
| **HTTP/2 peer stream limit** | Stream cap advertised via peer SETTINGS, possibly lower than expected pool config |

**A limit only makes sense within its enforcement scope**: cluster vs. host/priority, listener, upstream endpoint, connection pool instance, proxy instance, per Pod. Setting `maxConnections=100` in a DestinationRule **does not mean** the whole mesh has exactly 100 total connections; know how Envoy creates clusters/pools and how many proxy instances exist. Across 50 sidecars, the aggregate is far higher than on a single proxy.

### 5.3. Pending Queues Are Not Free

When requests arrive faster than upstream can finish:

~~~text
Downstream requests arrive: 200 rps
Backend can finish:         120 rps
                    |
     active slots / upstream connections full
                    |
       pending queue grows
                    |
         queue delay + memory rise
                    |
    pending limit overflow / timeout / 503
~~~

Increasing pending queue limits only **turns overflow errors into latency/timeouts** unless backend throughput increases. Longer queues cause downstream deadlines to expire, callers retry, and arrival rates climb further—the classic **retry storm + queue collapse** pattern.

### 5.4. HTTP/2 Can Bottleneck on Streams Even with Spare TCP Slots

An upstream HTTP/2 connection is active while peer `MAX_CONCURRENT_STREAMS` is low and request rate is high. Sometimes more connections/pools/endpoint capacity is needed, yet raising `maxConnections` does not guarantee Envoy will open more connections as expected: pool routing/HTTP2 behavior and scheduling decide.

Measure **active upstream connections, active requests, pending requests, queue time, HTTP2 flow control, and per-endpoint load** rather than seeing few TCP connections in `netstat` and concluding "the connection pool is capped".

### 5.5. Max Requests Per Connection Differs from Max Active Requests

`maxRequestsPerConnection` limits total requests served over a connection's lifetime; hitting it triggers drain/reconnect, raising churn, TLS handshake CPU/TIME_WAIT, and latency. `http2MaxRequests`/active request breakers limit **concurrency**; low connection counts do not mean max requests per connection is too low.

If you observe frequent connection opens/reconnects without a pending queue, inspect keepalive/idle/max duration/maxRequestsPerConnection before raising `maxConnections`.

## 6. Circuit Breakers: At Least Two Distinct Mechanism Groups

### 6.1. Upstream Resource-Limit Circuit Breaking

In Envoy/Istio, `connectionPool` usually maps to **circuit-breaker thresholds** protecting pools/clusters:

~~~text
New attempt arrives
       |
       v
Has capacity to establish/use upstream connection?
       |
     Yes -> send / queue within limit
       |
      No -> pending limit / active request / connection overflow
                 |
                 v
            local failure (often 503)
~~~

Metrics/flags like `upstream_cx_overflow` or `upstream_rq_pending_overflow` support an overflow hypothesis. They **do not prove by themselves** the backend process is broken; the proxy may be rejecting because thresholds were reached or the backend is too slow to free slots.

### 6.2. Outlier Detection: Temporarily Ejecting Failing Endpoints

Another mechanism is **outlier detection**: the proxy tracks consecutive errors or error rates per upstream endpoint and **ejects the endpoint** from load balancing for an interval, subject to minimum host counts and ejection caps.

~~~text
API endpoints:
 A: healthy
 B: repeated 5xx / connect failures
 C: healthy

Outlier detector -> eject B temporarily
Load balancer    -> select A, C
After ejection interval/probe conditions -> B may rejoin
~~~

Do not equate outlier detection with "circuit breaker open" in the connection/pending-counter sense. **One proxy ejecting endpoint B does not mean Kubernetes deleted Pod B or removed it from Service Endpoints**; multiple Envoy proxies maintain independent observations. A gateway may eject B while another sidecar keeps sending to B if proxies observe different states.

### 6.3. Health Checks and Outlier Detection Are Two Separate Sources

- **Kubernetes readiness** controls whether a Pod appears in EndpointSlice/Service discovery per the control plane.
- **Envoy active health checks** (if configured and supported) proactively probe upstreams depending on the mesh.
- **Envoy outlier detection** normally relies on live traffic outcomes (passive health).
- **Application health status** can differ from network connectivity/TLS behavior.

A Pod showing `Ready=True` while Envoy ejects it for upstream 5xx is not contradictory: readiness and passive health track different signals. Conversely, if all endpoints are ejected or none are healthy, the proxy may return `no healthy upstream`; inspect cluster health/ejection state rather than simply adding retries.

### 6.4. Min Hosts, Ejection Percentage, and Panic/Healthy Mode

Outlier detection typically includes guardrails such as interval, consecutive error thresholds, minimum hosts, base ejection time, max ejection percentage, and availability-protection logic. Field meanings and defaults vary by Envoy/Istio version.

For instance, if a cluster has only two endpoints, aggressive ejection can cut capacity sharply or leave zero healthy upstreams. Still, do not assume "exactly 50% always gets ejected" when `maxEjectionPercent: 50` is set: detection conditions, thresholds, health status, runtime overrides, and load balancing also play a role.

### 6.5. Circuit-Breaker Overflow Does Not Automatically Reduce Real Load

Early rejection by one proxy can protect a backend; yet if callers retry through other proxies or LBs route to remaining endpoints, total load still rises. Measure **aggregate attempts and concurrency across all proxies/endpoints**, not just falling traffic on one overflowing proxy.

### 6.6. Signals to Separate

| Signal | Prioritized branch |
| --- | --- |
| `pending_overflow` rises as backend latency grows | Pool queue limit, upstream saturation, retry amplification |
| `cx_overflow` rises | Connection pool capacity, connection churn/establishment |
| `max_retries`/retry overflow | Proxy concurrent retry budget/threshold; not per-request retry count |
| `outlier_detection.ejections_active` rises | Endpoints currently ejected on that proxy |
| `no healthy upstream` / no-healthy-endpoints flag | Endpoint health/discovery/outlier/routing |
| `upstream_cx_connect_fail` rises | TCP/mTLS/route/listener/firewall or overloaded upstream |
| HTTP 503 from **backend app** | Application overloaded/maintenance/erroring, not necessarily proxy breaker |
| HTTP 504 from **gateway/proxy** | Timeout at a hop; identify which timer and upstream request phase |

**Metric and flag names are common examples**, not guaranteed contracts across every Envoy/Istio distribution/version. Verify via metadata, `/stats`, docs, and actual access-log fields of the proxy handling requests.

## 7. Comparing VirtualService, DestinationRule, and Effective Config

### 7.1. Declarative Config Is Only the Starting Point

In Istio sidecars/waypoints/gateways handling HTTP, policies typically live in:

- **VirtualService**: matches hostname/path/headers, picks routes, HTTP timeouts, and retries.
- **DestinationRule**: configures destination behaviors like connection pools, outlier detection, subsets, load balancing, and TLS.
- **Gateway/mesh config/Sidecar scope**: defines listeners, host visibility, and where policies apply.
- **Proxy runtime**: Envoy receives config from the control plane (e.g. via xDS) and enforces per request.

A YAML object accepted by the API server **does not prove** the outbound proxy uses that route; the policy may not match host/port/path, live in another namespace, have restricted visibility, or not yet be received/ACKed by the proxy. A DestinationRule for `api.shop.svc.cluster.local` may apply at caller-side outbound proxies in sidecar mode; never assume inbound proxies apply the same pool thresholds.

### 7.2. Illustrative VirtualService for Timeouts and Retries

YAML for **lesson illustration only**; do not apply directly to production:

~~~yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: api-route
  namespace: shop
spec:
  hosts:
    - api.shop.svc.cluster.local
  http:
    - match:
        - uri:
            prefix: /v1/
      route:
        - destination:
            host: api.shop.svc.cluster.local
            port:
              number: 8080
      timeout: 3s
      retries:
        attempts: 2
        perTryTimeout: 800ms
        retryOn: "gateway-error,connect-failure,refused-stream"
~~~

How to read it **if live requests actually match the route**:

1. Matches host `api.shop.svc.cluster.local` and URI `/v1/...`.
2. Proxy selects the upstream cluster/service on port 8080.
3. `timeout: 3s` is the route-level request timeout budget in that Istio/Envoy context.
4. `attempts: 2` usually allows **up to two retries beyond the initial attempt**, not "two total attempts".
5. `perTryTimeout: 800ms` caps one upstream attempt, yet total attempts can still be cut short by route deadline, connect/pending delay, cancellation, retry budget, and policy.
6. `retryOn` retries only listed conditions; application-returned HTTP 500 **does not automatically** retry unless covered by the route's conditions.

Do not use this config to assume requests to another route `/checkout` also have a 3s timeout. VirtualServices have multiple rules, route ordering, gateways, host aliases, subsets, and header/URI matches; read the **effective match**.

### 7.3. Illustrative DestinationRule for Pools/Circuit Breakers/Outliers

~~~yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: api-traffic
  namespace: shop
spec:
  host: api.shop.svc.cluster.local
  trafficPolicy:
    connectionPool:
      tcp:
        connectTimeout: 500ms
        maxConnections: 100
      http:
        http1MaxPendingRequests: 100
        http2MaxRequests: 500
        maxRequestsPerConnection: 1000
        maxRetries: 50
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
~~~

**Numbers are hypothetical, not production recommendations.** Interpretation:

- `connectTimeout` covers upstream connection establishment, not route timeout.
- `maxConnections` relates to allowed upstream connections within the proxy/pool scope; not 100 connections cluster-wide.
- `http1MaxPendingRequests` caps pending requests; verify how it applies to pools/protocols in Envoy config.
- `http2MaxRequests` caps active requests per generated mapping/semantics; "http2" in the field name does not exempt HTTP/1.1 traffic.
- `maxRequestsPerConnection` caps requests over a connection's lifetime, potentially triggering drain/reconnect.
- `maxRetries` caps **outstanding/concurrent retries** in the pool/cluster, not retries per logical request.
- `consecutive5xxErrors`, `interval`, `baseEjectionTime`, and `maxEjectionPercent` govern health-based detection and temporary endpoint ejection.

Defaults, scopes, Envoy mappings, deprecated fields, and support apply only when checked against the actual Istio/Envoy version. **Setting maxConnections=100 does not mean 100 concurrent HTTP/2 requests**, because HTTP/2 multiplexing and active-request limits behave differently.

### 7.4. One Policy Does Not Affect Every Proxy Identically

Suppose there are 40 frontend Pods, each with an outbound proxy pool to the API. `maxConnections=100` does not cap the API at **100 connections cluster-wide**; multiple proxy instances/pools aggregate far higher load. Gateways also maintain their own pools/routes. Measure actual backend capacity, sidecar counts, cluster/endpoint distribution, and metric scopes.

In Istio ambient, L4 traffic through ztunnel without an L7 waypoint will not get the same HTTP routing/retry behavior as a sidecar Envoy. In Linkerd, policy APIs and timeout/retry semantics differ; never copy VirtualService/DestinationRule verbatim.

## 8. Comparing Declared Config Against Live Running Proxies

### 8.1. Identify the Right Proxy, Workload, and Endpoints

Read-only Kubernetes API commands below apply when permissions and names match:

~~~bash
kubectl config current-context
kubectl get pods,svc -n shop -o wide
kubectl get endpointslices -n shop
kubectl get virtualservice,destinationrule -n shop
kubectl get virtualservice -A
kubectl get destinationrule -A
~~~

`-A` can reveal cluster-wide metadata; use only when scope/RBAC allow. Verify whether `frontend` Pods actually have sidecars or run ambient, proxy revision, service host/targetPort, EndpointSlices/Ready conditions, Gateway and Sidecar scopes, and mTLS mode. A Ready EndpointSlice does not prove backend DBs or HTTP handlers are healthy.

Read the exact resource once names are verified:

~~~bash
kubectl get virtualservice api-route -n shop -o yaml
kubectl get destinationrule api-traffic -n shop -o yaml
kubectl describe pod frontend-abc-example -n shop
~~~

This reflects **desired API config** at read time. It may differ from Git files if GitOps/Helm/controllers applied a newer version or proxies have not yet synced.

### 8.2. Reading Effective Envoy Config When Supported by Istio

With a version-compatible `istioctl` and read permissions:

~~~bash
istioctl proxy-status
istioctl proxy-config listeners frontend-abc-example -n shop
istioctl proxy-config routes frontend-abc-example -n shop
istioctl proxy-config clusters frontend-abc-example -n shop
istioctl proxy-config endpoints frontend-abc-example -n shop
~~~

Syntax/filters and output vary by Istio version. Focus on:

1. Actual listener receiving the flow: IP/port/TLS/HTTP protocol.
2. VirtualHost/Route matching hostname, path, headers, and route context.
3. Effective route request timeout, retries, perTryTimeout, and retryOn.
4. Upstream cluster, connectionPool/circuit-breaker thresholds, and transport socket.
5. Endpoint list, health status, and outlier ejection state.
6. Proxy revision, control-plane sync, and any warnings/rejections/warming.

`proxy-status SYNCED` means synced per the tool's reporting mechanism—**it does not prove the route matched a given request** or that upstreams are truly healthy. If tooling/RBAC is insufficient, note "effective config unverified" rather than requesting cluster-admin, opening admin ports, or modifying workloads.

### 8.3. Finding the Overriding Timer

A request has a 900ms client deadline, 1s gateway route timeout, 3s frontend proxy route timeout, and 4s backend app timeout. The client may give up at 900ms even though the proxy correctly received its 3s config. To see which timer won, align timestamps and failure reporters.

Override/scope sources include: Gateways, VirtualServices in other namespaces/gateways, service aliases/FQDNs, port-level DestinationRules, EnvoyFilters, mesh defaults, app HTTP clients/SDKs, and CDNs/ingress controllers in front of Istio. Never raise a timeout in a similarly named resource unless **you proved it is the effective route**.

## 9. Logs, Response Flags, and Metrics to Pinpoint the Failing Layer

### 9.1. A Log Line Needs More Than Just an HTTP Code

Illustrative record showing useful fields; not verbatim Envoy output:

~~~text
ts=2026-12-08T10:20:31.230+07:00
request_id=req-42
reporter=frontend-outbound-proxy
route=api-v1
upstream_cluster=outbound|8080||api.shop.svc.cluster.local
upstream_endpoint=10.244.8.19:8080
response_code=503
response_flags=UO
response_code_details=overflow-related
duration_ms=81
attempts_observed=2
~~~

An Envoy instance will not necessarily log `attempts_observed` or `response_code_details` if the log format is unsupported/unconfigured. Do not trust request IDs from the public Internet unless normalized at the trust boundary.

### 9.2. Response Flags Guide Investigation, They Do Not Prove Root Cause Alone

| Common Envoy flag | Preliminary reading | Must cross-check |
| --- | --- | --- |
| `UO` | Upstream overflow | Pool limits/pending/active/connection breaker metrics |
| `UH` | No healthy upstream | EDS/health/outlier endpoints |
| `UF` | Upstream connection failure | TCP SYN/SYN-ACK/TLS/mTLS, listener, route |
| `UT` | Upstream request timeout | Route/per-try/client deadlines, timeline |
| `URX` | Upstream retry limit exceeded | Retry policy/attempts/max concurrent retries |
| `NR` | No route | Listener, SNI, VirtualHost, route matching |
| `DC` | Downstream connection termination | Client cancellation/edge/proxy transport |
| `UC` | Upstream connection termination | Backend reset/close, stale pool, idle timers |

Flags, response code details, and messages vary across Envoy versions; inspect the **actual cluster/route, timestamps, status, and flags** rather than treating one flag as the final answer.

### 9.3. Metric Groups to Measure Concurrently

| Group | Example Envoy/Istio metrics | Meaning |
| --- | --- | --- |
| User-facing HTTP | `istio_requests_total`, duration histogram, HTTP status | Downstream final outcome at chosen reporter |
| Upstream attempts | `upstream_rq_total`, `upstream_rq_5xx` | Requests/responses at cluster; may include retries |
| Retry | `upstream_rq_retry`, `upstream_rq_retry_success`, `upstream_rq_retry_overflow` | Extra attempts/budget |
| Timeout | `upstream_rq_timeout` and response flags/details | Timeouts on upstream route/cluster |
| Connections | `upstream_cx_active`, `upstream_cx_connect_fail`, `upstream_cx_overflow` | Pool and connect behavior |
| Pending queue | `upstream_rq_pending_active`, `upstream_rq_pending_overflow` | Pending queue depth/overflow |
| Active requests | `upstream_rq_active` and HTTP2 stats | Concurrency/streams |
| Outlier | `outlier_detection.ejections_active`, `outlier_detection.ejections_total` | Active/cumulative endpoint ejections |
| Backend app | CPU/GC, worker queue, DB pool, app errors | Capacity causes downstream of the proxy |

Envoy stats usually **carry cluster prefixes** and may be hidden/filtered by default stats filters. Labels/duration units in Istio telemetry change by version; never write Prometheus queries assuming metric names exist before checking live exporters.

### 9.4. Counting the Right Denominator

In a mesh with `reporter=source` and `reporter=destination` (depending on telemetry), multiple proxies can record **the same logical request**. Never blindly add metrics from both reporters and call that total user requests.

Distinguish:

- Downstream requests/response codes at ingress.
- Service calls from the caller app.
- Upstream attempts + retries at the outbound proxy.
- Requests actually entering inbound proxy/backend app.
- TCP connections/pending/active streams (not user request counts).

If the gateway returns final 200 while upstream attempts show 5xx, **edge success does not rule out upstream instability**. Inspect retry rate/success, attempt counts, and p99 latency.

### 9.5. Counters Must Be Computed by Delta and Checked for Restarts

~~~text
10:20:00 upstream_rq_retry = 4000
10:21:00 upstream_rq_retry = 4720
delta = 720 retries/min in the same proxy/cluster counter
~~~

Take deltas or rates over the same window and labels; proxy restarts/counter resets drop values. `ejections_total` incrementing last week does not show whether endpoints are ejected now; check `ejections_active` and events at the exact time.

### 9.6. Traces/Attempt-Numbers May Be Incomplete

~~~text
Trace logical request r-742 (user view ~1.18s)
   Ingress gateway
     Frontend app
       Outbound proxy
         attempt 1 -> API-A (~800ms timeout)
         backoff (~50ms)
         attempt 2 -> API-B (~300ms HTTP 200)
~~~

Not every tracing pipeline creates a **separate span per retry**; sampling, span suppression, and header propagation can hide attempts. Headers like `x-envoy-attempt-count` help only where configured and across trusted boundaries; do not assume they are always present or capture SDK/CDN retries.

## 10. Capacity Math: Offered Load, Concurrency, and Queues

### 10.1. Little's Law for Estimation

When a system is relatively stable:

\[
L \approx \lambda W
\]

Where `L` is average in-flight requests in a scope, `\lambda` is completed throughput in req/s, and `W` is average time per scope. If a backend serves 200 req/s at 0.4 s mean, concurrency is ~80. If mean rises to 1.5 s, concurrency rises to ~300 at the same completed throughput.

**Do not compare 300 HTTP requests against 100 TCP connections** and assume the pool definitely overflowed: HTTP/2 multiplexing, active request limits, and pending slots differ from connection counts. Also never substitute averages for p99/bursts and queue pressure.

### 10.2. Retries Increase Real Load

~~~text
Logical user traffic:       400 req/s
Assume 20% retry once:       80 extra attempts/s
Upstream offered traffic:   480 attempts/s
Amplification:              1.2x
~~~

Under overload, retry probability grows with saturation, creating a feedback loop: slow → timeout → retry → higher load/queues → slower. When multiple layers retry, the upper bound multiplies by attempts per layer, though deadlines/conditions/budgets usually reduce the realized factor.

### 10.3. Queues Do Not Create New Backend Capacity

~~~text
Requests arriving:  200/s
Backend completion: 120/s
     |
Active slots maxed
     |
Pending requests increase
     |
Pending overflow / deadline expiry / 503
     |
Caller retries -> even more offered traffic
~~~

Increasing the pending queue can temporarily lower `UO` yet raises p99 latency and caller timeouts. Raising maxConnections can just move the bottleneck from Envoy to the backend accept queue/DB pool. Tune only after measuring **upstream service time, worker counts, pending wait, accepted RPS, CPU/DB capacity, and downstream SLAs**.

### 10.4. Scope: Per-Proxy vs. Cluster-Wide

If 8 frontend sidecars each have `maxConnections:100`, that does not cap the API at 100 connections cluster-wide. Pool counts, endpoint selection, mTLS connection reuse, and HTTP/2 multiplexing all affect totals. Conversely, if a backend only has 40 workers, raising proxy max active requests to 500 **does not increase** backend throughput.

## 11. Distinguishing HTTP 429, 502, 503, 504, and gRPC Errors by Hop

### 11.1. Same Status, Multiple Origins

| Symptom | Possible origins | Diagnostic questions |
| --- | --- | --- |
| HTTP 429 | App rate limiter, gateway rate-limit service, proxy overload policy | Who emitted 429, which quota, request ID/Retry-After? |
| HTTP 502 | Gateway got invalid upstream response, upstream reset/TLS/protocol error | Which upstream cluster, did TCP/TLS complete? |
| HTTP 503 | App temporarily unavailable, no healthy upstream, connection/pending overflow, proxy local reply | `UO`/`UH` flag present or app access log 503? |
| HTTP 504 | Route/edge/gateway timed out waiting for upstream | Which timer expired first? Any per-try retries? |
| TCP reset/refused | No listener, firewall REJECT, stale connection, upstream process restart | Where did SYN/ACK/RST come from, `UF`/`UC` flag? |
| gRPC `UNAVAILABLE` | Endpoint/proxy/app/HTTP2 transport error | `grpc-status`, HTTP2 reset, proxy local reply |
| gRPC `DEADLINE_EXCEEDED` | Client/mesh/app deadline | Who set the deadline, how far did cancel propagate? |
| gRPC `RESOURCE_EXHAUSTED` | App/queue/rate/quota or proxy mapping | Limit in app, mesh, or gateway? |

Never look at an HTTP code alone and say "the breaker opened". An app returning 503 through a proxy is still 503; when the proxy itself generates 503 due to upstream overflow, proxy access logs carry distinct flags/details.

### 11.2. Final Status Differs from Upstream Attempts

~~~text
Gateway downstream:
  1 client request
  final HTTP 200 (after 1.08s)

Gateway/upstream:
  attempt #1 -> API-A: HTTP 503
  attempt #2 -> API-B: HTTP 200

Backend app logs:
  API-A logged 1 error 503
  API-B logged 1 success 200
~~~

On a gateway dashboard tracking downstream requests, error rate can look near 0%. On upstream attempts, 5xx is 50% in this example. Compare counters sharing the **same denominator**. Retries can hide errors while inflating p99, adding load, and increasing duplicate-write risk.

### 11.3. Response Source Is an Essential Field

Record one of: `proxy-local`, `backend-app`, `upstream-proxy`, `gateway`, or `unknown`. How to determine:

1. Proxy log `response_flags`, `response_code_details` (if present), and upstream cluster/endpoint.
2. Did the backend app receive the matching logical request/attempt?
3. Are upstream status/headers/trailers present?
4. Do trace spans on gateway and outbound proxy correspond?
5. Might the status originate upstream yet get mapped/overridden by a gateway filter?

If response origin cannot be proven, report `response_source=unknown`. Do not blame every ingress 504 on a "too slow" backend if the gateway route timeout is too short.

### 11.4. Deadlines and gRPC Trailers

With gRPC, wire HTTP status does not always reflect the business RPC status: an HTTP/2 response can carry `grpc-status` in trailers. A client can get `DEADLINE_EXCEEDED` from its own deadline while the proxy logs a downstream cancel. Inspect:

- HTTP/2 connection/stream state, reset reasons, `grpc-status`.
- `grpc-timeout` metadata if present and SDK behavior; not all clients emit identical formats.
- Envoy route/per-try timeouts and stream idle timers.
- App server method handling and cancellation/DB side effects.
- Whether the app gRPC SDK already retried independently of mesh retries.

A passing `curl GET /health` does not represent gRPC unary/streaming calls using different paths/mTLS/authorities.

## 12. Tracing One Request ID Across Gateway, Sidecar, and App

### 12.1. Conditional Timeline

Example:

~~~text
10:20:00.000  Caller: request r-742, deadline 1500ms
10:20:00.010  Gateway: receives request /v1/orders
10:20:00.018  Frontend outbound: routes to API:8080
10:20:00.020  API-A attempt 1 begins
10:20:00.820  Proxy per-try timeout on API-A
10:20:00.870  Backoff completes, retries API-B
10:20:01.170  API-B returns 200
10:20:01.180  Gateway returns 200, total 1180ms
~~~

When reading logs, separate:

- Did the caller send the request once, or did the SDK retry beforehand?
- How many upstream attempts did the outbound proxy make, and to which endpoint IPs?
- Did Backend A finish processing/committing after T=820ms?
- Does the gateway/ingress have a different route timeout than the frontend sidecar?
- Which route applies the retries/perTryTimeout? Is there retry budget/overflow?
- Did the caller cancel before the final response came back?

A backend can finish at 1.6 s while the client deadline expires at 1.5 s: backend logs show 200, caller gets a timeout. Do not call backend 200 proof of end-to-end success.

### 12.2. Clocks, Trace Spans, and Sampling

Proxy Pods/nodes can have different clocks/offsets. Record ISO timestamps with timezones, NTP sync, and per-process durations rather than subtracting two unsynchronized wall clocks. Trace sampling can miss retries; proxies may log one downstream record without per-attempt spans. If attempt-level evidence is needed, inspect attempt counters/Envoy debug stats **with bounded permissions and duration** rather than assuming standard logs suffice.

### 12.3. Idempotency and Cancellation in Postmortems

If retrying an order-creation POST:

~~~text
Request key: order-20261208-42
Attempt #1: DB commit finishes yet response times out
Attempt #2: another backend also receives request
Caller: final response succeeds
~~~

Without a server-side **idempotency key/transaction deduplication**, one logical user action can create 2 orders. Sidecar retries do not magically make POST idempotent. Product/DB teams must check commit histories, unique constraints, and event deduplication; ops cannot just raise perTryTimeout and claim duplicate-write risk is solved.

## 13. Safe Testing from the Exact Workload

### 13.1. Minimally Invasive Observation Order

1. Read existing metrics/logs at gateway/outbound proxy/app.
2. Read policies and effective proxy config.
3. Run **one read-only request** against an authorized test endpoint, if reproduction is truly needed.
4. Compare request IDs and timings across hops.
5. If TCP/TLS failure is suspected, inspect sockets/captures with approval; never flood traffic to force a breaker open.

**Do not inject faults, disable sidecars, crank up retries, or send high load to production payment/checkout** just to "watch the circuit breaker open".

### 13.2. Curl from a Pod in the Same Context (When Authorized)

Assuming the Pod has `curl` and the app container is `frontend`:

~~~bash
kubectl exec -n shop frontend-abc-example -c frontend -- curl -sS \
  --connect-timeout 3 --max-time 5 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://api.shop.svc.cluster.local:8080/v1/health'
~~~

- `-o /dev/null` discards the body locally yet still sends the request/load to the server.
- `time_connect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from the start of transfer**, not isolated stage durations.
- `http=000` means curl received no valid HTTP response, not an HTTP status 000 returned by the server.
- A `curl` request differs from the app's SDK in methods/headers/auth, connection pools, and proxy config; **this result is a control check, not guaranteed production simulation**.
- `kubectl exec` spawns a new process in the container; distroless images may lack curl. Never install tools or restart Pods yourself.

### 13.3. DNS vs. TCP vs. HTTP Checks

~~~bash
# If Pod has getent:
kubectl exec -n shop frontend-abc-example -c frontend -- \
  getent hosts api.shop.svc.cluster.local
~~~

DNS passing does not prove endpoint/port connectivity. In strict mTLS mode, direct TCP/TLS to an out-of-mesh PodIP may fail **per security policy**, not proving the mesh path is broken. Measure along the same ingress/egress interception path and service port used by the workload.

### 13.4. grpcurl and Streaming

If `grpcurl` exists in an authorized environment, call only authorized read-only methods with the right authority, TLS/mTLS, token policy, and deadline. Read `grpc-status`/trailers, method/service name, and HTTP/2 errors. Do not run heavy reflection/streaming if disallowed. A gRPC stream waiting for data can hit stream idle timers different from unary request timeouts.

### 13.5. Do Not Confuse Host vs. Pod Proxy Context

With Istio sidecars, `kubectl exec -c frontend -- curl` from inside the Pod gets intercepted and routed through the outbound proxy (when configured). Running `curl` on a node host, a `hostNetwork` Pod, or an uninjected Pod can **bypass** that behavior. If host curl PASSES while the app Pod FAILS, prioritize routing/policy/proxy/context rather than immediately declaring the backend broken.

## 14. Read-Only Kubernetes/Istio Command Set

### 14.1. Inspecting Request Scope and Policies

~~~bash
kubectl config current-context
kubectl get pods,svc -n shop -o wide
kubectl get endpointslices -n shop
kubectl get virtualservice,destinationrule -n shop
kubectl get virtualservice api-route -n shop -o yaml
kubectl get destinationrule api-traffic -n shop -o yaml
~~~

Resource names are hypothetical. `-o yaml` can expose sensitive metadata/topology. For failing client and backend Pods:

~~~bash
kubectl describe pod frontend-abc-example -n shop
kubectl describe pod api-abc-example -n shop
~~~

Look for `istio-proxy` containers in sidecar mode, labels/subsets, app readiness, backend endpoints, status/restarts, mTLS certificate/rotation events, and service port configs. In ambient mode, inspect ztunnel/waypoint associations with appropriate operational tools.

### 14.2. With Authorized, Version-Compatible istioctl

~~~bash
istioctl proxy-status
istioctl proxy-config routes frontend-abc-example -n shop
istioctl proxy-config clusters frontend-abc-example -n shop
istioctl proxy-config endpoints frontend-abc-example -n shop
istioctl proxy-config listeners frontend-abc-example -n shop
~~~

Outputs can be large or vary by version; filter to the exact host/route/cluster. `SYNCED` status does not prove timeout/retry policies matched a specific request. Compare effective route timeout/retries, cluster breaker thresholds, endpoint health, and proxy revision.

### 14.3. When Envoy Metrics/Admin Inspection Is Needed

Envoy exposes a stats admin interface, yet **do not expose admin ports or port-forward externally without approval**. Prefer RBAC-controlled Prometheus/Grafana/structured proxy access logs. If asking a mesh operator to query stats, request only the relevant metric groups:

~~~text
upstream_rq_retry / upstream_rq_timeout
upstream_rq_pending_active / upstream_rq_pending_overflow
upstream_rq_active
upstream_cx_active / upstream_cx_connect_fail / upstream_cx_overflow
outlier_detection.ejections_active / ejections_total
response_flags and response_code_details per route/cluster
~~~

Do not assume every field exists in every version. Missing metrics can be due to stats filters/scrape config; record `not observed`, never `zero`.

### 14.4. When Suspecting Upstream Transport Rather Than a Breaker

Only when `UF`/resets/connection failures are evidenced:

- DNS/EDS and Pod/EndpointSlice IP:port.
- TCP SYN/SYN-ACK/RST from the exact source Pod/proxy to the exact endpoint.
- CNI NetworkPolicy, host firewalls, mTLS/SDS trust.
- Socket backlogs, accept queues, CPU/GC, stale keepalive connections.
- HTTP/2 GOAWAY/RST_STREAM and max concurrent streams.

If `UO`/pending overflow clearly spikes while TCP connect succeeds and app worker queues grow long, investigate capacity/pools/budgets first; altering DNS/routes/MTU without evidence creates unnecessary churn.

## 15. Complete 12-Step Diagnostic Workflow

1. **Define the request**: caller, FQDN/route/path, method, request ID, deadline, Pod, and timestamp.
2. **Map hops**: gateway, app, outbound proxy, inbound proxy, upstream app, DB, and ambient/waypoint if present.
3. **Record caller outcome**: final HTTP/gRPC status, duration, and client cancellation.
4. **Verify effective routing**: VirtualService/DestinationRule/Gateway, xDS listeners/routes/clusters/endpoints on the exact proxy.
5. **Tabulate timers**: client overall, gateway, route, perTry, connect, idle/stream, app/DB.
6. **Count attempts**: actual retries, SDK/gateway/sidecar retries, request replayability, and backoff.
7. **Read pools**: TCP connections, active HTTP requests/streams, pending queues, and max concurrent retries.
8. **Read breakers/outliers**: overflow counters, endpoint ejections, healthy endpoints, readiness/EDS.
9. **Read backend capacity**: per-core CPU, cgroup throttling, worker queues, DB pools, GC, app errors.
10. **Single-variable controls**: same route/endpoint from another Pod/node/proxy, or an approved canary.
11. **Correlate logs/traces/PCAPs**: request ID, attempts, upstream endpoints, response flags/details, and TCP state at matching timestamps.
12. **Propose narrow change and verify**: owner/approval/rollback, re-measure final success, retry amplification, queues, p99, ejections, and backend load.

Reports must separate **observed / hypothesis / not proven**. Without effective proxy config or attempt-level telemetry, never claim "it retried twice" solely because YAML says `attempts:2`.

## 16. Scenario A — Per-Try Timeout Masks Upstream Errors While Final Response Is 200

**Hypothetical context:**

~~~text
User deadline:             2500 ms
Gateway route timeout:     2200 ms
Outbound proxy route:      2000 ms
Per-try timeout:            600 ms
Retry budget:             up to 2 retries beyond initial
API-A latency:              900 ms
API-B latency:              120 ms
~~~

**Observation:** User gets HTTP 200 after ~800–900 ms; backend API-A logs the request arriving yet responds late; proxy retry count rises.

**Workflow:**

1. Verify the 600ms timer **on the effective outbound route**.
2. Check whether the 2000ms route timeout still had sufficient budget after attempt #1 and backoff.
3. Trace/log attempt #1 timing out on API-A and attempt #2 succeeding on API-B.
4. Read API-A app/DB logs: did attempt #1 process/commit after T=600ms?
5. Compare downstream p99, upstream attempt errors, retry rate, and total API load.

**Conclusion:** Final HTTP 200 does not mean the initial attempt succeeded. Per-try timeouts can **mask tail latency** via retries while raising load; writes carry duplicate risk. Do not increase retries right away; investigate the cause of tail latency and idempotency.

## 17. Scenario B — Client Deadline Expires Before Mesh Timeout

**Context:** gRPC client sets a 1s deadline; frontend sidecar route timeout is 3s; backend takes 1.4s. Client returns `DEADLINE_EXCEEDED` while backend app logs success.

**Measurements to correlate:**

- Client deadline and cancellation timestamp, whether `grpc-timeout` metadata is sent.
- Proxy route/per-try timeout, downstream connection termination flags.
- Backend method/DB commit timestamp and whether cancellation signal arrived.
- Whether the SDK retries on caller deadline exceeded, and whether an idempotency key exists.
- Whether gateway timeout is shorter or longer than the client deadline.

**Conclusion:** This is a **deadline ownership mismatch**. Raising the route timeout from 3s to 6s will not extend the client's 1s deadline. Align end-to-end deadline budgets or optimize the backend to meet SLA, and verify cancellation propagation.

## 18. Scenario C — Multi-Layer Retries Amplify Backend Load

**Context:** Client SDK allows up to 2 attempts, ingress gateway up to 3 attempts, outbound sidecar up to 3 attempts; overloaded backend returns 503.

~~~text
Logical user request
  Client SDK:       2 attempts
    Ingress:        3 attempts / SDK attempt
      Sidecar:      3 attempts / ingress attempt
Worst-case bound:   2 × 3 × 3 = 18 backend attempts
~~~

18 is a **conditional upper bound**, not every request creates 18 attempts: timers, retry conditions, budgets/cancellations, and short-circuits can reduce it.

**Analysis:** Count logical request IDs at ingress, retries at SDK/gateway/sidecar, upstream attempt RPS, and backend 503/CPU/DB queues. Align when retry counters and pending overflows began rising. Inspect retryOn, per-try deadlines, backoff/jitter, and safe replay. Do not flood production to reproduce.

**Conclusion:** Retries help transient faults yet create a **slow → retry → more load → slower** spiral. Designate a single retry owner where sensible, enforce retry budgets and backend protection, and avoid enabling retries at every proxy layer.

## 19. Scenario D — HTTP 503/UO from Pending Queue Overflow

**Context:** Outbound Envoy returns HTTP 503 with response flag `UO`. `upstream_rq_pending_overflow` spikes at peak hours; API CPU/DB pool/worker queues are saturated.

**Required evidence:**

1. `UO`/response details show **proxy-local overflow**, not the app returning 503 itself.
2. `pending_active`/`pending_overflow` and `rq_active` rise in the same window.
3. Effective `maxConnections`/pending/active thresholds read from the proxy's cluster.
4. High backend latency and concurrency/DB queues exceeding capacity.
5. Rising retry attempts acting as an extra load multiplier.

**Conclusion:** Breaker thresholds are protecting resources. Increasing `http1MaxPendingRequests` may briefly lower 503s while pushing up queue delay/p99/timeouts; increasing `maxConnections` may simply push the bottleneck into the app. Prioritize capacity/overload analysis; do not alter DNS/MTU without L3/L4 evidence.

## 20. Scenario E — Many HTTP/2 Streams Over Few TCP Connections

**Context:** Proxy holds 6 TCP connections while 400 HTTP/2 requests are active and p99 rises.

**Analysis:** HTTP/2 multiplexing does not require one TCP connection per request. Inspect `http2MaxRequests`, peer `MAX_CONCURRENT_STREAMS`, `upstream_rq_pending_active`, HTTP/2 flow control, GOAWAY/RST_STREAM, backend worker queues, and DB pools. If connections are few while pending is low and backend CPU is saturated, increasing maxConnections may not help.

**Conclusion:** TCP connection count does not directly reflect HTTP concurrency. Measure **active streams, pending queues, request latency, and backend capacity** before tuning pools.

## 21. Scenario F — Low Max Requests Per Connection Causes Churn

**Context:** `maxRequestsPerConnection` is set too low; metrics show upstream connections constantly opening/closing, TLS handshakes and TIME_WAIT rising, while `pending_overflow` stays low.

**Investigation:** Read effective maxRequestsPerConnection/idle/max duration, connection creation/close rates, requests per connection, HTTP/1.1 keepalive vs. HTTP/2 GOAWAY, TLS CPU, and source-port/conntrack pressure. Do not assume all resets are packet loss; the proxy may be proactively draining connections.

**Conclusion:** Connection churn raises latency without hitting network bandwidth limits. Tuning requires canary testing while watching connection reuse, CPU, and response errors.

## 22. Scenario G — Outlier Ejection of One Endpoint Overloads the Rest

**Context:** API has endpoints A, B, C; B returns consecutive 5xx and gets ejected by several proxies. A/C take on extra load, CPU/queues rise, and proxies begin returning more 503s.

**Questions:**

- `ejections_active` on which proxies and starting when?
- Was endpoint B ejected for consecutive 5xx, connect failures, or another health signal?
- Did A/C have spare capacity, or did they saturate immediately?
- Are subsequent 503s `UH`/no healthy upstream, `UO`/pool overflow, or A/C apps themselves returning 503?
- Did Kubernetes readiness change? Passive Envoy ejection does not necessarily toggle Pod Ready.

**Conclusion:** Outlier detection shields against bad endpoints yet **shifts load onto remaining endpoints**. Do not blindly disable ejection or raise baseEjectionTime; investigate API-B and cluster-wide capacity.

## 23. Scenario H — `No Healthy Upstream` While Pods Are Ready

**Context:** Kubernetes Service has Ready EndpointSlices, yet a sidecar reports `UH`/no healthy upstream.

**Possibilities:**

- Envoy EDS has not received new endpoints, config rejected/warming.
- Endpoints were ejected according to that sidecar's observations.
- DestinationRule subset labels do not match endpoints.
- Route/cluster/port is not the expected Service.
- The EndpointSlice snapshot being read does not match the exact error window.

**Diagnosis:** Compare `istioctl proxy-config routes/clusters/endpoints` on the exact proxy, `kubectl get endpointslices`, Pod labels/subsets, outlier stats, and xDS status. Do not restart sidecars or delete Kubernetes Services before knowing why no healthy endpoints exist.

## 24. Scenario I — Stale Keepalive Connection Reset

**Context:** Envoy reuses an upstream keepalive connection after idle time. Backend/LB has a shorter idle timeout and closed the connection; the first request after idle hits reset `UC`, then a retry on a fresh connection succeeds.

**Verification:**

1. TCP capture or backend/LB logs show close/RST right as the connection is reused.
2. Compare Envoy pool idle/max duration, server/LB idle timeout, and keepalive policy.
3. Separate connection age from request age: a 2-minute-old connection does not mean the request waited 2 minutes.
4. Count connection churn, resets, attempt retries, TCP connect failures, and idle intervals.
5. Check safe retry/idempotency if write requests retry after resets.

**Conclusion:** This can be an **idle timeout mismatch**, not continuous network packet loss. Align timeout/keepalive ownership across app, Envoy, LB, and upstream.

## 25. Scenario J — gRPC Stream Cut by Idle Timeout

**Context:** A bidirectional gRPC stream runs for 20 minutes yet sends no messages for 5 minutes. The proxy terminates the stream even though the client's overall deadline is longer.

**Distinguish:**

- `streamIdleTimeout`, route timeout, max stream duration, and connection idle timeout.
- Whether HTTP/2 PING/keepalive counts as activity for the proxy's **stream** timer or only the **connection** timer.
- Whether the gRPC server sends messages/heartbeats per design.
- Which `grpc-status` the client receives, and whether `RST_STREAM`/GOAWAY occurred.
- Whether stream re-establishment has checkpoint/resume/idempotency.

**Conclusion:** This can be stream-idle semantics, unfixable by raising unary `perTryTimeout`. Retrying an entire stream without a resume protocol risks duplicating or losing data.

## 26. Scenario K — VirtualService Applied Yet Requests Do Not Match

**Context:** `VirtualService api-route` configures retries for URI `/v1/`, yet the app calls `/checkout` or uses a different `:authority`. Requests do not retry even when upstream returns 503.

**Workflow:** Compare actual hostname/HTTP Host, SNI, path, port, and gateway context against route match/order. Read `istioctl proxy-config routes` and proxy revision; check DestinationRule host/port/subsets and selected cluster logs. If `/checkout` is a non-idempotent POST, not retrying may be intentional policy.

**Conclusion:** Existing YAML ≠ matching request. Do not enable retries broadly across all URLs without classifying business safety.

## 27. Scenario L — mTLS Handshake Failure Mistaken for Breaker

**Context:** Callers see 503; outbound proxy logs `UF` and rising upstream connect failures, while `upstream_rq_pending_overflow` and `upstream_cx_overflow` stay zero. After cert rotation, some sidecars fail mTLS identity verification.

**Diagnosis:** Compare TCP handshake, Envoy SDS/cert/trust logs, SPIFFE identities/SANs, DestinationRule TLS mode, and PeerAuthentication if using Istio. Confirm TCP SYN/SYN-ACK succeeds followed by TLS alerts/failures; inspect selected upstream endpoints, revisions, and cert lifetimes.

**Conclusion:** 503 from **upstream mTLS connection failure** can look like a breaker 503 to the client yet has a completely different cause. Never use `curl -k` or disable production mTLS as a "quick fix".

## 28. Scenario M — Ingress Gateway 504 Even Though Backend Logs 200

**Context:** Gateway timeout is 800ms, frontend sidecar timeout is 3s, API takes 1.2s. User gets 504; API logs HTTP 200.

**Analysis:** The gateway returned a local timeout before the API finished. Check gateway request ID, effective timeout/flag, client deadline, frontend proxy timeline, app commit, and cancellation handling. A late API response cannot revive an already closed gateway request.

**Conclusion:** The earliest expiring timer on the path determines the final response. Do not raise app timeouts to 3s if ingress gives up at 800ms; align deadline budgets with SLAs and optimize service time.

## 29. Scenario N — Retrying HTTP 429 Worsens Quota Saturation

**Context:** Gateway returns 429 due to per-client rate limits. SDK retries immediately with no jitter and ignores `Retry-After`; RPS/attempts rise and proxy pending/connection pressure builds.

**Measurements needed:** 429 emitter, quota window/key, whether the SDK actually retries 429, actual backoff/budget, per-layer retry counters, final success/p99, and impact on other tenants. Never assume Istio's default retryOn always includes 429.

**Conclusion:** Rate limiting is normally a signal to **slow down**, not retry immediately. Raising maxConnections will not fix quotas. Coordinate retry ownership, backoff/jitter, and circuit/proxy budgets with operations teams.

## 30. Scenario O — Transport/CNI Fault Causes UF, Not Overflow

**Context:** Outbound sidecar cannot connect to upstream Pod `10.244.8.19:8080` after a CNI/NetworkPolicy change. Proxy logs `UF`, and breaker overflow counters do not increment.

**Gather evidence:**

- Do EDS endpoint IP/ports match Ready Pods and Service targetPort?
- Do TCP SYNs leave the caller Pod, cross node/CNI, and reach the destination node/Pod?
- Is there RST/refused, SYN timeout, or a TLS handshake error? Each differs.
- NetworkPolicy, node routes, overlay/CNI, host firewalls, backend listener/accept backlog.
- Compare same-node vs. cross-node endpoints with identical method/time window.
- Capture completeness, offloads, and return routes before blaming a single device drop.

**Conclusion:** `UF` supports transport/connection failure, not circuit-breaker overflow. Raising `maxConnections` or `maxRetries` will not fix a TCP path that never reaches upstream.

## 31. Symptom-Based Decision Matrix

| Observation with matching request/hop/time | Priority check | Cannot conclude yet |
| --- | --- | --- |
| Final 200 yet upstream retries/timeouts rise | Retry masking, backend tail latency, app capacity | Zero upstream errors |
| Per-try timeout longer than route timeout | Deadline budget/precedence | Per-try timer definitely fired |
| Client deadline 1s, proxy route 3s | Caller timeout/cancellation | Mesh ignored the 3s setting |
| `upstream_rq_pending_overflow` rises | Pending queue breaker/upstream saturation | DNS is broken |
| `upstream_cx_overflow` rises | Connection pool threshold/churn | Must raise maxConnections |
| `upstream_rq_retry_overflow` rises | Outstanding retries threshold/budget | Per-request retries equal maxRetries |
| Many H2 streams, few TCP connections | HTTP/2 active streams/peer limit | Connection count equals concurrency |
| Active ejections rise, remaining endpoints choke | Outlier detection and capacity/health | Ejected Pods are all dead |
| `UH` while Kubernetes Ready | Proxy EDS/health/ejection/subsets | Kubernetes readiness is wrong |
| `UF` and TLS errors yet zero overflow | mTLS/identity/transport | Circuit breaker opened |
| Backend returns HTTP 503, Envoy forwards | App overload/maintenance | Envoy local overflow |
| Gateway HTTP 504, app responds late | Gateway route/client deadline | App processed nothing |
| `UC` after idle, retry succeeds | Stale upstream connection/idle mismatch | Continuous network packet loss |
| gRPC stream idles then resets | Stream idle/HTTP2/client deadline | Unary per-try timeout |
| SDK + gateway + sidecar all retry | Retry amplification, ownership | Every request hits worst-case attempts |
| VirtualService applied yet proxy doesn't retry | Host/URI/port match, xDS, body replayability | Istio is definitely broken |
| HTTP 429 with simultaneous retries | Rate-limit/SDK retry behavior | Adding connections beats quota |
| Envoy counters drop after rollout | Proxy restart/series reset | Errors are gone |
| Host node cURL PASSES, mesh Pod FAILS | Pod context/mesh interception/policy/mTLS | Backend is completely healthy |
| `istio_requests_total` source + destination exceeds app RPS | Reporter double-count/attempt differences | Users sent double requests |

## 32. Two Walkthroughs: Interpreting the Same Symptom Under Two Causes

### 32.1. Walkthrough 1 — 503 from Breaker Overflow, Not Upstream App

**Hypothetical context:**

~~~text
10:01:00  Incoming: 200 req/s into frontend
10:01:10  Backend API p99: 120ms -> 1600ms
10:01:12  Envoy upstream_rq_pending_active spikes
10:01:14  Envoy upstream_rq_pending_overflow begins rising
10:01:14  Envoy local HTTP 503, response flag UO
10:01:15  Caller retries rise, backend attempts rise
10:01:16  API worker queue and DB pool remain near saturation
~~~

**Verification steps:**

1. Identify the exact outbound proxy emitting `UO`, route/cluster, and timestamp.
2. Check DestinationRule/Envoy cluster thresholds (connection, pending, active).
3. Inspect backend processing rate, worker queues, DB pool, and CPU in the same window.
4. Compare initial logical incoming rate vs. total upstream attempts: is retry amplification occurring?
5. Confirm the API app **did not receive some requests** rejected by proxy overflow; you cannot blame all 503s on the app.
6. Use a canary/narrow change with approval if needed; monitor final success, p99, retry counts, queues, and backend resources.

**Expected conclusion:** The proxy breaker emitted the error, yet **backend saturation and retries may be the underlying cause**. Raising pending queues does not add capacity; if p99 already exceeds client deadlines, bigger queues worsen user experience.

### 32.2. Walkthrough 2 — 503 from No Healthy Upstream After Outlier Ejection

**Hypothetical context:**

~~~text
10:11:00  API pods: A, B, C all Ready=True in Kubernetes
10:11:05  API-B returns frequent 5xx
10:11:10  One proxy's outlier detector ejects B
10:11:12  API-A/C see higher load, start returning 5xx
10:11:20  Healthy cluster endpoints drop; proxy returns UH/503
10:11:25  Another proxy still sees B, output differs from first proxy
~~~

**Verification steps:**

1. Compare Pod Ready/EndpointSlice against **Envoy endpoint health** on the **exact proxy**.
2. Read active/total outlier ejections and the error types triggering ejection.
3. Check `maxEjectionPercent`, consecutive errors, base ejection, min-host semantics, and runtime config.
4. Read API-B app logs/CPU/DB queues, separating true app errors from local TCP/TLS failures.
5. Check whether other proxies share the same observation; ejection state can be local.
6. Monitor load shifting onto A/C; subsequent 503s may be UH or UO, **not the same single cause**.

**Expected conclusion:** An application/endpoint fault can trigger outlier ejection and cause a capacity deficit. Do not fix by disabling all outlier detection; address API-B root cause, capacity redundancy, ejection tuning, and staged recovery.

## 33. Timeout, Retries, Pool, and Circuit Breaker Incident Report Template

All data in the template is **hypothetical**, not a live measurement:

~~~yaml
incident_id: NET-MESH-20261208-006
lesson: "Comparing timeouts, retries, connection limits, and circuit breakers"
status: investigating
window:
  from: "2026-12-08T10:20:00+07:00"
  to: "2026-12-08T10:22:00+07:00"
  clock_offset: "unverified across pod/proxy/node"
scope:
  kubernetes_context: "cluster-example; must verify real context"
  namespace: shop
  source_workload: frontend
  source_pod: frontend-abc-example
  source_proxy_instance: "unverified"
  destination_workload: api
  destination_service: api.shop.svc.cluster.local
  destination_port: 8080
  mesh: "Istio sidecar; example"
  istio_envoy_version: "unverified"
  control_plane_revision: "unverified"
request:
  request_id: "req-42; illustrative"
  trace_id: "none yet"
  protocol: "HTTP/2 (hypothetical)"
  method: GET
  path: /v1/health
  hostname: api.shop.svc.cluster.local
  destination_ip: "10.244.8.19; example"
  caller_deadline_ms: 2500
  user_final_status: 200
  user_latency_ms: 1080
routing:
  virtualservice: "api-route"
  destinationrule: "api-traffic"
  route_match: "FQDN/path/port need effective Envoy read"
  selected_upstream_cluster: "unverified"
  gateway_and_proxy_hops: "full map needed"
effective_timeouts:
  gateway_timeout_ms: "unverified"
  route_timeout_ms: "effective config not read"
  per_try_timeout_ms: "effective config not read"
  connect_timeout_ms: "effective config not read"
  stream_idle_timeout_ms: "unverified"
  app_db_timeout_ms: "unverified"
retries:
  retry_configured_attempts: 2
  retry_on: "must read real policy"
  observed_upstream_attempt_count: "no attempt-level logs yet"
  observed_attempt_endpoints: "unverified"
  client_sdk_retries: "unverified"
  ingress_gateway_retries: "unverified"
  outbound_proxy_retries: "unverified"
  idempotency_and_replay_safety: "read-only GET assumed"
pools:
  protocol: "HTTP/2; must verify"
  max_connections: "read effective cluster"
  max_pending: "read effective cluster"
  max_active_requests: "read effective cluster"
  max_concurrent_retries: "read effective cluster"
  connections_active_delta: "unavailable"
  pending_active_and_overflow: "unavailable"
  active_requests: "unavailable"
breaker_and_health:
  response_flags: "not yet extracted from proxy log"
  response_code_details: "unavailable"
  outlier_ejections_active: "unavailable"
  endpoint_health_status: "EDS vs. readiness not compared"
  application_cpu_worker_db_queue: "no concurrent metrics yet"
network:
  dns_and_route: "unverified"
  tcp_connect_and_reset: "no capture yet"
  mtls_sds_certificate: "unverified"
  node_cni_firewall: "no evidence requiring check yet"
observed:
  - "User sees HTTP 200 with high latency; hypothetical"
hypotheses:
  - "An upstream attempt timed out before proxy retried"
  - "Backend tail latency raised retries and pending queue"
not_proven:
  - "Effective route/per-try timeout unverified"
  - "Active circuit breaker overflow unproven"
  - "Client SDK or gateway retries not ruled out"
next_tests:
  - "Correlate request ID across ingress, outbound proxy, and API"
  - "Read Envoy route/cluster/EDS and active ejection state"
  - "Compute retry/overflow rates alongside p99 and backend queue"
  - "Read-only canary on same endpoint with owner consent"
changes_made: "No timeout, retry, breaker, mTLS, or network changes"
rollback_plan: "define only once exact change is identified"
owner: "mesh platform + frontend/API service owners + SRE"
security:
  scrub_tokens_and_traces: true
  raw_log_and_pcap_access: "per organization RBAC/retention"
~~~

The template intentionally marks many fields `unverified` as a reminder **never to turn assumptions into facts**. In a real incident, add source timestamps, tool/versions, query filters, before/after counters in the same window, policy revisions, and reproduction steps.

## 34. Exercises and Guiding Answers

### Exercise A — One Logical Request, How Many Attempts?

**Prompt:** Proxy is configured with `attempts:2` in an Istio VirtualService. Initial request hits connect-failure, first retry times out, second retry succeeds. What is the maximum number of upstream attempts in this example?

**Answer:** Up to **3** (initial + 2 retries) if retryOn/per-try/overall budget allow. Check actual logs and effective config; never assume from YAML alone since it may not match.

### Exercise B — Do Retries Create New TCP Connections?

**Prompt:** `upstream_rq_retry` increases by 100 while SYNs in captures increase by only 10. Is that a contradiction?

**Answer:** No. Retry attempts can reuse the TCP/HTTP2 connection pool. Requests/streams differ from TCP connections.

### Exercise C — Per-Try vs. Route Timeout

**Prompt:** Route timeout 1200ms, perTryTimeout 900ms, attempts=2. Are 3 attempts guaranteed?

**Answer:** No. Backoff, queueing/connect, deadlines, and conditions may allow only one or two attempts. The 1200ms route budget can expire during the second try.

### Exercise D — Client Deadline Shorter Than Mesh

**Prompt:** gRPC client deadline 800ms, mesh route 3s, backend 1.2s. What does the caller receive?

**Answer:** The caller can receive `DEADLINE_EXCEEDED` even though the backend logs late success. Inspect cancellation/deadline propagation; raising the mesh route timeout will not fix the client's 800ms deadline.

### Exercise E — Worst-Case Amplification

**Prompt:** Client max 2 attempts, gateway 2 attempts per request, sidecar 3 attempts per gateway attempt. Upper bound on backend attempts for one logical action?

**Answer:** `2 × 2 × 3 = 12` attempts, provided every layer retries and none is cut short by budgets/cancellations.

### Exercise F — Does 503/UO Prove the App Returned 503?

**Prompt:** Proxy logs HTTP 503 and flag `UO`, and `upstream_rq_pending_overflow` increases. Did the backend app definitely return 503?

**Answer:** No. `UO` supports local proxy circuit-breaking/overflow; compare app access logs, proxy response details, and pool counters.

### Exercise G — HTTP/2 Requests vs. TCP Connections

**Prompt:** There are 120 active HTTP/2 requests yet only 3 upstream TCP connections. Is the pool broken?

**Answer:** Not necessarily. HTTP/2 multiplexing carries many streams per connection. Check max active requests, peer concurrent stream limits, pending queues, and backend CPU/DB.

### Exercise H — Max Concurrent Retries vs. Attempts

**Prompt:** DestinationRule `maxRetries: 50`, VirtualService `attempts:2`. Does this let one request retry 50 times?

**Answer:** No. Connection pool `maxRetries` caps outstanding/concurrent retries, whereas `attempts` limits per-request retries on the route.

### Exercise I — Pending Queue Overflow

**Prompt:** Pending queue/overflow rises while backend DB pool is saturated. Should we raise the pending limit 10x?

**Answer:** Not automatically. Large queues raise p99 and timeouts without adding service capacity. Measure backend worker/DB capacity, arrival rate, retry budgets, and SLAs first.

### Exercise J — Outlier Ejection vs. Kubernetes Readiness

**Prompt:** Kubernetes Pods are Ready yet Envoy ejected an endpoint. Is that contradictory?

**Answer:** No. Kubernetes readiness and Envoy passive outlier detection have different mechanisms/scopes. Inspect EDS/health/ejections on the specific proxy and app logs.

### Exercise K — No Healthy Upstream

**Prompt:** Proxy logs `UH` while `kubectl get endpointslices` shows healthy endpoints. First investigative branch?

**Answer:** Effective cluster/EDS/subset/route, outlier ejection, xDS sync/revision, and timestamps; do not delete the Kubernetes Service.

### Exercise L — 503 from Backend

**Prompt:** API access logs show it returned HTTP 503; the proxy forwarded 503 with no overflow flag. Did the circuit breaker definitely open?

**Answer:** No. This may be app maintenance/overload or a business error. Check app capacity/logs and proxy response source/flags.

### Exercise M — Stale Keepalive

**Prompt:** The first request after 60s idle gets reset, then a retry succeeds. What to investigate first?

**Answer:** Upstream LB/server idle timeout/close behavior, Envoy pool reuse, connection reset timing, and safe retries; do not guess DNS or MTU.

### Exercise N — Retrying Non-Idempotent Requests

**Prompt:** A payment POST times out yet the DB committed; the proxy retries the POST once. What can happen?

**Answer:** Duplicate side effects if there is no idempotency key/deduplication/transaction isolation. A timeout does not prove the initial attempt failed to commit.

### Exercise O — gRPC Stream Idle

**Prompt:** A gRPC stream has a 1h deadline yet drops after 5 minutes with no messages. Should you raise unary perTryTimeout?

**Answer:** Not yet. Check stream idle/max stream duration, HTTP/2 keepalive, app heartbeats, and gRPC resume semantics.

### Exercise P — Gateway 504, Backend 200

**Prompt:** Gateway timeout is 1s; backend returns 200 after 2s. Can you tell the user it succeeded because the backend logged 200?

**Answer:** No. The caller already received 504 at 1s; check backend side effects/commits and deadline propagation. Final user outcome differs from app completion.

### Exercise Q — Route Match

**Prompt:** VirtualService defines retries for `/v1/` while the request is `/checkout`. Retry counts stay flat. Is the mesh broken?

**Answer:** Not yet shown. The request did not match the illustrative route. Read effective routes by Host/:authority, path, and proxy revision; the checkout route may intentionally disable retries.

### Exercise R — Circuit Breaker with Zero Network Loss

**Prompt:** TCP handshake succeeds, yet the proxy logs `UO` and HTTP 503. Do we need to edit Linux routes?

**Answer:** No evidence for that. Prioritize connection/pending/active breaker thresholds, backend saturation/queues, and retry amplification.

### Exercise S — Rate Limit 429

**Prompt:** SDK retries HTTP 429 immediately, raising request rates. Should we raise Envoy maxConnections?

**Answer:** Not automatically. 429 signals a quota; inspect the 429 origin, backoff/jitter/Retry-After if supported, clarify retry ownership, and avoid thundering herds.

### Exercise T — Source/Destination Metrics

**Prompt:** A dashboard sums `istio_requests_total` across source and destination reporters, showing double the app RPS. Are users sending double requests?

**Answer:** Cannot conclude that. Metrics are emitted by multiple reporters/hops; define the denominator and separate attempts, downstream requests, and backend-processed requests.

### Exercise U — mTLS vs. Overflow

**Prompt:** HTTP 503, `UF` rises with mTLS handshake errors, while `pending_overflow` is 0. What is the priority failure to investigate?

**Answer:** Upstream connection/TLS identity/trust/SDS/route/listener. Do not infer a circuit breaker without overflow signals; do not disable mTLS to test.

### Exercise V — Turning Many Knobs at Once

**Prompt:** During rising 504s, an operator plans to raise route timeout, attempts, maxConnections, maxPending, and disable outlier detection all at once. Why not?

**Answer:** Simultaneous changes destroy root-cause isolation, increase load/latency, open duplicate-write risks, and strip backend protections. Pick one hypothesis, canary, baseline, and rollback, comparing client outcomes/attempts/p99/queues.

## End-of-Session Checklist

1. Identified **mesh type/version/mode, Pod/gateway/sidecar/waypoint, and the exact proxy handling requests**?
2. Clearly mapped **downstream logical request vs. upstream attempts** per hop?
3. Distinguished TCP connections, HTTP/2 streams, pending requests, and active requests?
4. Identified request IP/port/hostname/SNI/route/cluster/endpoint from **effective proxy config**?
5. Recorded client deadline, gateway timeout, route timeout, perTryTimeout, connect/idle/stream timeouts, and app/DB timeouts?
6. Verified whether `VirtualService` actually matches URI/headers/Host/port/gateway context?
7. Inspected `DestinationRule` connectionPool thresholds/outlierDetection at the specific proxy/cluster scope?
8. Distinguished `retries.attempts` (per-request retries) from `connectionPool.http.maxRetries` (concurrent retry threshold)?
9. Recorded retryOn, backoff, jitter, budgets, multiple retry owners, and idempotency of write operations?
10. Tracked **final status + upstream attempt status** alongside p99, not just downstream HTTP 200?
11. Separated `UO` overflow, `UH` no healthy upstream, `UF` connection failure, `UT` timeout, and backend 503?
12. Checked `pending_active/overflow`, `rq_active`, `cx_active/overflow`, and retry overflow by delta within the same window?
13. Checked `outlier_detection.ejections_active`, endpoint health, and Kubernetes readiness **separately**?
14. Compared proxy xDS sync and **effective listeners/routes/clusters/EDS** rather than reading YAML alone?
15. Checked application CPU/GC/worker/DB queues and backend processing time without assuming the proxy is root cause?
16. For gRPC, inspected `grpc-status`, deadlines, stream-idle, and HTTP/2 resets/GOAWAY?
17. Correlated request IDs/trace IDs/attempts/endpoints and timestamps across gateway, outbound/inbound proxies, app, and DB?
18. Accounted for source/destination reporters and retries **changing denominators** when reading metrics?
19. If testing was required, used read-only endpoints, matched workload/context, bounded traffic, and never bypassed mTLS/auth?
20. Before changing timeout/retry/pool/outlier settings, confirmed **owner, approval, canary, baseline, rollback, and post-change metrics**?

## Key Takeaways

**Timeouts, retries, connection limits, and circuit breakers can appear together in one incident yet are not the same mechanism.** Timeouts decide when to stop waiting; retries generate extra upstream attempts; pool limits cap connections/pending/active requests; outlier detection ejects endpoints based on health; and app deadlines can expire before the mesh does. To isolate properly, measure **logical requests and attempts separately, per-hop deadlines, effective route/cluster/endpoint configs, Envoy response flags/details, queue/overflow/ejection metrics, backend CPU/DB capacity, and request timelines**, distinguishing proxy-local replies from app responses. Every change should target one evidenced cause, run as a canary, and carry a rollback; never raise all timeouts, retries, or pool limits by guesswork.
