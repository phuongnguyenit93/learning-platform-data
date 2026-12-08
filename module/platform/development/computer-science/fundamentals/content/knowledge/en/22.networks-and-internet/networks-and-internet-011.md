# Proxies, Load Balancing, Caching, and Intermediaries

> **Chapter:** Networks and the Internet  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networks, databases, and real-world problems.

When you open `https://shop.example/products/42`, an application server may not receive the connection directly from the browser. A request may pass through a **content delivery network (CDN)**, a **reverse proxy**, a **load balancer**, an **API gateway**, and one or more **cache** layers before reaching the process that executes business code. On the return path, an intermediary may compress the content, add headers, record metrics, or immediately return cached content **without calling the origin server**.

Illustrative diagram (not every system has all of these blocks):

~~~text
User / browser
          |
          | HTTPS request
          v
    [CDN / edge]
     |        |
     | cache  +-- hit: respond immediately
     v
 [Reverse proxy / WAF / API gateway]
          |
    [Load balancer]
       /       \
      v         v
 [App A]      [App B]      <-- multiple backends
      \         /
       v       v
      [Data cache]
             |
             v
       [Database / storage]
~~~

Proxies, load balancers, and caches should not be treated as **the same concept**: each solves a distinct group of problems. A real-world product or piece of software may combine multiple functions within **the same process or service**, yet we still need to distinguish their roles to evaluate capabilities and limitations accurately.

**Lesson Objectives**

1. Distinguish **forward proxies** and **reverse proxies**, along with the roles of HTTP/TCP intermediaries.
2. Explain the **client → edge → backend → response** path, including DNS, connections, TLS, and headers.
3. Distinguish **Layer 4 (L4)** and **Layer 7 (L7)** load balancing by observability, routing capability, and trade-offs.
4. Describe round-robin, weighted round-robin, least-connections, hashing, and the conditions affecting load distribution.
5. Understand **health checks, failover, connection draining, timeouts, retries**, and how to avoid incident amplification.
6. Distinguish **browser cache, shared HTTP cache, CDN cache, and application/data cache**.
7. Analyze `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, TTL, cache keys, and revalidation mechanisms.
8. Recognize risks such as **cache poisoning, personal data exposure, blindly trusting proxy headers, SSRF, and TLS termination**.
9. Design a preliminary web/API system with appropriate observability, fault tolerance, and caching policies.
10. Trace outcomes through code examples, compute latency/hit ratio, and solve applied exercises.

## 1. First: What Does an HTTP Request Actually Pass Through?

Suppose a user opens the URL:

~~~text
https://shop.example/products/42?currency=VND
~~~

In a common model:

1. The browser identifies the **scheme** `https`, hostname `shop.example`, path, and query.
2. Name resolution provides an **address or routing information** for an appropriate endpoint; DNS **does not necessarily return a single address or point directly to the origin**.
3. The client establishes a transport path to the endpoint; with HTTPS, **TLS** is required (over TCP for HTTP/1.1 and commonly HTTP/2; HTTP/3 uses QUIC over UDP).
4. The client sends an HTTP request according to the negotiated protocol version.
5. An edge/proxy decides whether to **serve from cache, reject, redirect, route, or forward**.
6. If the request must reach the origin, a load balancer selects an appropriate backend; the backend runs business logic and may query a data cache or database.
7. The response travels back or along a path consistent with the connection/protocol; components may add valid metadata, cache the response, or perform permitted transformations.

### 1.1. Layers of Addressing and Identity

| What the user sees or software uses | Meaning | Example |
|---|---|---|
| **URL** | Application-level resource address | `https://shop.example/products/42` |
| **Hostname** | Name being resolved/routed | `shop.example` |
| **IP address** | Network address of an endpoint or infrastructure | `192.0.2.10` (example address) |
| **Port** | Transport-layer communication endpoint identifier | `443` |
| **TCP connection/QUIC connection** | Transport connection context | Client–edge connection |
| **HTTP request** | Application operation with method/path/headers/body | `GET /products/42` |
| **Backend instance** | A serving process/unit that can be selected | `app-A`, `app-B` |

**One connection does not mean one request.** HTTP/1.1 can reuse connections under keep-alive; HTTP/2 and HTTP/3 allow multiple concurrent streams over a single suitable connection. Consequently, load-balancing algorithms **per connection** and **per request** can produce very different results.

### 1.2. What Is an “Origin”?

In web contexts, *origin server* usually refers to the **final authoritative server that generates application content**, in contrast to intermediate caches/proxies. Meanwhile, a **web origin** in the browser security model is defined by the tuple `(scheme, host, port)`. These two uses of “origin” are related but not identical; be explicit about whether you are discussing **caching** or the **same-origin policy**.

### 1.3. Multiple Roles Can Co-locate

A reverse proxy can simultaneously:

- Terminate TLS.
- Select a backend.
- Apply rate-limiting policies.
- Cache certain responses.
- Record logs/tracing.
- Forward headers according to policy.

Co-locating features **does not erase the differences in responsibility**. When debugging, ask: **which component generated the response, which component holds the cache, and which component selected the backend?**

## 2. What Is a Proxy?

A **proxy** is a component positioned between two parties that receives requests or communication streams from one side and either serves them directly or forwards them to the other side according to policy.

~~~text
Client  ---->  Proxy  ---->  Server
             (intermediary)
~~~

Proxies can exist at multiple layers:

- **HTTP proxy**: understands HTTP requests/responses within its functional scope.
- **TCP proxy**: forwards connections/byte streams; does not necessarily know the HTTP path.
- **SOCKS proxy**: forwards connections using a separate proxy protocol.
- **Transparent/intercepting proxy**: intercepts traffic along the network path; carries notable security/privacy requirements.

A proxy **does not automatically make a user anonymous**. The degree of anonymity depends on the proxy, network, DNS, application data, headers, logging policy, and who is observing.

### 2.1. The Question: “Who Does the Proxy Represent?”

The prominent distinction between the two common roles:

| Criterion | Forward proxy | Reverse proxy |
|---|---|---|
| Primarily represents | **Client / client group** | **Server / backend services** |
| Typically located | On the user/enterprise network side | On the website/API infrastructure side |
| Usually configured by | Client or client network admin | Service operator |
| Final destination | Potentially many external websites | Set of backends belonging to the service |
| Uses | Egress policy, access filtering, web access caching | TLS, routing, origin protection, load balancing, caching |

This classification is **by role and logical position**, not solely by product or process name. The same software can be deployed in either role.

## 3. Forward Proxy: An Intermediary on the Client Side

An organization may require internal devices to access the Internet through a **forward proxy**:

~~~text
Laptop A ─┐
Laptop B ─┼──> Forward proxy ──> Internet / many websites
Laptop C ─┘
~~~

A forward proxy can enforce access policies, restrict network egress points, log traffic for compliance, inspect permitted content, and cache shareable responses.

### 3.1. Example HTTP Request to a Forward Proxy

In a classic HTTP proxy, a client may send an **absolute-form request target** so the proxy knows the destination:

~~~http
GET http://example.test/articles/1 HTTP/1.1
Host: example.test
~~~

With a direct origin connection, the request target is typically in origin-form path syntax:

~~~http
GET /articles/1 HTTP/1.1
Host: example.test
~~~

This example illustrates HTTP/1.1 and does not dictate identical syntax for HTTP/2/3, which use pseudo-header fields and their own framing formats.

### 3.2. HTTPS and the CONNECT Method

A forward proxy supporting HTTPS can receive a `CONNECT` request to establish a **tunnel**:

~~~http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
~~~

Once the tunnel is accepted and established, the client typically performs TLS **inside the tunnel** with the destination. In a **non-decrypting tunnel** model, the proxy cannot automatically read the encrypted HTTP content inside merely because it forwards bytes, though it can still observe connection/target metadata, timing, traffic volume, and other details depending on implementation.

**Note:** enterprise environments may deploy **TLS inspection/interception** using certificates trusted by managed devices; that is a separate case with privacy and trust-model implications. Do not equate every CONNECT tunnel with HTTPS content decryption.

### 3.3. Forward Proxy vs. VPN

A forward proxy typically serves **a configured set of protocols/applications**. A VPN routes or encapsulates traffic via virtual private network tunneling mechanisms and routing policies, with a different scope. Both can become trusted intermediaries; they should not be called “the exact same thing under different names.”

### 3.4. Forward Proxy vs. NAT

**NAT** alters address/port information in network packets according to device rules. An **application proxy** can understand the protocol and establish connections on behalf of an application. NAT can exist without reading HTTP content, and a proxy can exist without acting as a NAT device. Both mechanisms sometimes appear together in a gateway, but they have distinct responsibilities.

## 4. Reverse Proxy: The Front Door of a Service

A **reverse proxy** accepts connections/requests from clients and interacts with servers behind it:

~~~text
             Internet
                |
                v
    api.example.test:443
        [Reverse proxy]
          /    |    \
         v     v     v
      App A  App B  App C
~~~

Clients may know only a single public name `api.example.test` without knowing the private addresses of individual app instances. The proxy chooses a backend based on **host, path, method, headers, backend health, load capacity**, or other configuration rules.

### 4.1. What Can a Reverse Proxy Do?

- **TLS termination**: accepts HTTPS and decrypts within a trust boundary to process HTTP.
- **Routing**: forwards `/api/*` to the API service and `/assets/*` to static asset serving.
- **Load balancing**: distributes requests or connections across multiple instances.
- **Caching**: stores eligible reusable responses.
- **Authentication gateway**: authenticates or passes identity information according to contract.
- **Rate limiting**: caps requests by key/policy.
- **Observability**: metrics, request IDs, tracing, and logs.

Every feature requires **proper configuration**; merely placing a reverse proxy in front does not make a system automatically secure or fault-tolerant.

### 4.2. A Request Through a Reverse Proxy

~~~text
Client              Proxy                  App A
   | GET /products/42 |                       |
   |----------------->|                       |
   |                  | select backend App A  |
   |                  |---------------------->|
   |                  |          200 JSON     |
   |                  |<----------------------|
   |   200 JSON       |                       |
   |<-----------------|                       |
~~~

If the proxy holds a valid cache entry and the response is still usable, it can return it from cache **without sending a request to App A**. If the proxy does not decrypt HTTP (such as Layer 4 TLS pass-through), it cannot route on the HTTP path unless another information source is available.

### 4.3. Example Routing Rules

~~~text
Host: shop.example.test
Path: /assets/logo.svg
  → static asset origin or CDN cache

Host: shop.example.test
Path: /api/orders
  → order-service

Host: admin.example.test
Path: /dashboard
  → admin-service, with a separate authentication policy
~~~

These are **logical** rules, not runnable configuration for a specific product. In a real deployment, you must choose exact syntax, match precedence, security rules, and path normalization behavior per product documentation.

### 4.4. A Reverse Proxy Does Not Automatically Protect the Origin

If the origin still has a public IP and accepts direct connections, a client can **bypass the proxy** unless firewalls, security groups, or network controls enforce that valid traffic enters through the edge. Thus security policy at the proxy is only one part; **the origin must know which traffic sources it trusts**.

## 5. Proxy, Gateway, API Gateway, and Service Mesh

Several terms are often used interchangeably.

| Concept | Primary role | Example responsibilities |
|---|---|---|
| **Reverse proxy** | Server-side entry point | TLS, routing, caching, load balancing |
| **API gateway** | API management gateway, typically at ingress | Authn/authz policy, quota, API routing, transformation |
| **Ingress controller/gateway** | Coordinates inbound traffic into a service cluster | Manages routes/TLS/backends from control resources |
| **Service mesh data plane** | Intermediary between services, typically east–west | Identity, mTLS, routing, retries, telemetry |
| **WAF** | Filters certain web request patterns per policy | Blocks certain classes of web attacks, detects anomalies |
| **CDN edge** | Brings content/compute closer to clients | Caching, TLS, routing, edge compute |

A single product may provide **all or some** of these capabilities. An API gateway is not automatically a WAF; a service mesh is not a single network solution; a CDN does not guarantee every dynamic page is cached.

### 5.1. North–South vs. East–West

In microservices architectures:

- **North–south traffic** typically refers to traffic entering or leaving infrastructure from external clients or external systems.
- **East–west traffic** typically refers to traffic **between internal services**.

An ingress reverse proxy usually sits on the north–south path; a service mesh often governs east–west flows. However, this naming is an **architectural convention**, not an immutable network boundary.

### 5.2. Sidecar Proxies vs. Centralized Gateways

~~~text
Service A ── Sidecar A ── network ── Sidecar B ── Service B
~~~

Some service meshes use sidecars; others use node proxies or ambient/sidecarless models. The goal can be moving **mTLS, policy, telemetry, and routing** out of business code. In return, the system gains a **data plane, control plane, and operational complexity**.

### 5.3. Intermediary Mechanisms Do Not Replace Application Logic

A gateway can validate a token against a policy, yet **access permission to a specific order** may still depend on application business data. A proxy filtering requests does not automatically validate database transaction invariants. **Security and correctness checks must live at the boundary that has sufficient information and authority.**

## 6. What Is Load Balancing?

**Load balancing** is the distribution of a set of connections, requests, or jobs across multiple backends in order to:

- Reduce overload on a single instance.
- Increase throughput.
- Improve continuity of service when an instance fails.
- Maintain reasonable latency and use resources effectively.

~~~text
              [Load balancer]
                /    |    \
               /     |     \
            App 1  App 2  App 3
