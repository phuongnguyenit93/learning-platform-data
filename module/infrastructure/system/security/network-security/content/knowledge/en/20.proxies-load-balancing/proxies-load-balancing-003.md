# Layer 4 and Layer 7 Load Balancers: Distribution Mechanisms, Security, and Operations

## 1. What Problems Do L4 and L7 Load Balancers Solve?

A **load balancer (LB)** distributes traffic from clients across one or more backends according to policy, improving **serving capacity, availability, scalability, and ingress control**. Depending on the architecture, an LB can be hardware, software, a cloud service, or a proxy cluster. A service address can be published via a **virtual IP (VIP)**, DNS name, Anycast, or a provider-managed endpoint.

Two common models:

- **Layer 4 (L4) load balancing:** routes a **transport-layer flow**, primarily using **IP, TCP/UDP, and connection/flow state**. L4 can forward via NAT, direct server return, or TCP proxying; it does not necessarily understand HTTP.
- **Layer 7 (L7) load balancing:** understands **application protocols** such as HTTP/HTTPS and can route by **hostname, URL path, method, headers, cookies, gRPC metadata**, and application policy once the required information is readable at the LB.

Within the **SECURITY_NETWORK_SECURITY** module, L4/L7 LBs also act as **trust-zone demarcation points** spanning the Internet, DMZ, applications, DNS, firewalls, IDS/IPS, and cloud infrastructure. Choosing an LB is not just about throughput; poor design can **expose origins, trust spoofed source headers, bypass WAFs, mix Dev/Prod traffic, or break sessions during failover**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the **L4/L7 boundary** via TCP/UDP and HTTP/HTTPS flows without treating product labels as absolute definitions.
2. Distinguish **NAT, full-proxy, DSR, TLS passthrough, and TLS termination**.
3. Select **distribution algorithms**, health checks, session persistence, and connection draining for each workload.
4. Analyze **source IP, PROXY protocol, Forwarded/X-Forwarded-For**, trust boundaries, and authentication requirements.
5. Design HA, failover, zone awareness, symmetric routing, segmentation, and IDS/IPS visibility.
6. Troubleshoot 502/503/504 errors, connection resets, sticky sessions, gRPC/WebSockets, and DDoS issues.
7. Build ALLOW/DENY tests, offline distribution examples, runbooks, and change plans with rollback.

## 2. Layer 4 and Layer 7 Are Functional Classifications, Not Two Sealed Boxes

| Aspect | L4 LB | L7 LB |
| --- | --- | --- |
| Typical decision unit | TCP connection or UDP flow | HTTP request, stream, or application transaction per capability |
| Inspected information | Source/dest IP, TCP/UDP port, protocol, flow state | HTTP Host/authority, path, method, headers, cookies, request metadata |
| Must decrypt TLS to read HTTP? | No, when operating purely at L4 | **Yes**, when routing depends on HTTP inside TLS; the LB/proxy must validly terminate/decrypt TLS |
| TCP handling | Can forward packets or terminate TCP like a proxy | HTTP reverse proxies usually terminate TCP/TLS and open backend connections |
| Distribution within one connection | Usually pins the entire flow to one backend | Can distribute per HTTP request/stream if supported |
| Arbitrary TCP/UDP support | Generally well suited | Only if the proxy understands and implements the protocol |
| HTTP-aware WAF/auth | Unavailable if inspecting only TCP/UDP | Can integrate WAF, routing/auth policies, though not automatically |
| Processing overhead | Typically less parsing | Parsing, buffering, TLS, logging, and policies consume CPU/RAM |

**Terminology warning:** A product marketed as an "L4 LB" may still offer **HTTP health checks**, inspect TLS handshakes, or read SNI from **ClientHello** without decrypting HTTP. Conversely, an "L7 reverse proxy" may support TCP passthrough. Evaluate the **actual data path in use**, not just the product name.

### 2.1. Flow Comparison Example

~~~text
Client 198.51.100.50:51515
  -> VIP 203.0.113.10:443

L4:
  IP/TCP flow -> selects backend 10.20.10.11:443
  Maintains flow affinity for the return path.

L7:
  Accepts TLS connection and reads HTTP after valid decryption.
  GET /images/logo.png, Host: shop.example.org -> static pool
  POST /checkout, Host: shop.example.org -> checkout pool
~~~

The **198.51.100.0/24** and **203.0.113.0/24** prefixes are reserved for documentation; **example.org** is an example domain. These are not public IPs for production services.

## 3. Basic Architecture Diagrams

### 3.1. L4 Balancing Multiple Backends

~~~mermaid
flowchart LR
    C["Client / TCP or UDP"] --> VIP["VIP :443"]
    VIP --> LB["L4 Load Balancer"]
    LB -->|"Flow A"| A["Backend A"]
    LB -->|"Flow B"| B["Backend B"]
    LB -->|"Flow C"| D["Backend C"]
~~~

L4 typically pins each flow to a backend—for example using the **TCP 5-tuple** (source IP/port, destination IP/port, and transport protocol). Because different flows may hit different backends, applications need **state sharing, replicated databases, or session persistence** if not designed to be stateless.

### 3.2. L7 Routing by HTTP Content

~~~mermaid
flowchart LR
    C["HTTPS Client"] --> LB["L7 Reverse Proxy / LB"]
    LB -->|"Host api.example.org, /v1/"| API["API Pool"]
    LB -->|"Host shop.example.org, /checkout"| CK["Checkout Pool"]
    LB -->|"Host shop.example.org, /assets/"| ST["Static Pool"]
    LB -. "WAF / Auth / Rate policy" .-> SEC["Security controls"]
~~~

L7 can switch backends per **request**, not just per initial connection. However, this is **not guaranteed** across every product or protocol: long-lived gRPC streams, WebSocket upgrades, or connection pinning may keep one backend handling many requests/messages over time.

### 3.3. A Critical Point That Must Be Explained

An HTTP request can traverse multiple hops:

~~~text
Browser --TLS 1--> CDN/WAF --TLS 2--> L7 LB --TLS 3/mTLS--> Service
                                                   |
                                                   +--> Database
~~~

**TLS 1, TLS 2, and TLS 3 are distinct security segments**, not three names for the same session. Certificates, ciphers, forward secrecy, log access, and plaintext visibility points must be controlled separately. If LB → Service uses internal HTTP, assess the network boundary and decrypted data exposure explicitly.

## 4. L4 Models: NAT, Full-Proxy, and Direct Server Return

Not all L4 LBs forward packets the same way. Three models explain **round-trip paths** and required state.

### 4.1. Destination NAT (DNAT)

The LB receives packets destined for the VIP and rewrites the **destination IP/port** to the chosen backend. Return traffic must traverse the corresponding reverse translation, typically back through the LB or a matching NAT/routing design.

~~~text
Before DNAT:
  198.51.100.50:51515 -> 203.0.113.10:443

After DNAT:
  198.51.100.50:51515 -> 10.20.10.11:443

Return via LB:
  10.20.10.11:443 -> 198.51.100.50:51515
  LB translates back to source VIP 203.0.113.10:443.
~~~

If the backend does not return through the LB without an appropriate mechanism, the client may see the wrong source IP or the **LB loses state**. Using DNAT/SNAT requires verifying NAT tables, routes, and policy ordering.

### 4.2. Full-Proxy TCP

The LB **terminates the client TCP connection** and opens a **separate TCP connection to the backend**:

~~~text
Client ---- TCP connection #1 ----> L4 TCP proxy
                                  L4 TCP proxy ---- TCP #2 ----> Backend
~~~

Although it manages two connections, this proxy is still considered **L4** if it does not inspect or parse HTTP. The backend may see the **LB's IP** instead of the real client IP; passing source metadata requires a supported, trusted mechanism.

### 4.3. Direct Server Return (DSR)

In **DSR**, the LB typically handles **inbound** traffic while the backend **sends responses directly to the client** in an architecture with matching VIP/routing setup:

~~~mermaid
flowchart LR
    C["Client"] -->|"Request"| L["L4 LB"]
    L -->|"Select backend"| B["Backend with VIP/DSR setup"]
    B -->|"Direct response"| C
~~~

DSR can offload return bandwidth from the LB, but requires precise backend/ARP/ND/VIP, source IP, and routing configuration. **Asymmetry here can be an intentional design**; verify that no stateful firewall, NAT, or IPS expecting bidirectional traffic sees only one direction.

### 4.4. Trade-off Table

| Dataplane type | Benefits | Operational risks |
| --- | --- | --- |
| DNAT | Clear VIP/flow mapping; can preserve source IP | Return routing, conntrack/NAT state, proper SNAT placement |
| L4 full-proxy | Decouples client/backend TCP; better timeout/buffer control | Loses direct source IP; dual sockets/timeouts; CPU/RAM cost |
| DSR | Direct backend return; reduces LB egress load | Complex VIP and return path; IDS/IPS may see only one direction |
| Stateless / platform packet steering | Reduces per-node state | Requires verifying hashing, protocol support, fragmentation, and failover |

**Never assume DSR is inherently safer or faster in every system.** Dataplane selection must weigh software/ASIC capabilities, real throughput, security policies, connection counts, NAT, observability, and failover.

## 5. How Does an L7 Reverse Proxy Process HTTP?

An L7 LB receives requests per **application protocol**, selects an upstream, and returns the response to the client. It can **read URI, Host/authority, method, headers, cookies**, enforce policies, and connect to the appropriate backend.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as L7 Reverse Proxy
    participant A as Application Backend
    C->>P: HTTPS: GET /api/v1/orders, Host: api.example.org
    P->>P: TLS termination, route/auth/rate/WAF policy
    P->>A: HTTP or TLS to selected upstream
    A->>P: Response status + body
    P->>C: HTTPS response
