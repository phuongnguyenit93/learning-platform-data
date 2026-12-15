# Timeouts, Connection Limits, and Preventing Resource Exhaustion at Proxies, Reverse Proxies, and Load Balancers

Within the **Proxies, Reverse Proxies, and Load Balancing** chapter of **SECURITY_NETWORK_SECURITY**, designing **timeouts**, **connection limits**, and **resource exhaustion** defenses determines whether a system continues serving legitimate users during traffic spikes, slow clients, backend degradation, or abuse. These controls go beyond raw performance: they cap how much state a single connection, request, tenant, or upstream can hold, enabling firewalls, WAFs, IDS/IPS, and layered network defenses to remain effective.

The challenge is that **no single timeout or connection limit fits every service**. Setting caps too high lets proxies exhaust file descriptors, memory, CPU, or backend pools; setting them too low severs legitimate uploads, gRPC streams, WebSockets, and slow mobile transactions. Measure **load profiles, latency distributions, in-flight concurrency, backend capacity, service times, and retry behavior** before enforcing policies.

After this lesson, you will be able to:

- Distinguish timeouts across **client–proxy**, **proxy–backend**, **idle connections**, **overall request deadlines**, and **health checks**.
- Separate **TCP connections**, **HTTP requests**, **HTTP/2/HTTP/3 streams**, **active upstream connections**, **queue depth**, and **request rate**.
- Explain root causes of resource exhaustion: slow clients, oversized bodies, request fan-out, retry storms, TLS handshake load, connection leaks, and slow upstreams.
- Build layered defenses: **connection limits, rate limits, concurrency budgets, backpressure, bounded queues, circuit breakers, resource quotas, and capacity planning**.
- Read and reason about an illustrative **NGINX reverse proxy** config with timeouts, limits, and upstream pools, noting version-specific caveats.
- Diagnose issues using logs, HTTP statuses, metrics, packet/flow evidence, and authorized load testing without risking production outages.

## 1. Problem Statement: How Long Can One Small Request Tie Up Resources?

Consider a client calling an API through a reverse proxy:

~~~mermaid
flowchart LR
    C["Client / mobile / browser"] -->|TCP/TLS/HTTP| L["WAF / Load balancer"]
    L -->|HTTP request| P["Reverse proxy"]
    P -->|Upstream connection| A["Application service"]
    A -->|Query| D["Database / cache / dependency"]
    L -. "Ingress metrics" .-> S["Monitoring / SOC"]
    P -. "Timeouts, pools, limits, errors" .-> S
    A -. "Queues, latency, saturation" .-> S
~~~

A single request touches resources across multiple tiers:

| Layer | Resources that can be held | Overload symptoms |
| --- | --- | --- |
| **Client ↔ edge** | Sockets, TLS state, conntrack entries, HTTP streams, send/receive buffers | High open-socket counts, slow handshakes, rising timeouts |
| **Load balancer / reverse proxy** | File descriptors, worker event state, header/body buffers, temp disk files, metadata | High FD/RAM/CPU, pending connections, 4xx/5xx spikes |
| **Proxy ↔ upstream** | TCP connections, keepalive pools, ephemeral ports, SNAT/conntrack state | Connect timeouts, upstream connection errors, pool saturation |
| **Application** | Workers/threads/event-loop tasks, heap, DB clients, per-request state | Rising p95/p99 latency, growing queues, rejections, OOMs/crashes |
| **Dependency** | DB connections, locks, cache ops, external API quotas | Long wait times cascading into API timeouts |

**Connections do not equal requests.** One HTTP/1.1 TCP connection carries many sequential requests; HTTP/2 and HTTP/3 multiplex **concurrent streams** on a single transport connection. A modest socket count therefore does not guarantee low active request concurrency.

### 1.1. Resource Exhaustion Differs from Volumetric DDoS

**Volumetric DDoS** saturates network uplinks or upstream appliances before traffic ever reaches the reverse proxy. **Application-layer resource exhaustion** can occur at far lower bandwidth by holding resources open slowly or triggering costly work. Both can happen together.

Common triggers:

1. Clients send headers or bodies extremely slowly while keeping sockets open.
2. Backends stall for tens of seconds on an API, piling up waiting requests.
3. Frontends retry aggressively upon timeouts, multiplying load on struggling backends.
4. Large uploads saturate RAM, temp disk, or network links.
5. An endpoint triggers heavy DB/service *fan-out*, amplifying work per request.
6. Load balancers keep routing to degraded backends because shallow health checks still pass.

These scenarios are **not always malicious**; code regressions, dependency stalls, or legitimate user surges can trigger them just as easily.

## 2. Distinguishing Different Timeout Types

The word "timeout" spans many independent timers. Investigations must always ask: **which timer, when does it start, when does it reset/stop, and which peer closes the connection?**

| Timeout | Where applied | Protects against | Common misconception |
| --- | --- | --- | --- |
| **TCP connect timeout** | Proxy establishing upstream connection | Unresponsive next hop/backend on connect | Not total HTTP processing time |
| **TLS handshake timeout** | TLS listener or outbound upstream TLS | Stalled TLS handshakes tying up sockets | Does not replace post-handshake request timeouts |
| **Client header read timeout** | Proxy reading request headers | Slow or incomplete headers | Not the backend response limit |
| **Client body read timeout** | Proxy reading body/uploads | Hung or trickle bodies | Must accommodate legitimate slow mobile uploads |
| **Upstream send/write timeout** | Proxy writing request to backend | Backends not draining writes fast enough | Does not mean every upload must finish inside this gap |
| **Upstream read timeout** | Proxy waiting/reading bytes from backend | Unresponsive backends | Many proxies reset this **between consecutive reads**, not total request duration |
| **Client response send timeout** | Proxy writing response to client | Clients failing to read responses, holding buffers | Can drop legitimate ultra-slow clients |
| **Idle keepalive timeout** | Connections with no active request/stream | Idle sockets consuming memory/FDs | Not an active request processing deadline |
| **Total request deadline** | Gateway, service, or app (where supported) | Bounding **end-to-end** operation duration | Distinct from inactivity timeouts |
| **Health check timeout** | LB probing backends | Selecting unresponsive endpoints | Passing probe does not guarantee full API health |
| **Stream/connection lifetime** | WebSocket, gRPC, HTTP/2, QUIC | Unbounded long-lived sessions | Never share blind values with short REST calls without checking |

### 2.1. Inactivity Timeout vs. Deadline

Suppose a backend streams one chunk every 10 seconds. If **upstream read timeout = 30 seconds** measured **between consecutive successful reads**, the stream runs for many minutes without timing out because no silent gap ever exceeds 30 seconds.

~~~text
t=0s     Proxy sends request to backend
t=10s    Backend sends chunk 1
t=20s    Backend sends chunk 2
t=30s    Backend sends chunk 3
t=40s    Backend sends chunk 4
...

