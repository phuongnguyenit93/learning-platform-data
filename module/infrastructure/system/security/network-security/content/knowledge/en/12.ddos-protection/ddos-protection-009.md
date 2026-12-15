# Rate limiting and connection limits: Controlling speed and concurrency in DDoS defense

## 1. Overview and objectives

**Rate limiting** caps the number of requests or traffic volume accepted within a **unit of time**. **Connection limiting** caps the number of **concurrent open connections**, typically per source, service, network zone, or system total. These two controls are related yet not synonymous: a client can fire hundreds of HTTP requests over a single connection, or hold open hundreds of connections while sending almost no requests.

Within the **DDoS** chapter of **SECURITY_NETWORK_SECURITY**, rate limiting and connection limits curb the impact of abnormal traffic, protect connection resources, and preserve availability for legitimate users. They work alongside network segmentation, firewalls, WAFs, DNS protection, IDS/IPS, connection authentication, traffic monitoring, and upstream/cloud DDoS mitigation.

**Scenario:** an API normally handles a few hundred requests per second, yet a sudden surge overloads CPU, connection pools, or the database. Limits at a CDN/gateway can reject or delay excess requests to keep the application healthy. However, if Internet link bandwidth is **already saturated before traffic reaches the gateway**, rules on the origin server cannot clear the pipe; traffic must be blocked or absorbed upstream.

### Learning objectives

After this lesson, you can:

1. Distinguish **request rate**, **new connection rate**, **concurrent connections**, **concurrent requests**, bandwidth, and packets per second.
2. Explain fixed window, sliding window, token bucket, leaky bucket, and concurrency limits.
3. Choose an appropriate **limiting key** accounting for IPs, accounts, API keys, workloads, and NAT/proxy environments.
4. Place rate limiting and connection limits at the right points across CDNs, WAFs, load balancers, reverse proxies, API gateways, and applications.
5. Understand 429 responses, retries, backoff, timeouts, queues, and impacts on legitimate users.
6. Design tests and operational metrics to tune DDoS defenses without causing self-inflicted outages.

## 2. Measure the right quantity before setting limits

| Quantity | Illustrative units | What does it count? | Problem it addresses |
| --- | --- | --- | --- |
| **Request rate** | requests/second (RPS), requests/minute | HTTP/API requests over a time interval | Over-called APIs, repetitive bot traffic |
| **New connection rate** | connections/second (CPS) | Newly initiated connections per second | TCP/TLS setup or state-table saturation |
| **Concurrent connections** | active connections | Connections open simultaneously | Socket, file descriptor, or conntrack exhaustion |
| **Concurrent requests** | in-flight requests | Application operations currently executing | Worker, thread, DB pool, or CPU-heavy exhaustion |
| **Bandwidth** | bits/second (bps), bytes/second | Data volume over time | Link saturation or egress transfer costs |
| **Packet rate** | packets/second (PPS) | Packets processed per second | Network appliance or packet-CPU saturation |
| **Request body size** | bytes/request | Size of each request | Oversized uploads/payloads; does not replace rate limits |
| **Quota** | requests/day, bytes/month | Cumulative consumption over longer windows | Cost budgets, shared capacity, and fair usage |

**Distinguishing examples:**

- A client sends **500 HTTP requests in one second** over one HTTP/2 connection: request rate is high while TCP connection count is one.
- A client opens **300 TCP connections** and leaves them idle: concurrent connections are high while request rate is near zero.
- A report export takes **20 seconds** to run: request rate may look low, yet several concurrent runs still exhaust workers or DB pools.
- A source emits huge volumes of tiny packets: PPS may hit hardware limits before bandwidth fills.

Never write a bare number like "100" and call it a "connection limit." Specify **100 requests/sec per API key**, **100 concurrent connections per IP**, or **100 new connections/sec per listener**.

### 2.1. Rate, burst, and concurrency do not replace each other

Rate limiting governs **event density over time**; connection limiting governs **open connections at a single instant**. Rapid connection churn can exceed CPS even when concurrent connections stay modest, whereas many idle sockets exceed concurrency despite low CPS.

At HTTP/2 and HTTP/3, one transport connection multiplexes many concurrent streams/requests. Thus limiting TCP/QUIC connections **does not** cap active HTTP requests; always verify how an enforcement point counts connections, streams, and requests.

## 3. Where does rate limiting sit in DDoS defense?

Distributed denial-of-service attacks can exhaust resources across multiple tiers:

| Impact class | Characteristics | Appropriate controls |
| --- | --- | --- |
| **Volumetric / L3–L4** | Excessive bandwidth or PPS from distributed sources | Upstream mitigation, Anycast, ISP/cloud filtering, network capacity |
| **Protocol/state exhaustion** | Pressures handshakes, state tables, connection tracking | Platform SYN protections, scoped CPS/concurrency limits, timeouts, capacity planning |
| **Application-layer / L7** | Dense HTTP requests or resource-heavy operations | CDN/WAF/API gateway rate limits, concurrency caps, caching, app resource bounds |
| **Slow connections** | Holds sockets open while sending bytes very slowly | Header/body/read timeouts, minimum data rates if supported, connection/worker limits |
| **Cost/resource exhaustion** | Triggers expensive APIs, DBs, or file processing | Identity quotas, weighted request cost, worker caps, financial budgets |