~~~

**Load balancing does not create infinite capacity.** If all three backends share one slow database, adding more app instances may simply shift the bottleneck down to the database. If login sessions are stored in each app’s RAM, routing a request to another instance can cause errors even though the balancing algorithm works as designed.

### 6.1. Units Being Balanced

A load balancer can select a backend per:

- **TCP/QUIC connection**: one connection may carry many requests.
- **HTTP request**: a separate backend can be selected per application-layer request.
- **Stream**: some proxies handle multiplexed connection streams individually.
- **Task/job**: dispatching a job from a queue to a worker.

When saying “evenly distributed,” specify **what is evenly distributed**: number of requests, number of connections, total bytes, CPU time, or load level? Each metric yields a different conclusion.

### 6.2. Not Every Request Costs the Same

~~~text
GET /health       → 1 ms CPU
GET /report       → 900 ms CPU + heavy I/O
~~~

Splitting **request counts** 50–50 may not split **processing time** 50–50. That is why algorithms also consider active connections, response time, backend load, or capacity weights.

### 6.3. Two Management Planes

- **Data plane**: receives and forwards live traffic, executing the backend selection algorithm.
- **Control plane**: configures upstreams, service discovery, weights, health policies, certificates, and routes.

Separating these clarifies the difference between “a backend is alive but not yet in configuration” and “a backend is registered but health checks have not yet allowed it to receive traffic.”

## 7. Layer 4 vs. Layer 7 Load Balancing

In a conceptual model:

| Criterion | L4 (transport-aware) | L7 (application-aware) |
|---|---|---|
| Data used for routing decisions | IP address, port, protocol, connection state | Host/path/method/headers, application payload within readable scope |
| Understands HTTP path `/api` | Not necessarily | Yes, when HTTP is observable |
| TLS | Can forward pass-through; or combine with other mechanisms | Typically requires termination/decryption to route by HTTP |
| Common goal | Efficient connection forwarding | Fine-grained routing, HTTP auth/rate-limiting/caching |
| Cost | Often less application-level parsing | Added protocol parsing, buffering/policy overhead |
| Logic example | Connections to `IP:443` pick a server | `/api/*` → API, `/images/*` → images |

“L4 is faster than L7” is **a conditional intuition**, not a law. Performance depends on implementation, hardware, TLS, keep-alive, buffering, algorithms, and actual workload.

### 7.1. TLS Termination and Routing

If a device only forwards **encrypted TLS bytes** without decrypting them, it generally cannot see the HTTP path inside the encrypted data. Certain handshake metadata such as **SNI** can assist name-based routing in appropriate configurations, though visibility depends on TLS version and mechanisms like **Encrypted ClientHello (ECH)**.

Do not assume an L4 device can inspect all application headers merely because traffic runs on port 443.

### 7.2. L4 Usually Pins Backends per Connection

Suppose there are 10 connections:

- 9 short connections, 1 request each.
- 1 long-lived connection carrying 1,000 requests.

If an L4 balancer assigns **5 connections to each backend**, request load can become heavily skewed because one connection carries most of the work. An L7 proxy can make per-request decisions in appropriate cases, though you still must consider session affinity, HTTP/2 multiplexing, and how the proxy manages upstream connections.

### 7.3. What Does “End-to-End TLS” Mean?

Several architectures exist:

~~~text
Client ==TLS==> Edge  ----internal HTTP----> App

Client ==TLS==> Edge ==TLS/mTLS==> App

Client ==TLS pass-through==> App
~~~

**TLS termination at the edge** means the edge has access to read the HTTP content. Re-encrypting from edge to app protects the second leg per configuration, but there is still a trusted intermediary in the middle. You should not call the first architecture **direct client-to-app TLS** when the edge decrypts the traffic.

## 8. Backend Selection Algorithms

A load-balancing algorithm answers: **Given a new request/connection and a set of eligible backends, which backend should be chosen?** Algorithms should not be evaluated in isolation from health checks, heterogeneous capacity, and uneven short/long workloads.

### 8.1. Round-Robin

**Round-robin** cycles sequentially through eligible backends:

~~~text
Backends: A, B, C
Request 1 → A
Request 2 → B
Request 3 → C
Request 4 → A
Request 5 → B
Request 6 → C
~~~

Strengths: simple to understand, minimal state. Limitations: ignores whether a request takes **1 ms** or **5 s**; if A is weaker than B yet receives the same request count, A can overload.

### 8.2. Weighted Round-Robin

When backends have different capacities, **weights** can be assigned:

~~~text
A: weight = 3
B: weight = 1

In an ideal 4-turn cycle:
A, A, A, B
~~~

This is **an illustrative schedule**, not a mandatory schedule across all weighted round-robin implementations. Some implementations use **smooth weighted round-robin** or other techniques to spread selections evenly. Weights should reflect **observed capacity and load**, not arbitrary guesses based on server names.

### 8.3. Least Connections