Upstream read inactivity timeout: 30s
Total request deadline:            not configured in this example
~~~

Therefore, capping total operation duration within SLOs sometimes requires an explicit **total request deadline** at the gateway or application. Conversely, for valid SSE or gRPC streams, a tight absolute deadline can break legitimate streams.

### 2.2. Chained Timeouts Must Align

Consider:

~~~text
Client deadline:          5s
Edge request timeout:    10s
Reverse proxy timeout:   15s
App DB timeout:          30s
~~~

This is an **inverted budget**: the client gives up at 5s while the app keeps waiting on the DB for 30s, wasting resources. Proxies do not always cancel downstream tasks automatically when clients disconnect.

A sound design defines an **end-to-end SLO**, partitions time across dependencies, and propagates/enforces **deadlines or cancellation** where supported, leaving network and cleanup margin:

~~~text
Illustrative operation budget: 4.0s
Edge/network overhead:         0.3s
App processing:                0.7s
DB/dependency budget:          2.5s
Safety/cleanup margin:         0.5s
~~~

These numbers are for study only, never production defaults. Some proxies offer only **inactivity timers** rather than total request deadlines; enforce deadlines in the gateway/app and test cancellation end-to-end.

### 2.3. Timeouts Do Not Automatically Abort In-Flight Work

When a proxy times out, the client gets an error while the backend **may keep executing** depending on protocol and disconnect detection. DB writes, queues, or external API calls can still complete.

For **writes, payments, or order creation**, a timeout **never proves failure**. Blind client retries risk duplicate execution; pair APIs with **idempotency keys, request IDs, reconciliation**, and safe retry rules.

## 3. What Unit Does a Connection Limit Actually Bound?

"Connection limit" can mean very different things:

- **Socket/TCP session concurrency:** physical sockets open at a listener or proxy.
- **HTTP/1.1 active requests:** executing requests, independent of idle keepalive sockets.
- **HTTP/2/HTTP/3 concurrent streams:** simultaneous requests multiplexed over one transport connection.
- **Upstream active connections:** sockets used by the proxy toward backends.
- **Per-source / per-identity limit:** connections or requests allowed per IP, verified user, API key, or tenant.
- **Global/instance/worker limit:** total resource cap per node, process, worker, upstream pool, or cluster.

| Control | Typical unit | Objective |
| --- | --- | --- |
| **Listener max connections** | TCP/QUIC sessions per node/listener | Keep sockets within host capacity |
| **Per-client connection limit** | Connections or concurrent requests per key | Stop one caller from monopolizing slots |
| **Max concurrent streams** | Streams per HTTP/2 or HTTP/3 connection | Bound per-connection multiplexing |
| **Max active upstream connections** | Connections to a backend | Protect backend connection limits |
| **Request concurrency limit** | In-flight ops per route/tenant | Cap expensive operations |
| **Rate limit** | Requests or bytes per unit time | Throttle request bursts/abuse |
| **Queue bound** | Waiting requests or wait duration | Prevent unbounded backlogs and cascading latency |
| **Bandwidth/body/header limit** | Bytes, payload sizes, transfer rates | Protect RAM, disk, network, and parsers |

**Rate limiting is not connection limiting.** A client can open a single HTTP/2 connection and fire thousands of RPS, or open thousands of idle sockets while sending barely any requests. Relying on only one leaves gaps.

### 3.1. HTTP/2 and HTTP/3 Change the Math

HTTP/2 multiplexes concurrent requests as **streams over one TCP connection**; HTTP/3 multiplexes via **QUIC over UDP**. Consequently:

- Counting **TCP sockets** undercounts concurrent HTTP requests.
- Configure **max concurrent streams**, **in-flight request caps**, **header limits**, and flow control per proxy capabilities.
- One highly multiplexed transport connection can consume major CPU/RAM and upstream slots.
- HTTP/3 also involves **QUIC connection state, stream limits, UDP paths, idle timers**, and firewall/WAF visibility.

Proxy modules apply specific accounting rules to HTTP/2 and HTTP/3. In NGINX, for example, **each concurrent HTTP/2 or HTTP/3 request may count as a connection** in `limit_conn` per docs/version. Never infer "connection" limits from raw TCP packet counts without verifying exact product behavior.

### 3.2. Client Connections and Upstream Connections Need Not Be 1:1

Proxies routinely:

- Hold client-side keepalives longer than individual requests.
- Share an upstream keepalive pool across sequential client requests.
- Translate client HTTP/2 into backend HTTP/1.1.
- Buffer responses and release backend connections before slow clients finish downloading.
- Open multiple upstream calls per request under routing/fan-out.

Track **client connections, active requests, upstream connections, and backend workers** separately. Knowing a proxy holds "5,000 sockets" does not tell you whether the backend is handling 5,000 concurrent operations.

## 4. Why Does Resource Exhaustion Happen?

### 4.1. Exhaustible Resources

| Resource | Typical causes | Evidence |
| --- | --- | --- |
| **File descriptors / sockets** | Too many open connections, long keepalives, socket leaks | Open FDs, active/idle connections, accept errors |
| **RAM and proxy buffers** | Large payloads, TLS/session state, HTTP/2 streams | RSS/heap, buffer usage, OOM logs |
| **CPU** | TLS handshakes, parsing, compression, WAF rules, JSON/XML | CPU/worker saturation, handshake/inspection latency |
| **Temporary disk** | Body/response buffering, large uploads, disk spills | Free disk, temp file counts, I/O wait, 507/5xx |
| **Conntrack/NAT entries** | High flow counts, long idle timers, DDoS | Conntrack usage/drops, firewall session tables |
| **Ephemeral ports / SNAT** | Heavy outbound churn to one target, low keepalive reuse | Upstream connect failures, port exhaustion metrics |
| **App threads/tasks** | Slow DBs, blocking I/O, lock contention | Busy workers, queue wait, thread-pool saturation |
| **Database pools** | Excess in-flight requests, slow queries, long locks | Active/waiting pool gauges, query timeouts, locks |
| **Network bandwidth** | Large uploads/downloads, amplification, traffic surges | Bytes/sec, packet drops, retransmits, link utilization |

Raising `worker_connections` or `ulimit -n` without sizing RAM, conntrack, backends, and bandwidth often just **pushes the bottleneck down one tier**.

### 4.2. Slow Clients and Slow Upstreams Are Separate Problems

**Slow clients:** browsers, IoT devices, weak cellular links, or callers trickling bytes. Proxies risk tied-up sockets and buffers without client-side header/body timeouts, size caps, and buffering policies.

**Slow upstreams:** backends stalled by compute, DB locks, deadlocks, or failing dependencies. Proxies waiting on upstreams accumulate **in-flight requests**, spreading saturation across instances if uncapped.