**No single rule stops every type of DDoS.** HTTP limits shield backends yet cannot clear a link saturated by invalid packets. Conversely, upstream volumetric scrubbing will not fix syntactically valid API calls burning backend CPU.

### 3.1. Placing controls ahead of the bottleneck

~~~mermaid
flowchart LR
    Client[Users / traffic sources] --> Edge[ISP / CDN / DDoS scrubbing]
    Edge --> WAF[WAF / API Gateway]
    WAF --> LB[Load balancer]
    LB --> Proxy[Reverse proxy / Ingress]
    Proxy --> App[Application]
    App --> DB[(Database / dependencies)]
    WAF -. RPS / bot policy .-> WAF
    Proxy -. Conn / timeout .-> Proxy
    App -. In-flight / quota .-> App
~~~

This diagram illustrates **functional roles**; in practice, CDNs and WAFs may share a platform, or proxies may sit ahead of load balancers depending on architecture.

Sound placement layers controls:

1. **Upstream:** absorbs or sheds traffic before links congest.
2. **WAF/API gateway:** governs requests by IP, identity, route, bot signals, or risk score where visibility exists.
3. **Reverse proxy/ingress:** bounds requests, connections, and timeouts ahead of backends.
4. **Application/worker:** enforces active-task concurrency, processing cost, DB pools, and business quotas.
5. **Database/dependencies:** enforces auth, resource limits, and self-protection.

**Check for bypass paths:** if origins accept direct Internet connections, bypassing traffic skips CDN/WAF policies. Lock down origin ingress via firewalls/security groups, private paths, or edge authentication.

## 4. Common rate-limiting algorithms

### 4.1. Fixed window counter

Counts requests inside discrete fixed intervals, such as each calendar minute. Requests exceeding the cap are rejected or delayed.

**Example:** allowing 100 requests/minute per client lets a source send ~100 requests at the end of minute 1 and ~100 right at the start of minute 2—creating a **~200-request burst across the boundary** while staying compliant in each window.

**Strengths:** simple to implement and reason about. **Weakness:** boundary bursts. Unsuitable if the backend cannot tolerate sudden 2x spikes.

### 4.2. Sliding window log/counter

Sliding windows evaluate requests over the trailing rolling interval rather than resetting cleanly on fixed clock boundaries.

- **Sliding log:** retains individual timestamps inside the window; exact, yet memory-heavy across high key and request counts.
- **Sliding counter approximation:** blends counts from smaller sub-buckets or adjacent windows; uses far less memory at the cost of minor approximation error.

**Strengths:** smooths boundary bursts. **Weakness:** greater complexity around distributed state, clock skew, and key memory.

### 4.3. Token bucket

Imagine each client owning a "bucket of tokens":

- The bucket holds at most **B tokens**.
- Tokens refill at **r tokens/second**, capped at B.
- Each request typically spends one token and proceeds if enough tokens remain.
- When tokens run short, requests are rejected, delayed, or queued per policy.

**Quantitative example:** r = 5 tokens/second, B = 10 tokens, 1 token per request. With a full bucket, 12 requests arriving **simultaneously** see up to 10 admitted immediately and 2 limited (assuming no queue). After 3 idle seconds, the bucket refills back to the cap of 10 tokens—**never accumulating endlessly to 15**.

Token buckets fit services needing **steady average rates with bounded short bursts**. When operations differ in cost, weighted rules can deduct more tokens per heavy request, provided cost calculations cannot be tampered with by untrusted clients.

~~~text
capacity = 10 tokens
refill_rate = 5 tokens/second
cost_per_request = 1 token

on_request(now):
    elapsed = max(0, now - last_update)
    tokens = min(capacity, tokens + elapsed * refill_rate)
    last_update = now

    if tokens >= cost_per_request:
        tokens = tokens - cost_per_request
        ALLOW
    else:
        RATE_LIMIT
~~~

This is **pseudocode**, not a thread-safe or production-ready implementation. When multiple workers share counters, reads and deductions require atomic synchronization.

### 4.4. Leaky bucket / paced processing

Leaky buckets emphasize **smoothing outbound processing pace**, commonly via queues or pacing. Fast bursts queue briefly and drain at a steady rate until queues fill or time out.

**Strengths:** shields backends from bursty arrivals. **Weaknesses:** adds latency and holds memory/sockets if queues grow. Under sustained overload, queuing endlessly never stabilizes a system; **backpressure** and fail-fast rejection are needed.

Different products use "leaky bucket," "token bucket," and "burst" with varying implementation details. Never infer exact runtime semantics from algorithm labels alone; read vendor docs and test edge cases.

### 4.5. Choosing between sliding window and token bucket