~~~

### 5.1. Host, Path, and Method Routing

| Criterion | Example | Risk if mishandled |
| --- | --- | --- |
| **Hostname / authority** | `api.example.org` → API pool | Host header spoofing; default vhost routing to wrong backend |
| **Path prefix** | `/admin/` → admin service | Path normalization/encoding mismatch between proxy and backend |
| **HTTP method** | `POST /upload` gets dedicated limits | Misblocking or bypassing via HEAD/OPTIONS/other methods |
| **Header** | `X-API-Version: 2` → service v2 | Client can forge headers if uncontrolled |
| **Cookie/identity** | Sticky route via signed cookie | Session fixation, cookie theft, or wrong scope |
| **gRPC method** | `/package.Service/Method` | HTTP/2 streams, deadlines, and auth metadata must align |

**L7 routing must enforce a clear default-deny / default-safe backend.** Requests with an unpublished Host/authority must never fall into an admin pool simply as a catch-all rule. Admin paths require **independent authentication, authorization, and network policies**, never obscurity by URL.

### 5.2. Reverse Proxy vs. Forward Proxy

- **Reverse proxy** stands in front of servers/applications on behalf of the service; commonly used as an L7 LB.
- **Forward proxy** stands on the client side to reach external targets under egress policies.

They may share software yet **do not share trust boundaries**. A reverse proxy misconfigured into an **open forward proxy** can be abused to reach internal or external destinations.

### 5.3. Request Routing Does Not Guarantee Authentication

An L7 LB can validate JWTs, mTLS client identities, OIDC, or external auth services when configured. Without configuration, it only **distributes traffic**. Ensure backends **never blindly trust client-sent headers**, and sensitive operations still authenticate/authorize per the threat model.

## 6. L4 vs. L7 Decision Matrix

| Need | Typically suitable choice | Rationale and notes |
| --- | --- | --- |
| Custom non-HTTP TCP protocol | **L4** or protocol-specific proxy | Avoids HTTP parsing; preserves payload compatibility |
| Arbitrary UDP protocol | **L4 UDP flow** | Track flow timeouts, fragmentation, and source affinity |
| HTTP API routing by path/host | **L7** | Exposes application attributes for routing or blocking |
| WAF, URL normalization, HTTP rate limiting | **L7** with WAF/HTTP enforcement | Must terminate TLS properly and manage false positives |
| TLS passthrough to backend | **L4** or TCP/SNI-aware passthrough | LB does not read encrypted HTTP; backend holds private key |
| Multi-tenant microservices, header-based canary | **L7** | Request-level routing, auth, and observability |
| High TCP connections/sec, minimal app logic | **L4** can be efficient | Benchmark on actual workload; never assume superiority |
| HTTP/2, gRPC, streaming | **L7** when request/stream policies are needed | Verify HTTP/2-to-upstream, grpc-timeout/trailers, stream lifetimes |
| HTTP/3/QUIC needing HTTP policies | **QUIC/HTTP/3-aware L7** | UDP L4 sees only limited flow/headers, not HTTP/3 payloads |
| Preserving client IP to application | Depends on dataplane: DSR/DNAT, transparent proxy, or protected headers | Verify source at backend; never trust client-set XFF |
| DNS, mail, database, or stateful protocols | L4 or protocol-aware LB | Health, session pinning, protocol correctness, and HA differ |

**No single choice is universally best.** Many architectures place **L4 in front of L7**: L4 distributes TCP/UDP across an L7 reverse proxy tier, which then routes HTTP to backends. Clearly document **NAT/source identity, health checks, TLS endpoints, logs, and security policy order** across each hop.

## 7. Load Balancing Algorithms and Backend Fairness

Selecting a backend must consider **per-host capacity, health state, request duration, active connections, and session state**. An algorithm's name alone does not guarantee optimal behavior.

| Algorithm | Idea | Best suited for | Limitations |
| --- | --- | --- | --- |
| **Round robin (RR)** | Cycles through healthy backends sequentially | Relatively uniform request/connection costs | Ignores heavy vs. light requests and long-lived connections |
| **Weighted round robin** | Allocates turns proportionally to weights | Backends with differing CPU/RAM capacity | Static weights may lag real-time load |
| **Least connections** | Picks backend with fewest active connections | Varying TCP connection durations | One HTTP/2 connection can hold many streams; conn count ≠ CPU |
| **Weighted least connections** | Combines connection counts and relative capacity | Heterogeneous pools | Requires consistent capacity/connection accounting |
| **Least requests / least outstanding** | Balances by active in-flight requests | Varying HTTP request durations | Depends on L7 telemetry, queues, and product specifics |
| **Consistent hashing** | Maps key → backend relatively stably | Cache locality / session affinity | Hot keys cause skew; pool changes still remap some keys |
| **Source IP hash** | Uses client IP to pick backend | Simple affinity needs | CGNAT/proxies collapse thousands of users onto one source IP |
| **Random / power-of-two choices** | Picks randomly or compares small samples | Large pools and suitable workloads | Depends on comparison metric used |
| **Latency-aware / adaptive** | Adjusts by observed quality and load | Systems with reliable metrics/feedback | Noisy metrics cause oscillation; needs guardrails |

### 7.1. Weighted Round Robin Example

~~~text
Pool of 3 backends:
  A: weight=3
  B: weight=2
  C: weight=1

Expected distribution over many turns:
  A ~ 50%
  B ~ 33.3%
  C ~ 16.7%

This does NOT mean every consecutive group of 6 requests hits exact ratios,
nor does it mean A can process 3x the work of C.
~~~

**Weights express distribution policy, not capacity measurements.** If A receives heavier requests, A can still overload even when selection ratios match weights.

### 7.2. Algorithms Must Account for Failures and Scaling

When a backend is marked unhealthy, every algorithm must update the **eligible pool**. When a node returns after restart, immediately sending full traffic to cold caches or uninitialized DB pools can trigger **flapping and cascading overload**. Use **slow start/warm-up**, connection/request caps, readiness gates, and SLI monitoring.

When scaling out, consistent hashing reduces remapped keys compared to simple modulo hashing, yet does not eliminate **cache warmup, shard movement, and hot-key** impacts. For stateful workloads, verify how the service handles traffic shifting across backends.

## 8. Health Checks: Distinguishing Alive, Ready, and Actually Serving

A health check tests **whether a backend qualifies to receive traffic**. Two common forms:

- **Active health check:** the LB proactively sends TCP, HTTP/HTTPS, gRPC health, or supported protocol probes.
- **Passive health observation:** the LB detects failures from real traffic—connection errors, timeouts, resets, or configured status codes.

An **L4 LB can use HTTP health probes** even when its dataplane does not parse HTTP traffic. What defines L4 vs. L7 is **how user traffic is processed**, not just the probe type.

### 8.1. Liveness, Readiness, and Actual Health

| Check | What it measures | What it does NOT guarantee |
| --- | --- | --- |
| TCP port open | Process/listener accepts TCP | HTTP handlers/DB/queues work properly |
| HTTP 200 from `/healthz` | Health endpoint responds successfully | Checkout/login/search work; dependencies may be mocked |
| Readiness endpoint | Backend can accept work per app logic | All dependencies for all requests are healthy |
| Deep synthetic probe | A test business journey completes | Every user group, region, or tenant succeeds |
| Passive error ratio | Real requests encounter errors | Can be skewed by client errors, uneven traffic, or sampling |

**Liveness and readiness serve different purposes.** An application may be alive while warming caches, running migrations, or initializing connection pools and thus **not yet ready**; the LB should withhold traffic until confirmed. Conversely, running deep checks with side effects or coupling to a shared failing dependency can cause the **entire pool to be evicted**, turning a partial issue into a wider outage.

### 8.2. Hysteresis and Preventing Health Flapping

~~~text
Health-check interval:    5 seconds (example)
Unhealthy threshold:      3 consecutive failures
Healthy threshold:        2 consecutive successes
Timeout:                  2 seconds (example)
Action when unhealthy:    Stop new assignments; handle existing flows per policy
Action when healthy:      Warm-up/slow-start before taking full load
~~~

These are **illustrative figures**, not default recommendations. Overly sensitive settings cause flapping; overly slow ones send traffic to dead nodes. Choose thresholds matching **RTO, backend latency, probe load, failure domains, and protocol characteristics**.

### 8.3. When All Backends Are Unhealthy

Products may **fail closed** (return 503/no destination), pick a **fallback pool**, use a **last-resort** mode, or behave otherwise per configuration. Never assume "send traffic to unhealthy backends anyway" automatically improves availability. In sensitive systems, know the **fail-open/fail-closed semantics** and security impact of fallbacks: never fall back to **Dev** or unverified backends.

## 9. Connections, Requests, Sessions, and Persistence

**One connection is not one request.** HTTP/1.1 keep-alive sends sequential requests on a single TCP connection; **HTTP/2** multiplexes concurrent streams; **HTTP/3** uses QUIC streams. Conversely, a single user journey may open multiple connections.

### 9.1. Different Layers Balance Different Units

~~~text
L4 TCP:
  1 TCP connection (client ↔ VIP) -> backend A
  HTTP requests inside that connection typically stay on backend A.

L7 HTTP/1.1:
  Request #1 -> backend A
  Request #2 -> backend B
  When the proxy handles per-request routing and policy permits.

L7 HTTP/2:
  Streams #1, #3, #5 on one client connection
  can select different upstreams if supported by architecture.
~~~