**Slowloris-style exhaustion** holds many incomplete HTTP connections open via tiny slow writes. Defend with **header/body timeouts, connection quotas, request caps, event-driven proxies, and network controls**—never test attack tools against production to verify settings.

### 4.3. Place Throttling Ahead of Expensive Work

If a request completes TLS handshakes, WAF inspection, large body uploads, and DB queries **before** hitting a rate limit, expensive work is already wasted. Enforce limits **as early as feasible**:

1. **Edge/DDoS providers, network ACLs, and firewalls** drop unwanted traffic at outer layers.
2. **TLS listeners/proxies** cap handshakes, headers/bodies, and incomplete connections.
3. **WAF/API gateways** validate requests, enforce rate/identity quotas, and apply per-endpoint rules.
4. **Applications** bound concurrency, query cost, deadlines, and cancellation.
5. **Databases/dependencies** maintain independent pools, quotas, and timeouts rather than trusting proxies alone.

Early blocking saves resources yet requires evaluating collateral impact on **NAT, CDNs, mobile carriers, and corporate proxies**.

## 5. Quantifying Concurrency with Little's Law

In steady state, **Little's Law** estimates concurrency:

\[
L = \lambda W
\]

Where:

- **L:** average requests present/executing in the system.
- **λ (lambda):** steady-state arrival/completion throughput (requests/second).
- **W:** average residence time per request (seconds).

Example at **600 requests/second**:

| Mean latency W | Mean in-flight requests L ≈ λ × W |
| --- | ---: |
| **0.2 seconds** | **120 requests** |
| **1 second** | **600 requests** |
| **2 seconds** | **1,200 requests** |
| **5 seconds** | **3,000 requests** |

When backend latency rises from 0.2s to 2s, required in-flight slots jump **10x** even with zero increase in incoming RPS. That explains how a DB slowdown turns into **socket/worker exhaustion** under constant traffic.

**Limits of the formula:** Little's Law models steady-state averages, ignoring p99 tail latency, queue bursts, retry fan-out, and TCP socket reuse. Once the system starts throttling or dropping requests, re-measure live λ and W.

### 5.1. Sizing a Backend Pool

Suppose **two application instances** each handle at most **300 safe in-flight requests** for a given workload—a theoretical total of **600** before subtracting headroom, load skew, and single-node failure margin.

Safe sizing requires:

- Measuring **capacity per endpoint class** (lightweight reads vs. uploads vs. heavy reports).
- Reserving headroom for **health checks, admin traffic, background jobs, retries, and failover**.
- Defining **single-replica degraded behavior**: tighten admission or degrade SLOs cleanly.
- Setting **bounded queues** and queue wait limits instead of accumulating requests endlessly in RAM.
- Ensuring rate limits and queues do not trigger client retries that multiply total load past backend limits.

Never treat illustrative figures here as defaults for any live API.

## 6. Bounded Queues, Load Shedding, and Backpressure

When arrival rate exceeds processing rate, systems have two options:

1. **Queue briefly** to absorb short bursts while waiting still helps users.
2. **Shed/reject early** to preserve resources and latency for accepted requests.

An **unbounded queue** lets requests wait past client timeouts, burning CPU/RAM on work nobody wants anymore. A **bounded queue** caps queued backlog.

~~~mermaid
flowchart LR
    I["Incoming requests"] --> L["WAF / Rate & connection policy"]
    L --> A{"Concurrency budget available?"}
    A -->|Yes| U["Backend / worker pool"]
    A -->|Full| Q{"Queue slot & deadline valid?"}
    Q -->|Yes| B["Bounded queue"]
    B --> U
    Q -->|No| R["Load shed: 429/503 per policy"]
    U --> O["Response + telemetry"]
    R --> O
~~~

### 6.1. Avoiding Useless Queueing

If a client's **remaining deadline** is 1 second while **estimated queue wait** is 3 seconds, admitting the request into the queue wastes resources. Enforce admission by **remaining deadline, route priority, tenant quotas, and backend capacity** where supported.

For **state-changing writes**, clearly distinguish:

- **Accepted/queued:** accepted, not yet finished.
- **Timed out:** caller missed the response; backend outcome unknown.
- **Rejected pre-execution:** proxy/gateway dropped before side effects occurred.

Never return a status encouraging blind retries if the backend may already have partially processed the write. Enforce **idempotency semantics** or status-lookup endpoints.

### 6.2. Circuit Breakers

A **circuit breaker** stops hammering failing or sluggish dependencies to shield workers and upstreams:

~~~text
CLOSED    -> Requests pass; system tracks errors/latency
OPEN      -> Fast-fail or fallback per policy
HALF-OPEN -> Allows limited probes to test recovery
~~~

Exact thresholds vary by proxy/mesh implementation. Coordinate circuit breakers with **outlier detection, health checks, concurrency caps, and retry budgets** so instances do not oscillate in lockstep.

### 6.3. Retry Storms Amplify Load

If a frontend retries **1 request** 3 times while the proxy also retries 3 times per attempt, downstream load multiplies far beyond original user actions.

Defenses:

- Retry only **appropriate errors on idempotent requests** (or with idempotency keys/contracts).
- Bound **total attempts and elapsed time** inside the end-to-end deadline.
- Use **exponential backoff with jitter** and retry budgets.
- Never burst-retry immediately on **503/429**; honor `Retry-After` where semantics and clients align.
- Cut or disable retries when backends are saturated; retries fuel resource exhaustion.

## 7. HTTP Response Statuses and What Lies Behind Errors

| Status / signal | Common meaning | What NOT to conclude prematurely |
| --- | --- | --- |
| **408 Request Timeout** | Server did not receive full request within expected time (implementation-dependent) | Does not prove backend failed |
| **413 Content Too Large** | Request body exceeded allowed limit | Not automatically a malicious payload |
| **429 Too Many Requests** | Rate/quota policy rejected request | Does not mean client opened too many TCP connections |
| **502 Bad Gateway** | Gateway got invalid upstream response or upstream comm error | Does not automatically mean timeout |
| **503 Service Unavailable** | Temporarily unable to serve (overload, maintenance, or limit) | Check policy/server logs to distinguish causes |
| **504 Gateway Timeout** | Gateway timed out waiting for upstream response | Backend may still be executing the request |
| **499 in NGINX logs** | **Non-standard** NGINX log code when client closes connection before response | Does not prove malicious client or proxy timeout |
| **TCP reset/FIN or QUIC close** | Transport connection closed mid-flight | No HTTP response guaranteed; correlate flow/session logs |

**Actual emitted codes depend on product and configuration.** For instance, NGINX's connection/rate-limit modules default to **503** unless overridden; never assume every limit violation emits HTTP 429.