| Method | What it controls well | Considerations |
| --- | --- | --- |
| Fixed window | Total requests per rigid interval | Boundary bursts |
| Sliding window | Requests within rolling interval | State storage / approximation tradeoffs |
| Token bucket | Average pace plus bounded bursts | Tuning refill rate, capacity, and token cost |
| Leaky bucket/pacing | Smooth forwarding rate to backends | Queuing latency and sustained overload handling |
| Concurrency semaphore | Active in-flight operations | Does not restrict request rates over long periods |

Mechanisms can be layered, yet avoid **stacking overlapping unmonitored limits**. For instance, CDN 100 RPS, gateway 50 RPS, and app 30 RPS can interact unpredictably and obscure which layer rejected a request.

## 5. Connection limits: types that must not be confused

### 5.1. Concurrent open connections

**Concurrent connection limits** cap active TCP/QUIC connections at a given instant, scoped to:

- A source IP or address group.
- A virtual host, listener, or service.
- An application or upstream backend pool.
- An entire appliance or resource pool.

This prevents one source from hogging sockets, file descriptors, or state entries. However, a single persistent connection can still carry huge sequential request loads; capping connections alone does not bound requests.

### 5.2. Connection establishment rate

**CPS limits** cap how many **new connections are initiated per second**, which is distinct from concurrent connection limits:

| Scenario | Concurrent connections | New connection rate |
| --- | --- | --- |
| 100 long-lived connections | High | Low once opened |
| 1,000 short connections opening and closing rapidly | Potentially moderate at any instant | Very high |
| Clients using HTTP keep-alive | Fewer long-lived sockets | Fewer handshakes |
| Clients multiplexing over HTTP/2 | Very few TCP/QUIC sockets | Request rates and stream concurrency can still be high |

CPS caps may live on load balancers, firewalls, or OSes where supported. Never assume any setting named "connection limit" measures CPS.

### 5.3. Connection concurrency vs. request concurrency

**Concurrent requests** cap HTTP requests or application tasks running simultaneously. With HTTP/1.1 keep-alive, one TCP socket handles many sequential requests; with HTTP/2 and HTTP/3, many concurrent streams share one socket. In async architectures, one request uses minimal thread time yet still holds DB connections or downstream locks.

**Capacity example:** an API steadily serves 40 requests/second with an average 0.25-second processing time. In steady state, average concurrent in-flight requests approximate:

~~~text
L = λ × W
L = 40 requests/second × 0.25 second
L ≈ 10 concurrent in-flight requests on average
~~~

This applies **Little's law** to steady state, not peak concurrency spikes. If processing slows to 2 seconds while 40 RPS persists, average in-flight work jumps toward **80**. Congestion compounds rapidly as queues lengthen.

Therefore pair controls:

1. Rate limits to bound incoming request arrival rates.
2. Concurrency limits to bound simultaneous in-flight tasks.
3. Timeouts and bounded queues to fail fast when capacity saturates.
4. Backpressure to clients/upstreams and caching for cacheable reads.

### 5.4. Slow connections, keep-alive, and timeouts

Connections trickling headers/bodies slowly tie up resources without completing many requests. Beyond connection caps, tune:

- Maximum header and body read timeouts.
- Idle/keep-alive timeouts.
- TCP/TLS handshake timeouts where supported.
- Request body limits, streaming rules, and minimum data rates if supported.
- Backend queue depths and connection caps.

Never set timeouts arbitrarily short: mobile networks, distant users, slow links, and valid uploads suffer. Calibrate per endpoint class.

### 5.5. Notes on TCP, TLS, HTTP/2, and HTTP/3

- **TCP SYN backlog** and **connection tracking** are distinct lower-layer resources. HTTP-layer limits run only after connection setup and cannot stop lower-layer exhaustion.
- **SYN cookies**, SYN filters, and kernel/network protections require architectural configuration and do not substitute for HTTP rate limits.
- **TLS handshakes** consume dedicated crypto CPU. Protect new connection rates and tune TLS session reuse without weakening cryptography.
- **HTTP/2 multiplexing** and **HTTP/3 over QUIC** break the "one socket = one request" assumption.
- Some proxies count **concurrent HTTP/2/3 streams as separate "connections" in their limit modules**. Always check vendor docs rather than equating rule counters with raw TCP sockets.

## 6. Choosing the right limiting key

A **limiting key** is the identifier counters attach to—such as source IP, account, API token, tenant, hostname, route, or a composite tuple.

| Key | Advantages | Risks / blind spots |
| --- | --- | --- |
| Source IP at enforcement point | Available pre-auth; useful for anonymous traffic | NAT/CGNAT aggregates many users; botnets rotate IPs; IPv6 shifts |
| Authenticated API key | Ties cleanly to app clients; stable | Leaked keys or clients holding multiple keys; needs protection/revocation |
| Authenticated account/user ID | Fair user/cost budgeting | Needs pre-auth brute-force limits; shared accounts |
| Tenant/customer ID | Fair allocation across tenants | Large tenants hold many end users or heavy jobs |
| Endpoint/route | Protects heavy paths tighter than static ones | Attackers shift to other routes; pair with global caps |
| IP + route or account + route | Context-specific API precision | Large key cardinality increases counter memory |
| Global service | Shields total platform capacity | Unfair if one bad actor burns the shared budget |