**WebSocket** typically upgrades from HTTP/1.1 to a long-lived connection (or uses HTTP-version-appropriate mechanisms); after upgrade, the LB must preserve backend binding for the session/stream. gRPC **unary** and **streaming RPCs** have distinct lifecycles: draining a backend can terminate long-lived streams even while health probes return OK.

### 9.2. Sticky Sessions / Session Affinity

| Mechanism | Benefit | Risk |
| --- | --- | --- |
| Source IP affinity | No app code changes required | CGNAT, mobile roaming, reverse proxies masking source IP |
| L7 cookie affinity | Easily pins a user/browser to a pool node | Cookies need proper Secure/HttpOnly/SameSite flags, scope, and lifetime |
| Session/user ID hash | Preserves identity locality | Key skew, PII, hot users, remapping when nodes leave |
| Shared session store | Backends stay relatively stateless; easier node replacement | Store dependency, latency, and store security |

**Affinity is not authorization.** A routing cookie or header must never allow a user to access another user's session. If the app keeps all session state in a single node's RAM, sticky routing alone does not solve **failover, node shutdown, and session loss**.

### 9.3. Connection Draining and Graceful Shutdown

When deploying or removing a backend:

1. Mark the backend **not ready / draining**, stopping new connections/requests per LB capabilities.
2. Allow **in-flight requests/streams** to finish within a configured deadline.
3. For HTTP/2/gRPC, use stream closure and **GOAWAY** mechanisms where supported.
4. For WebSocket/long-lived TCP, enforce timeout/reconnect policies rather than waiting indefinitely.
5. Verify connection/request counters and ensure apps retry only **safe/idempotent** requests.
6. Shut down only after criteria are met; document impact if forced timeout is reached.

**Never blindly retry POST/payment or side-effecting requests.** A response timeout does not prove the backend did not process the transaction; idempotency keys and application contracts are required to prevent duplicates.

## 10. TLS Termination, Passthrough, SNI, and ALPN

TLS is where L4 and L7 diverge most clearly: **L7 needs to read HTTP inside HTTPS**, so it normally terminates TLS at a valid trust boundary, whereas **TLS passthrough** forwards TLS bytes directly to the backend.

### 10.1. Three Common Diagrams

~~~text
A. TLS passthrough:
  Client ==== end-to-end TLS at Backend ====> L4 LB ---> Backend
  L4 routes flow; does not decrypt HTTP content.

B. TLS termination at L7:
  Client == TLS == L7 proxy ---- HTTP in controlled network ---> Backend
  Proxy reads HTTP; backend segment lacks TLS protection at this layer.

C. TLS re-encryption:
  Client == TLS #1 == L7 proxy == TLS #2 / mTLS == Backend
  Proxy reads HTTP at termination point and opens a separate TLS session.
~~~

**L7 TLS termination does not automatically mean the entire backend path is unencrypted**: re-encryption or mTLS on the backend hop is an explicit design choice. Conversely, **TLS passthrough** does not automatically guarantee private keys exist only on the backend if other systems can access those keys.

### 10.2. At What Level Are SNI and ALPN Visible?

- **SNI (Server Name Indication):** In many TLS handshakes, the target hostname appears in ClientHello and can be read for backend selection **without decrypting HTTP**. If **Encrypted ClientHello (ECH)** is used, the true hostname may be protected; verify fallback/outer-name behavior.
- **ALPN:** Application protocol negotiation (`h2`, `http/1.1`) visibility varies with TLS version, ECH, and handshake stage; never assume every field is always readable from every observation point.
- **L4/SNI-aware passthrough:** Can route based on ClientHello before forwarding encrypted streams, **but cannot inspect HTTP path or Authorization headers** without terminating TLS.
- **TLS 1.3:** Much handshake data after ServerHello is encrypted; passive sensors without secrets cannot arbitrarily read certificates or payloads on the wire.

### 10.3. Per-Hop Certificate Validation

A reverse proxy that terminates HTTPS and opens TLS to a backend must **verify the backend certificate** (name, chain, trust policy, or service identity)—never enable TLS with verification disabled. **mTLS** can also authenticate the proxy/workload on the backend hop.

If the proxy receives a client certificate, it must never blindly forward an arbitrary `X-Client-Cert` header from the Internet as trusted identity. Only an authenticated proxy may **re-assert identity metadata**, and the backend must accept it only over an authenticated, trusted network channel.

## 11. Preserving Source Addresses and Preventing Header Spoofing

For network forensics, rate limiting, and access control, backends need the **true source** of requests. Behind one or more reverse proxies, however, the TCP socket's source IP is typically the **nearest proxy's IP**.

### 11.1. X-Forwarded-For and the Forwarded Standard

Example:

~~~text
Real client:       198.51.100.50
CDN egress:        203.0.113.20
L7 proxy:          10.10.0.20
Backend TCP peer:  10.10.0.20

An X-Forwarded-For header may contain:
  X-Forwarded-For: 198.51.100.50, 203.0.113.20
~~~

**X-Forwarded-For (XFF)** is widely used; the HTTP **Forwarded** standard provides structured syntax for similar metadata. **Neither header is cryptographically protected merely by existing.** Clients can send a forged XFF, and a reverse proxy might append rather than strip existing values.

### 11.2. Trust Chain Rules

1. **Identify trusted proxies/edges** by IP ranges/certificates/identities and protected network paths.
2. At the **first trusted ingress** receiving untrusted traffic, **strip or normalize client-supplied source headers** per policy.
3. Have the ingress set header metadata it directly measures; downstream proxies append/normalize along the **trusted proxy chain**.
4. Backends trust metadata only when the TCP peer/identity is an **approved proxy**, never blindly taking the "leftmost IP."
5. Keep CDN IP ranges/identities synchronized when they change, and block direct **origin bypass**.
6. Log **socket peer IP, trusted client IP, request ID, proxy chain, and timestamp** for analysis.

**Danger:** Rate limiting on client-supplied XFF allows callers to rotate arbitrary IP strings to bypass quotas, or spoof another user's IP to lock them out.

### 11.3. PROXY Protocol

**PROXY protocol** (v1 text, v2 binary) is used by some L4 LBs/proxies to pass **source/destination address** metadata to backends at the start of a connection, outside the application payload in a defined format.

~~~text
Client -> L4 full proxy -> Backend

L4 proxy observes the client's socket source.
LB sends source metadata via PROXY protocol to backend
when both sides are configured and trusted.

Backend must parse PROXY protocol before reading TLS/HTTP
in the product-supported order.
~~~

**PROXY protocol does not inherently authenticate metadata.** If a backend exposes a PROXY-protocol-enabled port to arbitrary Internet clients, callers can inject **forged addresses** as if sent by a proxy. Enforce **network allowlists, mTLS/identity, or corresponding trust boundaries**, and never enable PROXY protocol on backends that do not parse it, as TLS/application framing will break.

### 11.4. Transparent Proxy and DSR

Some dataplanes **preserve source IP** at the packet level or via transparent sockets, while DSR allows direct return traffic. These are routing and connection-ownership choices and do not dictate whether XFF exists; verify **actual backend-observed source IP, return routing, NAT, and security monitoring**.

## 12. Routing, NAT, ECMP, and Asymmetric Networks

An LB never operates independently of routing. Packets entering via an LB and returning on another path can starve **conntrack, NAT, or stateful firewalls** of session state.

### 12.1. Two Topologies Frequently Confused

~~~mermaid
flowchart TB
    C["Client"] --> L["L4 NAT LB"]
    L --> A["Backend A"]
    A -->|"Return bypasses LB/NAT owner"| R["Router B"]
    R --> C
~~~

In this topology, **return traffic bypassing the L4 NAT LB** can leave packets with the wrong source VIP or missing inverse NAT. In a **properly designed DSR** topology, however, direct return is intentional; know the exact **mode and state ownership**.

### 12.2. ECMP and Flow Hashing

When multiple LB instances sit behind an ECMP router, 5-tuple hashing may keep one direction of a flow on a node without **guaranteeing the reverse direction** hits the same node. Stateful LBs require **consistent flow steering, session/state sharing, or properly engineered DSR/anycast**.

When an ECMP next hop leaves the group, flows may be **rehashed** to another node. Assess **RTO, session loss, NAT mappings, upstream/downstream route convergence**, and client retry behavior.

### 12.3. Source Validation, uRPF, and Anti-Spoofing

**Strict uRPF** can drop legitimate packets in multi-homed/asymmetric topologies if the reverse best path points out a different interface. Never disable anti-spoofing blindly; use **per-interface source ACLs, feasible/loose uRPF by design**, or adjust topology per policy. With transparent proxies/DSR, check where **source IP is preserved** and align anti-spoofing rules on routers and backends.

### 12.4. DNS-Based Balancing vs. Per-Flow LB

DNS can return multiple records or steer clients to different VIPs by region/health. However, clients and resolvers **cache per TTL and implementation behavior**, do not immediately shift away from failed backends, and DNS never inspects individual HTTP requests. **DNS steering** complements L4/L7 LBs rather than replacing data-plane connection draining or health checks.

## 13. HA, Failover, and Failure Domains

A single LB becomes a **single point of failure**, regardless of how many backends sit behind it. Separate:

- **Data plane:** processes live packets, connections, and requests.
- **Control plane:** holds configs, health state, service discovery, certificates, weights, and routes.
- **Failure domains:** host, rack, switch, power, zone, region, ISP, identity provider, and shared dependencies.

### 13.1. Active/Passive and Active/Active