### 7.1. Separating 504 from 499

- **504** occurs when the proxy/gateway gives up waiting on upstream per its timeout and generates an error response if possible.
- **499 in NGINX access logs** records that the client closed the connection before the proxy finished sending a response.
- Both can appear across hops or retry attempts within a single user transaction.

Correlate **request IDs, trace IDs, timestamps, upstream timings, and per-hop statuses**. Aggregated status counts alone cannot pinpoint which timeout needs tuning.

## 8. Illustrative NGINX Reverse Proxy Config with Limits

Below is a **learning template**, not a production-ready config. It assumes a direct Internet-facing reverse proxy fronting **two private backends**, valid certs, and sized host capacity. Verify syntax, modules, and **exact NGINX-version semantics** before deploying.

~~~nginx
# Illustrative template; never copy verbatim to production.
events {
    worker_connections 4096;
}

http {
    # Keys on NGINX-observed peer IP.
    # Behind a CDN/LB, configure real-IP trust boundaries first.
    limit_conn_zone $binary_remote_addr zone=per_client_conn:10m;
    limit_req_zone  $binary_remote_addr zone=per_client_req:10m rate=15r/s;

    upstream app_pool {
        # Shared state across workers for upstream limits where supported.
        zone app_pool 64k;
        least_conn;

        server 10.20.30.11:8080 max_conns=200 max_fails=3 fail_timeout=10s;
        server 10.20.30.12:8080 max_conns=200 max_fails=3 fail_timeout=10s;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app-chain.pem;
        ssl_certificate_key /etc/nginx/tls/app.key;

        client_header_timeout 10s;
        client_body_timeout   20s;
        client_max_body_size  10m;
        keepalive_timeout     15s;
        send_timeout          30s;

        # Illustrative policy: return 429 on limit violations here.
        limit_conn_status 429;
        limit_req_status  429;

        location / {
            limit_conn per_client_conn 20;
            limit_req zone=per_client_req burst=30 nodelay;

            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_connect_timeout 3s;
            proxy_send_timeout    20s;
            proxy_read_timeout    30s;

            proxy_pass http://app_pool;
        }
    }
}
~~~

`app.example.test` is illustrative; `10.20.30.11/12` are example private IPs; replace certs, upstream ports, thresholds, TLS hardening, headers, and logs with approved configs. This is **not a complete WAF, DDoS protection, or TLS hardening setup**.

### 8.1. Meaning of Directives in the Sample

| Directive | Conceptual role | Verification points |
| --- | --- | --- |
| `worker_connections` | Max simultaneous connections per worker per NGINX rules | Covers both client and upstream sockets; bounded by OS FDs and workers |
| `limit_conn_zone` | Shared memory zone tracking connection states by key | Zone size, key cardinality, source IP provenance |
| `limit_conn` | Caps concurrent connections/requests per module rules | H2/H3 behavior; counts only requests after reading full headers |
| `limit_req_zone` | Defines request-rate zone by key | NAT/shared IPs, fairness, bursts, cross-worker enforcement |
| `limit_req` | Caps request rate and burst | `nodelay` runs burst requests immediately; still requires concurrency headroom |
| `max_conns` on upstream server | Caps active connections to backend | Interactions with upstream zones, keepalive pools, and workers vary by version |
| `client_header_timeout` | Max time to read client request headers | Mitigates slow headers; does not replace header-size limits |
| `client_body_timeout` | Timeout between client body reads | Test slow mobile networks and valid uploads |
| `keepalive_timeout` | Idle timeout for client keepalive connections | Not an upstream response deadline |
| `proxy_connect_timeout` | Timeout establishing TCP connection to backend | Separate from TLS handshakes or full request time |
| `proxy_send_timeout` | Timeout between successive writes to upstream | Not total upload duration |
| `proxy_read_timeout` | Timeout between successive reads from upstream | Periodic chunks keep responses alive past this value |
| `send_timeout` | Timeout between successive writes to client | Closes stalled clients to reclaim sockets |

Multiple timers run concurrently. Which log entry appears and what error the client sees depend on whether headers/body already started transmitting, protocol version, and proxy state.

### 8.2. Be Careful with Source IP and `X-Forwarded-For`

The sample keys on `$binary_remote_addr`. Behind a **CDN or load balancer**, `remote_addr` becomes the upstream node's IP, **lumping all users into one bucket** and causing false blocks.

Conversely, never blindly key quotas on client-sent `X-Forwarded-For`, since callers can spoof arbitrary values.

Proper approach:

1. Identify **trusted proxy hops**, network/certificate controls, and edge header rules.
2. Enable **real-IP trust** strictly for **authorized proxy CIDRs**, never `0.0.0.0/0`.
3. Verify the edge **strips/overwrites client-supplied forwarding headers** before forwarding.
4. Key sensitive quotas by **verified identity/tenant** where possible.
5. Test **CGNAT, VPN concentrators, guest Wi-Fi, and corporate proxies** sharing public IPs.

### 8.3. Limits Omitted from the Sample

This NGINX template omits request header field/size caps, TLS handshake bounds, OS FD limits, `proxy_buffering` tuning, absolute request deadlines, app concurrency, distributed multi-node rate limiting, gRPC/WebSocket policies, abuse scoring, WAF rules, and per-user fair queuing. **Never treat an illustrative config as complete DDoS protection.**

Furthermore, `max_conns` interacts subtly with upstream keepalive: **idle keepalive sockets across workers or rebalancing** can push total backend TCP sockets higher than `max_conns`. Measure both active and total sockets live.

## 9. Timeouts for WebSocket, SSE, gRPC, and Large Uploads/Downloads

### 9.1. WebSocket

WebSockets upgrade from HTTP into **long-lived bidirectional connections**. If `proxy_read_timeout` is short and the app sends no frames/pings inside that window, the proxy drops valid idle sessions.

Controls:

- Tune **idle timeouts** alongside coordinated **ping/pong/heartbeats** across client, proxy, and backend.
- Consider **max connection lifetimes** or session revalidation without making intervals so short they trigger reconnect storms.
- Enforce per-tenant/user **concurrent WebSocket caps**.
- Bound **message/frame sizes**, outbound buffers, and slow-consumer backpressure.
- Implement reconnect **jitter** and token refresh so deploys never trigger synchronized thundering herds.

### 9.2. Server-Sent Events (SSE)

SSE holds HTTP responses open for server push. Align upstream inactivity timers with **SSE heartbeats** and actual event intervals. Prefer **per-route timeout policies** rather than inflating timeouts site-wide for one SSE endpoint.

### 9.3. gRPC Streaming

gRPC runs over HTTP/2 with RPC-layer **deadlines and cancellation**. Distinguish:

- **Unary RPCs:** suit bounded request deadlines.
- **Client/server/bidirectional streaming:** long-lived; require tuned liveness and idle policies.
- **HTTP/2 stream concurrency:** one TCP connection carries many concurrent RPCs; socket limits alone miss stream load.
- **Transport keepalives:** overly frequent pings can trigger gateway/server `ENHANCE_YOUR_CALM` drops; align settings.

If a proxy mishandles **gRPC/HTTP/2 trailers, statuses, and cancellation**, HTTP 200 at the edge may mask failed RPCs. Monitor **`grpc-status`, `DEADLINE_EXCEEDED`, and stream resets**.

### 9.4. Large Uploads and Downloads

Large transfers take longer, especially on mobile networks. Relevant controls:

| Control | Purpose |
| --- | --- |
| **Max body size** | Caps maximum valid request bytes entering the system |
| **Client body timeout** | Stops stalled clients from holding sockets indefinitely |
| **Streaming vs. buffering** | Balances backend shielding, latency, RAM, and temp disk |
| **Upload auth/quotas** | Prevents unauthenticated storage/disk abuse |
| **Chunked/resumable uploads** | Handles disconnects cleanly; requires chunk validation and auth |
| **Malware scanning** | Inspects uploaded payloads per threat model; does not replace size caps |

**`proxy_request_buffering` and `proxy_buffering`** trade resources across tiers. Disabling buffering saves disk yet ties up backend connections longer on slow clients; enabling it requires **disk quotas, filesystem alerts, and temp-file protections**.

## 10. Complementary Defense Layers: WAF, CDN, Firewalls, IDS/IPS

Timeouts and connection limits cannot stop every threat alone. Embed them in defense in depth:

~~~mermaid
flowchart LR
    I["Internet / clients"] --> E["DDoS edge / CDN"]
    E --> F["Firewall / network policy"]
    F --> W["WAF / API gateway"]
    W --> P["Reverse proxy / load balancer"]
    P --> A["Application pool"]
    A --> D["DB / external dependencies"]
    E -. "Traffic trends" .-> S["SOC / SRE telemetry"]
    W -. "Rate / abuse / WAF rules" .-> S
    P -. "Connections / timeouts" .-> S
    A -. "Latency / pool / 5xx" .-> S
~~~

### 10.1. Where Each Control Works Best

| Control | Most effective placement | Limitations |
| --- | --- | --- |
| **Volumetric DDoS mitigation** | High-capacity upstream ISP/CDN/edge | Does not replace app and backend limits |
| **L3/L4 firewall + conntrack quotas** | Network/host boundaries | Blind to HTTP semantics without L7 visibility |
| **WAF / API rate policies** | HTTP-aware edge post-TLS termination | Consumes CPU; risks false positives; needs verified keys |
| **Connection/stream limits** | Listeners/reverse proxies/gateways | Does not bound DB cost of few expensive requests |
| **Application concurrency** | Backend/service frameworks | Must coordinate queues, timeouts, and rejections |
| **DB pool/query timeouts** | Application and database | Cannot shield L3/L4 bandwidth |
| **IDS/IPS/NDR** | Strategic traffic observation points | Alerts do not guarantee prevention or end-to-end state |
| **Identity quotas / tenant fairness** | API gateway + application | Requires authenticated identity prior to accounting |

### 10.2. Never Open Broad Rules to "Fix 504"

Timeouts can stem from routing, firewalls, or DNS, yet **opening `Any–Any` firewall rules** rarely solves the right issue. Check:

- Do DNS and upstream hostnames resolve to the right backend?
- Do routes, NAT, and VRFs keep traffic inside expected security boundaries?
- Do TCP connects and TLS handshakes succeed?
- Do firewall logs show **deny events** for the exact 5-tuple?
- Does the backend send any bytes before read timeout?

Make only evidence-backed, tightly scoped changes with verified rollbacks.

## 11. Metrics to Measure Before Choosing Timeouts and Connection Limits

Dashboards need **multi-layer visibility**, separating successes, policy rejections, and timeouts.

| Metric / Group | Diagnostic value | Risk if missing |
| --- | --- | --- |
| **Request rate (RPS/QPS)** per endpoint/tenant | Measures load and bursts | Cannot separate traffic surges from backend slowdowns |
| **Active/idle client connections** | Measures socket pressure | Tracking only active requests misses idle socket hoarding |
| **Concurrent requests/streams** | Measures real executing work | H2/H3 hides concurrency behind low TCP counts |
| **Upstream active/idle connections** | Gauges backend pool pressure | Cannot tell frontend vs. upstream bottlenecks apart |
| **Queue depth and queue wait** | Shows backpressure and pre-execution wait | Long queues mask capacity saturation |
| **p50/p95/p99 total latency** | Measures user experience and tail | Averages hide slow-request clusters |
| **DNS/connect/TLS/TTFB/upstream timing** | Isolates slow phase | "504" alone fails to locate bottlenecks |
| **408/413/429/499/502/503/504** | Separates policy rejects, client aborts, upstream faults | Lumping errors into "WAF blocked" |
| **Timeout causes and limit triggers** | Identifies which timer/limit tripped | Unknown whether to adjust policy or capacity |
| **CPU/RSS/FD/worker utilization** | Tracks proxy/host headroom | Raising limits blindly risks OOM/FD exhaustion |
| **Conntrack / SNAT port usage** | Reveals OS/network ceilings | Mistaking port exhaustion for slow apps |
| **Backend thread/DB pools** | Exposes downstream bottlenecks | Proxy tuning never fixes saturated DBs |
| **Health/retries/circuit breakers** | Tracks failover and amplification | Retry storms perpetuate outages |

### 11.1. What Should Request Logs Contain?

A normalized record might look like:

~~~json
{
  "timestamp": "2026-11-28T03:20:13.120Z",
  "request_id": "req-example-027",
  "route": "/api/search",
  "client_ip_observed": "198.51.100.24",
  "tenant_id": "tenant-demo",
  "method": "GET",
  "status": 504,
  "duration_ms": 30012,
  "upstream": "app-02",
  "upstream_connect_ms": 8,
  "upstream_first_byte_ms": null,
  "limit_action": "none",
  "timeout_type": "upstream_read",
  "retry_attempts": 1,
  "response_bytes": 172
}
~~~

This is an **illustrative learning schema**, not universal out-of-the-box proxy fields. Fields like `timeout_type`, `tenant_id`, and `retry_attempts` must be instrumented explicitly. Never store session tokens, passwords, raw auth headers, or sensitive payloads just to debug timeouts.

**198.51.100.24** belongs to a documentation range. Production logs require PII governance, retention bounds, and access control.

### 11.2. Correlating Logs Across Multiple Proxies

~~~text
Client -> CDN -> WAF -> Reverse Proxy -> App -> DB