### 6.1. NAT, CGNAT, and enterprise networks

Many users share **one public egress IP**. Hard per-IP limits set too low lock out entire offices or mobile carrier gateways even when each user sends minimal traffic.

Multi-tier designs work best: generous pre-auth per-IP guardrails; stricter per-user/tenant/API-key quotas post-auth; and global per-route/backend caps. Never key login endpoints solely on account ID before authenticating the caller, or attackers can lock out victims.

### 6.2. Real client IP behind CDNs and reverse proxies

At an origin server, the TCP peer IP is the **CDN, ingress, or proxy IP**, not the end client. Limiting by peer IP there dumps all users into one shared bucket and causes massive false-positive outages.

HTTP headers like **`X-Forwarded-For`** are trustworthy **only when written or sanitized by trusted proxies**. Arbitrary Internet clients can forge headers if origins blindly read external inputs.

**Safe procedure:**

1. Define exact trusted proxy/load-balancer lists and permitted ingress sources.
2. Configure platform-native real-IP extraction honoring only the trusted proxy chain.
3. Block direct-to-origin traffic bypassing the edge where architecture mandates edge routing.
4. Test both through the edge and via disallowed direct paths to confirm counters key on the right entity.
5. Log **client identity, observed peer IP, and limiting key** safely without exposing sensitive fields.

### 6.3. IPv6 and distributed address pools

A single source can rotate across many IPv6 addresses. Limiting per individual **`/128`** address may be easily bypassed. Prefix grouping can help per policy, yet never blindly aggregate everything to `/64`: actual ISP allocations vary and grouping too broadly catches unrelated users. Prefer authenticated identities, behavioral signals, and resource budgets.

### 6.4. Distributed botnets

Thousands of IPs sending modest rates each can bypass **per-IP rate limits** while still crushing the backend. Combine global/tenant caps, bot management, behavioral analysis, tight caps on costly endpoints, caching, and upstream DDoS mitigation.

**Never treat CAPTCHAs, IP reputation, or ASNs as absolute block criteria.** They produce false positives and drift over time; calibrate controls to actual risk and user impact.

## 7. Lab Nginx configuration example

Nginx commonly provides two limit modules:

- **`ngx_http_limit_req_module`:** caps HTTP request processing rates per key and shared state zone, with burst support.
- **`ngx_http_limit_conn_module`:** caps active connections per key under module-defined conditions.

The snippet below is **illustrative**, assuming a lab API at `127.0.0.1:8080` behind Nginx on `127.0.0.1:8088`. It is **not** a complete production config—omitting TLS, auth, structured logging, and trusted-proxy real-IP handling.

~~~nginx
http {
    # Request counter keyed by peer IP; shared across workers
    # within this single Nginx instance.
    limit_req_zone $binary_remote_addr zone=api_rps:10m rate=10r/s;

    # Active connection counter keyed by the same peer IP.
    limit_conn_zone $binary_remote_addr zone=api_conn:10m;

    upstream api_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 127.0.0.1:8088;
        server_name app.lab.test;

        location /api/ {
            limit_req zone=api_rps burst=20 nodelay;
            limit_conn api_conn 20;

            # Return an explicit HTTP-layer code when limits trigger.
            limit_req_status 429;
            limit_conn_status 429;

            proxy_pass http://api_backend;
        }
    }
}
~~~

**Important explanations:**

1. **`rate=10r/s`** sets an average refill pace per key used by the module; it does not mean "10 requests per calendar second then hard reset."
2. **`burst=20`** allows short request bursts per the module's queuing rules before rejecting excess traffic. **`nodelay`** dispatches admitted burst requests immediately without artificial pacing delay; it does not disable rate limiting.
3. **`limit_conn api_conn 20`** caps active connections as counted by **`limit_conn`** at HTTP processing; it is **not** a CPS metric or TCP SYN limit.
4. **`limit_req_status / limit_conn_status 429`** sets the HTTP rejection code. Without them, Nginx versions default to codes like 503.
5. **`$binary_remote_addr`** reads the peer IP per Nginx configuration. Behind a proxy, configure trusted real-IP extraction before keying on it.
6. Shared **zones synchronize across workers on one instance**, **not across separate Nginx machines**. Load balancing across multiple nodes changes aggregate effective limits unless centralized limiting exists.
7. HTTP modules run only at HTTP processing; they cannot replace firewalls or upstream DDoS mitigation for lower-layer floods.

**HTTP/2 and HTTP/3 note:** Nginx documentation notes that concurrent HTTP/2 and HTTP/3 requests are treated as individual "connections" by `limit_conn`. That is **module-specific semantics**, not physical TCP/QUIC socket counts.

### 7.1. Caution when changing policies

Never copy this example onto a live server without verifying **actual traffic paths**, locations, key variables, and backend headroom. A misconfigured peer-IP rule can lump every CDN user into one bucket and take down your site.