| Design | Benefit | Items to verify |
| --- | --- | --- |
| **Active/passive** | Primary handles traffic; standby takes over on failure | VIP/route takeover, fencing, state/NAT sync, RTO |
| **Active/active** | Multiple nodes serve traffic simultaneously | ECMP/hashing, flow ownership, capacity when one node is lost |
| **Managed regional LB** | Provider manages data-plane redundancy per service | Multi-AZ support, SLA, limits, health, client endpoints |
| **Cross-region LB / DNS steering** | Regional redundancy for regional outages | Data replication, consistency, DNS TTL, failover ownership |

**Active/active does not automatically ensure zero downtime.** Long-lived TCP flows can reset when a backend or LB owner drops; clients/apps require **controlled reconnects, timeouts, and retries**. Successful failover means meeting **RTO/SLO** targets under tested failure modes, not merely moving a VIP.

### 13.2. N+1 Capacity

If a three-node LB cluster meets capacity only when **all three are healthy**, losing one node immediately overloads the survivors. Size **post-failure capacity**, including:

- Concurrent connections, new connections per second (CPS), UDP flows.
- Throughput bps/pps, TLS handshakes per second, HTTP requests per second (RPS).
- CPU for WAF/TLS/logging, RAM for buffers/session state, NIC/IRQ and kernel limits.
- Backend connections, pool sizes, ephemeral ports, NAT tables, and conntrack.
- Cross-zone/cross-region overhead, shared cache/DB dependencies, and quotas.

Evaluate capacity under the **actual LB mode and application workload**, rather than trusting datasheet maximums across all algorithms.

### 13.3. When Autoscaling Adds Nodes

Adding backend nodes will not increase throughput if the DB or external API is already saturated. Couple autoscaling with **readiness, warm-up, quotas, pool draining, service discovery, and cost bounds**. In stateful apps, adding nodes can dilute cache affinity or create session-store bottlenecks.

## 14. Load Balancing in Cloud, Kubernetes, and Hybrid Networks

### 14.1. Cloud L4 and L7

Cloud providers typically offer **network load balancers** for TCP/UDP/TLS passthrough or proxying, and **application load balancers** for HTTP/HTTPS/gRPC. Naming, limits, billing, NAT/source-IP preservation, WAF, and health probes differ by provider, tier, and region.

| Attribute | Verify in platform documentation |
| --- | --- |
| Public/internal LB | Can the LB be deployed strictly private within a VPC/VNet? |
| Protocols | Are TCP, UDP, TLS, HTTP/1.1, HTTP/2, HTTP/3, and gRPC natively supported? |
| TLS termination | Certificates, ciphers, mTLS, backend re-encryption, certificate verification |
| Backend targets | VM IPs, instances, containers/Pods, endpoint groups, serverless |
| Source identity | Client IP preservation, SNAT, XFF/Forwarded, PROXY protocol |
| Cross-zone | Cross-AZ traffic distribution, costs, and failure behavior when an AZ fails |
| Security controls | WAF integration, security groups/NSGs, route tables, private endpoints |
| Observability | Access logs, flow logs, metrics, tracing, log sampling, and retention limits |
| Quotas/SLA | Throughput, CPS/RPS, listeners, backend connections, and autoscaling behavior |

**Never assume "L4 preserves real source IP, L7 does not" across all clouds.** Some L4 services preserve source IP only in certain target modes or proxy with their own IP; L7 services may convey source IP via trusted metadata. Always inspect the **actual TCP peer observed at the backend** in your exact deployment mode.

### 14.2. Kubernetes Service, Ingress, and Gateway API

Kubernetes provides multiple abstraction layers:

- **Service:** declares an endpoint set and logical access address; L4 implementation may use kube-proxy, eBPF/CNI, or cloud integrations.
- **Service type LoadBalancer:** requests an external or internal LB from a cloud/cluster controller; it is **not automatically L7**.
- **Ingress:** declarative HTTP/HTTPS routing rules requiring an **Ingress controller**; the controller/deployment may run an L7 reverse proxy and integrate with a cloud LB.
- **Gateway API:** resource model separating Gateway, HTTPRoute/TCPRoute (as supported), implemented by a conforming controller.

~~~mermaid
flowchart TB
    U["Internet / Client"] --> N["Cloud or On-prem L4 LB"]
    N --> G["Ingress / Gateway implementation (L7)"]
    G -->|"HTTPRoute /api"| A["Service API"]
    G -->|"HTTPRoute /web"| W["Service Web"]
    A --> P["Pods / Endpoints"]
    W --> Q["Pods / Endpoints"]
~~~

**Note:** This is **one** possible topology; not all clusters require both layers. Some setups expose ingress directly via a managed L7 LB, or use TCP passthrough or a service mesh depending on the controller. **A Gateway API manifest provides no data plane** without a running implementation.

### 14.3. NetworkPolicy and Segmentation Do Not Appear Automatically from Ingress

An Ingress or Gateway exposing a service to the Internet **does not automatically isolate** backends from other sources. Verify **NetworkPolicy/CNI enforcement**, security groups/NSGs, VPC routes, mTLS, roles/service accounts, and block direct backend access outside approved paths.

Example:

~~~text
Internet -> Public L7 LB -> Ingress Pods -> API Pods -> DB

Objectives:
  Internet -> LB:443                           ALLOW
  LB/Ingress -> API:app-port                   ALLOW
  API identity -> DB:db-port                   ALLOW per policy
  Internet/Guest/Dev -> DB:db-port             DENY
  Internet -> Origin API NodePort directly     DENY (except approved paths)
~~~

Check **IPv4/IPv6, internal/external LBs, node IPs, hostNetwork, and Pod networking**. Another exposed path can accidentally bypass WAF/Ingress even when primary HTTP routing rules are right.

### 14.4. Hybrid and Private Service Connectivity

Organizations spanning private circuits, VPN/SD-WAN, and multiple cloud regions commonly place **L4 internal LBs** before private apps and **L7 LBs** for path- or identity-based API routing. Hybrid setups require checking **overlapping CIDRs, routing domains/VRFs, source NAT, return paths, TLS re-encryption, and health checks originating along the real traffic path**.

Never assume a cloud LB health check succeeding within one AZ proves on-prem clients over VPN can connect: they may traverse **different routes and trust boundaries**.

## 15. Threat Modeling L4/L7 Load Balancers

Because LBs are **traffic concentration points**, they are prime targets or pivot opportunities to cross security boundaries. Separate **availability**, **identity**, **confidentiality**, and **authorization** failures.

| Scenario | Layer involved | Risk | Control |
| --- | --- | --- | --- |
| **Volumetric DDoS** saturating uplink | Upstream of L4/L7 | Valid packets never reach LB despite healthy backends | ISP/upstream scrubbing, Anycast/CDN by design |
| **SYN/connection exhaustion** | L4/TCP | State tables, sockets, workers, or memory exhausted | Scoped SYN protection, capacity, connection limits |
| **Slow HTTP / slow body** | L7 | Ties up sockets/buffers, degrades throughput | Header/body timeouts, body limits, rate/buffer policies |
| **Host/path routing confusion** | L7 | Requests hit unintended admin/internal backends | Host allowlist, path normalization, default deny, authorization |
| **Request smuggling/desync** | L7 and HTTP intermediaries | Hops disagree on request boundaries (CL/TE, HTTP translation) | Strict parsing, hardening, patching, protocol translation tests |
| **Header spoofing** | L7/metadata | Spoofed client IP or identity/role; quota bypass | Strip/overwrite untrusted headers, trusted proxy chain |
| **PROXY protocol spoofing** | L4/backend metadata | Spoofed TCP source if backend accepts from untrusted senders | Restrict listener to trusted LB, authenticate channel |
| **Open proxy/SSRF** | L7/egress | Proxy abused to hit metadata/internal endpoints | Disable open forward proxying, upstream allowlist, egress controls |
| **TLS termination downgrade** | L7/backend | Plaintext backend hop or unverified peer | mTLS/re-encryption, certificate validation, TLS policy |
| **Origin bypass** | Network topology | Bypasses WAF/rate/auth via direct backend access | Network ACL/SG, private origin, trusted ingress only |
| **Cross-tenant routing** | Multi-tenant L7 | Tenant A reaches Tenant B service/host | Identity-aware authorization, route scoping, tests |
| **DSR/asymmetric visibility** | L4/IDS | Firewall or sensor sees only one direction | Security choke points, bidirectional monitoring, state design |
| **Health-check abuse** | Control plane/application | Probes trigger side effects or pool flapping | Read-only probes, thresholds, auth/restricted access |
| **Control-plane compromise** | LB API/IaC | Redirects targets to attacker hosts; alters certs/policies | MFA/RBAC, config review, audit, immutable deployments |
| **Log/secret leakage** | L7/access logs | Exposes Authorization, cookies, PII, cert keys | Redaction, retention, read ACLs, secret protection |

### 15.1. LB Health Status Does Not Prove Access Control

A backend returning HTTP 200 on `/healthz` only proves that probe passed. It **does not prove** the app enforces least privilege, backend certificates are verified, admin routes are locked down, or legitimate customer traffic isn't being falsely blocked.

### 15.2. Request Smuggling and HTTP Parsing

When multiple proxies and backends parse HTTP differently—for instance during **HTTP/2-to-HTTP/1.1 translation** or divergent handling of **Content-Length, Transfer-Encoding, duplicate headers, and request framing**—two hops can interpret a request differently.

Architectural prevention: **run patched software, enforce strict parsers, normalize or reject invalid header combinations, align policies consistently, and test in staging**. Never send attack payloads to systems you do not control to verify exposure.

### 15.3. Protecting the LB Control Plane

LB configuration controls **backend IPs/ports, TLS certificates, WAF rules, response headers, routing, access logs, and failover**. Therefore, control-plane changes require **MFA, RBAC/ABAC, peer review, IaC drift detection, audit trails, and rollback**. Never allow Dev pipelines to alter Production listeners or upstreams merely because they share a cloud account.