request_id: req-example-027
Edge:        request received, latency high
WAF:         allowed, no rate block
Proxy:       upstream_read_timeout
App:         DB pool wait > budget, work still in progress
DB:          slow query / connection pool saturation
~~~

Without linked **request/trace IDs**, operators blame the WAF or proxy where the timeout **surfaced**, missing the downstream root cause. Separate **where errors are detected**, **where latency originates**, and **the first bottleneck pushing concurrency past capacity**.

## 12. Method for Establishing Thresholds and SLOs

Base timeouts and limits on real workloads:

1. **Classify routes:** health checks, fast reads, writes, long reports, uploads, WebSocket/SSE, gRPC streams.
2. **Capture baselines:** RPS, p50/p95/p99 latency, error budgets, payload sizes, concurrency, peak-to-average ratios, DB pools, replica counts.
3. **Define SLOs:** e.g., 99% of short API calls finish within product targets—never one blanket timeout for all endpoints.
4. **Allocate deadline budgets:** client, edge, app, dependencies, plus network/cancellation margins.
5. **Size connection/concurrency/rate caps:** derive from capacity tests and resource budgets, not raw concurrent user counts.
6. **Design overload behavior:** bounded queues, priority shedding, status codes, `Retry-After`, retry budgets, fallbacks, autoscaling.
7. **Pilot with telemetry:** catch false positives, NAT group impact, mobile timeouts, and streaming breaks.
8. **Test failover:** how much load can the surviving pool handle when one backend drops? Does admission tighten proportionally?
9. **Assign owners:** who alters policies, rollback triggers, and alerts for user impact.

### 12.1. Illustrative Per-Route Target Matrix

| Request class | Conceptual goal | Policies to consider |
| --- | --- | --- |
| **Small cacheable GET** | Low latency; safe retries if idempotent | Short deadline, rate/quotas, caching, per-route concurrency |
| **State-changing POST** | Prevent duplicate writes on timeout | Idempotency keys, aligned deadlines, avoid blind retries |
| **Long reports** | High execution time | Async jobs + job ID/status polling instead of holding HTTP workers |
| **Large uploads** | Slow client transfers | Max body, streaming/resumable, storage quotas, tailored read timeouts |
| **WebSocket/SSE** | Valid long-lived connections | Heartbeats/idle/max lifetime, per-user conn caps, backpressure |
| **gRPC streaming** | Stream continuity and clean cancellation | Stream concurrency, keepalives, per-RPC deadlines |
| **Health checks** | Detect backend readiness | Strict short timeouts; never make unbounded expensive dependency calls |

Actual thresholds must come from testing and your system's SLOs, never copied verbatim from study materials.

## 13. Case Study: API 504s Snowballing into Outage via Retry Storm

### 13.1. Hypothetical Context

An ordering app runs a reverse proxy ahead of three app instances. After a DB query change, p99 latency spikes. Mobile clients start seeing 504s and retry aggressively; the proxy also retries upstreams. App pools and the DB stay saturated even though new user arrivals haven't grown.

### 13.2. Timeline from Aggregated Logs/Metrics

| Milestone | Observation | Questions to check |
|---|---|---|
| **T0** | 500 RPS, p95 200 ms, steady in-flight | What is the healthy baseline? |
| **T1** | DB query latency climbs; p99 breaches SLO | Recent release, lock, or dependency issue? |
| **T2** | Proxy `upstream_read_timeout` events spike | Slow backend or network/routing fault? |
| **T3** | Retries/request jump; backend RPS exceeds edge RPS | Is retry amplification active? |
| **T4** | DB pool waiters surge, app queues saturate, 503/504s escalate | Which slot pool is exhausted first? |
| **T5** | Retries capped, admission tightened, DB fix deployed | Do latency/errors/in-flight return to safe bounds? |

This is a **synthetic scenario**, not live production data. Never infer a DDoS solely from 504s; check **slow work**, retries, upstream errors, and change logs.

### 13.3. Layered Root-Cause Flow

~~~mermaid
flowchart TD
    Q["Slow DB query"] --> L["App latency rises"]
    L --> C["In-flight requests climb"]
    C --> P["Proxy/upstream pools saturate"]
    P --> T["Clients receive 503/504"]
    T --> R["Client/proxy retries surge"]
    R --> C
    P -. "Mitigation" .-> M["Bounded queues, concurrency caps, retry budgets, DB fix"]
~~~

**Effective containment** combines curbing unsafe retries, enforcing tested concurrency/queue caps, shedding expensive optional features, fixing the DB query, scaling carefully, and tracking live user health.

**Ineffective fix:** cranking `proxy_read_timeout` up to several minutes. That hides 504s briefly while **holding worker/DB slots open longer**, worsening saturation and forcing users to hang. Never extend timeouts without verifying backends can actually finish the work within capacity.

### 13.4. Proving Recovery

- In-flight/concurrent requests drop back within capacity budgets.
- Queue waits and DB pool waiters fall.
- Affected route p95/p99 and error rates normalize.
- Retries/request return to approved thresholds.
- Load-shedding 429/503s subside as legitimate traffic recovers.
- Positive/negative checks confirm timeouts/retries caused no duplicate writes.
- Alerts and root-cause remediation owners are documented in the incident record.

## 14. Case Study: Shared NAT Causes Per-IP Connection Limit False Positives

### 14.1. Context

Several hundred office employees connect to an app through a shared corporate proxy or CGNAT. The reverse proxy enforces a tight per-IP `limit_conn`. During morning meetings or dashboard use, users get rejected despite normal individual behavior.

### 14.2. Indicators

| Evidence | Observation | Meaning |
|---|---|---|
| **Client IP distribution** | Many users share one public IP | Per-IP quota does not equal per-user quota |
| **Proxy limit logs** | `limit_conn` trips during business peaks | Control rejects by chosen key |
| **Identity/session logs** | Requests span many authenticated users/tenants | No single actor is hoarding all slots |
| **Backend metrics** | Backend still has spare capacity at rejection time | Limit is tighter than real workload needs |
| **WAF events** | No independent signs of abuse | Tune policy rather than labeling as an attack |

### 14.3. Remediation

1. Verify **real source IPs** and trusted proxy hops without trusting caller-forged headers.
2. Pick **appropriate quota keys**: authenticated user/tenant, route, plus IP at the edge depending on auth state.
3. Tune **bursts, session caps, and fairness** from baselines instead of turning limits off completely.
4. Keep **global capacity caps** so large groups cannot overwhelm backends.
5. Test **corporate NAT**, heavy single users, roaming mobile clients, and unauthenticated routes.

A strong limiting policy stops abuse **without collaterally blocking legitimate shared-NAT users**.

## 15. Investigation Workflow for Timeouts and Resource Exhaustion

### Step 1 — Pinpoint Exact Symptoms