On a configured lab machine, validate syntax and test safely:

~~~bash
# Validate lab Nginx configuration syntax.
nginx -t

# Send a single legitimate test request to an authorized lab endpoint.
curl -i --max-time 5 \
  -H 'Host: app.lab.test' \
  http://127.0.0.1:8088/api/health
~~~

Passing syntax checks **does not prove** limits enforce properly; verify with controlled requests from expected paths and inspect HTTP statuses and Nginx logs.

### 7.2. Observe-only mode before blocking

Some Nginx builds support **`limit_req_dry_run`** and **`limit_conn_dry_run`** to log limit breaches without rejecting requests. Check version support and remember other layers may still block traffic.

Dry-run mode helps bridge monitoring and enforcement. Correlate logged breaches against client groups and business workflows; never assume every breach is hostile.

## 8. Responding to clients when limits trigger

### 8.1. HTTP 429 Too Many Requests

**429 Too Many Requests** (RFC 6585) tells clients they exceeded policy rate caps. Include **`Retry-After`** when the server can estimate a sensible wait interval.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30

{"error":"rate_limit_exceeded","retry_after_seconds":30}
~~~

This is an **illustrative response**. `Retry-After` may carry seconds or an HTTP date per specification. Not every 429 includes it; never hardcode 30 seconds blindly without backend basis.

### 8.2. Differences among 429, 503, drops, and timeouts

| Action | Typical use | Considerations |
| --- | --- | --- |
| HTTP **429** | Client exceeded request/rate quota | Ideal for API clients; pair with retry/backoff policies |
| HTTP **503** | Service temporarily overloaded/unavailable | Can carry `Retry-After`; distinct from per-client rate limiting |
| HTTP **403** or challenge | WAF/bot policy blocked request | Do not interpret every 403 as rate limiting |
| TCP drop/reset | Network/IPS rejected connection | Clients only see resets or timeouts, no HTTP code |
| Queue/delay | System still holds wait headroom | Raises latency; bound queue depth and wait time |

If lower layers drop connections before HTTP handling, clients **never see a 429**. Choose response modes matching where capacity still exists.

### 8.3. Retries and thundering herds

Clients should apply **exponential backoff with jitter** and honor `Retry-After` rather than hammering immediately. Unbounded retries amplify mild slowdowns into outages.

A healthy client strategy caps maximum retries, increases wait intervals exponentially, adds random jitter, and retries only safe operations. For mutating APIs, understand **idempotency** and the risk that a timed-out request actually executed on the server.

## 9. Tailoring policies by endpoint and cost

**Never apply one uniform threshold across an entire app.** Cached reads, file uploads, logins, report exports, and compute-heavy APIs impose drastically different CPU/I/O loads.

| Endpoint group | Protective goal | Conceptual policy approach |
| --- | --- | --- |
| Static/cacheable pages | Minimize origin fetches | CDN caching + generous edge limits prioritizing real users |
| Lightweight read APIs | Prevent excessive polling | Per-client/tenant limits + global backend guardrails |
| Order/payment APIs | Prevent overload and duplicate charges | Identity rate limits + idempotency keys + transaction safeguards |
| Login/password reset | Stop brute force and credential stuffing | Per-account + IP/device signals + MFA + behavioral detection |
| Search/analytics | Shield costly CPU/DB queries | Concurrency limits, cost-based quotas, strict timeouts |
| Uploads/processing | Protect bandwidth, disk, workers | Body caps, quotas, active job caps, scanning |
| Partner webhooks | Avoid dropping valid bursts | Contracted rates, durable queues, signature verification, replay protection |
| Health checks | Preserve system observability | Dedicated probe policies for trusted sources without leaving gaps |

### 9.1. Multi-tier quotas

A single service can layer:

- **Per-IP:** curbs pre-auth spam.
- **Per-account/API key:** prevents single-client monopolization.
- **Per-tenant:** enforces fair sharing across customers.
- **Per-route:** protects heavy operations tightly.
- **Global/cluster:** shields aggregate capacity when distributed floods exceed headroom.
- **Concurrency:** stops DB/worker exhaustion even at modest RPS.

Define **evaluation order, scope, and rejection behavior per tier** so a tight global limit never starves healthy tenants unexpectedly.

### 9.2. Cost-weighted limits

Heavy CPU/DB endpoints deserve higher **weights** than cached reads—for instance, costing 20 budget units for an export versus 1 unit for metadata. Weighting is an application-level strategy, not automatic HTTP or Nginx behavior.

Base cost weights on profiling data and **never trust client-supplied cost claims** without server-side validation.

## 10. Design considerations in distributed systems

### 10.1. Local limits vs. global limits

Suppose four API instances each enforce a local **100 RPS per client** counter. With even load balancing, a client reaches nearly **400 RPS cluster-wide** before triggering per-node limits. Thus **100 RPS per node does not equal 100 RPS globally**.

Architectural options:

1. Enforce limits at a **single shared gateway/edge**.
2. Use a distributed atomic counter store where strict global quotas are mandatory.
3. Divide budgets across nodes with rebalancing during autoscaling.
4. Combine approximate local rate limits with strict backend concurrency/pool protections for high availability.