**Least connections** picks the backend with the **fewest active connections** (as tracked by the load balancer's metrics). This works reasonably well when connection lifetime correlates meaningfully with load:

~~~text
A: 12 active connections
B:  4 active connections
C:  9 active connections

New connection → B, assuming all backends are healthy and other conditions are equal.
~~~

In HTTP/2, however, one connection can carry **many streams/requests**, and with keep-alive a connection may sit idle most of the time. **Connection count is not necessarily active work.**

### 8.4. Least Requests / Least Outstanding

Some systems balance based on the **number of in-flight requests** rather than connection count. This can fit better when connection lifetimes vary, but it requires a proxy that observes application-layer requests.

### 8.5. Weighted Least Connections

If A has twice the capacity of B, consider **connection count normalized by weight** rather than raw count:

\[
score_i=\frac{activeConnections_i}{weight_i}.
\]

Example:

| Backend | Connections | Weight | Score |
|---|---:|---:|---:|
| A | 10 | 5 | 2 |
| B | 6 | 2 | 3 |
| C | 4 | 1 | 4 |

Under this simple scoring model, A has the lowest load-to-weight ratio. This is an **illustrative formula**, not a mandatory standard across every product.

### 8.6. Random and “Power of Two Choices”

Random selection helps spread load under certain conditions. **Power of two choices** picks two eligible backends at random and chooses the one with the lower load metric. This often avoids excessive pileups on one backend compared to pure random selection in suitable workload models, without scanning every backend on each decision.

Effectiveness still depends on **metrics, workload distribution, backend count, and load information freshness**.

### 8.7. Hash-Based / Consistent Hashing

When a key (such as user ID, session ID, or cache key) should generally map to **the same backend**, hashing can be used:

~~~text
hash(customer_id) → slot/partition/backend
~~~

**Hash modulo N** is simple, but changing N can reassign many keys. **Consistent hashing** and variants like rendezvous hashing can reduce how many keys move when adding or removing backends, subject to algorithm assumptions and configuration.

Do not assume consistent hashing guarantees “zero keys ever move” or automatically provides replication/failover. When a node fails, you must decide where its keys go and whether **the corresponding state is available there**.

### 8.8. Session Affinity (Sticky Sessions)

A service storing sessions in each backend's RAM may require a user to stay on the same backend:

~~~text
User U → Backend B (via cookie or affinity key)
~~~

Drawbacks:

- Backend B fails → in-RAM sessions can be lost.
- A group of heavy users skews load.
- Scaling up/down alters mappings.
- Cookies/keys used for routing carry spoofing risks or require signed validation per design.

A **stateless app** design with shared session storage or well-defined tokens generally gives more routing freedom, though the shared store itself becomes a dependency to protect.

### 8.9. Choosing an Algorithm

| Situation | Algorithm to consider | What to verify |
|---|---|---|
| Relatively uniform requests | Round-robin | Do backends have comparable capacity? |
| Heterogeneous backend specs | Weighted algorithm | Do weights reflect real capacity? |
| Varying connection durations | Least connections | Do connections reflect actual workload? |
| Diverse requests, HTTP-aware proxy | Least outstanding requests | Can active requests be tracked accurately? |
| Key locality needed | Hash/consistent hashing | Handoff on scale, statefulness, and hotspots |
| Session pinning needed | Sticky sessions | Failover behavior and load skew |

## 9. Simulating Load Balancing in Python

To inspect routing logic independently of any specific product, let us build a **logical routing** simulation without opening sockets or sending real HTTP traffic.

### 9.1. Round-Robin with Health Filtering

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Backend:
    name: str
    healthy: bool = True
    weight: int = 1

def round_robin(backends: list[Backend], count: int) -> list[str]:
    eligible = [b.name for b in backends if b.healthy]
    if not eligible:
        raise RuntimeError("No eligible backends")
    return [eligible[i % len(eligible)] for i in range(count)]

backends = [
    Backend("A"),
    Backend("B", healthy=False),
    Backend("C"),
]

assert round_robin(backends, 6) == ["A", "C", "A", "C", "A", "C"]
~~~

The simulation treats `healthy` as **state already supplied by a health subsystem**. In a real system, status can change mid-selection; you need synchronization/membership updates and policies for requests already sent to an old backend.

### 9.2. Simple Sequential Weighted Selection

~~~python
def weighted_cycle(backends: list[Backend]) -> list[str]:
    cycle: list[str] = []
    for b in backends:
        if b.healthy and b.weight > 0:
            cycle.extend([b.name] * b.weight)
    if not cycle:
        raise RuntimeError("No eligible backends")
    return cycle

cycle = weighted_cycle([Backend("A", weight=3), Backend("B", weight=1)])
assert cycle == ["A", "A", "A", "B"]
~~~

This sample expands a list by weight and can consume excessive RAM if weights are large; it only demonstrates **selection proportions**, not production implementation.

### 9.3. Snapshot-Based Least Connections

~~~python
def least_connections(active: dict[str, int]) -> str:
    if not active:
        raise RuntimeError("No backends")
    return min(active, key=lambda name: (active[name], name))

assert least_connections({"A": 12, "B": 4, "C": 9}) == "B"
~~~

A connection-count snapshot can already be **stale** the moment the function returns because other requests are choosing concurrently. A real load balancer must handle concurrent updates and may accept some approximation rather than halting the whole system for a globally exact count.

### 9.4. Request Distribution vs. Byte Distribution

Suppose A handles 5 requests of 1 KiB each; B handles 5 requests of 20 MiB each. **Request counts are equal**, yet data volume differs by thousands of times. Metrics should therefore include **request rate, active requests, latency, bytes, CPU, and errors** matching the workload.

## 10. Health Checks: Knowing Whether a Backend Should Receive Traffic

Load balancers typically maintain a set of **eligible** backends. One way to determine eligibility is **health checks**, which include:

- **Active checks**: the load balancer periodically calls a check endpoint or opens a probe connection.
- **Passive checks**: observing errors/timeouts from live traffic to evaluate backend health.

### 10.1. Liveness, Readiness, and Startup

Different questions and goals:

| Check type | Question | Example |
|---|---|---|
| **Liveness** | Is the process still functioning reasonably? | Event loop is not deadlocked |
| **Readiness** | Can this instance **accept new requests**? | Config loaded, required dependencies reachable |
| **Startup** | Has the application finished initializing? | Loaded model or completed initial state setup |

Not every load balancer or platform uses these exact three names, but **distinguishing their purposes** is vital. If a readiness endpoint always returns `200` just because the process is alive while a mandatory database is down, the load balancer may send traffic to an instance unable to serve it.

### 10.2. Overly Strict Checks Are Also Dangerous

If **all backends share the same database** and every readiness check marks itself unhealthy during a few seconds of DB slowness, the load balancer could remove **every** backend simultaneously. That does not fix the DB issue; it can turn a slowdown into a total outage.

Readiness policy must reflect **actual serving capability** and define what happens when **no healthy backends remain**. Some systems allow conditional fail-open or degraded modes, which must be deliberate decisions about **safety and availability**, not arbitrary defaults.

### 10.3. Thresholds to Prevent Flapping

A single failed probe can be caused by transient jitter. Thresholds can be used:

~~~text
3 consecutive failed checks → mark unhealthy
2 consecutive successful checks → mark healthy again
~~~

Counts and intervals depend on **desired detection time** and backend stability. If checks run every 10 seconds and require 3 consecutive failures, detection is not “instantaneous after the first failed request.”

### 10.4. Failover and In-Flight Requests

When a backend fails:

1. The load balancer stops selecting it for **new traffic** once detection/policy takes effect.
2. Requests already in progress may complete, fail, or time out.
3. Some requests may be **retried** on another backend if safe by method/business logic and policy.

**Load balancing does not guarantee zero downtime across every failure.** Especially with in-flight writes, you cannot tell whether a commit happened purely from a connection reset.

## 11. Connection Draining, Rolling Deploys, and Removing Backends

When updating an application, avoid severing in-flight requests abruptly.

~~~text
Backend A is serving
    |
    v
Place A into draining state
    |
    +-- Stop accepting new requests/connections per policy
    +-- Allow in-flight requests to finish
    |
    v
Timeout expires or in-flight hits zero
    |
    v
Shut down / reclaim A safely
~~~

### 11.1. Draining Differs from Failed Health Checks

- **Unhealthy**: the system detects that an instance is unreliable for serving.
- **Draining**: the instance may still be healthy, but it **deliberately stops taking new work** for maintenance or deployment.

These are two separate reasons to exclude an instance from new backend selection.

### 11.2. Long-Lived Connections Complicate Draining

WebSockets, streaming responses, HTTP/2 gRPC streams, or long polling can stay open for a long time. To avoid deployments waiting indefinitely, you need **graceful shutdown and deadline** policies, such as:

- Stop accepting new connections.
- Signal stream closure or use protocol cues so clients reconnect.
- Wait a reasonable grace period.
- Force-close after a controlled deadline.

You cannot guarantee every unbounded long-lived connection survives a process restart without any interruption.

### 11.3. Rolling Updates

A rollout cycle:

~~~text
N old backends are ready
  → introduce a new backend
  → wait for genuine startup/readiness
  → shift a portion of traffic
  → drain one old backend
  → repeat
~~~

Consider **minimum replicas, surge/unavailable limits, startup time, and data/API compatibility** between versions. Rolling deploys do not automatically solve database schema incompatibilities or breaking client/server API changes.

## 12. Timeouts, Retries, and Retry Storms

A reverse proxy can enforce several kinds of timeouts:

- **Connect timeout**: maximum wait time to establish an upstream connection.
- **Read/response timeout**: wait time for response data or read condition as defined by the product.
- **Idle timeout**: duration a connection/stream may remain inactive per policy.
- **Overall deadline**: total end-to-end time budget for the request.

**Avoid confusion:** `read timeout=5 s` might mean “5 seconds with zero bytes received,” not “the entire request must finish within 5 seconds”; always check the library/proxy contract.

### 12.1. Why Retries Help on Some Errors

If backend A drops the connection **before receiving the request** or a safe `GET` fails transiently, retrying can recover. But for `POST /charge-card`, if the backend already charged the card before the response was lost, retrying **without idempotency** can double-charge.

### 12.2. Idempotent vs. Safe Methods

In HTTP semantics:

- A **safe method** like `GET` is intended **not to request any business state change**; this does not forbid server logging or metrics.
- An **idempotent method** means **repeating the same request multiple times has the same intended server effect** as a single request under method semantics. `GET`, `PUT`, and `DELETE` are defined as idempotent at the HTTP method level; `POST` **is not idempotent by default**.

However, a poorly implemented `GET` can still trigger side effects; protocol semantics and **application implementation** must match. Conversely, a `POST` with an **idempotency key** and proper transaction protocol can support safe retries within a documented scope.

### 12.3. Retry Storms

Suppose 100 requests/second hit an overloaded backend. If every layer retries up to **3 times**, attempts can multiply rapidly—especially when client, gateway, and service clients **all retry**.

~~~text
Client retries 3 times
   × gateway retries 3 times
       × service client retries 3 times
   → in the worst case, up to 27 upstream attempts
      for one logical task if every layer exhausts retries.
~~~

This is a **budget-multiplication illustration**, not a claim that every request always produces 27 attempts. When a backend is failing, amplified retry traffic can make it **even harder to recover**.

### 12.4. Controlled Retry Policies

- Enforce an **overall deadline** and **retry budget**.
- Retry only transient-class errors and **requests safe to repeat**.
- Use **exponential backoff + jitter** to prevent synchronized retry waves.
- Limit **which layers are allowed to retry**; often designate one authoritative retry layer.
- Combine with a **circuit breaker** or load shedding when backends overload.
- Distinguish **failure before sending** from **ambiguous commit state**.

### 12.5. Deadline Example

A client has a total deadline of **2 seconds**; the proxy spends 1.4 seconds on the first attempt. The next attempt **must not receive another fresh 2-second budget** if the end-to-end target is 2 seconds. You must propagate/subtract the remaining budget or terminate on schedule.

## 13. Circuit Breakers, Bulkheads, and Rate Limiting

These techniques often appear alongside proxies and distributed systems, though they are not backend load-balancing algorithms.

### 13.1. Circuit Breaker

The **circuit breaker** idea: after repeated failures crossing a policy threshold, temporarily **stop sending traffic** to the troubled dependency; after a cooldown or condition, allow limited probe requests to test recovery.

~~~text
CLOSED (allow requests)
  | too many errors
  v
OPEN (fail fast / fallback)
  | retry window elapsed
  v
HALF-OPEN (limited probes)
  +-- success → CLOSED
  +-- failure → OPEN
~~~

Do not use a circuit breaker to “swallow errors”: callers still need failure visibility or meaningful fallback. Any fallback returning stale/partial data must satisfy **freshness, security, and business requirements**.

### 13.2. Bulkhead

A **bulkhead** partitions resources (queues, thread pools, semaphores, connection pools) so **one failing or overloaded workload cannot consume the entire system**.

~~~text
User API      → pool A (separate limit)
Batch export  → pool B (separate limit)
Admin API     → pool C (separate limit)
~~~

Isolating risky workloads is not about slowing down the system; it provides **fault isolation**.

### 13.3. Rate Limiting

A **rate limiter** governs allowed requests over a window, rate, or token budget. For example, **100 requests/minute per API key** can protect a backend from one overly chatty client.

Common algorithms:

- **Fixed window**: counts per window; can allow boundary bursts.
- **Sliding window**: tracks requests over a sliding window or approximation.
- **Token bucket**: refills tokens at a rate with capacity for bursts.
- **Leaky bucket**: smooths output/rate via a queuing model.

Running multiple edge proxies requires deciding between **per-instance vs. global rate limits**, whether counters are shared, and what accuracy is required.

### 13.4. Rate Limiting vs. Load Shedding

- **Rate limiting** generally enforces a **permitted quota** per client/key.
- **Load shedding** rejects excess work when the system genuinely **lacks capacity**, even if clients are within quota.

Both may return `429 Too Many Requests`, `503 Service Unavailable`, or other responses depending on protocol/policy; inspect status semantics and headers rather than guessing from a single error code.

## 14. Caching: Keeping Results to Avoid Redoing Work

A **cache** stores **reusable copies or computed results** to reduce latency, origin load, or cost.

~~~text
Client requests resource K
        |
        v
    Cache lookup
      /      \
     / hit    \ miss
    v          v
 Return       Origin computes result
 permitted       |
 copy            v
              May populate cache
                  |
                  v
              Return response
~~~

Not all data should be cached. Responses may hold **personal data, rapidly changing balances, or access-controlled information**. Correct caching must answer three questions:

1. **What is the *cache key*?**
2. **Under what conditions does this entry remain valid?**
3. **Who is permitted to receive that copy?**

### 14.1. A Cache Is a Copy, Not the Default Source of Truth

If cache holds `stock=10` while the database was updated to `stock=4`, serving `stock=10` for purchase decisions causes bugs. Distinguish:

- **Display cache:** may tolerate a few seconds of staleness in UI views.
- **Business decision source:** inventory confirmation and transaction commit must consult authoritative data/conditions as required.

**A fast cache hit does not automatically mean a correct response.** It is correct only if it satisfies **freshness, authorization, and content-variant rules**.

### 14.2. Common Types of Caches

| Type | Typical location | Typical key | Purpose |
|---|---|---|---|
| **Browser/private HTTP cache** | Client device | URL + variant metadata | Reduce network traffic, load faster |
| **Shared HTTP cache** | Enterprise proxy or edge | Request target + `Vary`/policy | Reuse responses across authorized clients |
| **CDN edge cache** | Content delivery edge near users | Configured URL/host/headers | Lower latency and origin load |
| **Reverse proxy cache** | In front of web backend | HTTP cache key | Reduce calls to app servers |
| **Application cache** | In-process or cache server | Business ID, query key | Reduce DB/compute load |
| **Database buffer/page cache** | DB/OS | Page/data block | Reduce storage I/O |

These types have **different invalidation protocols and security models**. A TTL in Redis is not an HTTP `Cache-Control` header.

### 14.3. Cache Hit, Miss, and Stale

- **Hit:** a matching entry exists and can be used per policy.
- **Miss:** no usable entry exists, or policy forces re-fetching from origin.
- **Fresh:** entry can be served directly under age/TTL rules.
- **Stale:** freshness lifetime expired; may need revalidation, refresh, or only be served under an allowed exception.
- **Eviction:** removal of an entry due to capacity or replacement policy, **not necessarily because TTL expired**.

**An entry still sitting in RAM** does not automatically mean **it is permitted to be served for the current request**.

## 15. HTTP Caching and Cache-Control Directives

HTTP defines headers that control **storability, reuse lifetime, and revalidation** of responses. Specific proxy/CDN implementations add their own policies, so core HTTP semantics matter first.

### 15.1. Public Resource Example

~~~http
HTTP/1.1 200 OK
Content-Type: image/svg+xml
Cache-Control: public, max-age=3600
ETag: "asset-v3"

<svg>...</svg>
~~~

`public` indicates the response **may be stored by a shared cache under HTTP rules** (though it does not force caching); `max-age=3600` states a freshness lifetime of **3600 seconds** relative to response age under the protocol, not simply “3600 seconds from whenever any given proxy happens to see it” if the response already has age.

### 15.2. Important Directives Table

| Directive | General meaning | Caveat |
|---|---|---|
| `max-age=N` | Maximum freshness of N seconds under HTTP | Does not force cache storage |
| `s-maxage=N` | Freshness for **shared caches** per precedence rules | Often differs from browser policy |
| `public` | Allows shared caches to store per HTTP rules | Does not make private data safe to share |
| `private` | Must not be stored by shared caches as a shared resource per semantics | Private/browser caches may still store unless restricted |
| `no-store` | Compliant caches must not store response/request per scope | Cannot undo copies written by non-compliant systems |
| `no-cache` | May be stored, but **must revalidate before reuse** per protocol | **Does not strictly mean “never store”** |
| `must-revalidate` | Once stale, must not be reused without successful validation under spec conditions | Does not mean revalidation is required while still fresh |
| `stale-while-revalidate=N` | May serve stale for an allowed window while refreshing asynchronously | Depends on support and semantic correctness |
| `stale-if-error=N` | Allows serving stale on origin errors within limit | Unsuitable for all business data |
| `immutable` | Signals resource is unlikely to change during freshness lifetime | Must pair with URL fingerprinting/versioning |

**Crucial distinction:** `no-cache` and `no-store` **are different**. To prevent storing sensitive data, review `private`, `no-store`, browser behavior, and resource properties. Never write `no-cache` assuming content can never enter a cache.

### 15.3. Public, Private, and Authorization

Example endpoint:

~~~text
GET /me/profile
Authorization: Bearer <token>
~~~

The response contains private information for user A. If a proxy caches it under the key `/me/profile` and returns it to user B, that is a **data leak**.

Under HTTP semantics, shared caches face **special restrictions** on responses to requests containing `Authorization` unless specific cache-control directives allow reuse. Yet you should **never rely solely on a generic default** if custom CDN/proxy rules might override it. Private resources need explicit policy like `Cache-Control: private` or `no-store` as appropriate, alongside proper authorization checks.

### 15.4. Cookies and Cacheability

Presence of a `Cookie` header does not universally mean HTTP responses are **never cached**, nor does absence of cookies guarantee a response is public. Behavior depends on **headers, policy, authorization, cache keys, and actual content**.

A page returning prices by **membership tier** without including the tier in the cache key can serve the wrong variant. For private or personalized content, safer practice is usually **disabling shared caching** unless every variant and protection is proven.

### 15.5. `s-maxage` vs. `max-age`

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Under HTTP semantics, a private cache uses `max-age=60` for freshness; a shared cache may prioritize `s-maxage=300`. Thus the edge can keep the response fresh longer than the browser in this example, **if cached and no other constraints override it**.

### 15.6. Cache Directives Do Not Freeze the Origin

`max-age=3600` does not make origin data **immutable for 1 hour**. It is a **policy permitting caches to reuse a stored copy for that duration**. If the origin changes price after 10 minutes, caches may continue serving the old copy while fresh under contract. This is a **freshness–performance trade-off** the product must accept.

## 16. Validators: ETag and Last-Modified

When a cache entry becomes stale, a client or cache can send a **conditional request** asking the origin: “Is the copy I hold still valid?”

### 16.1. ETag and If-None-Match

First round-trip:

~~~http
GET /articles/42 HTTP/1.1
Host: content.example.test

HTTP/1.1 200 OK
ETag: "article-42-v7"
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":42,"title":"Networks"}
~~~

After the entry needs revalidation:

~~~http
GET /articles/42 HTTP/1.1
Host: content.example.test
If-None-Match: "article-42-v7"
~~~

If the representation has not changed per the condition, the server may respond:

~~~http
HTTP/1.1 304 Not Modified
ETag: "article-42-v7"
Cache-Control: public, max-age=60
~~~

The cache combines updated metadata per HTTP rules with the **already-stored body**, avoiding re-downloading the full payload from the origin.

### 16.2. `304` Does Not Mean “Resource Missing”

`304 Not Modified` answers a **conditional retrieval**: the cached representation still matches the condition; it is **not 404** and omits the message body of a standard `200` response.

### 16.3. Strong vs. Weak ETags

- **Strong ETag** such as `"v7"` is used where byte-for-byte representation equivalence is required by standard comparison.
- **Weak ETag** prefixed with `W/`, e.g., `W/"v7"`, can indicate **semantic equivalence** even when byte representations differ in permitted ways.

Do not assume an `ETag` is always a **cryptographic hash of a file**; it is a server-generated validator conforming to policy and protocol rules.

### 16.4. Last-Modified and If-Modified-Since

Another pair:

~~~http
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
~~~

Later, the client sends:

~~~http
If-Modified-Since: Wed, 21 Oct 2015 07:28:00 GMT
~~~

The server evaluates the condition and may return `304`. However, modification timestamps have **finite resolution and precision**; if a resource changes multiple times per second, `Last-Modified` cannot always distinguish every version. Suitable ETags are often stronger for revalidation.

### 16.5. Conditional Requests and Lost Updates

`If-Match` can be used for **conditional updates**:

~~~http
PUT /documents/7 HTTP/1.1
Host: api.example.test
If-Match: "doc-v5"
Content-Type: application/json

{"title":"Revised"}
~~~

Under HTTP semantics, the server may accept the update only if the current representation matches the validator and reject mismatches with `412 Precondition Failed`. This is **optimistic concurrency control**, distinct from `If-None-Match` used to revalidate GETs.

## 17. Cache Keys and the Vary Header

A cache key answers: **Which two requests are considered to ask for the same reusable representation?**

In a shared HTTP cache, URI/method along with `Vary` fields and cache policy determine entry selection. A specific CDN may configure custom keys, ignore query parameters, or normalize paths—these choices must be verified against application data.

### 17.1. Wrong Cache Keys Serve the Wrong Data

Suppose:

~~~text
GET /products/42?currency=VND → 200 "100.000 ₫"
GET /products/42?currency=USD → 200 "$4"
~~~

If a custom cache key omits the `currency` query parameter, both requests collide on one entry → **wrong currency shown**. The same applies to `lang`, region, A/B variant, or API version.

### 17.2. Vary: Declaring Header Dependencies

For example, when the origin gzips responses if the client supports it:

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=600
~~~

`Vary: Accept-Encoding` tells caches that the selected representation depends on the `Accept-Encoding` request header. Compliant caches match this request header when selecting a stored copy, avoiding returning a gzipped payload to a client that does not support it.

### 17.3. Vary and Language

~~~http
Vary: Accept-Language
~~~

Useful when the origin picks English/Vietnamese by header. However, **key fragmentation** across many `Accept-Language` header strings can sharply lower hit ratio; if the product uses distinct URLs `/vi/` and `/en/`, path-based variants can be easier to manage in some systems.

### 17.4. Vary Is Not an Automatic Cure for User Data

Adding `Vary: Cookie` or `Vary: Authorization` tells caches to distinguish requests by those header values, but it does not by itself guarantee **access control, token secrecy, exclusion of personal data from shared cache storage, or safe reuse logic**. Private content generally requires **forbidding shared caching** or a strictly verified design.

### 17.5. Cache Key Fragmentation

Two URLs:

~~~text
/assets/app.js?utm_source=a
/assets/app.js?utm_source=b
~~~

may return identical content yet produce two separate cache keys if query strings are kept intact. A CDN can be configured to strip **tracking parameters proven not to alter the representation** to raise hit ratio. However, **never strip parameters that affect content, authorization, or security**, or you introduce cache key collisions.

## 18. Response Age, Age Header, and TTL

Suppose an edge caches a response allowed to stay fresh for 120 seconds. A request arriving after 20 seconds can use the fresh entry; a request after 150 seconds must revalidate or re-fetch.

### 18.1. Simple Age Model

\[
remainingFreshness\approx\max(0,\ TTL-age).
\]

If `TTL=120` and entry age is 45 seconds, roughly **75 seconds of freshness** remain under the simple model. HTTP actually defines **current_age** using `Date`, `Age`, transmission delays, and clock calculations; do not assume `time.now()-received_at` alone is fully spec-compliant.

### 18.2. The Age Header

A shared cache can add:

~~~http
Age: 45
~~~

to convey the protocol-estimated age of the response at send time. `Age` is not “seconds since the business object was originally created at the origin” in every domain sense; it exists for **HTTP cache age calculation**.

### 18.3. Heuristic Caching

Some caches apply **heuristic freshness** to cacheable responses lacking explicit freshness lifetimes, subject to spec rules and policy. For fast-changing or sensitive APIs, **do not rely on heuristics**; send explicit `Cache-Control` directives.

### 18.4. Eviction Before TTL

An entry with `max-age=3600` can still be evicted after 20 seconds due to memory limits or eviction policy. `max-age` is a **freshness ceiling**, not a retention guarantee that an entry stays in RAM for 3600 seconds.

### 18.5. Stale-While-Revalidate

A response:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30
~~~

allows supporting caches to serve a stale copy for **30 seconds past freshness expiration** while validating/updating asynchronously per semantics. This lowers tail latency at TTL expiration at the trade-off of **short-lived stale data**.

**Never apply blindly** to checkout prices, authorization decisions, account balances, or order status if stale reads could cause bad decisions.

## 19. CDNs: Bringing Content Closer to Users

A **Content Delivery Network (CDN)** is distributed infrastructure that serves content or processes requests through **edge** nodes to reduce latency, cut origin load, and potentially improve resilience.

~~~text
Hanoi user      ──> Edge near Hanoi  ────┐
                                         |
Singapore user  ──> Singapore Edge  ─────┼──> Origin / central service
                                         |
Paris user      ──> Paris Edge  ─────────┘
~~~

The diagram depicts **logical placement** and does not guarantee requests always hit the geographically closest edge. Actual routing depends on DNS, anycast, BGP routing, ISP peering, POP load, and CDN policies.

### 19.1. Content That Caches Well at a CDN

- Images and icons with **versioned URLs**.
- Bundled/fingerprinted CSS and JavaScript.
- Public fonts and static assets.
- Public documents updated in a controlled manner.
- Public GET APIs with well-defined freshness policies.

User/session-specific or immediately consistent content requires careful design; **having a CDN does not mean every response is automatically cached**.

### 19.2. URL Fingerprinting

Example:

~~~text
/assets/app.7ac491.js
/assets/app.e8102f.js
~~~

If every content change produces a new URL and old names are **never overwritten with different bytes**, long caching is safe:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Maintain the rule that **bytes at a published URL never change**; overwriting bytes at the same URL traps clients on stale assets. Entry HTML referencing the new hashed assets often needs shorter TTLs or revalidation.

### 19.3. Edge and Origin Shield

Some CDNs offer an **origin shield / tiered cache**: multiple edge misses query an intermediate shield cache rather than all hitting the origin:

~~~text
Edge A ─┐
Edge B ─┼──> Shield cache ──> Origin
Edge C ─┘
~~~

This reduces origin hits, while adding another intermediary whose **TTL, cache key, revalidation, and failover** policies must be understood.

### 19.4. A CDN Does Not Automatically Solve Distributed Data

A CDN edge cache is typically not the place to execute **database transactions**. An e-commerce site may cache product images at the edge while calling backend/database systems to confirm **actual inventory** and checkout pricing.

Never commit transactions violating business invariants based solely on a stale edge display snapshot.

## 20. Application Data Caching: How It Differs from HTTP Caching

A service may read data from a cache such as Redis or an in-memory map:

~~~text
GET /products/42
     |
     v
App backend
  | lookup key product:42
  v
Data cache ── hit ──> product object
  |
  +-- miss --> Database --> set cache --> return object
~~~

**HTTP caches** store HTTP representations and metadata per HTTP semantics; **data caches** store objects, records, query results, or computations under application-defined protocols. A data cache does not automatically interpret `Cache-Control` or `Vary` unless application code implements compatible logic.

### 20.1. Cache-Aside (*Lazy Loading*)

A common pattern:

~~~python
def get_product(product_id):
    key = f"product:{product_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    product = database.read_product(product_id)
    if product is not None:
        cache.set(key, product, ttl_seconds=30)
    return product
~~~

Here `cache` and `database` are **hypothetical interfaces**, not a specific library API. Concurrency, serialization, cache backend failures, negative caching, and consistency are omitted. `None` acts as a **miss marker** in this sketch; if legitimate values can be `None`, use a distinct sentinel.

### 20.2. Cache-Aside and Updates

Suppose updating a product:

1. Database update transaction commits.
2. Application **deletes/invalidates** the related cache key.
3. Subsequent requests read DB and repopulate the cache.

Yet races can happen between steps:

~~~text
Reader A: cache miss
Reader A: reads old DB version
Writer B: updates DB to new version
Writer B: invalidates cache
Reader A: writes old version back into cache
~~~

The result is **stale data re-inserted into cache** even though the writer invalidated it. Choose protocols matching consistency needs: versioned keys, atomic compare/version checks, ordered invalidation events, short TTLs, or authoritative reads on critical decisions.

### 20.3. Write-Through and Write-Behind

| Strategy | Idea | Caveats |
|---|---|---|
| **Cache-aside** | App loads and populates cache on miss | Stale values / invalidation races |
| **Read-through** | Cache layer loads from source on miss | Depends on layer availability/failure handling |
| **Write-through** | Writes coordinate across cache and source | Commit semantics and consistency if one step fails |
| **Write-behind/write-back** | Writes to cache and flushes asynchronously to source | Risk of data loss if cache fails before durable flush |

Do not confuse **CPU cache** write-through/write-back with networked application caching; the terms sound similar, but scopes and guarantees differ.

### 20.4. Negative Caching

If a nonexistent ID receives heavy repeated traffic, caching a **not found** result briefly per policy can protect the DB. In HTTP, statuses like `404` can be cacheable when spec rules permit; in application caches, explicit rules are required.

**Risk:** a newly created resource continues returning 404 until negative cache invalidates; choose TTLs and invalidation points carefully.

### 20.5. Local In-Memory Caches Across Instances

If App A holds an in-memory cache map and App B holds its own, after A updates:

~~~text
App A cache: product 42 v2
App B cache: product 42 v1
~~~

Two requests hitting two backends can return **different values**. A shared distributed cache unifies storage but still requires **invalidation, replication, fault handling, and serialization**; “using Redis” does not make updates instantaneously consistent under every failure mode.

## 21. Cache Invalidation: When Data Changes

Cache correctness depends on rules for **when a cached copy stops being valid**.

### 21.1. TTL-Based Invalidation

An entry gets an expiration lifetime:

~~~text
set(key="product:42", value=..., TTL=60s)
~~~

After 60 seconds, the entry is considered expired and reloaded. Simple to operate, though for up to 60 seconds **stale data can be served** if the source changes right after caching.

### 21.2. Event-Driven Invalidation

When a product changes, an event:

~~~text
ProductUpdated(id=42, version=19)
~~~

triggers caches to drop or update the key. You must handle **delays, dropped events, duplicate events, and out-of-order delivery**; if `version=19` arrives before stale `version=18`, do not regress state back to v18.

### 21.3. Versioned Keys

Instead of mutating a fixed key `product:42`, encode versions:

~~~text
product:42:v18
product:42:v19
~~~

If the current-version pointer is published safely, readers fetch v19 without overwriting v18. This avoids stale overwrites but still requires **discovering the latest version and cleaning up old entries**; it does not solve consistency of the version pointer itself automatically.

### 21.4. Purging and Cache Busting

CDNs often provide **purge by URL, tag, prefix, or API**. Another approach is changing the URL when an asset updates, e.g., `app.abcd.js` to `app.efgh.js`.

Purge propagation across global POPs takes time; **do not assume instantaneous global consistency** unless the provider explicitly guarantees it.

### 21.5. Choosing TTL by Data Characteristics

| Data | Typical tolerable staleness | Suggested design |
|---|---|---|
| Hashed asset logo | Long | Long cache with immutable URL |
| Public article | Minutes depending on editorial policy | TTL + revalidate/ETag |
| Product catalog | Seconds/minutes per product | Controlled caching |
| Final checkout price | Often needs live verification | Validate in transaction/authoritative source |
| Stock at order commit | Must not commit oversells from stale cache | Conditional transaction |
| Personal account info | Depends on security/requirements | Avoid shared caches unless proven safe |
| Authorization decisions | Usually strict freshness/special policy | Authz at trusted boundary, careful invalidation |

These are **design guidelines**, not universal TTL rules for every business.

## 22. Cache Stampedes and Thundering Herds

When many requests encounter a miss or simultaneous expiration on a popular key, they can **flood the origin/database together**:

~~~text
Cache key "homepage" expires
  ├── Request 1 ──> DB
  ├── Request 2 ──> DB
  ├── Request 3 ──> DB
  ...
  └── Request 1000 ──> DB
~~~

This is a **cache stampede** (a form of thundering herd). Caches normally reduce load, yet simultaneous misses can **cause sharp load spikes**.

### 22.1. Request Coalescing / Single-Flight

A **single-flight** mechanism allows only one in-flight fetch per key at a time while concurrent misses **await that shared result**:

~~~text
100 concurrent misses for key K
        |
        +--> 1 loader to origin
        |
        +--> 99 waiters sharing the result
~~~

On success, 100 origin hits collapse into 1 within the coordination scope. However, if the loader fails or hangs, you must define **timeouts, cancellation, retries, and error propagation to waiters** so none hang indefinitely.

### 22.2. TTL Jitter

If 10,000 keys are populated together with identical 300-second TTLs, they may expire together. Adding a small **controlled random offset** to TTL spreads out expirations.

Note that jitter does not cure stampedes on **a single hot key**; hot keys still need single-flight, stale serving, prefetching, or similar controls.

### 22.3. Stale-While-Revalidate and Stale-If-Error

A cache may serve an **allowed stale copy** while refreshing or when origin fails, per headers/policies and scope. This avoids stalling all callers on origin fetches at the trade-off of **freshness**.

Do not serve stale copies for **user-specific private data** or payment/authorization checks solely to lower latency.

### 22.4. Hot Keys and Sharding

An extremely popular key can saturate a single cache shard even with 100% cache hits. Replication, local in-process caches, or key splitting/read scaling can help, balanced against **invalidation fan-out** and consistency costs. Very hot data does not scale effortlessly if every reader serializes on one sync point.

### 22.5. Cache Penetration

Requests for many nonexistent keys can miss cache continuously and hit the DB. Negative caching, input validation, rate limiting, and abuse protection help shield storage. Never cache **sensitive/invalid payloads** forever just to inflate hit ratios.

## 23. Measuring Cache Benefit via Hit Ratio and Latency

Request **hit ratio**:

\[
H=\frac{N_{hit}}{N_{hit}+N_{miss}}.
\]

For example, 8,000 hits and 2,000 misses in a window:

\[
H=\frac{8000}{10000}=0.8=80\%.
\]

### 23.1. Average Latency in a Simple Model

If a cache hit takes \(t_h\) and a miss takes \(t_m\), ignoring overlap and load variation:

\[
E[T]\approx H\,t_h+(1-H)\,t_m.
\]

With \(H=0.8\), \(t_h=10\,ms\), \(t_m=200\,ms\):

\[
E[T]\approx0.8\cdot10+0.2\cdot200=48\,ms.
\]

Compared to 200 ms without caching in the baseline model, average time drops markedly. In reality, misses can be far slower when **1,000 requests hit the DB at once**, and unhelpful caches add lookup overhead.

### 23.2. Byte Hit Ratio

If 90% of requests hit cache, but the 10% misses are **large videos**, origin bandwidth can still stay high. Distinguish:

- **Request hit ratio**: share of requests served by cache.
- **Byte hit ratio**: share of client-delivered bytes served from cache per metric definition.
- **Origin fetch rate**: requests/bytes reaching the origin.

Never infer “90% origin cost savings” from an unqualified “90% hit rate.”

### 23.3. P95/P99 and Tail Latency

Mean latency may fall while the **slowest 1% of requests** still suffer cache misses, revalidations, or long timeouts. Track **median, p95, p99**, break down hit/miss/stale, and verify whether retries are inflating tail latency.

### 23.4. Hit Rate Is Not Correctness Rate

A cache with a broken key can post **99.9% hits** while serving **wrong users or wrong currencies**. Always evaluate **correctness, freshness, error rate, and security** alongside performance metrics.

## 24. Simulating a TTL Cache in Python

Let us use a cache keyed by **explicitly passed time**, making behavior deterministic without waiting on the system clock or opening sockets.

### 24.1. Minimal Cache

~~~python
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")

@dataclass(frozen=True)
class CacheEntry(Generic[T]):
    value: T
    expires_at: float

class TtlCache(Generic[T]):
    def __init__(self):
        self._items: dict[str, CacheEntry[T]] = {}

    def get(self, key: str, now: float) -> T | None:
        entry = self._items.get(key)
        if entry is None:
            return None
        if now >= entry.expires_at:
            self._items.pop(key, None)
            return None
        return entry.value

    def set(self, key: str, value: T, now: float, ttl: float) -> None:
        if ttl <= 0:
            raise ValueError("TTL must be positive")
        self._items[key] = CacheEntry(value, now + ttl)

    def invalidate(self, key: str) -> None:
        self._items.pop(key, None)
~~~

### 24.2. Tracing TTL

~~~python
cache = TtlCache[str]()
cache.set("product:42", "Version 1", now=100.0, ttl=60.0)

assert cache.get("product:42", now=120.0) == "Version 1"
assert cache.get("product:42", now=159.9) == "Version 1"
assert cache.get("product:42", now=160.0) is None

cache.set("product:42", "Version 2", now=161.0, ttl=30.0)
cache.invalidate("product:42")
assert cache.get("product:42", now=162.0) is None
~~~

These `assert` statements represent **expected outcomes of the example**, not a claim of external execution. This toy cache is not a compliant HTTP cache and omits:

- Thread safety across concurrent callers.
- Negative caching and storing genuine `None` values.
- LRU/eviction under memory bounds.
- Wall-clock vs. monotonic-clock TTL semantics.
- Cache stampede mitigation.
- `ETag`, `Age`, `Vary`, or `Cache-Control`.
- Security, tenant isolation, and key canonicalization requirements.

### 24.3. From Raw String Keys to Structured Keys

A structured design might format keys like:

~~~text
product:<tenant>:<product_id>:<locale>:<currency>:<version>
~~~

Verify that **every factor affecting content or authorization** appears in the key or separate checks. Conversely, including unnecessary high-cardinality parameters **fragments** the cache, reducing hit ratio and inflating memory.

### 24.4. Demonstrating a Cache Key Bug

~~~python
def bad_key(product_id: str) -> str:
    return f"product:{product_id}"

assert bad_key("42") == bad_key("42")
~~~

The snippet does not attempt to model full request objects; it simply illustrates how an ID-only key **cannot distinguish** VND vs. USD representations for the same ID. To fix the key structure:

~~~python
def price_key(product_id: str, currency: str) -> str:
    return f"price:{product_id}:{currency}"

assert price_key("42", "VND") != price_key("42", "USD")
~~~

Production pricing may also depend on **store, region, pricing tier, authorization**, and price version; two lines of code do not capture all business rules.

## 25. Security at Proxies and Caches: Trust Boundaries

A proxy in front of an application is often the **entry point for untrusted input**. Properly configured, it shrinks attack surface; misconfigured, it adds **extra places handling URLs, headers, TLS, and cached state**. Common risks:

### 25.1. Trusting Forged Client IP Headers

When traffic flows through a proxy:

~~~text
Client (IP C) → Reverse proxy (IP P) → App
~~~

The app sees the TCP peer as **proxy P**, not necessarily IP C. Proxies commonly forward original client metadata using headers like:

~~~http
X-Forwarded-For: 198.51.100.10
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
~~~

These are common conventions, yet **their values are trustworthy only when set/controlled by trusted proxies under sound policy**. A direct client can spoof the same headers. If an app trusts user-supplied `X-Forwarded-For` for **admin allowlisting, rate limits, or geo-blocking**, attackers can bypass controls.

### 25.2. The `X-Forwarded-For` Trust Chain

Across multiple proxies, `X-Forwarded-For` can carry a **list of addresses** appended hop by hop. Configure **known trusted proxies** and extract client IP by walking the trusted chain properly rather than blindly grabbing “the first element.”

~~~text
Untrusted client → Trusted edge → Trusted internal proxy → App
~~~

At the Internet boundary, the edge should typically **strip/sanitize untrusted forwarded headers** before appending verified information. Downstream services should trust such headers only from authorized network peers/proxies.

### 25.3. `Forwarded` and `Via`

HTTP defines the standard `Forwarded` header for hop metadata and `Via` to record intermediate proxies/gateways under protocol semantics. Do not mash them together as “guaranteed verified real IP”; each has its own syntax and purpose.

### 25.4. Host Headers and Generated URLs

If an application blindly uses untrusted `Host` or `X-Forwarded-Host` values to build **password-reset links, redirects, or callback URLs**, it may generate attacker-controlled links. Controls:

- Validate **allowed hostnames** against configured domains.
- Trust forwarded host headers only from trusted proxies.
- Never construct sensitive URLs from unvalidated input.

This shows how **proxy header handling** directly affects **application-layer security**.

### 25.5. Cache Poisoning

**Cache poisoning** occurs when an attacker tricks a cache into storing a response or variant **that should not be served to other requests**, causing subsequent users to receive it.

Conceptual cause: the origin renders output based on header `X-Theme`, yet the CDN cache key **ignores that header**. Once an attacker primes the cache with a manipulated response, normal visitors receive the unintended output.

Mitigations:

- Cache only responses matching **sharing scope and policy**.
- Include every representation-affecting input in the cache key / `Vary`.
- Normalize/validate headers, hosts, queries, and request targets.
- Never cache user-specific content without strict isolation/authorization.
- Monitor HIT/MISS behavior and test **differing requests hitting the same key**.

### 25.6. Web Cache Deception

A classic risk arises when a URL looks like a static asset, causing an intermediate cache to store it based on path/extension matching, while the application actually returns **private user data**.

Never infer public cacheability solely from “the URL ends in `.css` or `.jpg`.” **Authorization, data classification, headers, and cache policy** must align across all layers.

### 25.7. Request Smuggling and Parsing Discrepancies

When consecutive HTTP intermediaries **parse request boundaries differently**, bytes from one request can bleed into another connection/request, creating severe vulnerabilities. Prevention principles:

- Keep HTTP implementations patched and up to date.
- Strictly enforce framing rules and reject ambiguous requests.
- Normalize or reject malformed requests.
- Test parser compatibility across proxy/backend pairs.
- Restrict trust in client-supplied headers.

You do not need memorized exploit chains to grasp the core invariant: **adjacent components must agree unambiguously on message framing boundaries**.

### 25.8. SSRF via Proxies and Gateways

If an application or proxy fetches user-supplied URLs freely, attackers may abuse it to reach **internal IP addresses, cloud metadata services, or non-public endpoints**. This is *server-side request forgery* (**SSRF**).

Design defenses:

- Avoid fetching arbitrary user URLs; enforce allowlists of genuinely needed destinations.
- Resolve DNS and verify destination IPs per policy, accounting for **DNS rebinding and HTTP redirects**.
- Block access to sensitive internal networks at the **network boundary**.
- Restrict schemes, ports, protocols, and response sizes.
- Never rely on a naive URL regex as a complete network sandbox.

### 25.9. TLS Termination and Plaintext Secrets

Where TLS terminates, request bodies and tokens exist in **plaintext inside process memory**. Access logs and traces must redact **Authorization headers, session cookies, card numbers, and private data** by default. Transport encryption on the wire does not automatically protect **logs, memory, caches, or backends**.

### 25.10. WAFs and Their Limits

A WAF can spot certain malicious request shapes, yet **cannot know per-object business authorization** across every app. A syntactically valid `GET /orders/100` is still unauthorized if the caller does not own order 100. **Backend authorization remains mandatory.**

## 26. Multi-Layer Observability: Logs, Metrics, and Distributed Tracing

When a request fails, pinning down **which layer broke** can be hard:

~~~text
Browser → CDN → Gateway → LB → Service → Data cache → DB
                      ↑          ↑               ↑
                   timeout?   backend?        DB slow?
~~~

Observability layers complement each other:

### 26.1. Access Logs

A structured request log might capture:

~~~text
request_id=7f31
method=GET
path=/products/42
status=504
duration_ms=1200
upstream=app-B
upstream_duration_ms=1000
cache_status=MISS
~~~

This is an **illustrative format**, not logs from a specific product. Avoid logging tokens, cookies, sensitive query parameters, or customer data beyond permitted operational need.

### 26.2. Key Metrics

| Metric | Helps answer |
|---|---|
| Request rate (RPS) | How much traffic is arriving? |
| Error rate by status | Where are failures rising? |
| Latency p50/p95/p99 | Typical vs. tail latency? |
| Active connections/requests | Which backends carry load? |
| Queue depth | Is backlog building from overload? |
| Health check state | Which backends left the pool? |
| Retry count | Are retries amplifying an incident? |
| Cache hit/miss/stale/revalidate | Is caching helping or misconfigured? |
| Origin fetch rate/bytes | Is origin load actually reduced? |
| TLS handshake failures | Are certs, protocols, or paths failing? |

**No single metric tells the whole story.** Falling RPS might mean higher CDN hit rates, client drop-offs, or gateway rejections; correlate across layers.

### 26.3. Request IDs

A **request ID** traces one request across logs and services. The gateway can mint or validate an ID and forward it per policy while backends include it in logs. Guard against spoofed client IDs corrupting logs or metrics by generating/sanitizing at trusted boundaries.

### 26.4. Distributed Tracing

Tracing connects operation **spans** into a trace:

~~~text
Trace T
  ├─ Edge request:            140 ms
  ├─ Gateway → order API:     125 ms
  │    ├─ Validate token:     10 ms
  │    ├─ App logic:           8 ms
  │    └─ DB query:           90 ms
  └─ Send response:            5 ms
~~~

This diagram illustrates **time intervals**; never naively sum nested spans since work may **overlap**. Tracing pinpoints latency, subject to **sampling, clock skew, instrumentation overhead, and dropped spans**.

### 26.5. Trace Context Through Proxies

Standard header formats propagate trace context over HTTP, such as W3C Trace Context `traceparent` in compatible stacks. A reverse proxy can preserve or inject trace context per trust policy.

Do not treat client-supplied trace IDs as **authenticated data**; limit how they influence logging, sampling, and data correlation.

### 26.6. When Cache Hits Have No Backend Spans

A request served from CDN cache may **never appear in origin access logs**, because the origin **never received the request**. When analyzing total system traffic, combine **client/edge and origin** metrics within scope rather than looking solely at backend logs.

## 27. Status Codes Related to Proxies and Upstreams

Common HTTP status codes:

| Code | General meaning | Investigation hint |
|---:|---|---|
| **200** | Success with representation | Served from cache or origin? |
| **301/302/307/308** | Redirect per code semantics | Who emitted redirect; are scheme/host right? |
| **304** | Representation unchanged per condition | Valid cached body and validator present? |
| **401** | Authentication missing/invalid | Auth policy and forwarded headers intact? |
| **403** | Access forbidden | Rejected by proxy/WAF or backend? |
| **404** | Resource not found | Wrong route, origin 404, or negative cache? |
| **408** | Server request timeout per HTTP semantics | Distinguish client vs. proxy timeout |
| **429** | Too many requests | Which layer enforced rate limit? |
| **500** | Generic server error | Origin exception or intermediary failure? |
| **502** | Bad Gateway | Proxy/gateway got invalid upstream response or equivalent error per implementation |
| **503** | Service Unavailable | Zero healthy backends, overload, maintenance, etc. |
| **504** | Gateway Timeout | Gateway/proxy timed out waiting on upstream |

HTTP codes have **standard semantics**, while how a specific proxy **maps internal faults to codes** depends on configuration and implementation. **You cannot diagnose “the backend crashed” from `502` alone**—it might be protocol mismatch, TLS failure, connection refusal, or another intermediary issue.

### 27.1. Different Timeouts Produce Different Signals

A client timeout can surface on the client with **no HTTP status response at all**, whereas a proxy returning `504` generates **an explicit HTTP response**. Distinguish carefully:

~~~text
Client gives up on its own: no HTTP 504 necessarily exists.
Proxy times out waiting on upstream: proxy may return HTTP 504.
Backend returns 503: proxy may forward that 503 directly.
~~~

### 27.2. `Retry-After`

Responses such as `429` or `503` may carry `Retry-After` indicating a suggested wait duration per HTTP semantics. Clients must still respect **retry budgets, deadlines, idempotency, and jitter**, without treating the header as a guarantee that the next try will succeed.

### 27.3. Redirect Loops

If a proxy fails to pass `X-Forwarded-Proto`/`Forwarded` accurately along a trusted chain, the backend may assume the client arrived over plain HTTP and endlessly redirect to HTTPS while the edge already uses HTTPS:

~~~text
Client HTTPS → Proxy TLS termination → Backend HTTP
Backend misreads scheme → 301 HTTPS
Client HTTPS → Proxy ... repeats
~~~

This is a **proxy-boundary scheme-awareness misconfiguration**, not a DNS failure. Fix it by setting trusted forwarded headers, configuring canonical external scheme/URLs in the app, and checking redirect rules.

## 28. HTTP/1.1, HTTP/2, HTTP/3, and Proxies

Application-layer HTTP runs over different transport foundations:

| Characteristic | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Common transport | TCP | TCP | QUIC over UDP |
| Multiplexed streams per connection | No equivalent standard H2 stream model | Yes | Yes |
| Header representation | Text lines | Binary framing, header compression | QUIC framing, H3 header compression |
| TLS in typical web setups | HTTPS over TLS | HTTPS over TLS | QUIC integrates TLS 1.3 |
| Transport head-of-line blocking on packet loss | TCP stream affected | TCP stalls all streams on that connection | QUIC streams avoid cross-stream transport HOL blocking in applicable cases |

**Do not assume HTTP/3 always outperforms HTTP/2 on every network.** Real gains depend on RTT, packet loss, connection reuse, middleboxes, stack maturity, and workload.

### 28.1. Can Proxies Translate Versions?

A proxy can speak HTTP/2 or HTTP/3 to clients while talking HTTP/1.1 or HTTP/2 to upstreams depending on product and settings. Client and backend **do not have to share the same HTTP version** because they communicate across **two separate connection legs**.

### 28.2. How Multiplexing Affects Load Balancing

HTTP/2 carries many concurrent requests over **one client–proxy connection**. A connection-level L4 balancer pins all those streams to the same endpoint, while an L7 proxy can distribute individual requests/streams across backends per its pooling model.

Checking whether “connection counts look balanced” is therefore especially misleading under **HTTP/2, gRPC, or WebSockets**.

### 28.3. Hop-by-Hop vs. End-to-End Headers

Certain HTTP headers govern a **single connection/hop** and must not be blindly forwarded across proxies; others represent end-to-end semantics. Intermediaries must enforce header-handling rules, especially when translating HTTP versions.

Forwarding **hop-by-hop** headers onto another hop can break framing, corrupt connection state, or open security holes. “Copy every header” is never a safe generic proxy strategy.

### 28.4. WebSockets and gRPC

- **WebSockets** typically require proper protocol upgrade handling (or equivalent support), connection lifetime tuning, and idle timeouts.
- **gRPC** typically runs over HTTP/2 with long-lived streams and specific metadata/trailers.

A reverse proxy tested only with short `GET` requests often **misbehaves on long streams** if timeouts, buffering, HTTP/2 support, and draining are neglected.

## 29. Case Study: High-Traffic E-Commerce Site

An online store must:

- Deliver images and CSS/JS quickly across regions.
- Display a public product catalog updated periodically.
- Show each shopper their personal cart.
- Verify inventory and process payments safely.
- Continue serving most requests if one app instance fails.
- Prevent database overload during flash sales.

### 29.1. Proposed Logical Architecture

~~~text
                           +---------------+
Browser ------------------>| CDN / Edge    |
                           | static cache  |
                           +-------+-------+
                                   |
                                cache miss
                                   |
                                   v
                           +---------------+
                           | Reverse proxy |
                           | + WAF policy  |
                           | + routing     |
                           +-------+-------+
                                   |
                 +-----------------+------------------+
                 |                                    |
          /api/products                         /api/orders
                 |                                    |
         +-------v--------+                    +-------v-------+
         | Load balancer  |                    | API gateway / |
         +--+----------+--+                    | order route   |
            |          |                       +-------+-------+
            v          v                               |
        Catalog A   Catalog B                          v
            |          |                        Order service
            +-----+----+                               |
                  |                             transaction DB
             Data cache                        + idempotency key
                  |
               Catalog DB
~~~

This is an **illustrative architecture**, not a rigid blueprint forcing specific products or proxy tiers. Smaller systems can collapse routing/LB into one proxy with a single DB; larger ones span multiple clusters and regions.

### 29.2. Policy per Endpoint Class

| Endpoint | Data | Suggested policy | Why |
|---|---|---|---|
| `/assets/app.<hash>.js` | Public versioned file | Long shared cache, immutable URL | Cut origin traffic |
| `/images/product-42.webp` | Public versioned image | CDN cache by URL/version | Closer to users |
| `/api/products/42` | Public catalog info | Short TTL / ETag if suitable | Balance freshness & speed |
| `/api/me/cart` | Personal cart | Never shared-cache; strict authz | Prevent data leaks |
| `/api/orders` (POST) | Order creation | No shared response cache; idempotency | Avoid duplicates |
| `/api/checkout` | Payment | Authoritative transaction/validation | Business invariants |
| `/health/ready` | Serving readiness | Never cache to mask outages | LB needs live status |

These are **policy examples**, not prebuilt CDN defaults. Headers, cache keys, routes, and permissions must match actual data contracts.

### 29.3. Flash-Sale Traffic Spike

Suppose catalog requests surge from 300 to 3,000 req/s. With a 90% hit ratio under simple assumptions, roughly 300 req/s reach the origin (ignoring revalidation, coalescing, and other factors).

\[
R_{origin}\approx R_{total}(1-H)
=3000(1-0.9)=300.
\]

**However, if catalog keys expire simultaneously**, 3,000 requests can miss together in a tight window and still spike the origin. Combine TTL jitter, controlled revalidation, single-flight, or appropriate stale policies.

### 29.4. Display Price vs. Checkout Price

Displayed prices can tolerate a short TTL. At **order placement**, the backend must determine the **actual price under business rules** and prompt confirmation if prices changed. Never treat a browser-cached price as authoritative.

### 29.5. One Catalog Instance Loses Connectivity

When Catalog A becomes unhealthy:

1. Health subsystem detects the failure.
2. LB removes A from new backend selection per policy.
3. In-flight requests on A may finish or fail.
4. B absorbs traffic if capacity suffices.
5. If B overloads, apply backpressure/rate limiting or scale out rather than retrying endlessly.

### 29.6. Database Disruption

The catalog cache can keep serving **permitted stale public catalog data**. Meanwhile, Order service must never report **order succeeded** unless the transaction actually committed and commit status is verified.

This illustrates **bounded degraded mode**: keep low-risk reads available without sacrificing order correctness for fast 200 responses.

## 30. Incident Investigation: Tracing a Request Outside-In

Suppose users report:

> “Opening the product list is sometimes fast, sometimes slow, and occasionally throws a 504 error.”

Do not jump straight to “the database is slow” just because `504` appeared. Systematic workflow:

### 30.1. Separate Client Issues from Edge Responses

Identify:

- URL, method, timestamp, network region.
- Was an actual **HTTP 504 response** returned, or did the client time out itself?
- Cache status: HIT, MISS, BYPASS, STALE, REVALIDATED?
- Request ID/trace ID and which edge/endpoint handled it.

### 30.2. Locate the Slow Segment

~~~text
Client → Edge           20 ms
Edge → Gateway           5 ms
Gateway → Catalog App   40 ms
App → DB              1120 ms
Response                 ... 
~~~

If trusted tracing shows 1,120 ms in the DB, inspect queries and connection pools. If a request **HIT at the edge** yet was still slow, inspect **edge/client network, TLS, compression, or edge queuing** instead of blaming the DB.

### 30.3. Inspect LB and Health

- Are any backends **unhealthy/flapping**?
- Do weights match real capacity?
- Is there a **hot backend** caused by sticky sessions or long-lived connections?
- Is a retry storm pushing upstream RPS above client RPS?
- Are upstream or DB connection pools exhausted?

### 30.4. Inspect Caches

- Did hit ratio drop around a deploy?
- Did a cache key or `Vary` change fragment the cache?
- Did a bulk purge or simultaneous TTL expiration occur?
- Are `Authorization` requests intentionally bypassing cache per policy?
- Is negative caching holding stale 404s after creation?

### 30.5. Inspect Data Sources and Permissions

- Is the DB suffering slow queries, deadlocks, connection exhaustion, or high disk I/O?
- Are large queries missing indexes?
- Did security groups/firewalls break upstream reachability?
- Did proxy-to-backend TLS fail due to expired/invalid certificates?

### 30.6. Verify After Remediation

Do not declare victory after one successful test request. Verify:

1. Error rate returns to acceptable levels.
2. P95/p99 latency improves.
3. Retries and queue depths stabilize.
4. Origin traffic stays within capacity.
5. Cache correctness and security invariants remain intact.

Enabling caching on private user data to “improve latency” might speed responses up while **breaking security catastrophically**. Performance fixes must preserve security and business invariants.

## 31. Step-by-Step Proxy, Cache, and LB Design Plan

**Step 1 — Identify users and SLA/SLOs.** Set latency, availability, throughput, and freshness targets per endpoint. Avoid one-size-fits-all policies.

**Step 2 — Classify data.** Public static, public dynamic, private authenticated, transactional writes, long-lived streams. Document **how stale each data class may be**.

**Step 3 — Define TLS and trust boundaries.** Where does TLS terminate? Is re-encryption/mTLS used? Do backends accept traffic only from trusted proxies?

**Step 4 — Define routing rules.** Which hosts/paths route where, and how are URLs canonicalized? Control `Host` and forwarded headers.

**Step 5 — Choose L4 vs. L7 by requirements.** Do you need HTTP path routing, auth/rate-limiting, and caching, or plain transport forwarding?

**Step 6 — Choose balancing algorithms.** How do RPS/connections/CPU compare? Are backends asymmetric? Is local state requiring affinity present?

**Step 7 — Design health checks and draining.** Ensure readiness reflects real capability; add anti-flapping thresholds; handle in-flight work during graceful shutdown.

**Step 8 — Separate timeouts and retries.** Enforce end-to-end deadlines; restrict retries to safe request semantics; add backoff + jitter; avoid multi-layer retry amplification.

**Step 9 — Design cache keys and freshness.** Include every variant/auth factor; configure `Cache-Control`, `ETag`, `Vary`, and TTL per data class.

**Step 10 — Plan invalidation.** Use TTLs, purges, versioned URLs, or event-driven invalidation; protect against stampedes and stale re-population races.

**Step 11 — Protect private data.** Never leak another user’s response via shared cache; keep origin authorization; trust forwarded headers only from verified chains.

**Step 12 — Observe every hop.** Track metrics, request IDs, tracing, cache status, health, upstream latency, and error codes; keep secrets out of logs.

**Step 13 — Test failure modes.** Single backend loss, slow DB, cold cache, mass purge, rolling deploy, TLS failures, client timeouts, duplicate retries.

**Step 14 — Measure then tune.** Benchmark RPS/latency across hit/miss and payload sizes; monitor cost and access controls without trading away invariants for one metric.

### 31.1. Quick Decision Table

| Need | Suitable approach | Caveats to verify |
|---|---|---|
| One hostname serving multiple backends | Reverse proxy/LB | Health, routing, TLS, retries |
| Routing by HTTP path | L7 proxy/gateway | Needs readable HTTP |
| Forwarding TCP without reading app protocol | L4 load balancer | Cannot inspect encrypted HTTP paths |
| Global public images/CSS/JS | CDN + immutable URLs | TTL/purge and versioning |
| Slowly changing public GET APIs | HTTP cache + ETag/TTL | Vary, stale tolerance |
| Private session data | Avoid shared cache or prove strict isolation | Auth, keys, policy |
| Protecting backends from bursts | Bounded queues/rate limits/load shedding | Graceful rejection, user impact |
| Unstable backend | Health/failover/circuit breaker | In-flight requests, retry safety |
| Deduplicating client writes | Idempotency keys/transactions | Commit scope and deduplication window |
| Adding services dynamically | Service discovery + routing | Config/control plane consistency |

## 32. Common Misconceptions

| Misconception | Why it is wrong | Correct mental model |
|---|---|---|
| “Proxy and load balancer are the same.” | A proxy may simply forward; LB distributes load | Distinguish role and function |
| “A forward proxy is just a reverse proxy with flipped arrows.” | They represent opposite parties | Ask whether it serves clients or servers |
| “Using any proxy guarantees anonymity.” | Proxies/logs/headers/DNS can still leak identity | Define the actual privacy model |
| “CONNECT always decrypts HTTPS.” | CONNECT can simply tunnel encrypted bytes | Identify where TLS terminates |
| “NAT is an HTTP proxy.” | NAT rewrites packet addresses/ports; proxies can speak app protocols | Separate operating layers |
| “L4 can route by encrypted HTTP paths.” | Paths sit inside TLS-encrypted HTTP | L7 reads HTTP or needs another signal |
| “TLS to the edge means TLS to the app.” | The edge can decrypt and forward plain internal HTTP | Check each hop and trust boundary |
| “Round-robin balances CPU evenly.” | Requests vary hugely in cost | Track RPS/CPU/latency and pick accordingly |
| “Least connections is always fair on HTTP/2.” | One connection carries many streams | Account for active requests |
| “Hashing keeps every user pinned during scaling.” | Adding/removing nodes remaps keys | Plan handoff or stateless design |
| “Health check `200` proves the app works.” | Shallow checks miss broken dependencies | Readiness must reflect serving ability |
| “Unhealthy backends have zero in-flight requests.” | Detection and draining take time | Account for running work |
| “Retrying any POST is safe.” | Retries can duplicate side effects | Require idempotency/transactions |
| “Retries at every layer improve reliability.” | Retry storms amplify overload | Use budgets and deadlines |
| “A cache hit means the data is right.” | Keys/TTLs/authz may be broken | Correctness before hit ratio |
| “`no-cache` means do not store.” | It typically mandates revalidation | `no-store` forbids storage |
| “`max-age` forces caches to keep entries.” | Caches can evict early | TTL caps freshness, not retention |
| “All GET APIs should be shared-cached.” | GET responses can be private | Classify data first |
| “`Vary` automatically secures authorization.” | Vary only selects cache variants | Enforce authz and privacy policy |
| “Presence of cookies disables caching.” | Proxy/CDN config may override or ignore | Inspect headers and actual config |
| “CDNs cache every response equally.” | Rules vary by status, key, headers, config | Check cache status metadata |
| “304 means file not found.” | 304 confirms conditional cache validity | Distinguish 304 from 404 |
| “ETag is always a SHA-256 hash.” | Servers choose validator formats | Rely on protocol semantics, not assumptions |
| “Long TTL stops the origin from changing.” | Origin still updates independently | Accept bounded staleness per policy |
| “CDN purges take effect instantly worldwide.” | Propagation across POPs takes time | Verify provider guarantees |
| “Cache-aside invalidation prevents races.” | Stale readers can write back old data | Use versioning/fencing or proper protocol |
| “Cache stampedes only happen when cache crashes.” | Hot-key TTL expiry triggers them too | Use single-flight/jitter/stale policies |
| “A CDN prevents database overload.” | Misses and writes still hit DB | Monitor origin traffic |
| “Reading the first XFF entry gives real client IP.” | Clients can spoof headers | Configure trusted proxies |
| “A WAF replaces backend authorization checks.” | WAFs lack object-ownership context | Enforce authorization in backend |
| “502 always means the backend died.” | Can be protocol/TLS/upstream errors | Inspect hops and logs |
| “504 means the client timed out.” | Proxies actively generate 504s | Separate client deadlines from proxy timeouts |
| “HTTP/3 beats HTTP/2 on every link.” | Depends on network and stack | Benchmark your workload |
| “One TCP connection equals one HTTP request.” | Keep-alive and H2 multiplexing reuse connections | Count requests separately |
| “Origin logs capture all website requests.” | Cache HITs bypass the origin | Observe edge and origin together |
| “Copying all headers in a proxy is safe.” | Breaks hop-by-hop framing and leaks trust | Enforce HTTP framing/trust rules |
| “Good LB setup eliminates transaction bugs.” | DBs/queues/authz remain critical | Verify end-to-end invariants |

## 33. Applied Exercises

Solve each problem before checking the answers. Scenarios and numbers are **exercise assumptions**, not measurements from a live system. For RFC/HTTP questions, answer using **general protocol semantics** while noting stated caveats/policies.

**Exercise 1 — Identifying proxies.** A company configures employee laptops to reach external websites through a single egress server. Is that typically a forward or reverse proxy? If a website places a proxy in front of its three apps, what kind is that?

**Exercise 2 — Intermediate layers.** Name four components that may sit on the path from browser to database and state the main responsibility of each.

**Exercise 3 — CONNECT.** A client sends `CONNECT api.example.test:443` through a forward proxy. Does the proxy automatically decrypt all HTTP inside the HTTPS tunnel by default?

**Exercise 4 — Proxy vs. NAT.** At what layers do NAT and an HTTP proxy primarily differ? Can both appear together?

**Exercise 5 — Reverse proxy and origin.** Clients only know `api.example.test`. If the proxy selects App B, must the client know App B's private IP? Why or why not?

**Exercise 6 — L4 vs. L7.** A service wants to route `/images/*` to the image service and `/api/*` to the API service based on HTTP path. Which layer must the load balancer understand, assuming decrypted HTTP is inspected?

**Exercise 7 — TLS.** An edge terminates TLS from clients and sends plain HTTP to apps inside a private network. Can you claim traffic remains TLS-encrypted on the edge–app leg? Name one change needed if encryption on that leg is mandatory.

**Exercise 8 — Connections vs. requests.** One HTTP/2 client uses a single connection carrying 800 requests, while 9 other clients each open one connection with 1 request. If L4 splits **5 connections** per backend, does that prove requests are balanced evenly?

**Exercise 9 — Round-robin.** Backends A, B, and C are all healthy; each request picks the next backend. Starting from A, which backends serve the first 8 requests?

**Exercise 10 — Weighted round-robin.** A has weight 3 and B has weight 1. In an ideal proportional model over 40 requests, how many requests are A and B expected to receive?

**Exercise 11 — Least connections.** A has 8 active connections, B has 3, and C has 5; all are healthy. Whom does simple least-connections select? Why might this fall short with long-lived streams?

**Exercise 12 — Weighted least connections.** A: 12 connections, weight 4; B: 8, weight 2; C: 5, weight 1. Using score `connections / weight`, which backend has the lowest score?

**Exercise 13 — Hashing.** Why can `hash(key) % N` force many keys to switch backends when N increases? What does consistent hashing improve, and what does it not automatically provide?

**Exercise 14 — Sticky sessions.** User U always goes to App B because sessions live in B's RAM. What can happen if B crashes? Suggest a design that reduces dependence on sticky sessions.

**Exercise 15 — Health checks.** A `/health` endpoint always returns 200 even when a mandatory DB connection is broken. Does the load balancer have enough signal to conclude the instance is ready for order traffic?

**Exercise 16 — Draining.** During a deployment, why stop sending new requests to an old instance while giving active requests time to complete? How do WebSockets complicate this?

**Exercise 17 — Safe retries.** `POST /charge` successfully charged a card, but the response got lost. What consequence can arise if a gateway retries automatically without an idempotency key?

**Exercise 18 — Retry amplification.** Client, gateway, and service client each allow up to 3 attempts. In the worst case where every attempt at each layer exhausts retries below, what is the maximum multiplicative upstream attempt count?

**Exercise 19 — Deadlines.** The caller's total budget is 2 seconds. After the first attempt takes 1.6 seconds, should the retry receive an independent 2-second timeout while still claiming to meet the total deadline?

**Exercise 20 — Circuit breaker.** After repeated upstream failures, a circuit breaker trips OPEN. Must the system keep forwarding every request upstream and waiting for timeouts? What is HALF-OPEN for?

**Exercise 21 — Rate limiting.** One key is allowed 100 requests/minute. Is this backend load distribution or client rate control? Why might local limits on 10 separate proxies differ from a global limit?

**Exercise 22 — Cache types.** Distinguish browser cache, CDN/shared HTTP cache, and application data cache by location, stored data form, and main risk.

**Exercise 23 — no-cache vs. no-store.** Does `Cache-Control: no-cache` forbid caches from storing a response in all cases? Which directive explicitly instructs caches not to store?

**Exercise 24 — max-age vs. s-maxage.** Given `Cache-Control: public, max-age=60, s-maxage=300`, how do shared HTTP caches treat freshness compared to private caches?

**Exercise 25 — ETag.** A browser holds a copy with `ETag: "v5"`. Once stale, which conditional request header does the browser send to check if the origin copy changed? If unchanged, which status code may the server return?

**Exercise 26 — 304.** Why is `304 Not Modified` not equivalent to `404 Not Found`? What can a cache use upon receiving a valid 304?

**Exercise 27 — Vary.** The origin returns gzip when supported by the client and uncompressed otherwise. Why is `Vary: Accept-Encoding` needed in HTTP caching?

**Exercise 28 — Broken cache key.** `/prices/42?currency=VND` and `/prices/42?currency=USD` return different payloads, yet the CDN omits `currency` from the cache key. What bug can occur?

**Exercise 29 — Private data.** `GET /me/profile` returns the signed-in user's profile. A shared cache keys only on `/me/profile`. What is the main danger and how should policy be designed?

**Exercise 30 — TTL.** TTL is 120 seconds and entry age is 45 seconds in the simple model. How many fresh seconds remain? If memory pressure evicts the entry after 20 seconds, does TTL prevent eviction?

**Exercise 31 — Cache hit ratio.** Out of 12,000 requests, 9,000 hit and 3,000 miss. What is the request hit ratio?

**Exercise 32 — Cache latency.** Hit ratio is 75%, hits take 8 ms, and misses take 168 ms. Under the simple average latency model, what is the expected latency?

**Exercise 33 — Origin RPS.** Total CDN traffic is 5,000 RPS with a 92% request hit ratio, assuming every miss generates exactly one origin request. How many RPS reach the origin?

**Exercise 34 — Cache stampede.** A hot key expires and 500 concurrent requests miss. Name three techniques to reduce synchronized origin hits, along with one limitation of each.

**Exercise 35 — Cache-aside race.** A reader misses and reads an old DB value; a writer updates the DB and deletes the cache; the reader writes the old value back into cache. Why is single invalidation insufficient? Name one mitigation.

**Exercise 36 — Versioned assets.** Why does an immutable URL `app.7ac491.js` suit long-lived caching better than `app.js` overwritten on every deploy?

**Exercise 37 — Cache poisoning.** If responses vary by header `X-Variant` while the cache key ignores that header, why can one client corrupt what other clients receive?

**Exercise 38 — Trusted proxies.** A direct client can forge `X-Forwarded-For`. Why must a backend not blindly trust the first value in that header as the verified client IP?

**Exercise 39 — Proxy with WAF.** A well-formed request lets user A try reading an order owned solely by user B. Can a WAF reliably replace backend authorization checks?

**Exercise 40 — Status codes.** Briefly distinguish `502`, `503`, and `504`; why isn't the status code alone enough to identify which hop or backend failed?

**Exercise 41 — Redirect loops.** The edge serves HTTPS and speaks internal HTTP to the app; unaware of the external scheme, the app keeps redirecting to HTTPS. What information between proxy and app fixes this?

**Exercise 42 — CDN cache HIT.** A request is served from edge cache and never appears in origin logs. Does that mean origin logging dropped the request? Where should you observe?

**Exercise 43 — HTTP/2.** HTTP/2 multiplexes many streams over one TCP connection. Why do raw connection counts fail to reflect active HTTP requests?

**Exercise 44 — Incomplete data cache key.** An application cache keys product prices only by `product_id`, though price also depends on `region` and `customer_tier`. How must key/policy change?

**Exercise 45 — End-to-end design.** A retail API has multiple backends, a public catalog, personal carts, checkout APIs, and 10× traffic flash sales. Propose an architecture using **reverse proxy, load balancing, cache/CDN, health/draining, retries, backpressure, and tracing**. Name at least three risks the application/DB must still protect against.

## 34. Answers and Explanations

### 34.1. Proxies and Load Balancing (Exercises 1–21)

1. The company acts on behalf of multiple **clients**, using a **forward proxy** to govern outbound access. A website fronting three apps uses a **reverse proxy**; it may also balance load, though proxies are not LBs by definition.
2. For example: **CDN** caches public content near clients; **reverse proxy** terminates HTTPS and routes; **load balancer** picks an app instance; **application server** runs business logic; **data cache** reduces DB reads; **database** stores/commits authoritative state. Naming any four while distinguishing roles suffices.
3. **No.** `CONNECT` can open an encrypted tunnel where the client completes TLS directly with the target and the proxy merely forwards encrypted bytes. The proxy reads inner plaintext only if architecture explicitly performs trusted TLS interception; it still observes tunnel metadata.
4. **NAT** mainly rewrites address/port fields at network/transport layers per device policy, whereas an **HTTP proxy** parses and acts on application-layer requests/responses. One gateway can run both; they are not synonymous.
5. **No.** The reverse proxy is the public endpoint accepting client requests, knows backend membership, and connects to App B. Clients talk only to the public endpoint; backend IPs can stay private and change during scaling.
6. **L7/application-aware routing** is needed to inspect the **HTTP path**. Over HTTPS, the proxy needs readable decrypted HTTP or equivalent trusted metadata; pure L4 forwarding cannot see encrypted paths.
7. **No.** Client–edge TLS terminates at the edge; edge–app is plain HTTP under the scenario. Use **TLS/mTLS on the edge–app hop** with appropriate certificates, trust boundaries, and configuration to protect the internal leg.
8. **No.** One connection carries **800 requests**; whichever backend receives that connection handles vastly more requests than the other despite both having **5 connections**. Active requests/streams and real cost must be tracked.
9. Sequence: **A, B, C, A, B, C, A, B**. Simple per-request round-robin assumes all three are healthy with equal weights.
10. Weight ratio \(3:1\). Over 40 requests in an ideal proportional model, A receives **30 requests** and B receives **10 requests**. Exact per-request ordering varies by weighted RR algorithm.
11. Picks **B**, which has the fewest (**3 active connections**). Long-lived or HTTP/2 connections can carry many streams/requests, so connection count does not necessarily reflect CPU or request load.
12. Scores: A \(12/4=3\), B \(8/2=4\), C \(5/1=5\). **A** has the lowest score in this weighted least-connections model.
13. Changing \(N\) alters **modulo remainders across many hash values**, shifting keys to different backends. Consistent hashing **reduces remapped keys** during membership changes; it does not automatically replicate state, guarantee absolute affinity, or recover lost node data.
14. In-RAM sessions on **B** become inaccessible after failover, losing state or forcing re-login. Use a **shared session store** or an appropriate stateless design (while still securing tokens and revocation) so requests can land on any backend.
15. **No.** Checking only whether the process is alive is **liveness**, not readiness. If a DB mandatory for checkout is down, readiness/degraded-mode policy must reflect whether the instance **can genuinely serve** that traffic.
16. **Draining** stops sending new work while letting in-flight requests finish, cutting errors during rolling updates. Long-lived WebSockets/streams may not end quickly and require **deadlines, closure/reconnect signals, and graceful shutdown** rules.
17. It may **double-charge**, because the first request committed before the response vanished; without idempotency/transactions, the retry looks like a brand-new charge. Use **idempotency keys, stored receipts, and commit-state reconciliation**.
18. Under worst-case amplification: \(3\times3\times3=\boxed{27}\) upstream attempts for one logical operation. Real policies cap attempts, budgets, and retry conditions so not every call hits 27.
19. **No.** Only about **0.4 seconds** remain out of the 2-second deadline after spending 1.6 seconds, before overhead. Retries must receive the **remaining budget** or abort if insufficient; granting another full 2 seconds violates the end-to-end deadline.
20. While OPEN, the breaker can **fail fast or run an approved fallback** rather than waiting for upstream timeouts. **HALF-OPEN** admits limited probe requests to test whether the upstream has recovered enough to close the breaker.
21. This is **client/key rate limiting**, distinct from distributing load across backends. If 10 independent proxies each enforce 100/min without shared state, a key may get **more than 100/min globally** depending on routing; global vs. local scope must match requirements.

### 34.2. HTTP Caching, CDNs, and Freshness (Exercises 22–37)

22. **Browser cache** stores HTTP copies per-client; **CDN/shared HTTP cache** serves multiple clients so data isolation and `Vary` are critical; **application data cache** stores objects/query results under business keys and explicit invalidation without automatically implementing HTTP caching semantics.
23. **No.** `no-cache` generally permits storage while requiring **revalidation before reuse** under HTTP semantics. The **`no-store`** directive instructs compliant caches **not to store** per scope.
24. Private caches may use `max-age=60`; shared caches are given **`s-maxage=300`** with appropriate precedence. Other directives and conditions can still restrict storage or reuse.
25. The browser sends **`If-None-Match: "v5"`**. If the validator matches, the origin may return **`304 Not Modified`**, letting the cache reuse the stored body with updated metadata.
26. `304` confirms **unchanged representation on a conditional request**; `404` means resource not found. With a valid 304, the cache reuses the **stored body** and refreshes response metadata per HTTP rules.
27. `Vary: Accept-Encoding` tells caches to key representations by the **Accept-Encoding request header** so compressed payloads are not mistakenly sent to non-supporting clients.
28. The CDN may return **VND prices to USD users** or vice versa due to **cache key collision across distinct representations**. Include currency in the cache key or enforce an equivalent verified policy.
29. **User B could receive User A's profile**, breaking confidentiality and authorization. **Prevent shared caching of private responses** (e.g., `Cache-Control: private` or `no-store` as appropriate), guard Authorization/Cookies, and enforce backend authorization. Relying on `Vary` alone is insufficient.
30. \(120-45=\boxed{75}\) seconds remain under the simple model. **No**, entries can be evicted before TTL due to memory pressure or eviction policy; TTL limits freshness, not retention.
31. \(\frac{9000}{12000}=0.75=\boxed{75\%}\) request hit ratio.
32. \(0.75\times8+0.25\times168=6+42=\boxed{48\text{ ms}}\) under the simple average model, ignoring load changes and cache overhead.
33. Miss ratio \(1-0.92=0.08\); origin sees \(5000\times0.08=\boxed{400\text{ RPS}}\) assuming **one origin request per miss**.
34. Examples: **single-flight/coalescing** (limit: loader failure affects all waiting callers), **stale-while-revalidate** (limit: serves stale data briefly, unsuitable where strict freshness is required), **TTL jitter** (limit: does not prevent stampedes on a single hot key). Prewarming helps too, provided refresh load is bounded.
35. Readers can **read stale state before the writer updates**, then overwrite cache after the writer invalidates. Mitigations: **versioned cache keys**, version-checked CAS updates, ordered invalidation, or serialized commit/update protocols; short TTLs only bound exposure duration.
36. Fingerprinted URLs support **immutable caching**: every content change yields a fresh URL while old cached URLs remain accurate. Overwriting `app.js` attaches different contents to one key over time, requiring careful TTL/revalidation/purging.
37. If output depends on `X-Variant` while the cache key omits it, one client can populate the cache with **their own variant's response**, which later clients receive erroneously. Sanitize inputs, include variants in **key/`Vary`**, and cache only shareable responses.

### 34.3. Security, Diagnostics, and Architecture (Exercises 38–45)

38. Direct clients can **forge that header**, so it is untrusted evidence. Backends must accept client IP metadata only from **trusted proxies** configured in a known trust chain, rather than grabbing the first address blindly.
39. **No.** A WAF inspects request shapes, whereas a well-formed request can still violate **resource ownership**. The backend must verify user A is authorized to read that specific order.
40. **502 Bad Gateway** generally relates to an invalid upstream response or equivalent proxy/upstream fault; **503 Service Unavailable** signals temporary unavailability/overload; **504 Gateway Timeout** means the gateway received no timely upstream response. **Status alone does not pinpoint which hop failed**; inspect logs, traces, and health metrics.
41. Forward the **external scheme** reliably—such as `Forwarded` or `X-Forwarded-Proto` set by trusted proxies—and configure the app's canonical external URL. Backends must reject untrusted scheme headers sent by arbitrary clients.
42. **Not necessarily a logging bug.** Edge cache HITs **do not hit the origin**, so origin logs rightly omit them. Combine **edge/CDN metrics and logs** with origin logs per scope.
43. One HTTP/2 TCP connection multiplexes **many independent streams**, each carrying its own request and lifecycle. Thus “one connection” no longer means “one active request”; balancing and metrics should track active streams/requests or workload cost.
44. Keying only on `product_id` collides across regions and tiers. Expand the key to distinguish **`product_id + region + customer_tier`** (plus version/authorization if applicable), or **bypass shared caching** where safe keying cannot be guaranteed. Guard against leaking tier/privilege differences across users.
45. One architecture:

    - **CDN** caches fingerprinted static assets and public catalog views with appropriate TTL/ETags and variant cache keys/`Vary`.
    - **L7 reverse proxy** terminates TLS, validates trusted hosts/headers, routes by path, and applies WAF/rate limits.
    - **Load balancer** distributes traffic across stateless backends by capacity-aware algorithms, using readiness probes and draining during rolling deploys.
    - **Personal carts and checkout** bypass shared response caches; enforce backend authn/authz and execute authoritative DB transactions verifying live price and stock.
    - **Retries** apply only to safe/idempotent calls with deadlines, budgets, backoff, and idempotency keys on order creation/payment.
    - **Backpressure** enforces bounded queues, pool caps, and load shedding under saturation to prevent retry storms.
    - **Observability** spans edge to origin: request IDs, traces, p95/p99 latency, cache HIT/MISS, retries, health, and DB latency.
    - **Remaining app/DB risks**: lost updates/overselling from flawed DB transactions; duplicate charges when acks are lost; data leaks from flawed cache keys; blindly trusting forwarded headers; DB single point of failure; cache invalidation races; multi-region consistency gaps.

## 35. Self-Assessment Checklist

- [ ] I can trace the path client → DNS/edge/proxy → backend → response.
- [ ] I know one connection can carry multiple HTTP requests/streams.
- [ ] I can distinguish **forward proxies** from **reverse proxies** by whom they represent.
- [ ] I can explain `CONNECT` and when an HTTPS tunnel is not decrypted by the proxy.
- [ ] I do not confuse **proxies, VPNs, and NAT**.
- [ ] I know reverse proxies can route, terminate TLS, cache, and balance load.
- [ ] I can distinguish **API gateways, WAFs, CDNs, ingress, and service meshes** by responsibility.
- [ ] I can distinguish **L4** from **L7**, especially when routing by HTTP path.
- [ ] I can explain **TLS termination, re-encryption, and TLS pass-through**.
- [ ] I know how round-robin, weighted round-robin, and least-connections pick backends.
- [ ] I understand the limits of connection-count balancing under HTTP/2.
- [ ] I know consistent hashing reduces remapping without automatically migrating state.
- [ ] I understand **session affinity** and the risks of keeping sessions in backend RAM.
- [ ] I can distinguish **liveness, readiness, and startup checks** by goal.
- [ ] I know poorly tuned **health checks** can cause flapping or drop all backends at once.
- [ ] I can explain **draining/graceful shutdown** during rolling deploys.
- [ ] I distinguish **connect/read/idle timeouts** from end-to-end deadlines.
- [ ] I understand why **retrying side-effecting POSTs** requires idempotency or explicit protocols.
- [ ] I can calculate multi-layer retry amplification.
- [ ] I understand **circuit breakers, bulkheads, rate limiting, and load shedding**.
- [ ] I know caches hold **copies** requiring explicit keys, freshness rules, and authorization boundaries.
- [ ] I can distinguish **browser cache, shared HTTP cache, CDN cache, and application cache**.
- [ ] I understand **hit, miss, fresh, stale, and eviction**.
- [ ] I distinguish `Cache-Control: no-cache` from `no-store`.
- [ ] I understand `public`, `private`, `max-age`, `s-maxage`, and `must-revalidate`.
- [ ] I grasp `stale-while-revalidate` and the limits of serving stale data.
- [ ] I can explain **ETag/If-None-Match** and `304 Not Modified`.
- [ ] I understand how `If-Match` supports conditional updates.
- [ ] I know how `Vary` and cache keys control variant selection.
- [ ] I recognize the risk of **exposing private profiles via shared caches**.
- [ ] I know TTL neither guarantees retention duration nor prevents origin changes.
- [ ] I can compute **hit ratio, origin RPS, and average latency** in simple models.
- [ ] I distinguish **request hit ratio** from **byte hit ratio**.
- [ ] I know CDNs cut origin load without automatically solving transactional state.
- [ ] I can explain **cache-aside, invalidation, versioned keys, and stale write-back races**.
- [ ] I recognize **cache stampedes** and approaches like single-flight, jitter, and stale serving.
- [ ] I understand why **X-Forwarded-For/Host/Proto** are trustworthy only from configured proxies.
- [ ] I understand the principles behind **cache poisoning, web cache deception, and SSRF**.
- [ ] I never treat a WAF as a substitute for application authorization checks.
- [ ] I broadly distinguish `502`, `503`, `504`, `429`, and `304`.
- [ ] I know edge cache HITs do not automatically appear in origin logs.
- [ ] I understand the role of metrics, request IDs, and distributed tracing across hops.
- [ ] I know HTTP/2 multiplexing and HTTP/3 QUIC affect connections and proxies.
- [ ] I can design a request path with appropriate **LB, CDN, cache policy, TLS, security, and observability**.
- [ ] I understand intermediate layers **do not automatically prove** business invariants, transactions, or authorization correctness.

**Key Takeaway:** A **proxy** acts on a party's behalf to forward traffic and enforce policy at trust boundaries; **load balancing** distributes connections or requests across backends; **caching** keeps permitted reusable copies to cut latency and origin load. These three mechanisms often work together inside reverse proxies, CDNs, gateways, and service meshes, yet they must be engineered with **clear scope, accurate health checks, bounded timeouts/retries, exact cache keys and freshness rules, full authorization, and end-to-end observability**. A fast system that returns **another user’s data**, executes **duplicate transactions**, or sends **thousands of simultaneous misses straight to the database** is still broken. Understanding each layer’s exact responsibility is foundational to building reliable networked services.