Record **timestamp + timezone, host/route, client group, request ID, HTTP/transport status, error message, and detecting layer**. Separate 429 policy rejects, 503 overload, 504 upstream timeouts, 499 client disconnects, TCP resets, and TLS failures.

### Step 2 — Check Health and Capacity at Every Hop

Inspect **CDN/WAF → proxy → upstream → DB/dependencies**. Ask: did RPS rise, or only latency? Check active/idle connections, queues, CPU/RAM/FDs, backend pools, conntrack, and ephemeral ports.

### Step 3 — Inspect Configured Timers and Retries

Collect **client deadlines, WAF/LB timeouts, proxy connect/read/send timeouts, app/DB timeouts, retry policies, and cancellation behavior**. Note whether each timer measures **inactivity** or **total elapsed time**, and when it starts.

### Step 4 — Prove the Bottleneck with Evidence

Use **request/trace IDs**, upstream error logs with timings, backend/DB metrics, and network flows. On connect timeouts, inspect **DNS, routing, firewalls, TCP handshakes, and TLS**; on read timeouts, inspect **TTFB, app execution, and dependencies**.

### Step 5 — Apply Least-Risk Containment

Fix root causes when clear. Otherwise deploy tested **bounded concurrency, queues, rate policies, retry reductions, traffic shifting, or controlled scaling**. Never open `Any–Any` firewall rules, disable WAF/IDS globally, or raise timeouts indefinitely.

### Step 6 — Verify User Journeys and Security

Test **fast APIs, uploads, WebSockets/gRPC, NATed users, mobile clients, VPNs, health checks, and failover**—checking latency, errors, rejections, and backend load while confirming traffic still traverses security enforcement points.

### Step 7 — Preserve Evidence and Post-Incident Review

Archive config revisions, change tickets, metric sources, time windows, sample request IDs, and visibility gaps. Document root cause, mitigations, residual risk, owners, and rollback triggers; never treat temporary capacity bumps as a cure for an unfixed **retry storm or expensive query**.

## 16. Safe Pre-Production Test Suite for Limits

Run benchmarks/load tests only against **labs, staging, or explicitly authorized infrastructure**. Bound **RPS, concurrency, and duration** with live monitoring, stop conditions, and rollback plans. Never run exhaustion tests against public third-party services or unauthorized networks.

| Test | Verification method | Expected outcome |
|---|---|---|
| **P1 – normal traffic** | Controlled replay of valid request sample | Latency/SLO met; zero false throttling |
| **P2 – keepalive reuse** | Valid HTTP keepalive workload | Idle/active sockets managed cleanly without leaks |
| **P3 – HTTP/2 concurrency** | Bounded staging H2 clients sending concurrent streams | Policy accurately counts streams/requests; backend protected |
| **P4 – route-specific profiles** | Light APIs and long endpoints under separate budgets | Long valid calls aren't killed by short global timers |
| **N1 – concurrency cap** | Ramp concurrency in approved test window to threshold | Bounded/rejected cleanly per policy; zero OOM/crash |
| **N2 – rate/burst** | Controlled bursts per test user/tenant | Rate policy trips with key/rule logged; other users unaffected |
| **N3 – slow client fixture** | Test harness simulating slow sender within limits | Header/body timeouts reclaim sockets per policy |
| **N4 – upstream hang** | Lab backend deliberately stalls one request | Connect/read/deadlines and cancellation behave as designed |
| **N5 – large body** | Test uploads just above and below max body | 413 when exceeded; valid under-limit uploads succeed |
| **N6 – retry storm prevention** | Controlled failing test dependency | Retry budgets/backoff/circuit breakers prevent load amplification |
| **N7 – NAT fairness** | Multiple test identities behind one source IP | Legitimate group isn't unfairly blocked; global cap holds |
| **F1 – backend failure** | Stop one staging replica per procedure | Clean load shedding/failover without overloading survivors |
| **F2 – slow recovery** | Restore replica and ramp traffic gradually | No flapping, retry surges, or unbounded queuing |
| **P5 – streaming** | Lab WebSocket/SSE/gRPC tests | Heartbeats, idle timers, lifetimes, and cancellation match design |
| **O1 – observability** | Trigger controlled timeout and limit rejection | Logs/metrics distinguish timeout type, upstream, and policy |

### 16.1. Minimum Acceptance Criteria

A rollout passes when:

- Under **normal load**, p95/p99 latency and error rates stay within approved SLOs.
- Under **controlled overload**, the proxy sheds excess early while backends/DBs stay stable.
- **Request rate, active connections, concurrent streams, queues, and rejections** are independently observable.
- Logs record **request ID, route, upstream, timings, verified limit key/scope, policy, and action**.
- Users behind **NAT/VPN/CDN** avoid collateral lockouts.
- **WebSocket/SSE/gRPC/upload** routes run under dedicated tested profiles where used.
- **Failover and retries** never amplify load beyond planned capacity.
- Verified **rollback runbooks** and config owners are assigned.

## 17. Common Mistakes

1. **"Bigger timeouts make systems more stable."** Oversized timeouts tie up sockets/workers and hide degrading backends.
2. **"Ultra-short timeouts stop all DDoS."** They cause false positives on cellular networks, uploads, and streams.
3. **"A 30s read timeout means responses never exceed 30s."** Many proxies reset read timers on each chunk received.
4. **"Capping TCP at 100 connections caps concurrent HTTP requests at 100."** HTTP/2 and HTTP/3 multiplex many streams per connection.
5. **"Connection limits and rate limits are the same."** One bounds simultaneous concurrency/sockets; the other bounds request velocity over time.
6. **"504 means a firewall blocked it."** 504 usually means the proxy timed out waiting on upstream; verify logs/timings.
7. **"Every 429 comes from the WAF."** Rate/connection limits also live in CDNs, API gateways, proxies, and apps.
8. **"Status 499 is a standard HTTP server error."** It is NGINX's non-standard log status for client-initiated disconnects.
9. **"Raising `worker_connections` fixes exhaustion."** You may simply hit FD, RAM, conntrack, SNAT port, or DB pool ceilings instead.
10. **"If the proxy timed out, the backend definitely didn't write data."** Backends often finish processing anyway; enforce idempotency and reconciliation.
11. **"Retrying all 503/504s boosts reliability."** Unbounded retries trigger storms that worsen outages.
12. **"One IP always equals one user."** NAT/CGNAT, corporate proxies, and VPNs aggregate many users behind one IP.
13. **"X-Forwarded-For is always trustworthy."** Clients can forge headers; trust only verified proxy chains.
14. **"Upstream `max_conns` strictly equals backend socket count."** Keepalives and multi-worker sharing can create differences.
15. **"Unbounded queues protect backends."** Unbounded queues burn RAM, spike latency, and retain expired requests.
16. **"Green health checks mean heavy APIs are fine."** Health endpoints may bypass saturated DBs or workloads.
17. **"Enabling response buffering always saves resources."** It raises RAM/temp-disk demand and requires storage quotas.
18. **"Average latency is enough."** p95/p99, queue waits, and timeout rates reveal tail degradation.
19. **"A proxy alone prevents backend exhaustion."** Apps, DBs, and cloud/network layers still need native limits and telemetry.
20. **"One tuned config works for every SSID, VLAN, route, and service."** Policies must fit request class, trust boundaries, client profiles, and SLOs.