Each option trades off latency, precision, availability, and cost. Avoid calling a slow remote counter store on every network-layer packet if that store itself becomes the bottleneck.

### 10.2. Clock sync, atomicity, and failure modes

In distributed limiters:

- Node clocks drift; timestamp-based sliding windows require consistent time synchronization.
- Read-modify-write increments must be atomic so concurrent workers cannot race past caps.
- Key TTLs and eviction policies must prevent memory leaks under massive unique IP/account churn.
- Define **fail-open** vs. **fail-closed** behavior explicitly if the quota store fails, calibrated to endpoint criticality. Fail-open preserves availability while relaxing caps; fail-closed preserves policy while risking legitimate outages.
- Fallback local limits help, provided teams understand when enforcement shifts from "exact global" to "best-effort local."

### 10.3. Avoid creating a new bottleneck

If every request blocks waiting on a centralized quota store, the **rate limiter** becomes a latency or availability single point of failure. Monitor p95/p99 lookup times, limiter errors, active key counts, memory usage, and degraded-mode behavior.

## 11. Testing safely in approved lab environments

Never run large-scale stress tests against out-of-scope services. For rate-limiting logic, **small controlled tests right around configured thresholds** uncover most bugs. Full capacity/DDoS drills need dedicated schedules, boundaries, monitoring, and explicit approval.

### 11.1. Test matrix

| Scenario | How to test | Expected result |
| --- | --- | --- |
| Below RPS threshold | Send spaced legitimate requests | Not blocked by rate limit |
| Burst above capacity | Send small controlled burst across threshold | Throttled/delayed accurately per algorithm |
| Across minute boundary | Probe fixed/sliding windows spanning boundary | No unintended double-burst beyond design |
| At/above concurrent connections | Open approved lab socket count | Hits connection cap cleanly without crashing service |
| Few sockets, many HTTP/2 requests | Send concurrent streams over single connection | Validates request/stream caps accurately |
| Few slow requests | Measure concurrent requests and backend pool | Engages backpressure/timeouts properly |
| Two users behind shared NAT | Compare IP key vs. user identity key | Avoids unfair collateral blocks |
| Many IPs, high total load | Approved multi-source simulation | Global/backend limits protect total capacity |
| Via CDN vs. direct origin | Approved lab origin path test | Policy cannot be bypassed directly |
| 429 and retries | Inspect status, headers, retry limits | No retry storm triggered |
| Limiter instance failure | Planned lab failover/fail-mode test | Predictable fail-open/closed behavior and recovery |
| IPv4 and IPv6 parity | Probe both address families in lab | No unmonitored key-handling gaps |

### 11.2. Non-disruptive test probes

In a lab configured with low thresholds like **3 requests per test window**, send a handful of manual or scripted requests and verify which pass or fail. You never need thousands of sockets to validate 429 handling.

~~~bash
# Single normal probe against an authorized lab endpoint.
curl -i --max-time 5 https://app.lab.test/api/health

# Inspect response headers specifically under rate limiting.
# Systems may or may not include Retry-After or RateLimit headers.
curl -sS -D - -o /dev/null --max-time 5 \
  https://app.lab.test/api/health
~~~

These single commands **create no DDoS load** and do not prove limits work on their own. Verification requires defined request counts, intervals, sources, enforcement logs, and independent telemetry.

### 11.3. Reasoning through a token bucket test

Given a bucket:

~~~text
capacity = 6 tokens
refill_rate = 2 tokens/s
cost = 1 token/request
state at t=0: 6 tokens
~~~

If 8 requests arrive simultaneously at **t = 0** with no queue, 6 succeed and 2 hit limits. If idle until **t = 2 seconds**, the bucket refills 4 tokens—allowing 4 immediate requests while limiting a 5th. This reflects an idealized token bucket; real products may quantize time or burst queues differently.

### 11.4. Verifying true source attribution

An origin rate limiter seeing a **CDN peer IP** keys wrongly unless trusted real-IP rules are active. Send requests from two lab users through the CDN alongside one authorized admin test path, and inspect logs to confirm the **actual limiting key**. Never punch open WAF bypasses or expose origins publicly just for testing.

## 12. Monitoring and incident investigation

### 12.1. Essential metrics

| Group | Metrics to monitor | Question answered |
| --- | --- | --- |
| Traffic | RPS, PPS, bps, CPS, per-route requests | Which layer sees surging load? |
| Concurrency | Active TCP/QUIC connections, in-flight requests, queue depth | Which resource nears exhaustion? |
| Limiter | Allowed, rejected, delayed, dry-run breaches, counter errors | What is the policy actually doing? |
| HTTP | 429, 503, 403, retry rates, latency | Are clients failing or confused? |
| Resources | CPU, RAM, FDs/sockets, DB pools, cache hit ratio | Is the backend staying protected? |
| Network | Packet drops, retransmits, link utilization, conntrack pressure | Is congestion ahead of or behind the limiter? |
| Business | Transaction success rate, upload success, login success | Can legitimate users still work? |
| Security | WAF/IDS alerts, bot scores, sources, regions, routes | Can anomalous traffic be classified? |