## 16. WAF, Rate Limiting, Bot Control, and DDoS: Choosing the Right Layer

### 16.1. L4 and L7 Handle Different Pressures

| Problem | Appropriate enforcement point | What to avoid |
| --- | --- | --- |
| WAN bps/pps saturation before LB | ISP/upstream DDoS mitigation, CDN, Anycast | Waiting for L7 filtering once the link is full |
| TCP SYN/connection surge | L4/SYN protection, connection quotas, upstream | Treating every high-conn IP as an attacker |
| HTTP request flood on an endpoint | L7 rate limits, caching, app circuit breakers, WAF | Site-wide IP bans locking out CGNAT customers |
| Bot traffic with valid HTTP | Scoped bot mitigation and behavioral/identity signals | Relying solely on simple User-Agent matching |
| Backend DB pool exhaustion | L7 admission control, bounded queues, app/DB capacity | Unbounded web autoscaling worsening DB saturation |
| HTTP protocol exploits | L7 WAF, app patching, input validation | Relying solely on L4 because "there's an LB" |
| Direct calls to origin | Network ingress policies/ACLs/private endpoints | Believing DNS pointing only to CDN protects the origin |

### 16.2. Rate Limiting by Identity and Request Cost

One IP address can represent **thousands of users behind CGNAT**, while one user may hold multiple IPs. L7 can use **authenticated user/tenant/API key**, path, request type, quotas, and behavior for finer control—provided metadata is verified.

**Token bucket / leaky bucket** models are common. Apply tailored rate limits for **login, search, reporting, uploads, and checkout** aligned with risk and SLIs to catch false positives. Every block or challenge must have an **owner, scope, TTL, and rollback**.

### 16.3. One Security Goal, Two Mandatory Metrics

After enabling mitigation, measure both:

1. **Did resource pressure drop?** Bps/pps, connections, backend RPS, CPU, DB queues.
2. **Are legitimate users served better?** Login/checkout/API success rates, p95/p99, false-positive 403/429s, conversion.

**Lower request volume alone does not prove success**, because overly broad rules may be dropping valid requests.

## 17. Capacity Planning, Queueing, and "Healthy LB, Dead App" Risk

An LB typically has at least two capacity planes: **front side (client ↔ LB)** and **back side (LB ↔ upstream)**. A proxy might accept 100,000 sockets while the application can handle only a fraction of that throughput.

### 17.1. Metrics to Separate

| Metric | Definition | Unit |
| --- | --- | --- |
| **CPS** | New TCP connections per second | connections/s |
| **Concurrent connections** | Simultaneously open connections | connections |
| **RPS** | HTTP requests per second | requests/s |
| **Active requests/streams** | Concurrently executing requests/streams | requests/streams |
| **Throughput** | Bytes/bits transferred over time | B/s or bps |
| **PPS** | Packets per second | packets/s |
| **Latency p95/p99** | Response-time percentiles within measurement scope | milliseconds |
| **TLS handshakes/s** | Rate of new TLS session/key establishments | handshakes/s |
| **Upstream queue** | Requests waiting for a connection/worker | count/time |
| **Error/drop rates** | Failures by type: 5xx, resets, rejections | %/s |

### 17.2. Little's Law Example

In a steady-state system with **consistent units**:

\[
L = \lambda W
\]

Here \(L\) is the average number of work items in the system, \(\lambda\) is the average throughput (requests/second), and \(W\) is the average time a request spends in the system (seconds).

Suppose throughput is **200 requests/second**, and each request takes an average of **0.15 seconds** from arrival to completion within the same measurement boundary:

\[
L = 200 \times 0.15 = 30 \text{ requests in the system (on average).}
\]

**Do not conclude from this that servers only need 30 TCP sockets or 30 workers.** Request concurrency differs from TCP connection count; HTTP/2 multiplexing, timeouts, queueing, bursts, retries, and tail latency can push peak demand far above the average.

### 17.3. Hidden Bottlenecks Behind the LB

- Bounded backend connection pools while the LB queues requests without bound.
- TLS termination/WAF saturating LB CPU before requests ever reach backends.
- One hot HTTP/2 connection carrying hundreds of streams, skewing least-connections distribution.
- Saturated DB/Redis/message queues where adding web nodes further degrades dependencies.
- Stale DNS/service discovery returning dead endpoints before health checks evict them.
- Autoscaled instances lacking warmed caches, migrations, or readiness gates.
- NAT/SNAT port exhaustion, ephemeral port/TIME_WAIT exhaustion, kernel conntrack limits.

**The fix is not just adding more LBs.** Implement *backpressure*, bounded queues, connection/request limits, timeout budgets, and circuit breakers aligned with business priority.

## 18. Defense-in-Depth Architecture for a Public API

~~~mermaid
flowchart LR
    USER["Internet Client"] --> EDGE["Upstream DDoS / CDN"]
    EDGE --> NLB["L4 LB / TCP entry"]
    NLB --> ALB["L7 Reverse Proxy / WAF"]
    ALB --> API["API service pool"]
    API --> DB[("Database")]
    ALB -. "Auth + Rate limit" .-> POL["Identity / Security policy"]
~~~

The diagram shows **both L4 and L7** for illustration; not every organization needs every separate box. In practice, a CDN may provide L7/WAF, a managed cloud ALB may terminate directly, or an internal LB may sit behind ingress.

### 18.1. Data and Access Matrix

| Flow | Desired outcome | Enforcement point |
| --- | --- | --- |
| Client → Public endpoint TCP/443 | ALLOW per policy | Edge/L4/L7 ingress |
| Client → Origin API IP directly | DENY except approved admin paths | Firewall/SG/private network |
| Client → `/admin` | DENY without required auth and role | L7 + application |
| L7 proxy → Required API ports | ALLOW | NetworkPolicy/SG + workload identity |
| API → DB with proper principal/port | ALLOW per least privilege | DB auth + network policy |
| Dev/Guest → Prod DB | DENY | Segmentation/routing/firewall |
| LB logs → log collector | ALLOW over controlled secure channel | IAM/mTLS/retention |
| Arbitrary Internet → LB management API | DENY | Management network/IAM |

### 18.2. Invariants Before Considering an Architecture Secure

1. **No origin bypass path** circumvents mandatory WAF/identity controls.
2. All trust headers (client IP, client cert identity, role) are **set only by trusted proxies**.
3. TLS hops enforce **peer validation** and scoped certificate/secret access.
4. Routing and source IP/NAT avoid **asymmetric stateful drops** and IDS visibility gaps.
5. Health, canary, and fallback policies **never route Prod requests to Dev** on failure.
6. The cluster maintains capacity and policy when **losing an LB node, backend, or AZ** per HA targets.

## 19. Deploying and Rolling Back LB Changes

### 19.1. Design-to-Production Workflow

1. **Confirm requirements:** protocols, endpoints, owners, peak CPS/RPS, p95/p99 SLOs, sessions, TLS, and security zones.
2. **Diagram data flow:** source/dest, NAT, TLS termination, XFF/PROXY protocol, return paths, firewall/IDS placement.
3. **Select L4/L7 dataplane:** understand TCP/UDP/HTTP2/HTTP3 limits, what is parsed vs. encrypted.
4. **Choose algorithm:** RR/weighted/least requests/hash based on real load; set weights and persistence.
5. **Configure health/readiness:** avoid side-effecting probes and synchronized all-unhealthy collapses from shared dependencies.
6. **Lock down policy:** Host/path allowlists, auth, WAF, TLS-to-origin, trusted headers, rate limits, log redaction.
7. **Assess HA/capacity:** N+1 or required headroom, AZ/route redundancy, and LB failover.
8. **Stage testing:** test ALLOW apps, DENY flows, DDoS false positives, backend draining, and failover within authorized scope.
9. **Canary deploy:** small shift; measure metrics, logs, and business impact before expanding.
10. **Readback:** compare running config/API/observed routes against IaC/change records; update diagrams and runbooks.

### 19.2. Change Ticket Template

~~~text
CHANGE ID / UTC TIME:
OWNER / APPROVER:
SERVICE / ENVIRONMENT / ZONE:
CURRENT: L4/L7 architecture, VIP/listeners, pools and weights
PROPOSED: exact route/backend/TLS/security changes
EXPECTED: application SLO and traffic distribution
RISKS: 502/503/504, retry storm, NAT, sticky sessions, header spoofing
SECURITY: ALLOW/DENY, origin bypass, XFF trust, TLS backend validation
HEALTH: probes, thresholds, draining/warm-up
ROLLBACK: previous config, listener/route restoration, state behavior
MONITORING: front/backend connections, latency, error, saturation
READBACK: deployed state + application and firewall test evidence
~~~

**Do not just roll back config files.** When DNS/routes, affinity cookies, certificates, backend registrations, or NAT tables changed, understand **which states do not revert instantaneously** and whether existing sessions must reconnect. Assign clear operational ownership for every change.

## 20. Evidence-Based L4/L7 Troubleshooting

Before editing configurations, establish **client, protocol, hostname/VIP, source/destination IP:port, UTC timestamp, zone, request ID, and user journey**. "Cannot reach website" can stem from DNS, TCP, TLS, HTTP routing, backend, data, or authorization.

### 20.1. Layered Triage Tree