## 18. Applied Exercises

### Exercise 1 — How In-Flight Concurrency Scales

A system handles **400 requests/second** at 0.25s average latency. When the DB slows, average latency rises to 2s while throughput stays steady. Estimate average in-flight requests.

**Hint:** by Little's Law, originally **400 × 0.25 = 100**, rising to **400 × 2 = 800** in-flight requests. Averages still do not replace p99 and burst testing.

### Exercise 2 — Is Read Timeout a Total Request Cap?

An SSE endpoint sends heartbeats every 15 seconds while the proxy sets a 30-second upstream read inactivity timeout. The stream stays up for 10 minutes. Does this prove the timeout is broken?

**Hint:** no. If the timer resets on every read, heartbeats keep resetting the 30s clock indefinitely. Capping total session duration requires an explicit deadline or connection lifetime limit.

### Exercise 3 — Per-IP Rate Limit False Positives

Hundreds of employees share one CGNAT IP and get blocked on dashboards during office hours. What must you verify before raising limits?

**Hint:** verify source IP trust chain, user/tenant identity, per-IP bucket counts, backend headroom, route mix, limit logs, and CDN/proxy headers. Prefer identity quotas plus global caps over removing limits.

### Exercise 4 — 504 and Unsafe Retries

A client `POST` creating an order gets 504 after 30 seconds, and the user immediately resubmits the identical request. What can happen, and how should the API be designed?

**Hint:** the backend may have committed the first order despite the slow/lost response; retrying creates two orders. Use **idempotency keys, transaction state tracking, reconciliation**, and bounded retry budgets.

### Exercise 5 — Matching Controls to Exhausted Resources

A reverse proxy exhibits **high FD usage, a saturated upstream DB pool, and growing temp disk files**. Match each symptom to metrics and controls.

**Hint:** FDs → active/idle connection counts, keepalive/header timeouts; DB pool → app concurrency/queue/query timeouts; temp disk → buffering settings, max body caps, quotas, cleanup. Raising `worker_connections` alone solves none of the three.

### Exercise 6 — NGINX Behind a CDN

NGINX sits behind a CDN and keys `limit_conn` on `$binary_remote_addr`, causing all users in one region to hit limits together. Should you switch the key directly to incoming `$http_x_forwarded_for`?

**Hint:** never trust raw client-controllable headers. Verify CDN source IPs/trust chains, configure `real_ip` strictly for approved proxies, confirm how the CDN overwrites headers, and prefer verified identity/tenant keys paired with global capacity caps.

### Exercise 7 — Threat → Control → Evidence Design

A system combines **CDN + WAF + NGINX + 3 app servers + DB**, serving REST APIs, WebSockets, and uploads. Build a matrix answering:

- Which request classes require **finite deadlines** vs. **idle/heartbeat policies**?
- Which layers enforce **connections, HTTP/2 streams, in-flight requests, rates, and queues**?
- On backend failure, how do **failover, retries, and circuit breakers** protect surviving nodes from exhaustion?
- How do logs distinguish **429/503/504/499**, network faults, DNS, TLS, and app errors?
- Which **positive/negative tests** prove valid traffic succeeds while over-budget requests reject cleanly?

**Hint:** start from **SLOs and actual request paths**, measure per-layer capacity, pin down exact enforcement points and rejection evidence, and avoid untyped limits or untrusted keys.

## 19. Design and Operations Checklist

| Question | Required evidence |
|---|---|
| Is client → proxy → upstream → dependency fully diagrammed? | Diagram, ingress/egress network boundaries, owners |
| Which timeouts are configured? | Client header/body, connect, send/read, idle, request deadline, health |
| Does each timer measure **inactivity** or **total duration**? | Live docs/configs and controlled validation tests |
| What unit do connection limits count? | TCP sockets, active requests, H2/H3 streams, upstream active/idle |
| Are both global and per-identity/tenant caps enforced? | Configs plus bucket/key/capacity telemetry |
| Are NAT/CDN forwarding headers handled safely? | Trusted proxy list, real-IP policy, spoofing tests |
| Do backends enforce bounded concurrency/queues? | Worker/DB pool metrics and rejection behavior |
| Are retries and circuit breakers bounded? | Retries/request, backoff, thresholds, recovery logs |
| Do WebSocket/SSE/gRPC/uploads have dedicated timeout profiles? | Route configs, heartbeat/lifetime/body quota tests |
| Can telemetry separate rate rejects, timeouts, and client aborts? | 408/413/429/499/502/503/504 logs + request/trace IDs |
| Does capacity headroom survive losing a replica/zone? | Capacity tests and degraded-mode SLO checks |
| Are temp disk, FDs, conntrack, and ephemeral ports monitored? | Host/system metrics and alert thresholds |
| Do timeouts leave downstream tasks running unchecked? | Cancellation and idempotency test results |
| Do rejections enforce at the right tier without bypassing WAF/FW/IDS? | Flow records, policy IDs, positive/negative tests |
| Are rollout and rollback plans documented? | Canary process, versioned configs, owners, maintenance windows |
| Are sensitive tokens/headers kept out of logs? | Retention, access controls, token/header redaction rules |

## 20. Summary

**Timeouts** bound how long a peer can tie up resources without making expected progress, provided you separate **connect, inactivity, and total operation deadlines**. **Connection limits** work only when you know the exact unit counted: sockets, requests, streams, upstream pools, or tenants. When backends slow down, **concurrency climbs proportionally with residence time**; unbounded queues, retries, and buffers quickly turn slowdowns into cascading overload.

In **SECURITY_NETWORK_SECURITY**, effective resilience combines **early edge/WAF limits, precise proxy bounds, application backpressure, DB/OS/network protections, and end-to-end observability**. Policies must explicitly address **HTTP/2/HTTP/3, TLS, NAT/CDN identity, VPNs, WebSocket/SSE/gRPC, uploads, failover, and legitimate slow clients**—never relying on oversized timeouts or massive connection limits as substitutes.

A reliable design proves three outcomes: **valid requests meet SLOs; over-budget traffic is rejected cleanly before exhausting resources; and when faults occur, logs and metrics immediately isolate the bottleneck for controlled recovery**.