Log **timestamp, route, action, configured limit, anonymized key where appropriate, observation point, and request/correlation ID** to correlate CDN, WAF, proxy, and app telemetry. Never log plaintext API keys, passwords, `Authorization` headers, or session cookies.

Illustrative **synthetic** log entry:

~~~text
timestamp=2026-11-28T10:00:00Z
service=api-lab
layer=edge-waf
route=/api/search
limit_type=request_rate
limit_key=tenant:lab-42
configured_rate=10rps
action=REJECT
http_status=429
request_id=req-lab-0042
~~~

This entry shows a policy rejection, **not automatic proof of an attack**. Legitimate clients exceed quotas due to retry bugs, batch jobs, or shifting traffic. Check context, change logs, and trends over time.

### 12.2. When legitimate users keep hitting 429

Check sequentially:

1. Did requests traverse CDN/WAF or direct origin; which layer enforced the counter?
2. Is the limiting key isolating users/tenants properly, or collapsing NAT/proxy users?
3. Are multiple nodes enforcing unsynchronized local limits or mismatched configs?
4. Did legitimate demand genuinely climb, or are clients retrying without backoff?
5. Does the limited operation need dedicated burst headroom or queuing?
6. Does the backend have capacity to raise limits, or should caching/optimization come first?
7. Did recent code, policies, batch schedules, or legitimate campaigns precede the errors?

Blindly raising limits can trade "visible 429s" for "overloaded DB, 503s, and timeouts." Always locate the bottleneck and rationale first.

### 12.3. When DDoS causes outages despite active rate limits

Common causes:

- **Link saturated ahead of edge:** engage ISP/CDN/upstream DDoS mitigation.
- **Distributed sources:** each IP stays below caps while aggregate load overwhelms backends.
- **Bypass gaps:** traffic hits origin or unprotected routes directly.
- **Misconfigured keys:** shared proxy/IP collapses all clients into broken buckets.
- **Protocol attacks:** TCP/TLS/conntrack exhausts before HTTP limiters run.
- **Valid yet heavy L7 calls:** low RPS still exhausts expensive DB queries.
- **Excessive concurrency:** missing concurrency caps, bounded queues, backpressure, or timeouts.
- **Desynchronized distributed limiters:** local caps underestimate cluster-wide concurrency.

Correlate telemetry at **every control point** to pinpoint which tier saturated rather than assuming WAF blocks shield everything downstream.

## 13. Policy governance and operations

A rollout discipline minimizing self-inflicted outages:

1. **Profile flows and capacity:** measure headroom, per-route/tenant baselines, valid bursts, tail latency, and backend limits.
2. **Threat model:** separate volumetric, connection exhaustion, slow requests, and heavy L7 abuse.
3. **Select keys and enforcement points:** account for proxy IPs, NAT/CGNAT, IPv6, client identities, and bypass paths.
4. **Layer thresholds:** sustained rates, bursts, CPS, concurrent connections, in-flight tasks, queues, timeouts, and quotas.
5. **Observe first:** use dry-run/simulation modes where supported; quantify potential impact on real users.
6. **Test and canary rollout:** validate normal traffic, valid bursts, threshold breaches, and fallback modes.
7. **Enforce with rollback:** log rule IDs, owners, thresholds, exception TTLs, approvers, and step-down plans.
8. **Monitor continuously:** watch 429/503s, affected cohorts, latency, queues, sensor health, and bypass traffic.
9. **Audit regularly:** retire stale exceptions and recalibrate for seasonality, new features, and capacity changes.

**Partner/monitoring exemptions** must tightly scope identity, source, route, TTL, and quota. Never grant broad network exemptions or strip auth just because a legitimate batch job hit a limit.

## 14. Integrated design scenario

**Context:** an e-commerce app serves three endpoint classes:

- **`GET /catalog`:** mostly cached reads serving public shoppers.
- **`POST /orders`:** order creation requiring auth and transactional consistency.
- **`POST /reports`:** heavy report generation taking several seconds.

The stack includes CDN/WAF, API gateway, and two app instances. During a promotional sale, RPS climbs while order success drops and DB pools fill. Individual IPs send modest rates, yet aggregate traffic from many IPs is huge.

**Analysis:**

1. **Per-IP** caps alone fail when distributed aggregate load exceeds DB capacity.
2. **`/catalog`** load should shift into CDN caching rather than hitting origin.
3. **`/orders`** needs per-account/tenant quotas, global backend caps, and idempotency keys preventing duplicate charges on retries.
4. **`/reports`** needs dedicated concurrency caps and bounded queues/workers; low RPS still exhausts pools when jobs run slowly.
5. Two app instances need coordinated policies; per-instance counters **do not enforce cluster-wide caps**.
6. If upstream links saturate, engage ISP/CDN mitigation rather than tweaking app rate limits alone.

### 14.1. Discussion matrix