~~~mermaid
flowchart TD
    A["Client cannot use service"] --> DNS{"DNS returns right VIP/endpoint?"}
    DNS -- "No" --> D["DNS, cache, zone, health steering"]
    DNS -- "Yes" --> TCP{"TCP/UDP reaches VIP?"}
    TCP -- "No" --> N["Routing, ACL, L4, NAT, SYN/flow limits"]
    TCP -- "Yes" --> TLS{"TLS/ALPN valid?"}
    TLS -- "No" --> T["Certificate/SNI, ciphers, backend TLS"]
    TLS -- "Yes" --> HTTP{"HTTP/gRPC routed properly?"}
    HTTP -- "No" --> P["L7 rules, Host/path, auth/WAF, retries"]
    HTTP -- "Yes" --> APP["Backend readiness, DB, queues, SLIs"]
~~~

**The diagram illustrates triage ordering**, not a claim that every outage sits in a single box. Stale DNS caches and WAF false positives can overlap; TLS may terminate at a CDN rather than the LB under inspection.

### 20.2. Common Symptoms

| Symptom | Initial hypothesis | Evidence to gather |
| --- | --- | --- |
| TCP handshake timeout to VIP | Routing/ACL/uRPF/SYN backlog, missing L4 listener | Packet/flow counters and bidirectional routes |
| Immediate TCP reset after connect | Listener/proxy/backend reset, protocol mismatch, conn limits | Correlated client + LB + backend events |
| TLS certificate mismatch | SNI, default certificate, backend trust | Negotiated SNI, cert identity, trust validation |
| HTTP **502 Bad Gateway** | Proxy received invalid upstream response or upstream conn/protocol failure | LB upstream error detail, backend log, TLS-to-origin |
| HTTP **503 Service Unavailable** | Pool empty/unhealthy, overload, maintenance, or app 503 | Healthy targets, admission policy, backend status |
| HTTP **504 Gateway Timeout** | Proxy received no timely upstream response | Proxy timeouts, backend latency, network drops |
| HTTP **403 Forbidden** | WAF/auth/authorization policy or app | Rule ID, identity, false-positive scope |
| HTTP **429 Too Many Requests** | Edge/L7/app rate limit or tenant quota | Quota key, trusted client IP, retry policy |
| Subset of users fail behind CDN | Origin bypass, IPv4/IPv6, region/edge, cookie affinity | Endpoint/region distribution, header chain, DNS |
| WebSocket drops after minutes | Idle timeout, heartbeat, drain/rollout | Connection lifetime, LB/backend timeout, close code |
| gRPC stream fails while HTTP probe passes | Upstream HTTP/2, trailers, deadlines, streaming behavior | gRPC status, h2 logs, stream concurrency |
| Only large requests fail | Body limits, timeouts, proxy buffering, PMTU | Content-Length, upload size, upstream response/counters |

HTTP status codes in this table reflect **common meanings**; products vary. For instance, **499** is a non-standard reverse-proxy status/log code indicating client disconnect; **gRPC status** may reside in **trailers** despite an HTTP 200. Verify the **generating layer and request ID** before assigning root cause.

### 20.3. Separating Frontend and Backend Failures

~~~text
Client:
  DNS A/AAAA, VIP, TCP connect, TLS validation, HTTP request ID

LB Frontend:
  listener, protocol, client peer IP, TLS/SNI, WAF/auth decision

LB Upstream:
  selected pool/backend, connection attempt, retries, response timing

Backend:
  request ID, application logs, DB/dependency calls, resource usage

Network:
  forward/return routes, NAT/conntrack, firewall allow/deny, IPS visibility
~~~

Not every issue requires packet capture. Start with **application metrics, proxy access/error logs, cloud flow logs, and routing snapshots**. If capture is needed, restrict it to an **authorized interface, filter, and time window**, stripping tokens/cookies/PII whenever possible.

### 20.4. Retry Verification Principle

When a POST request times out, **never retry blindly without limit**: the backend may have committed the transaction while the response was lost. L7 retries by method/status/timeout require an **idempotency contract**, idempotency keys where applicable, a retry budget, jitter/backoff, and attempt caps.

## 21. Offline Python Lab: Pool Distribution and HTTP Routing

The lab below uses **in-memory simulated data only**; it opens no sockets, sends no requests, and modifies no proxies or firewalls. Its purpose is to demonstrate **weighted round robin across eligible backends** alongside L7 pool selection by hostname/path.

### 21.1. Simulation Code

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Backend:
    name: str
    weight: int
    ready: bool
    draining: bool = False


def choose_backend(pool: list[Backend], request_index: int) -> str | None:
    """Simple weighted RR for learning; NOT a production data plane."""
    eligible = [
        node for node in pool
        if node.ready and not node.draining and node.weight > 0
    ]
    schedule = [
        node.name for node in eligible for _ in range(node.weight)
    ]
    if not schedule:
        return None
    return schedule[request_index % len(schedule)]


def route_http(host: str, path: str) -> str | None:
    """Illustrates HTTP pool selection without normalization or auth."""
    if host == "api.example.org" and path.startswith("/v1/"):
        return "api"
    if host == "shop.example.org" and path.startswith("/checkout"):
        return "checkout"
    if host == "shop.example.org" and path.startswith("/assets/"):
        return "static"
    return None  # Unknown host/path: never fall through to sensitive admin/default


pool = [
    Backend("api-a", weight=3, ready=True),
    Backend("api-b", weight=2, ready=True),
    Backend("api-c", weight=1, ready=True),
]

print("normal:", [choose_backend(pool, i) for i in range(6)])

drain_pool = [
    Backend("api-a", weight=3, ready=True),
    Backend("api-b", weight=2, ready=True, draining=True),
    Backend("api-c", weight=1, ready=True),
]
print("draining:", [choose_backend(drain_pool, i) for i in range(4)])

print("route API:", route_http("api.example.org", "/v1/orders"))
print("route unknown:", route_http("unknown.example.org", "/admin"))

assert choose_backend(pool, 0) == "api-a"
assert choose_backend(pool, 5) == "api-c"
assert choose_backend(drain_pool, 3) == "api-c"
assert route_http("unknown.example.org", "/admin") is None
~~~

Expected output:

~~~text
normal: ['api-a', 'api-a', 'api-a', 'api-b', 'api-b', 'api-c']
draining: ['api-a', 'api-a', 'api-a', 'api-c']
route API: api
route unknown: None
~~~

### 21.2. Interpreting the Output

- Weights 3:2:1 yield an **illustrative 6-slot schedule**; real latency/CPU is not measured.
- When backend B is **draining**, it stops receiving new requests in the model; the code **does not simulate** existing connections still finishing on B.
- Host/path routing returns **None** on mismatch rather than accidentally sending unknown requests to an admin/default backend.
- Passing assertions **does not prove security**: the snippet does not parse real HTTP, validate JWT/TLS, normalize paths, defend against smuggling, or verify trusted XFF chains.

### 21.3. Limitations to Remember

1. **Not smooth weighted RR**: identical backends cluster consecutively; production LBs often interleave smoothly.
2. No **distributed state** across LB nodes; `request_index` across nodes need not synchronize.
3. Ignores **TCP connection affinity, HTTP/2 streams, retries, concurrency, and upstream timeouts**.
4. **Eligible pool changes** shift the schedule; draining a node does not migrate user state.
5. **Naive path checks are unsafe in production**: URL encoding, percent-decoding, Unicode, dot segments, case, duplicate headers, and URI canonicalization must be handled by a compliant HTTP stack/policy.
6. Does not model **header spoofing, PROXY protocol, NAT, WAF, authorization**, or TLS certificates.

### 21.4. Extension Exercises

1. Add backend **api-d** with weight 4; calculate expected selection ratios.
2. Set all backends to **ready=False**; what should the program return, and how must a production LB respond?
3. Add an **active_requests** field to model least-requests; explain why concurrency does not strictly equal CPU usage.
4. Add a simulated **trusted_proxy=False** flag and explain why Internet-sent XFF must not serve as client identity.
5. Add an HTTP routing test with an **unknown Host** and prove it never reaches an admin backend.
6. Model **backend draining** with a deadline for in-flight requests, separated from new-request selection.
7. Add **backend 5xx and retry budget** counters that only raise alerts without generating network traffic.

## 22. Case Studies

### 22.1. Case Study A — ECMP and L4 NAT After Failover

**Context:** Two L4 NAT LB nodes sit behind ECMP. When Node A fails, the router shifts new traffic and some existing flows to Node B. **Node B lacks NAT/conntrack state for existing flows**, while backends may still route responses back via Node A or stale paths.

| Observation | Possible explanation | Evidence |
| --- | --- | --- |
| New TCP connects succeed; existing sockets reset | Node B lacks existing session state | Session/NAT counters, client resets/retransmissions |
| Backend sends responses, client never receives them | Missing inverse NAT or asymmetric return route | Flow logs before/after LB, gateway FIB |
| VIP ping still succeeds | VIP is reachable; does not prove TCP session continuity | Test TCP and application, not just ICMP |
| IDS sees requests without responses | Return path traverses a different branch | Sensor placement and packet correlation |

**Remediation:** Implement **supported flow ownership/state sharing or consistent routing**, controlled health/failover, N+1 capacity, client reconnect expectations, and application metrics. Never allow **ACCEPT all out-of-state packets** on firewalls just to mask resets.

**Safe verification:** In a lab, simulate node loss and inspect new vs. existing flows, routing, NAT, session drops, application success, and **DENY** rules. On managed HA services, read vendor specs; never assume every LB preserves TCP sessions across failover.

### 22.2. Case Study B — Unchecked X-Forwarded-For Used for Login Rate Limiting

**Context:** A public API sits behind a CDN and L7 reverse proxy. The application rate limiter uses the **first IP in X-Forwarded-For** as identity without realizing external clients can pre-populate that header. Consequently, rate limits can be bypassed while shared-NAT users get falsely locked out.