| Route | Limit layers | Target outcome |
| --- | --- | --- |
| `/catalog` | CDN caching + edge rate/bot policies | Shield origin while keeping public browsing fast |
| `/orders` | Per-account/tenant + global caps + idempotency | Prevent spam and duplicate transactions |
| `/reports` | Per-account + concurrent job quota + deadlines | Prevent starving workers and DB pools |
| Entire API | Global protection + health/latency feedback | Keep backend below saturation |
| L3/L4 infra | Upstream mitigation + firewall/connection controls | Protect bandwidth and connection state |

This matrix specifies **policy classes**, omitting hard RPS/CPS numbers because real capacity, legitimate mixes, and traffic profiles have not been measured.

### 14.2. Self-check questions

1. Why do **50 concurrent connections** not equal **50 requests/second**?
2. With a token bucket of r = 2 tokens/sec and B = 6, starting full, what happens when 8 simultaneous requests arrive?
3. If origin rate limits exist yet Internet bandwidth saturates upstream, what layer is missing?
4. Why might an API behind a CDN lock out everyone if keyed on the proxy peer IP?
5. Why does **`/reports`** need concurrent job caps despite low RPS?
6. If a user sends 100 HTTP/2 requests over one TCP socket, is a 1-TCP-connection limit sufficient?
7. Across four instances with local 100 RPS caps each, is a client guaranteed to stay capped at 100 RPS cluster-wide?
8. When 429s jump right after a policy deploy, how do you distinguish blocked bots from impacted real users?
9. When an overloaded server returns 503, why shouldn't you blindly raise all rate-limit thresholds?
10. Which controls stop CPU-heavy API abuse even when per-IP request rates stay low?

**Hints:** (1) Connections are open state; rate is events per time. (2) Up to 6 admitted immediately, 2 limited if unqueued. (3) CDN/ISP/upstream scrubbing and edge absorption. (4) All clients traversing the proxy share one bucket. (5) Long runtimes inflate active concurrency. (6) No; need request/stream concurrency limits. (7) No; local counters do not synchronize. (8) Inspect keys, routes, identities, logs, and business completion. (9) Raising caps can crash the backend faster. (10) Concurrency/weighted quotas, queues, timeouts, caching, auth, and global limits.

## 15. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Rate limiting means connection limiting." | Rate and concurrency measure different dimensions. |
| "Per-IP blocking stops all DDoS." | Distributed botnets and NAT/CGNAT limit per-IP effectiveness. |
| "100 RPS limit per node means 100 RPS cluster-wide." | Account for global caps and multi-node distribution. |
| "Every 429 is an attack." | Legitimate bursts, retry loops, and misconfigs trigger 429s too. |
| "HTTP 429 stops TCP SYN floods." | HTTP rules run too late and do not protect L3/L4 state. |
| "One connection equals one HTTP request." | Keep-alive, HTTP/2, and HTTP/3 send many requests per connection. |
| "Always queue requests instead of rejecting." | Long queues inflate latency, memory pressure, and timeouts. |
| "Raising burst caps carries no risk." | Excess bursts exceeding backend headroom still cause crashes. |
| "`X-Forwarded-For` is always the real IP." | Trustworthy only across verified, properly configured proxy chains. |
| "WAF limits guard every path to the origin." | Audit internal ingresses, hostnames, IPv6, and bypasses. |
| "One fixed rate limit fits every endpoint." | Costs and normal volumes vary by route, user, and time. |

## 16. Summary

**Rate limiting** bounds events over time, whereas **connection limiting** bounds simultaneous open sockets; alongside them sit **new connection rates**, **request concurrency**, payload caps, timeouts, and resource quotas. Measure and enforce controls at the exact layer matching each threat—from HTTP request floods to connection state exhaustion.

Within **SECURITY_NETWORK_SECURITY**, resilient DDoS defense layers **multiple controls together**: upstream/CDNs shield bandwidth, firewalls and L4 tiers shield connection state, WAFs/API gateways govern requests, applications enforce capacity budgets and quotas, and IDS/IPS plus telemetry drive detection and response. Sound policies rest on **legitimate baselines, threat models, scoped tests, business-impact monitoring, and tested rollbacks**—never on one arbitrary RPS number.

### Further reading

- **RFC 6585 — Additional HTTP Status Codes:** defines HTTP 429 Too Many Requests.
- **RFC 9110 — HTTP Semantics:** HTTP status codes and `Retry-After` semantics.
- **NGINX Documentation — `ngx_http_limit_req_module`:** request rate limiting, bursts, dry-run, and `limit_req` configuration.
- **NGINX Documentation — `ngx_http_limit_conn_module`:** connection limiting, counting semantics, and `limit_conn` configuration.
- **OWASP Denial of Service Cheat Sheet:** principles for curbing resource consumption and protecting apps.
- **OWASP API Security Top 10 (2023), API4 — Unrestricted Resource Consumption:** API resource-budget risks.
- **CISA — Distributed Denial-of-Service (DDoS) guidance:** preparing, detecting, and coordinating DDoS response.