~~~text
Request from Internet:
  TCP peer to CDN = 198.51.100.50
  Client injects X-Forwarded-For: 192.0.2.99

If edge fails to strip/normalize untrusted headers:
  Backend may treat real client as 192.0.2.99.

Risk:
  "Client IP" rate limit becomes untrustworthy,
  audit mapping corrupts, attack attribution degrades.
~~~

**Defensive remediation:** At the first trusted ingress, **overwrite/strip untrusted source headers**, configure a trusted proxy chain matching CDN/LB addresses/identities, and block direct public access to the origin; base sensitive rate limits on **authenticated user/tenant/API key** where suitable. Log both socket peer and sanitized client IP for investigations.

**Lesson:** L7 provides richer metadata than L4, but that metadata requires **verified provenance and clear trust boundaries**; adding a header does not create authenticity.

### 22.3. Case Study C — Healthy Pool, Failing Checkout

**Context:** `/healthz` checks only that the process is alive and returns HTTP 200. During a traffic surge, the DB connection pool saturates; the LB continues routing all checkout requests to "healthy" app instances, triggering widespread 5xx errors.

**Analysis:** This is not necessarily a load-balancing algorithm bug. Backend readiness and app telemetry failed to reflect **dependency saturation**, while web autoscaling can worsen DB load.

**Improvement:** Track checkout SLIs, DB pool/queue depth, admission control, circuit breakers, bounded retries, valid caching, and capacity caps. Do not turn every health check into a side-effecting DB write; design dependency-aware readiness with guardrails preventing **synchronized pool-wide eviction**.

## 23. Load Balancing and Security Test Matrix

Test only in **labs, staging, or owned/authorized assets** within approved scope and change windows. Never run network-disrupting tests, forced failovers, DDoS, TCP exhaustion, or malformed protocol tests on the Internet or Production without formal approval.

| Test ID | Scenario | Expected outcome and evidence |
| --- | --- | --- |
| LB-01 | L4 TCP balancing across 3 backends | Flows pinned stably; success/error and backend flow logs align |
| LB-02 | L4 UDP balancing | Flow/timer distribution accurate; valid requests/responses |
| LB-03 | L4 DNAT and reverse NAT | Client receives response from VIP; no state mismatch |
| LB-04 | L4 DSR in lab | Backend replies directly with right source; stateful policy unbypassed |
| LB-05 | L4 full-proxy | Two TCP connections operate; source identity recorded accurately |
| LB-06 | L7 host/path routing | `api.example.org /v1` → API, `/assets` → Static per policy |
| LB-07 | Unknown Host/authority | Never routes to sensitive admin/internal/default backend |
| LB-08 | TLS passthrough to backend | LB does not decrypt HTTP; backend validates cert and handles TLS |
| LB-09 | TLS termination + re-encryption | Edge/backend cert validation works; invalid peers rejected |
| LB-10 | Trusted XFF/Forwarded chain | Backend derives true source from valid ingress, not client claims |
| LB-11 | Client spoofs XFF/identity headers in lab | Does not bypass authentication, quotas, or audit mapping |
| LB-12 | PROXY protocol backend listener | Accepts metadata only from trusted LB; other sources rejected |
| LB-13 | Unhealthy backend | New requests stop reaching evicted backend per policy |
| LB-14 | Recovering backend | Slow-start/readiness prevents sudden overload spikes |
| LB-15 | All backends unhealthy | 503/fallback/fail-closed matches documented policy |
| LB-16 | Weighted RR under static config | Distribution matches weights across sufficient sample size |
| LB-17 | HTTP/2, gRPC unary and streaming | Proxy properly supports upstream HTTP/2, trailers, deadlines, stream lifecycle |
| LB-18 | Long-lived WebSocket connection | Idle timeouts/heartbeats/draining work without unexpected resets |
| LB-19 | HTTP/3/QUIC enabled | QUIC/HTTP/3 path compatible; UDP L4 never assumed to provide HTTP WAF |
| LB-20 | Backend graceful shutdown/deploy | Stops new requests; in-flight work finishes within deadline |
| LB-21 | L4 node failover/ECMP | New and existing routes/NAT/sessions measured; no loops or bypasses |
| LB-22 | Cross-AZ or region failure tabletop | Capacity and health steering follow plan without cross-region leakage |
| LB-23 | IPv4 vs. IPv6 listener | TLS, routing, WAF, and origin protection match across families |
| LB-24 | Direct origin backend from Internet | **DENY** except approved paths |
| LB-25 | Guest/Dev → Prod DB via invalid path | **DENY** across both primary and failover routes |
| LB-26 | WAF rate limit false positive in staging | Rule audited, user impact measured, scoped rollback verified |
| LB-27 | Authenticated vs. unauthenticated `/admin` | ALLOW only for valid identity/role; DENY all others |
| LB-28 | HTTP parser/normalization discrepancy in lab | Proxy and backend agree on boundaries or reject ambiguous input |
| LB-29 | POST timeout and retry policy | No duplicate side-effecting transactions without idempotency |
| LB-30 | Listener/TLS/backend pool/route rollback | Paths and security policies revert cleanly, verified by readback |

### 23.1. Evidence Template per Test Case

~~~text
TEST ID:
Service / environment / region:
Time UTC / owner / approval:
Client source IP:port / VIP / protocol:
Expected L4 or L7 behavior:
TLS hop / HTTP authority / request ID:
Backend selection / pool health:
NAT / source identity / trusted proxy chain:
Security zone / expected ALLOW or DENY:
Application outcome (SLI):
Route, access, error and security logs:
Rollback / remaining risk:
~~~

**Bidirectional requirement:** Verify both **legitimate users succeed** and **unauthorized paths remain blocked**. A system can return HTTP 200 because the WAF was bypassed; availability metrics alone never prove security.

### 23.2. Checking Divergence Between Simulation and Live Deployment

The Python lab in Section 21 predicts only **selection order for a weighted schedule**. Real deployments must measure **actual request/flow counts, origin health, retry behavior, TLS, source identity, routing, and latency**. Never cite a 6-request simulation as proof of N+1 capacity or real-world fairness.

## 24. Monitoring, Logging, and Continuous Operations Runbook

### 24.1. Separating Frontend and Upstream Metrics

| Category | Metrics/telemetry | Questions to answer |
| --- | --- | --- |
| Frontend traffic | Connections, CPS, RPS, PPS, bps, protocol versions | How much load is the LB receiving? |
| Frontend errors | TCP resets, TLS handshake failures, 4xx/5xx, 429 | Which layer is failing users? |
| Backend health | Healthy/unhealthy counts, readiness, flaps | Does the pool have enough targets? |
| Upstream latency | Connect time, time-to-first-byte, request duration | Is latency at the proxy or backend? |
| Queues/buffers | Pending requests, proxy buffer usage, memory | Is backpressure or exhaustion occurring? |
| Balancing behavior | Backend distribution, weights, conn/request skew | Is traffic concentrating abnormally? |
| TLS | Cert expiry, cipher/version, backend verification | Are all TLS hops properly secured? |
| NAT/routing | Conntrack, SNAT port usage, ECMP next hops | Risk of broken return paths or state loss? |
| Security | WAF rule hits, blocks/challenges, auth decisions, origin bypass | False blocks or enforcement gaps? |
| Business SLIs | Login, checkout, API success, p95/p99 | Are valid users meeting SLOs? |

**Do not log all HTTP headers and bodies verbatim.** Authorization tokens, cookies, PII, client certificates, and sensitive query parameters can leak if ingested raw. Apply **redaction, data minimization, access controls, and retention policies**.

### 24.2. Request-ID Correlation

A useful trace record captures:

~~~text
UTC:               2026-01-10T09:15:00Z
Request ID:        req-example-001
Client socket IP:  198.51.100.50
Trusted client IP: per verified CDN metadata
Edge location:     region-a
Listener/VIP:      203.0.113.10:443
Protocol:          HTTPS / HTTP/2
LB rule:           api-v1-route
Selected backend:  api-a / upstream pool
WAF/Auth decision: allowed / policy-id
Proxy response:    200
Backend response:  200
Duration:          total, upstream, queue (per available metrics)
~~~

Never treat a client-supplied request ID as proof of integrity without **trusted ID generation/validation** at ingress. Across multiple proxies, align timestamps/trace IDs and define **client IP scope before and after NAT**.

### 24.3. Incident Response Procedure for Error Spikes

1. **Confirm impact:** application SLIs, affected customers/partners, region/zone, start time.
2. **Isolate failing layer:** DNS/VIP, transport, TLS, HTTP/L7 policy, upstream/backend, dependency.
3. **Check change history:** certs, routing, WAF, backend weights, pool membership, autoscale, deployments.
4. **Collect targeted logs:** frontend and upstream metrics, selected backend, identity/rule ID, route/NAT state.
5. **Narrow scope:** is it tied to a hostname, path, protocol, IPv6, tenant, edge zone, source ASN, or single backend?
6. **Approved mitigation:** drain faulty node, throttle/shed traffic appropriately, roll back known-bad route/policy.
7. **Post-change validation:** ALLOW/DENY checks, real transactions, false positives, TLS, and backend data consistency.
8. **Handoff/postmortem:** capture timeline, owner, root cause/unknowns, action items, and regression checks.

**Never relax identity validation, open a forward proxy, disable all WAF rules, or temporarily expose origins publicly** just to mask symptoms without assessing risk and impact.

## 25. Common L4/L7 Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "L4 is stateless, L7 is stateful." | L4 often tracks NAT/connection state; L7 tracks application/proxy state. |
| "L4 is always just NAT." | L4 can be full TCP proxy, DSR, NAT, or packet steering. |
| "L7 always routes every request to a different backend." | Connection reuse, gRPC/WebSocket, and implementations may pin traffic. |
| "Having an HTTP health check means the LB is L7." | L4 dataplanes can also run HTTP health probes. |
| "TLS passthrough can route by URL path." | Impossible unless the proxy decrypts HTTP inside TLS. |
| "TLS termination means plaintext to the backend." | Proxy-to-backend can use re-encryption or mTLS. |
| "RSA certificates prevent TLS forward secrecy." | PFS depends on negotiated key exchange, not solely certificate key type. |
| "X-Forwarded-For is always the real client IP because it's standard." | Clients can forge it; require a trusted proxy chain. |
| "PROXY protocol prevents spoofing automatically." | It is unauthenticated metadata; restrict sender sources/identities. |
| "Backend source IP is always the client IP under L4." | Full-proxy/SNAT changes IP; DSR/DNAT depends on mode. |
| "DSR direct return is an asymmetric routing bug." | DSR is intentionally asymmetric; verify NAT/state/security design. |
| "Weighted RR prevents backend overload." | Weights ignore request cost, dependency bottlenecks, and hot keys. |
| "Least connections equals least workload." | One HTTP/2 connection can hold many streams and high CPU load. |
| "Adding backends always fixes 503s." | Bottlenecks may be DB, queues, WAF/TLS, or quotas. |
| "Health 200 means checkout works." | Health endpoints may not exercise real business flows. |
| "Enabling retries always improves availability." | Can duplicate transactions and trigger retry storms. |
| "Kubernetes Service LoadBalancer is automatically L7." | Service type LB provisions an LB per controller; protocols vary. |
| "Ingress routes traffic without a controller." | Ingress is declarative; a controller/implementation runs the data plane. |
| "Using a CDN prevents direct origin access." | Origins remain reachable if public/unrestricted. |
| "An L7 WAF eliminates upstream DDoS needs." | Volumetric floods saturate uplinks before reaching the WAF. |
| "Redundant LBs mean sessions never drop." | Failover, conntrack, and stream state loss can require client reconnects. |
| "Fewer 5xx at the proxy means users recovered." | Measure application/business SLIs, auth, and false positives. |

## 26. Self-Check Questions and Design Exercise

1. **What fields does a Layer 4 LB typically inspect?** IP, TCP/UDP port, protocol, and flow/connection state depending on mode.
2. **What additional capability does an L7 LB gain for HTTPS?** After valid TLS termination, it can inspect HTTP Host/path/method/headers for routing and policy enforcement.
3. **How does an L4 full-proxy differ from DNAT?** Full-proxy establishes a separate backend connection; DNAT translates destination addresses and usually requires inverse NAT on the return path.
4. **Does DSR require every packet to return through the LB?** No. Backends respond directly per the DSR design.
5. **Can SNI-aware TLS passthrough inspect HTTP paths?** No; it reads only visible ClientHello metadata, never plaintext HTTP.
6. **Why must backends not trust XFF from the Internet?** Clients can forge XFF; trusted proxies must normalize and verify the chain.
7. **Does PROXY protocol include built-in cryptographic authentication?** No; secure the channel and restrict metadata senders.
8. **Is least connections optimal for all HTTP/2 workloads?** No; one connection multiplexes many streams with varying costs.
9. **What is the difference between ready and alive?** Alive means the process/endpoint is running; ready means it qualifies to accept workload traffic per policy.
10. **What does connection draining accomplish?** Stops new assignments and lets in-flight work finish within a deadline before shutting down the backend.
11. **Why not retry every POST after a 504?** The backend may have written data; non-idempotent retries risk duplicate transactions.
12. **Can an L7 WAF stop upstream link saturation?** No, if the WAN link saturates before reaching the WAF; upstream mitigation is required.
13. **Distinguish Kubernetes Service LoadBalancer and Ingress.** Service type LB provisions an endpoint per controller; Ingress declares HTTP routing enforced by an Ingress controller.
14. **If one L4 node fails while the VIP still responds to ping, does that prove the service is healthy?** No; test TCP/UDP, NAT, application success, and security policies.
15. **How do L4/L7 relate to Dev/Prod segmentation?** LBs only distribute traffic; routing, firewalls, and identity must block unauthorized flows even if Host/path are spoofed.
16. **Why must IPv6 be tested?** Listeners, routes, TLS/WAF, and origin bypass exposure may differ from IPv4.
17. **When should L4 sit in front of L7?** When distributing transport load across a scalable L7 proxy tier, with clear health, identity, TLS, and return-path design.
18. **Why must TLS re-encryption validate backend certificates?** Encryption without peer verification fails to authenticate the endpoint.
19. **Is high RPS alone the measure of LB success?** No; measure business SLOs, latency, errors, saturation, and policy enforcement.
20. **When all Prod backends are unhealthy, should traffic spill into Dev?** Never route Prod traffic to Dev automatically; follow approved fail-closed or fallback policies.

### Comprehensive Design Exercise

Design a platform hosting an HTTPS retail app, gRPC APIs, large file uploads, a Production database, a Dev environment, two availability zones, and users connecting over both IPv4 and IPv6. Requirements include DDoS protection, canary deployments, and mobile users behind NAT.

Deliverables:

1. Draw a **data-flow diagram** showing edge/upstream protection, L4/L7 tiers, TLS termination, firewall zones, application pools, and databases.
2. Explain **why L4 or L7 is chosen** for HTTPS, gRPC streaming, custom TCP/UDP services, and HTTP/3 if applicable.
3. Choose distribution algorithms, **weights, readiness, draining, and warm-up** for heterogeneous pools.
4. Define a **trusted proxy chain** for source IP and request ID without trusting client-sent headers.
5. Build a **TLS matrix** covering client→edge, edge→LB, and LB→backend with certificate validation/mTLS.
6. Design **rate limiting, WAF, and upstream DDoS controls**, including false-positive metrics and cost considerations.
7. Specify failover topology for LB node or AZ loss, including **return paths, NAT state, ECMP, and N+1 capacity**.
8. Write at least **10 test cases** covering auth, Dev→Prod DENY, origin bypass DENY, WebSocket/gRPC draining, IPv6, 429/502/504, and rollback.

**Grading criteria:** A strong design goes beyond drawing an LB distributing traffic to backends—it proves **valid traffic runs reliably, network security boundaries hold, and failures are detectable and recoverable by procedure**.

## 27. Pre-Production L4/L7 LB Review Checklist

- [ ] Defined **protocols, applications, owners, peak traffic, and SLOs**?
- [ ] Specified **L4 vs. L7**, DNAT/full-proxy/DSR mode, and flow vs. request distribution unit?
- [ ] Mapped **VIP/listeners, NAT/SNAT, source preservation, and return routing**?
- [ ] Verified ECMP, anti-spoofing/uRPF, and any intentional asymmetric paths?
- [ ] Matched RR/weighted/least connections/least requests/hash algorithms to workload?
- [ ] Configured health checks measuring true **readiness**, with anti-flapping thresholds and zero side effects?
- [ ] Configured slow start/warm-up and **graceful connection/request draining**?
- [ ] Assigned owners and failure handling for sticky sessions / consistent hashing?
- [ ] Verified required protocol support: HTTP/1.1, HTTP/2, gRPC, WebSocket, HTTP/3/QUIC, or custom TCP/UDP?
- [ ] Documented TLS passthrough/termination/re-encryption accurately per hop?
- [ ] Verified certificates, SNI/ECH, ALPN, mTLS, and **backend peer validation**?
- [ ] Ensured **X-Forwarded-For/Forwarded/PROXY protocol** are trusted only from authorized channels/proxies?
- [ ] Configured Host/path normalization, safe default routes, admin path locks, and header policies?
- [ ] Prevented **direct bypass** to origin/private backends outside approved paths?
- [ ] Enforced **DENY** on Dev/Guest/Internet → Prod DB and management APIs?
- [ ] Placed L4/L7 rate limits, WAF, bot mitigation, and upstream DDoS controls at appropriate tiers?
- [ ] Added **false-positive user impact monitoring** and clear rollback for WAF/429 rules?
- [ ] Sized CPS/RPS, throughput, HTTP streams, TLS CPU, NAT/conntrack, memory, and N+1?
- [ ] Planned redundancy across LB nodes, switches, AZs, regions, ISPs, and critical dependencies?
- [ ] Verified Kubernetes Service/Ingress/Gateway API controllers, CNI, and NetworkPolicy enforcement?
- [ ] Checked IPv4/IPv6, public/internal listeners, DNS steering, caching, and TTLs?
- [ ] Configured frontend/upstream metrics, request IDs, trace correlation, and redacted logs?
- [ ] Tested backend failures, all-unhealthy behavior, graceful drain, reconnects, rollout, and rollback?
- [ ] Verified **valid ALLOW and mandatory DENY** both normally and post-failover?
- [ ] Reviewed config/IaC with RBAC/MFA/audit and post-deploy readback?
- [ ] Prepared diagnostic runbooks covering DNS → L4 → TLS → L7 → backend/dependency?

**Conclusion:** **L4 load balancing** distributes traffic by TCP/UDP flow and dataplane mechanism (NAT, proxy, or DSR); **L7 load balancing** understands application requests such as HTTP to route by host/path and apply deeper policies. The two complement each other and never replace **authentication, segmentation, TLS, IDS/IPS, or DDoS protection**. Sound design balances **performance, availability, security, and observability**, proving **valid users are served, unauthorized flows are blocked, and failures follow safe recovery procedures**.
