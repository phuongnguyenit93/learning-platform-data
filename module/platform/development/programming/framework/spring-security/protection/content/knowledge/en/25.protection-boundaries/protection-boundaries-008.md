# Rate Limiting in the Application, Gateway, or Infrastructure

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects HTTP requests and browsers via authentication, authorization, CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Still, a request that **is valid in identity, role, and CSRF** can abuse resources if sent too frequently. Conversely, **unauthenticated** requests can still consume connections, CPU, or bandwidth before ever reaching Spring Security.

**Rate limiting** is a policy controlling how many times an action may occur within a time window or at a sustained rate. It usually works alongside **concurrency limiting** (capping active in-flight work), **quotas** (cumulative usage caps), **timeouts**, **request-body limits**, and **circuit breakers**. Never treat any one of those mechanisms as a synonym for all the others.

This lesson belongs to the **Protection Boundaries** chapter and answers the question:

> **Which limits belong in the gateway, in Spring Security/application code, or in infrastructure—and how do you keep them accurate across multiple instances, proxies, and attack traffic?**

Throughout this lesson we use a Spring Boot system with these endpoints:

```text
POST /api/login                 # Sign in
POST /api/attachments           # Upload document
GET  /api/search?q=...          # Search
POST /api/reports               # Request report export
GET  /api/reports/{id}          # Check status
```

An authorized user can still send 100 requests/second while uploading, generate thousands of reports, or tie up every scan worker. One IP may hide thousands of accounts behind NAT; one user may rotate across many IPs. Therefore, **choosing the rate-limit key**, **cost unit**, **time window**, and **enforcement point** matters just as much as the threshold number.

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x, showing Servlet MVC and Reactive WebFlux separately. Thresholds in this lesson are **illustrative learning values**, not safe defaults for every system. In particular, in-JVM algorithms apply only to that single instance; multi-node production deployments usually need a gateway or a sufficiently consistent distributed store.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **rate limiting**, **request-size limiting**, **quotas**, **concurrency limiting**, **load shedding**, and **circuit breaking**.
- Explain enforcement placement across CDN/WAF, gateway/ingress, reverse proxy, Spring Security filter/WebFilter, service, and background workers.
- Compare fixed window, sliding window, token bucket, leaky bucket, and in-flight concurrency caps.
- Choose keys by IP, principal, API key, tenant, endpoint, and operation, understanding IP-spoofing risks when reading `X-Forwarded-For`.
- Design policies for login, upload, search, report generation, webhooks, and multi-tenant APIs.
- Configure NGINX `limit_req` and `limit_conn`, distinguishing them from byte/body limits.
- Implement a **single-instance** limiter with a monotonic clock usable in a Servlet filter and a Reactive `WebFilter` with explicit caveats.
- Explain why multi-instance apps cannot enforce global quotas with per-node counters, and apply atomic distributed counters or gateway limits.
- Return HTTP `429 Too Many Requests` and `Retry-After` properly without confusing `403` (CSRF/authorization) with `429` or `503` (system overload).
- Test bursts, refills, key isolation, retries, trusted proxies, multi-instance setups, and resource exhaustion without relying on `Thread.sleep()`.
- Handle intentional fail-open/fail-closed policies, key storage, log redaction, observability, and user experience.

## 2. Protection Boundaries and Request Path

```mermaid
flowchart TD
    A["Browser, mobile app, bot"] --> B["CDN/WAF/edge"]
    B --> C["Gateway/reverse proxy"]
    C --> D["HTTP server: Tomcat/Netty"]
    D --> E["Spring Security: authn, CSRF, authz"]
    E --> F["App limiter: principal/tenant/action"]
    F --> G["Service: authorization + quota"]
    G --> H["Database / storage / job queue"]
    H --> I["Worker: concurrency/CPU/time limits"]
    B -. "IP/ASN, edge abuse policy" .-> B
    C -. "Request/connection/body limit" .-> C
    F -. "Per identity, endpoint, operation" .-> F
    G -. "Business cost and quotas" .-> G
    I -. "Active jobs and resource budgets" .-> I
```

This diagram illustrates **responsibilities**, not an absolute filter order across every configuration. A reverse proxy can read/buffer part of the body before forwarding; containers accept sockets before Java filters run; multipart parsers can create temp files before controllers reject.

### 2.1. Comparing Controls Often Misnamed "Rate Limits"

| Control | What It Counts | Example | Does Not Replace |
| --- | --- | --- | --- |
| **Rate limit** | Actions over time | 30 searches/min/user | File size, storage quotas, concurrency |
| **Token bucket** | Tokens consumed and refilled at a steady rate | Burst 10, refill 1 token/sec | Concurrency caps when requests are very slow |
| **Concurrency limit** | Active in-flight tasks | Max 2 active uploads/user | Daily request totals or byte caps |
| **Quota** | Cumulative usage or reserved capacity | 1 GiB uploaded/day/tenant | Stopping 100 requests in a single second |
| **Request-size limit** | Bytes per request or part | Max 5 MiB per file | Stopping 100 valid files/minute |
| **Timeout** | Duration of a task or connection | Max 20s per scan | Scan count quotas or retry caps |
| **Circuit breaker** | Pauses calls to a failing dependency | Stop calling failing payment service | Fairness across users |
| **Load shedding** | Drops work under actual overload | Return 503 when worker queue is full | Per-actor abuse limits |

An API needs multiple controls together. If each upload is 4 MiB under an 8 MiB request cap, yet a user sends 100 requests/second, **the per-file size limit works while the system still overloads**.

### 2.2. Controls Before and After Authentication

- **Before auth:** no trusted principal exists yet, so limit by **infrastructure-verified client address**, route, connections, and aggregate load; protect login/token endpoints, TLS, and HTTP decoding.
- **After auth:** key by verified principal ID, API key identity, or tenant from security context—never a client-declared `userId`; enforce fairness and business cost.
- **Before expensive work:** check quotas and concurrency **before** parsing, rendering, scanning, or heavy DB queries whenever feasible; never count limits only after generating a report.
- **After enqueuing:** background jobs need worker/queue caps; returning HTTP 202 does not eliminate downstream cost.

Spring Security answers **who may call the endpoint**; rate limiters decide **how often and within what budget**. Those are two independent questions.

## 3. Sample Policy per Endpoint

Do not apply a single "100 requests/minute" rule blindly to every feature.

| Endpoint | Primary Key | Illustrative Limit | Other Controls |
| --- | --- | --- | --- |
| `POST /api/login` | Trusted client IP + **normalized** account identifier per risk tier | 10 attempts/min/IP; separate account tier | Account enumeration defenses, anomaly detection, CAPTCHA where warranted |
| `POST /api/attachments` | Authenticated principal + tenant | Burst 2, refill 1 per 10s | Max 2 concurrent uploads/user; bytes/day; file/part/body limits |
| `GET /api/search` | Principal + tenant + operation | Burst 20, refill 5/s | Query complexity, result cap, DB timeout |
| `POST /api/reports` | Tenant + actor | 5 jobs/hour/user | Active jobs/tenant, queue cap, export row cap, idempotency |
| `GET /api/reports/{id}` | Principal + operation | 30 requests/min | Owner authorization, caching, polling backoff |
| Outbound webhooks | Partner/tenant + event type | 10 requests/s/partner | Concurrency, timeouts, retries, SSRF destination policy |
| Health check | Trusted monitoring caller | Dedicated policy | Keep public endpoints cheap and never bypass core security |

**Numbers are illustrative only.** Mobile NAT users, corporate shared IPs, public events, and authorized crawlers behave differently. Tune policies to business SLOs, costs, legitimate user traffic, and load, then measure false positives.

### 3.1. Multiple Keys Often Apply Together

A single request may have to pass **all of**:

1. Global/edge limit for the app.
2. Trusted IP/network limit.
3. Principal / API client limit.
4. Tenant limit.
5. Operation or resource-class limit.
6. Concurrency/quota for actual execution.

Keying only by IP blocks hundreds of legitimate users behind corporate NAT together. Keying only by user lets attackers create many accounts. Keying only by tenant lets one noisy actor starve teammates in that tenant. Combine keys to **balance fairness and abuse resistance**, returning helpful error responses.

### 3.2. Cost Units Are Not Always 1 Request

A simple filtered `GET /api/search` differs from a query scanning millions of rows. A 10-row report export differs from a 10-million-row export. A 1 KiB POST upload differs from 100 MiB. You can charge **weighted token costs** instead of 1 token per request:

```text
Simple search          : 1 token
Complex search         : 5 tokens
Generate PDF report    : 10 tokens
Upload 1 MiB           : 1 token per MiB (illustrative)
```

Compute costs from trusted server-side measurements rather than trusting a client-sent `cost=1` parameter. **Total byte quotas** and **weighted rates** still serve distinct roles.

## 4. Common Rate-Limiting Algorithms

### 4.1. Fixed Window Counter

Concept: count requests in a fixed calendar/aligned window, e.g., from 12:00:00 to 12:00:59.

```text
Limit: 5 requests per minute
12:00:58: 5 requests allowed
12:01:01: 5 requests allowed
=> 10 requests can arrive closely around the boundary
```

**Pros:** simple via Redis counter + TTL, low overhead. **Cons:** boundary bursts; does not strictly enforce "at most 5 in any rolling 60-second span."

### 4.2. Sliding Window Log

Store timestamps of each request; before deciding, evict timestamps older than the window.

**Pros:** enforces accurate rolling windows. **Cons:** high entry count, memory/Redis overhead, cleanup complexity, and requires atomicity across concurrent writers.

### 4.3. Sliding Window Counter

Combines counts from the current and previous fixed windows weighted by overlap. Uses less memory than a log and smooths boundary spikes, yet **is an approximation**; understand its margin of error when setting thresholds.

### 4.4. Token Bucket

A bucket holds up to `capacity` tokens; tokens refill at `refillRate`, and a request must consume enough tokens to proceed.

```text
capacity = 5 tokens
refill   = 1 token/second

t=0: bucket full: 5
5 requests immediately: all pass, bucket = 0
6th request immediately: rejected
after 2 seconds: ~2 tokens available, 2 more requests allowed
```

**Pros:** supports controlled short bursts alongside a steady long-term rate. **Cons:** needs accurate per-key state/timestamps, atomic updates, and clock-skew/multi-node handling.

### 4.5. Leaky Bucket and Queuing

In queue-based leaky buckets, requests enter a bounded queue and drain at a roughly constant rate. This **smooths** backend load, yet must never be an "unbounded queue":

- Queues need `maxDepth`, `maxWaitTime`, and cancellation.
- Short-deadline requests should not wait past expiry.
- Reject intentionally when full rather than tying up sockets/threads forever.
- For long jobs, return a job ID and process asynchronously when business rules allow.

### 4.6. Concurrency Semaphore

A rate limiter saying "2 uploads/sec" ignores how long each upload lasts. Semaphores or leased slots cap **active in-flight work**, complementing rate limits. In distributed clusters, a local semaphore does not enforce global concurrency.

### 4.7. Choosing an Algorithm by Need

| Need | Suitable Option | Caveats |
| --- | --- | --- |
| Simple setup, boundary bursts acceptable | Fixed window | Watch window-edge spikes |
| Accurate rolling-window enforcement | Sliding window log | Higher state/memory cost |
| Low state, smoother than fixed window | Sliding window counter | Approximate counts |
| Small bursts with steady long-term average | Token bucket | Easy to explain to API consumers |
| Smooth fixed-rate worker processing | Queue / leaky bucket | Requires backpressure and queue caps |
| Long-running resource-holding operations | Concurrency guard | Must release slots on success, error, and cancel |
| Cumulative volume or period credits | Quota counter / reservation | Requires atomic accounting and reset/rollover |

## 5. What Rate Limiting **Does Not Fix on Its Own**

- **SQL injection / XSS / SSRF / path traversal:** a single request can exploit the bug; fix the underlying trust boundary.
- **Authentication bypass:** slowing guesses does not replace proper identity and password checks.
- **CSRF:** a victim's browser forced to send 1 unsafe request still causes harm; CSRF tokens exist for that purpose.
- **Broken authorization / IDOR:** 1 unauthorized request can still read another user's document if the service lacks owner checks.
- **RAM exhaustion from huge bodies:** 1 oversized request can still trigger OOM; enforce request/multipart limits and streaming.
- **Large-scale distributed DoS:** app-level limiters run **after** network, socket, and TLS costs; use edge/network protections.
- **Leaking keys in logs:** limiters do not scrub secrets, raw API keys, or IPs from telemetry.

Rate limiting is an **availability and anti-abuse layer**, never a substitute for fixing input parsing or authorization.

## 6. Edge, Reverse Proxy, and API Gateway: Block Before Java Whenever Possible

Gateways and edge proxies are ideal for curbing load occurring **before Spring Security filters run**: open connections, requests per trusted client IP, request-body sizes, read timeouts, and obvious bot traffic.

Benefits:

- Avoids opening backend connections for every rejected request.
- Throttles unauthenticated traffic early.
- Protects multiple backend instances behind one enforcement point when routing/cluster policies align.
- Offloads TLS termination, HTTP parsing, and network I/O from app nodes.
- Produces metrics highlighting spikes by source and route.

Limitations:

- Gateways rarely understand deep application concepts like **owner, tenant, or domain operation**.
- Multiple gateway replicas with local memory turn "10 req/s/IP" into **10 per gateway**, not 10 globally.
- IP-based fairness degrades under NAT, mobile carriers, corporate proxies, IPv6 privacy addresses, and botnets.
- Does not replace storage quotas, active job caps, authorization, or SQL/scan workload bounds.
- Cannot protect direct backend origin routes if those remain reachable.

### 6.1. NGINX Example Limiting Requests and Connections

The snippet below illustrates NGINX core module syntax with two shared-memory zones inside **one NGINX instance**:

```nginx
http {
    # State keyed by $binary_remote_addr in shared memory
    # across worker processes of this NGINX instance.
    limit_req_zone $binary_remote_addr
        zone=per_ip_requests:10m rate=5r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_connections:10m;

    server {
        listen 443 ssl;
        server_name app.example.test;

        # Status code returned when rate-limited.
        limit_req_status 429;
        limit_conn_status 429;

        location /api/login {
            # Allow a short burst without queuing login attempts
            # indefinitely.
            limit_req zone=per_ip_requests burst=10 nodelay;
            limit_conn per_ip_connections 5;

            client_max_body_size 16k;
            client_body_timeout 10s;

            proxy_pass http://spring_backend;
        }
    }
}
```

Explanation:

- `limit_req_zone` declares a request-counting zone keyed by IP at `5r/s`.
- `limit_req` applies the policy to the location; `burst=10` allows short spikes above the average rate, and `nodelay` serves allowed burst requests immediately while rejecting excess ones.
- `limit_conn` caps **open connections** per key—not "5 scan/upload jobs in the app." NGINX's connection accounting depends on request/header state and differs for HTTP/2 and HTTP/3; never treat it as business concurrency.
- `client_max_body_size` and `client_body_timeout` are **separate defenses** against oversized/slow bodies, not rate counters.
- `limit_req_status 429` explicitly selects `429`, whereas defaults vary by module if omitted.
- Shared-memory zones synchronize across workers **within that NGINX instance**, not across separate NGINX hosts automatically.

This is an illustrative snippet omitting full TLS/certificates, upstream blocks, health checks, trusted-proxy config, and operational tuning. Measure fairness, latency, and false rejections on real traffic.

### 6.2. Be Careful with Client IP and Trusted Proxies

At the backend, `request.getRemoteAddr()` may be the load balancer's IP rather than the browser's. If the gateway uses `X-Forwarded-For`/`Forwarded` with misconfigured trust, clients can spoof a fresh IP on every request to evade rate limits.

**Anti-pattern:**

```java
// DO NOT USE to identify internet clients:
String ip = request.getHeader("X-Forwarded-For");
rateLimiter.take(ip);
```

An arbitrary header from the internet is **spoofable input**, not verified network identity. It can contain multiple hops, comma-separated chains, and mixed IPv4/IPv6. Passing raw headers as keys also causes unbounded cardinality and memory exhaustion.

When proxies sit in front of the app:

1. Trust forwarded headers only when requests **arrive from a proxy/edge in a trusted network**.
2. Edge gateways must **strip or overwrite untrusted incoming forwarded headers** instead of blindly appending.
3. Configure trusted proxy CIDRs via infrastructure policy, never copying illustrative addresses into production.
4. Use your proxy/server/framework's real-IP/trusted-forwarded mechanism rather than grabbing "the first comma element" blindly.
5. Enforce IP rate limits at the edge whenever possible; in the app after authentication, prefer **verified principal/tenant IDs**.
6. Test sending a spoofed `X-Forwarded-For: 203.0.113.99` from an external client; keys must reflect the trusted proxy chain, not client-supplied text.

**Note:** Spring Boot's `server.forward-headers-strategy` affects how requests resolve scheme/host/client address where supported, **it does not create a trusted-proxy allowlist** or replace edge header sanitization. Enable it only when the proxy chain is controlled and verified.

### 6.3. Do Not Rely Solely on IP

Cases where IP keys break down:

- Corporate office sharing one public IP → legitimate users get blocked together.
- Botnet across thousands of IPs → stays below per-IP thresholds.
- IPv6 clients rotating temporary privacy addresses → keys keep resetting.
- Mobile clients switching networks → keys change mid-session.
- Multi-node API clients → one API key sends traffic from many IPs.
- Unauthenticated users trying arbitrary usernames → cardinality or lockout abuse.

Combine identity-level and network-level policies. For IPv6, grouping by subnet prefix can help depending on threat model, yet **never assume `/64` is always right** given varying enterprise and privacy allocations.

### 6.4. Ensure the Gateway Cannot Be Bypassed

If the application server remains directly reachable at another origin, port, or debug interface, attackers can hit the app directly and bypass NGINX/CDN rate limits. Ensure:

- Firewalls/security groups block direct public ingress to app nodes.
- App nodes accept traffic only from trusted load balancers/gateways.
- WebSocket/gRPC, actuator, admin endpoints, and callbacks are audited too.
- Multi-region policies are synchronized or clearly documented as **per-region vs. global**.
- Tests verify direct backend addresses are unreachable, not just the public hostname.

## 7. Choosing Keys: Principal, Tenant, Operation, and Trusted Client Address

A rate-limit key should be a **small, stable, system-trusted identifier**.

### 7.1. Never Use Full URIs as Keys

Bad example:

```java
// DO NOT USE:
String key = request.getRequestURI()
        + "?" + request.getQueryString();
```

`/api/search?q=1` and `/api/search?q=2` become separate buckets; an attacker simply varies the query parameter to get unlimited buckets. Moreover, raw query strings can leak tokens, emails, or PII and explode key cardinality into millions.

Use a fixed **operation class**:

```text
key namespace     : api-search
actor identity    : authenticated user id from SecurityContext
tenant identity   : verified membership/server-side tenant
route group       : search
result            : "rl:v2:<stable actor digest>:search"
```

When including tenant IDs, take them from trusted sources (verified DB memberships or signed claims), **never from an unverified `tenantId` query parameter**. Hashing/HMACing identifiers keeps raw IDs out of Redis keys and metrics, though never build security solely on obfuscating key names.

### 7.2. Namespacing and Policy Versioning

Separate namespaces so windows never collide:

```text
rl:v2:user:<digest>:search
rl:v2:user:<digest>:upload
rl:v2:tenant:<digest>:reports
rl:v2:ip:<normalized-address>:login
```

- Version policies explicitly when changing counting rules so stale state is not reused incorrectly.
- Canonicalize IPs before keying, paying close attention to IPv6 formatting.
- Never turn multi-kilobyte header or body strings into keys.
- Enforce TTLs/eviction and cardinality caps so the limiter itself cannot become a memory DoS vector.
- Tag metrics with **policy ID**, never high-cardinality raw user IDs or IPs.

### 7.3. Multi-Dimensional Quotas

Suppose an upload has three guards:

```text
user "alice" : <= 2 upload requests/10s
tenant "acme": <= 10 upload requests/10s
global       : <= 200 active uploads
```

A request runs only if all required guards allow it. If the user's distributed counter increments and then the tenant guard rejects, decide explicitly:

- Does the user bucket **lose that token**?
- Should tokens be refunded or checked in a single atomic operation?
- Should rejected attempts count against an abuse budget?

Make this an **explicit policy decision**, not an accidental side effect of filter ordering. In Redis Cluster, multi-key atomic scripts face hash-slot and transaction constraints; design around cluster topology rather than assuming one Lua script can update arbitrary keys across slots.

### 7.4. Login Endpoints Differ from Authenticated APIs

During login, there is no authenticated principal yet. Rate-limiting **solely by the typed username** lets attackers lock out arbitrary accounts by sending wrong passwords repeatedly—a **denial of service via account lockout**.

Safer strategy:

- Combine trusted IP/device signals, normalized account-level risk, and global anomaly detection.
- Apply risk-based throttling and backoff without disclosing account existence via responses or timing.
- Monitor distributed credential stuffing across IPs.
- Avoid permanent hard lockouts that are easy to weaponize; provide safe recovery and support flows.
- Never let an untrusted CAPTCHA replace authentication or network protections.
- Measure authentication failures right inside the login/token flow; a filter **running only after authenticated authorization** cannot throttle unauthenticated login attempts.


## 8. Local Application-Layer Token Bucket (Single-JVM Illustration)

To study the algorithm clearly, here is a thread-safe **in-process** Java limiter using a **monotonic clock**. It stores buckets in RAM, making it suitable for demos or low-cardinality single-instance setups. Multi-instance production needs the shared-state or gateway designs in later sections.

### 8.1. The Counter Itself Is Independent of Servlet/WebFlux

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.LongSupplier;

public final class LocalTokenBucket {

    public record Decision(boolean allowed, long retryAfterSeconds) {}

    private static final long NANOS_PER_SECOND = 1_000_000_000L;

    private static final class Bucket {
        private double tokens;
        private long updatedNanos;

        private Bucket(int capacity, long now) {
            this.tokens = capacity;
            this.updatedNanos = now;
        }

        synchronized Decision take(
                int capacity,
                double refillPerSecond,
                int cost,
                long now) {

            // If a call was scheduled late, never move time backward
            // relative to newer state on the same bucket.
            long effectiveNow = Math.max(now, updatedNanos);
            long elapsed = effectiveNow - updatedNanos;

            tokens = Math.min(
                    capacity,
                    tokens + (elapsed / (double) NANOS_PER_SECOND)
                            * refillPerSecond);
            updatedNanos = effectiveNow;

            if (tokens >= cost) {
                tokens -= cost;
                return new Decision(true, 0);
            }

            double secondsToRefill =
                    (cost - tokens) / refillPerSecond;
            long waitSeconds = Math.max(
                    1L, (long) Math.ceil(secondsToRefill));

            return new Decision(false, waitSeconds);
        }
    }

    private final int capacity;
    private final double refillPerSecond;
    private final LongSupplier nanoClock;
    private final ConcurrentHashMap<String, Bucket> buckets =
            new ConcurrentHashMap<>();

    public LocalTokenBucket(
            int capacity,
            double refillPerSecond,
            LongSupplier nanoClock) {

        if (capacity < 1
                || !Double.isFinite(refillPerSecond)
                || refillPerSecond <= 0
                || nanoClock == null) {
            throw new IllegalArgumentException(
                    "Invalid limiter configuration");
        }
        this.capacity = capacity;
        this.refillPerSecond = refillPerSecond;
        this.nanoClock = nanoClock;
    }

    public Decision tryConsume(String key, int cost) {
        if (key == null || key.isBlank()
                || cost < 1 || cost > capacity) {
            throw new IllegalArgumentException("Invalid key/cost");
        }

        long now = nanoClock.getAsLong();
        Bucket bucket = buckets.computeIfAbsent(
                key, k -> new Bucket(capacity, now));

        return bucket.take(
                capacity, refillPerSecond, cost, now);
    }

    public static LocalTokenBucket demoSearchLimiter() {
        return new LocalTokenBucket(5, 1.0, System::nanoTime);
    }
}
```

Explanation:

- `capacity=5` permits bursts up to 5 tokens when full.
- `refillPerSecond=1` refills at an average of 1 token/second.
- `System.nanoTime` measures **monotonic elapsed time within the JVM**; never use `System.currentTimeMillis()` for refills across system clock adjustments.
- `synchronized` keeps read–compute–write atomic **per bucket in one JVM**.
- `ConcurrentHashMap.computeIfAbsent` creates one bucket per key in one map, without synchronizing across instances.
- `retryAfterSeconds` estimates time to refill enough tokens, rounded up for `Retry-After`; it does not guarantee success if concurrent requests with the same key spend tokens first.

**Important limitation of demo code:** `buckets` has **no TTL, eviction, or key-count cap**. Any endpoint allowing arbitrary keys can exhaust heap memory. Production code must bound key lifecycles and memory, or use a datastore/gateway configured with capacity limits and TTLs; never expose this class directly to untrusted internet keys.

### 8.2. Do Not Reset Buckets on Restart and Claim a Global Policy

On every app restart, local buckets reset → every key gets full burst capacity again. If a load balancer spreads one actor across three instances, that actor gets three independent buckets. That is not a Java memory-model bug; it is a **deployment boundary mismatch** with a global policy.

```text
Intended rate policy:
alice <= 5 requests immediately, then 1 request/s system-wide

If local per node with 3 nodes:
node A: 5 requests
node B: 5 requests
node C: 5 requests
=> up to 15 burst requests across nodes
```

Sticky sessions reduce spread in some cases, yet never guarantee correctness: failovers, rolling deploys, multiple devices, and routing shifts still send requests to other nodes.

## 9. Servlet: Applying the Limiter After Authorization, Before the Controller

When limiting an **authenticated** Servlet route, place a `OncePerRequestFilter` **after `AuthorizationFilter`** inside the Spring Security filter chain so only requests passing URL authorization and CSRF are counted. This is not the only pattern—complex policies may belong in services or gateways—so **verify ordering with tests**.

### 9.1. Filter for the Search Endpoint

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class SearchRateLimitFilter
        extends OncePerRequestFilter {

    private final LocalTokenBucket limiter;

    public SearchRateLimitFilter(LocalTokenBucket limiter) {
        this.limiter = limiter;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        if (!"GET".equals(request.getMethod())
                || !"/api/search".equals(request.getServletPath())) {
            chain.doFilter(request, response);
            return;
        }

        Authentication authentication =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        // Route requires ROLE_SEARCHER; key strictly by the
        // Spring Security-authenticated principal.
        if (authentication == null
                || !authentication.isAuthenticated()) {
            chain.doFilter(request, response);
            return;
        }

        String key = "search:user:" + authentication.getName();
        LocalTokenBucket.Decision decision =
                limiter.tryConsume(key, 1);

        if (!decision.allowed()) {
            response.setStatus(429);
            response.setHeader(
                    HttpHeaders.RETRY_AFTER,
                    Long.toString(decision.retryAfterSeconds()));
            response.setHeader(
                    HttpHeaders.CACHE_CONTROL, "no-store");
            response.setContentType("application/problem+json");
            response.getWriter().write("""
                    {"type":"about:blank",
                     "title":"Too Many Requests",
                     "status":429}
                    """);
            return;
        }

        chain.doFilter(request, response);
    }
}
```

**Usage precondition:** `authentication.getName()` serves as a simple verified identifier here. Multi-tenant production should prefer an **immutable user ID** plus verified tenant ID, never client-supplied nicknames or headers. For public routes with anonymous traffic, use a separate trusted-source key policy rather than lumping all traffic under `"anonymous"`.

### 9.2. `SecurityFilterChain` Integrating the Filter

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

@Configuration
public class SearchHttpSecurity {

    @Bean
    LocalTokenBucket searchLimiter() {
        return LocalTokenBucket.demoSearchLimiter();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            LocalTokenBucket searchLimiter) throws Exception {

        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.GET, "/api/search")
                            .hasRole("SEARCHER")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .addFilterAfter(
                        new SearchRateLimitFilter(searchLimiter),
                        AuthorizationFilter.class)
                .build();
    }
}
```

Notable points:

- The filter is instantiated **inside the security chain**, without also annotating it `@Component` or registering a Servlet `FilterRegistrationBean`, avoiding **double execution** from dual registration.
- `AuthorizationFilter` checks route roles before the limiter runs, so unauthorized requests receive `403` without spending search tokens.
- `CsrfFilter` protects unsafe methods like POST per policy; the demo route is a read-only GET, requiring no CSRF token by default.
- `OncePerRequestFilter` avoids duplicate runs on certain dispatches, yet **async servlet processing** has a separate lifecycle. If concurrency slots must span async execution, manage async lifecycle explicitly rather than assuming a sync filter caps "active jobs."
- `getServletPath()` depends on dispatcher mapping and context paths; use a tested `RequestMatcher` in complex apps instead of duplicating route literals.
- This local-bucket filter is **single-instance only**, providing no shared enforcement behind a load balancer.

### 9.3. The Controller Keeps Its Own Responsibilities

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SearchController {

    @GetMapping("/api/search")
    public String search() {
        // Real app: validate q, enforce data authorization,
        // parameterized queries, row limits, and timeouts.
        return "ok";
    }
}
```

Never replace parameterized SQL, row-level authorization, or bounded queries with "we limited searches to 5 per second." **One single request** can still execute an expensive query or exploit SQLi if the service/repository is broken.

## 10. Reactive WebFlux: `WebFilter` and Request Lifecycle

WebFlux uses `WebFilter` and `SecurityWebFilterChain`. You cannot use Servlet `OncePerRequestFilter` in Reactive apps, nor may you block the event loop waiting on Redis or a database for a rate limiter.

### 10.1. `SecurityWebFilterChain` for the Search Route

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSearchHttpSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(
                                HttpMethod.GET, "/reactive/api/search")
                            .hasRole("SEARCHER")
                        .anyExchange().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

### 10.2. Non-Blocking Single-Instance `WebFilter`

```java
import java.security.Principal;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.server.WebFilter;
import reactor.core.publisher.Mono;

@Configuration
public class ReactiveSearchRateLimitConfig {

    @Bean
    LocalTokenBucket reactiveSearchLimiter() {
        // Keep Reactive app separate from Servlet example app.
        return new LocalTokenBucket(
                5, 1.0, System::nanoTime);
    }

    @Bean
    @Order(Ordered.LOWEST_PRECEDENCE)
    WebFilter reactiveSearchRateFilter(
            LocalTokenBucket reactiveSearchLimiter) {

        return (exchange, chain) -> {
            if (exchange.getRequest().getMethod()
                    != HttpMethod.GET
                    || !"/reactive/api/search".equals(
                            exchange.getRequest()
                                    .getPath().pathWithinApplication()
                                    .value())) {
                return chain.filter(exchange);
            }

            // Obtain identity from framework-provided principal.
            // Place defaultIfEmpty BEFORE flatMap so an empty Mono<Void>
            // completion never invokes chain.filter twice.
            return exchange.getPrincipal()
                    .map(Principal::getName)
                    .defaultIfEmpty("anonymous")
                    .flatMap(name -> {
                        String key = "reactive-search:user:" + name;

                        var decision = reactiveSearchLimiter
                                .tryConsume(key, 1);

                        if (!decision.allowed()) {
                            var response = exchange.getResponse();
                            response.setStatusCode(
                                    HttpStatus.TOO_MANY_REQUESTS);
                            response.getHeaders().set(
                                    HttpHeaders.RETRY_AFTER,
                                    Long.toString(
                                            decision.retryAfterSeconds()));
                            response.getHeaders().setCacheControl(
                                    "no-store");
                            return response.setComplete();
                        }

                        return chain.filter(exchange);
                    });
        };
    }
}
```

Intentional design details:

- `@Order(Ordered.LOWEST_PRECEDENCE)` runs the `WebFilter` after higher-priority framework filters so identity is established first under standard security configuration. **Verify actual ordering with `WebTestClient`**, especially with multiple custom `WebFilter`s.
- `defaultIfEmpty(...)` sits **on `Mono<Principal>`** before chaining into `Mono<Void>` from `chain.filter(...)`. Writing `flatMap(principal -> chain.filter(exchange)).switchIfEmpty(chain.filter(exchange))` would treat `chain.filter`'s empty completion as empty and **invoke the chain twice**.
- `LocalTokenBucket.tryConsume` performs fast in-memory updates with no I/O, fitting the event loop. **Never swap in a blocking Redis client inside `flatMap`.** Use a reactive Redis client or proper scheduler/timeouts.
- On public routes or pre-auth throttling, do not collapse all traffic under `"anonymous"`: use an edge/trusted-IP policy; here, `ROLE_SEARCHER` rejects unauthenticated callers in security first.
- This Reactive sample returns **status and headers** without a JSON body; to emit `application/problem+json`, write a bounded `DataBuffer` properly or delegate to a consistent error handler.
- Like the Servlet sample, this limiter **has no key TTL and shares no state across instances**.

### 10.3. Reactive Handler

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveSearchController {

    @GetMapping("/reactive/api/search")
    Mono<String> search() {
        return Mono.just("ok");
    }
}
```

If real search calls R2DBC, `WebClient`, or heavy services, rate limiting caps only **frequency**; you still need query timeouts, concurrency pools, cancellation, and size budgets.

### 10.4. When Rate Limiting Belongs in the Service Instead of `WebFilter`

Some operations do not map 1:1 to HTTP requests: one request spawns 10 background jobs, jobs retry multiple times, or queue events arrive outside HTTP. Enforce **service/domain quotas** where work is created:

```text
HTTP: POST /api/reports
    Spring Security: is user permitted to request reports?
    Service: does tenant have daily report quota left?
    Service: reserve job slot atomically?
    Queue: enqueue idempotently
    Worker: concurrency/CPU/time limits
    Response: 202 + jobId
```

Never equate "1 HTTP request = 1 report" when retries, scheduled jobs, or admin APIs also create reports. Every entry point creating that resource must pass through the same **domain admission policy**.

## 11. Concurrency Caps: Distinct from Token Buckets

Suppose 2 upload requests each take 5 minutes, and a user is allowed only 2 simultaneous uploads. A token bucket allowing 2 requests/second **does not stop** hundreds of accepted uploads from running concurrently.

Concurrency controls can use a local `Semaphore` (single-JVM demo) or distributed leases with TTLs and recovery.

### 11.1. Illustrative Reactive Global In-Flight Cap

```java
import java.util.concurrent.Semaphore;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.WebFilter;
import reactor.core.publisher.Mono;

// Inside a WebFlux @Configuration: expose as a WebFilter bean.
// Focuses on in-flight limiting; route and security order
// should follow Section 10.
Semaphore activeUploads = new Semaphore(2);

WebFilter uploadConcurrency = (exchange, chain) -> {
    if (exchange.getRequest().getMethod() != HttpMethod.POST
            || !"/reactive/api/attachments".equals(
                    exchange.getRequest().getPath()
                            .pathWithinApplication().value())) {
        return chain.filter(exchange);
    }

    return Mono.defer(() -> {
        if (!activeUploads.tryAcquire()) {
            exchange.getResponse().setStatusCode(
                    HttpStatus.TOO_MANY_REQUESTS);
            return exchange.getResponse().setComplete();
        }

        // Hold permit until complete, error, or cancel.
        return Mono.defer(() -> chain.filter(exchange))
                .doFinally(signal -> activeUploads.release());
    });
};
```

This is an **illustrative snippet meant for a bean factory/config method**, not top-level class statements. `Semaphore(2)` caps **2 concurrent requests per JVM**, not 2 per user or tenant. Per-user maps of semaphores require **safe cleanup/TTLs** to prevent memory leaks and races when evicting an entry while a permit is held.

`doFinally` releases the permit on completion, error, or cancel. Note that this spans only the **HTTP request publisher lifecycle**, not background jobs continuing after `202 Accepted`. To cap background jobs, enforce semaphores at the worker queue or distributed scheduler.

**Warning:** Across multiple instances, 2 permits per instance allow `2 × nodes` globally. For strict global concurrency, coordinate at a shared store, queue capacity, or the resource-owning service.

### 11.2. Combined Upload Quotas and Concurrency

A typical layered policy:

```text
Request body max       : 8 MiB (ingress/parser)
Single file max        : 5 MiB (multipart/service)
Request rate           : 10 uploads/min/user
Concurrent uploads     : 2/user
Concurrent scans       : 5/tenant
Upload bytes per day   : 500 MiB/tenant
Persistent storage cap : 20 GiB/tenant
```

Each limit addresses a **distinct risk**. Enforce concurrency before accepting files whenever possible, remembering proxies and multipart parsers may still consume I/O beforehand—hence early ingress limits remain necessary.


## 12. Distributed Rate Limiting: When One User Hits Multiple App Instances

In multi-node deployments, enforcing **10 requests/minute/tenant system-wide** requires keeping state at a matching scope:

- A shared enforcing gateway with appropriate shared state.
- A distributed store like Redis (with atomic operations) for admission.
- A centralized service or job scheduler for expensive quotas and tasks.
- API gateway or service-mesh rate limiting when it meets identity and consistency needs.

**What matters is not the brand name, but atomic check-and-update consistency.** If two nodes both read "9 of 10, 1 left" and admit requests before writing, the limit is exceeded. Counters need **atomic check-and-consume** within the target boundary.

### 12.1. Never Split Check and `INCR` into Two Separate Commands

Broken pattern:

```text
Node A: GET rl:user:alice => 9
Node B: GET rl:user:alice => 9
Node A: 9 < 10, allow
Node B: 9 < 10, allow
Node A: INCR => 10
Node B: INCR => 11
```

A distributed limiter must check and increment atomically via scripts, conditional writes/transactions, or native atomic data structures.

### 12.2. Redis Lua Example: Simple Window Counter with TTL

This **single-key example** illustrates atomic updates. Each key expires relative to the first request when absent.

```lua
-- KEYS[1]: key built by backend from actor/tenant and route-group
-- ARGV[1]: windowMillis, positive integer from server config
-- Result: {count, remainingTtlMillis}
local windowMillis = tonumber(ARGV[1])

if not windowMillis or windowMillis < 1 then
    return redis.error_reply("Invalid window")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], windowMillis)
end

local ttl = redis.call("PTTL", KEYS[1])
return {count, ttl}
```

The application reads the atomic response and enforces:

```text
limit = 10 per 60_000 ms

count <= 10:
    allow
count > 10:
    return 429
    Retry-After = max(1, ceil(remainingTtlMillis / 1000))
```

Properties:

- Redis executes the script atomically on the shard owning that key, eliminating races between `INCR` and `PEXPIRE`.
- TTL ensures keys expire after the window instead of lingering indefinitely in normal traffic.
- The window is **anchored to the key's first request**—a per-key non-overlapping window, not a true sliding window or aligned calendar minutes.
- Users can still send bursts across TTL expiry boundaries within shorter intervals than the full window.
- Rejected attempts still increment `count` ("count all attempts"), unlike token buckets that spend tokens only on accepted requests.
- The script covers a single key. Multi-key quotas (user + tenant + global) require Redis Cluster hash-slot awareness and failure handling.

**Operational note:** Redis keys with TTLs can still balloon memory if clients generate unbounded distinct keys. Enforce **cardinality caps, clean namespaces, memory limits, eviction policies, and network abuse protections**. Never put raw tokens, passwords, emails, or full URLs into Redis keys.

### 12.3. Calling the Lua Script from Spring

In Spring Data Redis, invoke server-side scripts via `RedisTemplate.execute(...)` or the reactive equivalent in WebFlux. An application adapter should:

1. Build keys from verified identity or trusted IP, fixed route/operation, and policy version.
2. Take `windowMillis` and limits strictly from **server configuration**, never client input.
3. Run the script atomically and parse count and TTL.
4. Return `allowed` and `retryAfterSeconds` rather than mutating `HttpServletResponse` directly inside the data layer.
5. Handle Redis errors/timeouts according to an **explicit fail-open or fail-closed policy**.
6. Emit latency, denial, and datastore-error metrics without exposing raw identities.

Flow diagram:

```mermaid
sequenceDiagram
    participant U as API caller
    participant A as Spring API instance
    participant R as Redis
    participant S as Domain service

    U->>A: Request + authenticated principal
    A->>R: Atomic check-and-count(key, policy)
    alt Below limit
        R-->>A: Allowed, TTL
        A->>S: Execute business operation
        S-->>A: Result
        A-->>U: 200/201/202
    else Exceeds limit
        R-->>A: Denied, remaining TTL
        A-->>U: 429 + Retry-After
    else Datastore unavailable
        R-->>A: Timeout/error
        Note over A: Apply explicit fail policy + local safety controls
        A-->>U: Allowed (limited) or 503/429 by contract
    end
```

### 12.4. Multi-Region, Replication, and Consistency

Redis primary + replicas, Redis Cluster, and multi-region setups offer different consistency guarantees:

- Independent regional counters multiply effective global limits by the number of regions.
- Reading stale replicas allows limits to be exceeded.
- Key eviction or asynchronous failover can restore burst capacity.
- Clock skew between app nodes or clients distorts client-timestamp-based refill/window math.
- Network partitions can cause requests to bypass checks or fail closed depending on policy.

**Never promise a strict global "exactly 10 requests" guarantee if your datastore lacks that consistency.** For strict financial or legal quotas (issuing vouchers, money transfers), enforce a **transactional business quota** in the domain's authoritative datastore rather than relying solely on a best-effort API rate limiter.

### 12.5. Multi-Key Limiters and Fairness

Sequential checks:

```text
check user-key: allowed, consumes 1 token
check tenant-key: rejected
=> user loses a token even though the request never ran
```

This suits an **attempt-counting** policy, yet violates a contract promising "only deduct credits on accepted requests." For the latter, use atomic multi-key admission or idempotent reserve/rollback with documented race/failure behavior.

Request-frequency limiters should never serve as financial accounting or **durable capacity** ledgers. Credits, stored bytes, and active jobs need transactions or leases tied to work lifecycles.

## 13. Redis/Gateway Failures: Fail-Open, Fail-Closed, and Degraded Mode

When an external rate-limit store times out, the app must decide explicitly: **allow requests or reject them?**

| Policy | Pros | Risks | When to Consider |
| --- | --- | --- | --- |
| Fail-open | Preserves availability for legitimate traffic | Abuse can flood backend if limiter fails | Cheap read-only endpoints still backed by gateway/global guards |
| Fail-closed | Protects budgets and blocks abuse | Redis outage becomes an API outage | Expensive, sensitive, or strictly quota-enforced operations |
| Degraded local limit | Provides an in-JVM fallback guard | Does not enforce global quotas; key cardinality risk | Paired with conservative gateway thresholds to limit cascading overload |
| Static fallback | Throttles or blocks expensive routes specifically | May turn away valid traffic | Reports, video transcoding, heavy imports |
| Bounded queue | Smooths bursts within capacity | Adds latency; requires expiry/cancel | Background jobs with compatible SLAs |

**Never default to "Redis failed → unlimited bypass."** If failing open, keep independent edge, body, and concurrency safeguards active. If failing closed, design HA, tight timeouts, and clear user messaging.

### 13.1. Do Not Return 429 for Every Redis Error

`429` tells callers **they exceeded their rate limit**. When the limiter store is down, the app **does not know** whether the caller exceeded anything. Rejecting due to an unavailable dependency is more accurately `503 Service Unavailable` unless your API gateway contract specifies otherwise. Also separate `rate_limited` metrics from `limiter_unavailable`.

### 13.2. Limiter Timeouts and Retry Budgets

Never let requests hang on Redis just to make a rate-limit check. Enforce:

- Short connection/command timeouts aligned with endpoint latency budgets.
- Never blindly retry **`INCR`/consume** commands, since the write may have succeeded before the response dropped.
- Account for **double-counting** or idempotency if retrying after timeouts.
- Isolate limiter connection pools so limiter congestion does not starve DB or app pools.
- Monitor p95/p99 limiter latency and error rates per shard/region.
- Cap keys and memory so attack traffic cannot OOM Redis.

### 13.3. Redis Does Not Measure Actual Server Load

A healthy rate-limit store still admits 10 requests/second if configured to do so, even if each request burns 30 seconds of CPU. **Concurrency controls, resource budgets, and backpressure** are still required in services and workers.

Conversely, a server overloaded by a downstream dependency may need to return `503` even when no caller's rate limit was exceeded.

## 14. HTTP 429, `Retry-After`, and Rate-Limit Headers

When a caller exceeds a rate limit, a common response is:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Search rate limit exceeded."
}
```

`429 Too Many Requests` is defined in RFC 6585, and `Retry-After` follows HTTP semantics indicating how long the client should wait before retrying. `Retry-After: 12` advises waiting **at least ~12 seconds**, not a guarantee that tokens will remain available then.

### 14.1. Two Formats for `Retry-After`

- `delta-seconds`: non-negative integer seconds, e.g., `Retry-After: 12`.
- HTTP-date: formatted timestamp, e.g., `Retry-After: Wed, 21 Oct 2015 07:28:00 GMT`.

Choose the format fitting your clients and policy. For per-second token buckets, `delta-seconds` is convenient. Never send milliseconds without converting units: `Retry-After: 1000` means 1,000 seconds, not 1,000 milliseconds.

### 14.2. RateLimit Response Fields

Some systems emit `RateLimit-Limit`, `RateLimit-Remaining`, and `RateLimit-Reset` headers per HTTP conventions/specs, though **exact header names and semantics depend on the standard and gateway version adopted**.

If exposed, document clearly:

- **Which bucket** the headers describe when multiple limits apply (IP + actor + tenant).
- Which quota `Remaining` reflects.
- Whether `Reset` is a relative delay or timestamp, and in what unit.
- Whether any sensitive routes should omit exact limits to hinder enumeration/probing.
- Whether the system can still reject for overload when `Remaining > 0`.
- Whether proxies/gateways overwrite or inject those headers.

**Never promise "`Remaining > 0` guarantees the next request succeeds."** Concurrency races, secondary quotas, and load shedding can still reject it.

### 14.3. `429` vs. `403`, `413`, and `503`

| Status | Meaning in Context | Client Handling |
| --- | --- | --- |
| 401 | Unauthenticated per API policy | Authenticate or refresh token via supported flow |
| 403 | Missing permission or invalid CSRF token | Fix role/token/session; **do not hammer with retries** |
| 413 | Request body or file exceeds byte cap | Send a smaller file or use supported chunking |
| **429** | Caller exceeded rate/usage policy | Honor `Retry-After`, apply backoff + jitter |
| 503 | Temporary overload or unavailability | Bounded retries when idempotent and permitted by contract |

An app may return `429` for per-actor concurrency limits, clearly stating "too many concurrent requests" rather than inventing a rate window. For global overload affecting all callers, `503` usually diagnoses better.

### 14.4. Client Backoff, Idempotency, and Retry Amplification

If 1,000 clients receive `Retry-After: 10` and all retry at second 10, traffic spikes again. Prevent amplification:

- Use exponential backoff with **jitter**, treating `Retry-After` as a floor.
- Cap retry counts and total elapsed time; never retry indefinitely.
- For resource-creating POSTs, use **idempotency keys** and server-side deduplication so retries remain safe.
- Avoid stacked retries across browser, SDK, proxy, and worker that multiply single actions.
- Never switch POST to GET to evade CSRF or limiters.
- When capacity is full, bound queues or ask users to retry later instead of spamming retries.

`Retry-After` guides **timing**, while idempotency preserves **operation semantics** across retries. They solve two different problems.


## 15. Testing Algorithms: Inject a Fake Clock Instead of Sleeping

Time-dependent rate limiters become **flaky** if tests call `Thread.sleep(1000)` and assume CI schedulers wake up cleanly on time. `LocalTokenBucket` injects `LongSupplier` so tests advance ticks deterministically.

### 15.1. Unit Tests for Refill, Burst, Key Isolation, and Weighted Cost

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class LocalTokenBucketTests {

    @Test
    void allowsBurstThenRejectsUntilRefill() {
        AtomicLong ticks = new AtomicLong(0L);
        var limiter = new LocalTokenBucket(
                3, 1.0, ticks::get);

        assertTrue(limiter.tryConsume("user:alice", 1).allowed());
        assertTrue(limiter.tryConsume("user:alice", 1).allowed());
        assertTrue(limiter.tryConsume("user:alice", 1).allowed());

        var denied = limiter.tryConsume("user:alice", 1);
        assertFalse(denied.allowed());
        assertEquals(1, denied.retryAfterSeconds());

        // Simulate 1 second without Thread.sleep().
        ticks.addAndGet(1_000_000_000L);
        assertTrue(limiter.tryConsume("user:alice", 1).allowed());
        assertFalse(limiter.tryConsume("user:alice", 1).allowed());
    }

    @Test
    void differentUsersHaveIndependentBuckets() {
        AtomicLong ticks = new AtomicLong(0L);
        var limiter = new LocalTokenBucket(
                1, 1.0, ticks::get);

        assertTrue(limiter.tryConsume("user:alice", 1).allowed());
        assertFalse(limiter.tryConsume("user:alice", 1).allowed());

        // Bob has his own key, starting with 1 token.
        assertTrue(limiter.tryConsume("user:bob", 1).allowed());
    }

    @Test
    void weightedOperationsConsumeMoreTokens() {
        AtomicLong ticks = new AtomicLong(0L);
        var limiter = new LocalTokenBucket(
                5, 1.0, ticks::get);

        assertTrue(limiter.tryConsume("tenant:acme", 4).allowed());
        assertFalse(limiter.tryConsume("tenant:acme", 2).allowed());

        ticks.addAndGet(1_000_000_000L);
        assertTrue(limiter.tryConsume("tenant:acme", 2).allowed());
    }

    @Test
    void costCannotExceedBucketCapacity() {
        var limiter = new LocalTokenBucket(
                5, 1.0, () -> 0L);

        assertThrows(IllegalArgumentException.class, () ->
                limiter.tryConsume("user:alice", 6));
    }
}
```

These tests verify **core invariants**:

- Bursts up to `capacity` succeed immediately.
- Insufficient tokens reject without letting balances go negative.
- Refill tracks elapsed monotonic time, not NTP-adjusted wall clocks.
- Per-user and per-tenant states remain isolated.
- Weighted costs larger than `capacity` are rejected.

### 15.2. Concurrent Unit Test: Never Exceed Capacity Inside One JVM

Multiple threads may contend for the same key simultaneously. This test ensures the demo code has no race allowing > 5 calls when time is frozen:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class LocalTokenBucketConcurrencyTests {

    @Test
    void atMostCapacityAcceptedWhenConcurrent()
            throws Exception {

        var limiter = new LocalTokenBucket(
                5, 1.0, () -> 0L);

        var executor = Executors.newFixedThreadPool(8);
        try {
            var attempts = new ArrayList<Callable<Boolean>>();

            for (int i = 0; i < 30; i++) {
                attempts.add(() ->
                        limiter.tryConsume("user:alice", 1).allowed());
            }

            var results = executor.invokeAll(attempts);

            long accepted = 0;
            for (var future : results) {
                if (future.get()) {
                    accepted++;
                }
            }

            assertEquals(5, accepted);
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

This proves **single-JVM thread safety** only; it does not test multiple processes, Redis, or gateways.

### 15.3. Never Use `nanoTime` as a Cross-Process Timestamp

`System.nanoTime()` works well for elapsed durations inside a single JVM, yet:

- Never compare `nanoTime` values across **two machines**.
- Never persist monotonic ticks to Redis across process restarts.
- Never issue cross-process token/URL expirations based on `nanoTime`; use protocol-appropriate clocks.
- For distributed Redis token buckets, pick a consistent clock source across nodes (such as datastore-side time where supported) and test clock skew.

## 16. MockMvc: Separating Authorization and 429 Responses

Servlet HTTP tests verify:

1. A user missing `ROLE_SEARCHER` receives `403` without spending search tokens.
2. A valid user succeeds on the first two requests with `capacity = 2`.
3. The third request from the same user returns `429` with `Retry-After`.
4. Another user gets an independent bucket.

To eliminate timing flakiness, **override the limiter bean with a frozen clock** in tests.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(SearchController.class)
@Import({
        SearchHttpSecurity.class,
        SearchHttpRateLimitTests.TestLimiterConfig.class
})
class SearchHttpRateLimitTests {

    @TestConfiguration
    static class TestLimiterConfig {
        @Bean
        @Primary
        LocalTokenBucket deterministicSearchLimiter() {
            return new LocalTokenBucket(2, 0.000001, () -> 0L);
        }
    }

    @Autowired MockMvc mvc;

    @Test
    void roleThenRateLimitThenIndependentIdentity()
            throws Exception {

        mvc.perform(get("/api/search")
                        .with(user("viewer").roles("VIEWER")))
                .andExpect(status().isForbidden());

        mvc.perform(get("/api/search")
                        .with(user("alice").roles("SEARCHER")))
                .andExpect(status().isOk());

        mvc.perform(get("/api/search")
                        .with(user("alice").roles("SEARCHER")))
                .andExpect(status().isOk());

        mvc.perform(get("/api/search")
                        .with(user("alice").roles("SEARCHER")))
                .andExpect(status().isTooManyRequests())
                .andExpect(header().exists(HttpHeaders.RETRY_AFTER));

        mvc.perform(get("/api/search")
                        .with(user("bob").roles("SEARCHER")))
                .andExpect(status().isOk());
    }
}
```

`@TestConfiguration` registers a `@Primary` bean in test scope so the filter uses a deterministic `capacity = 2` bucket with a frozen clock. This demo registers one `SecurityFilterChain`; if your app has multiple chains, verify requests hit the chain containing the limiter.

**This test does not verify** Redis counters, gateways, or IP normalization; it tests **Spring Security + filter + controller** wiring in MockMvc.

### 16.1. Additional MockMvc Cases to Cover

| Case | Expected Result |
| --- | --- |
| Missing authentication | Handled by authentication entry point; route is not bypassed. |
| Missing role | `403`; spends zero search tokens when filter runs after authorization. |
| Authorized user within limit | Controller executes. |
| User exceeds limit | `429`; controller does not run; `Retry-After` present. |
| Different user | Independent bucket outside tenant/global caps. |
| Request to another route | Not counted as search if policies are separated. |
| Rapidly varying query strings | No new buckets created when keying by operation class. |
| Double-registered filter | Caught by seeing valid requests spend two tokens. |
| Servlet async re-dispatch | Not double-counted on async dispatch; tested against real async lifecycle. |
| Non-root context path | `RequestMatcher` and keys still match intended route. |

## 17. WebTestClient: Testing Reactive Security, Key Isolation, and 429

In WebFlux, bind `WebTestClient` to the application context with `spring-security-test`, overriding `LocalTokenBucket` deterministically just as in Servlet.

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(ReactiveSearchController.class)
@Import({
        ReactiveSearchHttpSecurity.class,
        ReactiveSearchRateLimitConfig.class,
        ReactiveSearchHttpTests.TestLimiterConfig.class
})
class ReactiveSearchHttpTests {

    @TestConfiguration
    static class TestLimiterConfig {
        @Bean
        @Primary
        LocalTokenBucket deterministicReactiveLimiter() {
            return new LocalTokenBucket(2, 0.000001, () -> 0L);
        }
    }

    @Autowired ApplicationContext context;
    private WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void verifiedUserIsRateLimitedWithoutBlocking() {
        client.mutateWith(mockUser("alice").roles("SEARCHER"))
                .get().uri("/reactive/api/search")
                .exchange().expectStatus().isOk();

        client.mutateWith(mockUser("alice").roles("SEARCHER"))
                .get().uri("/reactive/api/search")
                .exchange().expectStatus().isOk();

        client.mutateWith(mockUser("alice").roles("SEARCHER"))
                .get().uri("/reactive/api/search")
                .exchange()
                .expectStatus().isEqualTo(429)
                .expectHeader().exists(HttpHeaders.RETRY_AFTER);

        client.mutateWith(mockUser("bob").roles("SEARCHER"))
                .get().uri("/reactive/api/search")
                .exchange().expectStatus().isOk();
    }

    @Test
    void missingRoleIsForbidden() {
        client.mutateWith(mockUser("viewer").roles("VIEWER"))
                .get().uri("/reactive/api/search")
                .exchange().expectStatus().isForbidden();
    }
}
```

**Isolating test state:** Because `LocalTokenBucket` is a singleton bean in the test context, multiple test methods share its map/buckets. Here one method exercises Alice/Bob's sequence while the other checks `VIEWER` (which spends no tokens because security rejects beforehand). In larger suites, reset or isolate limiter beans per test to avoid order-dependent failures.

Binding directly to the application context uses mock principals without simulating real network ingress. Against `RANDOM_PORT` over real HTTP, use genuine authentication/sessions; `mockUser` does not inject cookies/principals across the network.

### 17.1. Reactive `WebFilter` Ordering Is an Invariant to Test

If a rate-limiting `WebFilter` accidentally runs **before** Spring Security while keying on `exchange.getPrincipal()`, it can:

- Lump all requests into `"anonymous"`, letting users starve one another.
- Spend tokens on unauthorized requests, causing DoS against legitimate users.
- Waste limiter capacity on requests security should reject immediately.
- Mishandle authentication failures in the reactive pipeline.

Therefore, alongside `429` tests, **verify `403` never spends tokens**, and re-run order regression tests whenever upgrading Spring Security or adding custom filters.

### 17.2. Never Run Blocking Redis Calls on the Event Loop

With Redis or reactive stores, use non-blocking Reactive clients such as `ReactiveStringRedisTemplate` and reactive script execution where supported. If only a blocking library exists, never invoke it in a `WebFilter` on Reactor Netty's event loop—use dedicated schedulers/pools with timeouts and concurrency bounds, or move limiting to the gateway.

Also measure **per-check limiter cost**. Hitting Redis on every trivial request can turn the limiter itself into a bottleneck; balance edge limits, local guards, and distributed state against your consistency goals.

## 18. Multi-Node and Gateway Testing: Different Evidence from Unit Tests

A synchronized map unit test does not prove global rate enforcement. Use **real distributed integration tests** whenever limits span multiple nodes.

### 18.1. Evidence Classification

| Test | What It Verifies | What It Does Not Prove |
| --- | --- | --- |
| `LocalTokenBucket` + fake clock | Refill, burst, single-JVM atomicity | Multi-node, Redis, ingress |
| MockMvc | Chain order, auth/role + 429 | Network IP, gateway, proxy, Redis |
| Context-bound `WebTestClient` | Reactive `WebFilter`/chain integration | Reverse proxy, Reactor Netty networking |
| Redis integration | Script atomicity, TTL, limits | Source IP trust, user auth, gateway routing |
| Two-instance integration | Shared counter consistency for one key | Multi-region partition behavior unless tested |
| Gateway test | NGINX/Envoy rate/conn limits, 429 responses | Domain quotas or tenant ownership |
| Load test | High load, latency, fairness, utilization | Correctness of every authorization rule |
| Network security test | No gateway-bypass paths exist | Backend session/quota logic bugs |

### 18.2. Live-Server Multi-Node Matrix

| Scenario | Expected Outcome |
| --- | --- |
| 1 user sends 20 requests across 2 nodes with global limit 10 | At most 10 admitted in the window while datastore is healthy. |
| Load balancer shifts nodes mid-burst | Global counter stays shared rather than resetting per node. |
| 2 users share a public IP | Authenticated per-principal API fairness keeps them separate. |
| 1 user sends from 2 IPs | Per-user limiter tracks the same principal identity. |
| Client spoofs `X-Forwarded-For` | Trusted-IP limiter ignores forged header values. |
| Redis disconnects | App follows documented fail-open/fail-closed/degraded policy. |
| Redis key TTL expires | Budget resets/refills per documented algorithm. |
| Redis failover or key eviction | Behavior, metrics, and alerts record it; strict quotas are not silently violated. |
| Endpoint returns 429 | `Retry-After` uses proper units; business logic does not run. |
| Long-running task | Concurrency slot stays held until job/request finishes. |
| Client cancels Reactive request | Slots, buffers, and streams are released. |
| Huge upload body | Ingress/multipart byte limits still block despite low request rate. |
| Direct-to-backend request | Blocked at network/firewall to prevent edge bypass. |
| Thundering herd of retrying clients | Backoff/jitter and global safeguards prevent secondary spikes. |

### 18.3. Load Tests Must Be Authorized and Isolated

Run load tests only in authorized test/staging environments using test accounts and explicit cost/capacity bounds. Never flood production systems or unowned services just to "see if the limiter blocks."

Small k6 snippet illustrating **response measurement**, not an attack script:

```javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
    vus: 3,
    duration: "10s"
};

export default function () {
    // TEST_URL and TEST_TOKEN are strictly for authorized staging.
    const response = http.get(__ENV.TEST_URL, {
        headers: {
            Authorization: "Bearer " + __ENV.TEST_TOKEN
        }
    });

    check(response, {
        "200 or 429 per policy": r =>
            r.status === 200 || r.status === 429
    });

    sleep(0.5);
}
```

Tests must also inspect **exact 200 counts** per window, `Retry-After`, load-balancer/backend metrics, and cross-node distribution. Asserting only "200 or 429" does not prove the limit matches policy. Never expose access tokens in public logs or artifacts.

### 18.4. From "Right Limit" to "Stable System"

While ramping authorized load, measure:

- Accepted vs. rejected requests per policy and route.
- p50/p95/p99 latency for permitted requests.
- CPU, heap, GC pauses, event-loop lag, threads, and open connections.
- Redis latency, timeouts, memory, and key count.
- Database pool wait, lock waits, query timeouts, and downstream errors.
- Temp disk/inodes/throughput and active job counts.
- Fairness: are legitimate users behind NAT suffering abnormal false blocks?
- Error breakdown: clear separation of 401/403/413/429/503 causes.
- Skew between gateway and app state caused by retries or multiple instances.
- Requests rejected **after** expensive work already started—a sign the limiter sits too late.

A limiter that "blocks plenty of requests" can still **cause an outage** if checking the limit itself is slow or creates unbounded state.

## 19. Protecting Logins, API Keys, and Sensitive Flows

Abuse-sensitive features do not all share the same rate-limiting model.

### 19.1. Login and Credential Stuffing

At password check time, there is no trusted principal yet. Rate-limiting `POST /login` solely by IP misses distributed stuffing campaigns, whereas limiting solely by username lets attackers **lock out victims' accounts**.

Combine defenses:

- Limit by **trusted source IP** and global login traffic.
- Limit by **normalized account identifier** paired with anti-lockout and anti-enumeration strategies.
- Detect distributed failed attempts across IPs, ASNs, and devices.
- Add progressive delays or step-up verification on elevated risk scores rather than arbitrary permanent lockouts.
- Adopt MFA, passkeys, and credential-stuffing defenses per risk model.
- Control logging: never log passwords, raw tokens, or full request bodies.
- Distinguish 401/429/503 per contract without leaking account existence.

Place enforcement inside the **login authentication flow**, not in a filter **running after authorization on logged-in routes**. With Spring Security form login, authentication filters may handle login before MVC controllers ever run, so match enforcement to the authentication mechanism.

### 19.2. API Keys, OAuth2 Tokens, and Machine Clients

For API clients:

- Once a token/API key is **verified**, limit by stable client ID or token subject; never put raw API keys into Redis keys or metric labels.
- Aggregate at tenant/app-credential level when partners run multiple workers.
- Rotating client credentials should not grant fresh quota if policies are scoped per application or tenant.
- JWT resource servers must verify signature, issuer, audience, and claims before trusting identity as a key.
- Token scopes/roles govern permissions; rate limiters govern frequency/cost without replacing scope checks.
- With mTLS or gateway-asserted identity, document clearly which component authenticates the client and where limits run.

An API consumer must never be able to send an unverified `X-Client-Id: premium` header to claim higher quotas.

### 19.3. Sending OTPs, Emails, or SMS

Verification-code endpoints can be abused to run up billing or harass targets. Usually **multiple limits** are needed:

- Per authenticated user/session or trusted IP.
- Per **normalized recipient** and per account to prevent spam.
- Per device or risk tier where appropriate.
- Per SMS/email provider per hour/day alongside a global spend cap.
- Cooldowns, resend caps, idempotency, and risk checks.

Never grant every raw "new recipient string" an independent quota if attackers can invent endless aliases. Never return messages revealing whether an email already exists in the system.

### 19.4. Webhooks and Callbacks

Apps may receive webhooks from partners or send webhooks outward:

- **Inbound webhooks:** verify signature, timestamp, and replay protection before domain work; rate-limit by verified partner/secret or trusted network depending on provider.
- **Outbound webhooks:** cap requests/partner, concurrency, timeouts, retries, and enforce SSRF destination policies.
- Never trust a self-declared `partner-id` header without signature or mTLS verification.
- Events may retry repeatedly: idempotency keeps business side effects once-only while rate limiters may still count attempts to curb overload.
- Background queue quotas run outside HTTP filters and must be enforced at workers.

### 19.5. Never Treat CAPTCHA as the Sole Rate Limiter

CAPTCHAs and challenges raise the cost of naive automation, yet never replace:

- Resource, connection, and body limits.
- Rate and concurrency caps.
- Authentication and CSRF protection.
- Per-user and per-tenant quotas.
- Server-side abuse monitoring.
- Accessible flows for legitimate users.

Challenges can be solved by humans or solving farms, add UX friction, and raise privacy issues. Use them as a risk-based supplement, never the sole barrier protecting backend resources.

## 20. Rollout, Tuning, and Monitoring

Overly tight rate limits become a **self-inflicted denial of service** against legitimate users. Roll out visibly, incrementally, and reversibly.

### 20.1. Shadow Mode Before Blocking

Initially, **evaluate limits without rejecting**, emitting `would_have_limited` metrics by policy/version. Goals:

1. Measure real request distributions by route, actor, and tenant.
2. Spot legitimate bursts such as dashboard loads or client startup spikes.
3. Estimate false positives for NAT, mobile, and batch API clients.
4. Compare user/tenant-keyed policies against IP-keyed policies.
5. Identify expensive endpoints better served asynchronously.
6. Roll out enforcement per group/route while watching 429 rates and support feedback.

**Shadow mode provides zero protection** during an active exhaustion attack; keep gateway/global load shedding active. Under active abuse, enable a conservative edge cap while fine-tuning details.

### 20.2. Versioning and Threshold Changes

Changing `10/min` to `5/min` impacts live Redis keys and client expectations:

- Use explicit policy IDs/versions to isolate state or migrations.
- Manage config via reviewed rollout rather than per-node hardcoding.
- Keep gateway, app, and API docs aligned without conflicting limits.
- Maintain a rollback plan if 429s spike unexpectedly.
- Document window-transition math when changing algorithms or intervals.
- Check whether config reloads reset burst buckets and cause spikes.

### 20.3. Keep Metrics Privacy-Safe and Low-Cardinality

Measure:

| Metric / Log | Purpose | Never Record |
| --- | --- | --- |
| `requests_allowed_total{policy,route}` | Permitted traffic volume | Raw tokens, full URLs/queries |
| `requests_limited_total{policy,reason}` | 429s by policy | Per-user IDs as metric labels |
| `limiter_errors_total{backend}` | Redis/gateway failures | Secrets, sensitive exception bodies |
| `limiter_latency_ms` | Admission-check overhead | Full keys or credentials |
| `active_uploads`, `active_reports` | Real concurrency | Sensitive file metadata |
| `queue_depth`, `job_wait_time` | Load shedding and worker pressure | Job payloads or customer data |
| `temp_disk_bytes`, `heap_used_bytes` | Resource exhaustion signals | Private filenames |
| `429_rate_by_route` | UX impact and false positives | High-cardinality personal IPs in labels |

To investigate specific users, write **pseudonymized/hashed identifiers** into restricted audit logs rather than creating per-user metric labels. Enforce retention and access controls per data policy.

### 20.4. Alerts and Objectives

Alerting solely on "429 count increased" is misleading: during a blocked bot surge, rising 429s mean **defenses are working**. Monitor together:

- Fraction of legitimate requests rejected and customer reports.
- App/gateway CPU, open connections, and latency.
- Redis health, TTL/key cardinality, and memory usage.
- Overload `503` rate vs. caller-rate `429` rate.
- Queue backlog and active job counts.
- Whether single actors/tenants consume disproportionate budgets.
- Whether NAT-sharing users experience broad collateral blocks.

Distinguish **successfully blocked abuse** from **fairness regressions** before raising limits automatically.


## 21. Troubleshooting Common Issues

| Symptom | Likely Cause | How to Verify and Fix |
| --- | --- | --- |
| Limit is 10/min, yet user sends 20 across 2 nodes | Per-JVM local buckets | Use shared gateway or distributed atomic limiter; test multi-node. |
| Bursts exceed limits right after deploy | Local state reset on restart | Use shared state per SLO or document restart burst behavior. |
| Everyone behind a proxy gets 429 | Key uses load balancer's IP for all users | Configure trusted real-IP handling; key by authenticated principal/tenant. |
| Attacker rotates `X-Forwarded-For` to bypass limit | App trusts internet-supplied forward headers | Sanitize at edge, trust only verified proxy chain, test spoofing. |
| Shared Wi-Fi / NAT users get blocked repeatedly | Keyed strictly by public IP | Pair identity-level and risk policies; tune IP caps. |
| User varies `q`/filters to get fresh quota | Raw URI/query string used as key | Key by fixed route class and stable user/tenant ID. |
| Login bypasses MVC filter limiter | Spring Security auth filter handles form login earlier | Place limit at gateway or inside authentication flow in proper order. |
| Attacker locks out victim accounts at login | Hard lockout by username | Combine network/risk signals, avoid permanent lockouts, add recovery flows. |
| Redis/heap key count grows unbounded | Arbitrary input creates keys with no TTL/cap | Canonicalize keys, add TTL/eviction, cap identity dimensions. |
| Redis timeout stalls entire API | Blocking limiter or missing timeouts | Use short timeouts, reactive clients, isolated pools, and fail policies. |
| 429s spike with no traffic surge | Policy change, clock skew, or key-namespace collision | Audit config versions, refills, namespaces, and metrics. |
| `Retry-After: 1000` when 1 second remains | Sent milliseconds instead of seconds | Convert units per HTTP semantics. |
| Synchronized client retries cause secondary spikes | Missing jitter; stacked retries across layers | Exponential backoff + jitter + retry caps. |
| One search query burns huge CPU | Frequency limit ignores query cost | Enforce query timeouts/cost budgets, size caps, weighted rates. |
| Uploads accepted, yet temp disk fills up | Rate limit ignores byte/concurrency bounds | Enforce multipart body/file caps, disk quotas, in-flight caps, cleanup. |
| Reports queue grows despite POST rate limit | Non-HTTP triggers or worker retries spawn jobs | Add job quotas, queue caps, idempotency across all entry points. |
| WebFlux returns 429, yet controller still runs | Misordered `WebFilter` or double chain invocation | Test `WebFilter` with Spring Security; never misuse `switchIfEmpty` on `Mono<Void>`. |
| Unauthorized caller gets 429 instead of 403 | Limiter runs before authorization, or global edge rule | Verify chain order and contract; run per-principal limits after security. |
| Gateway returns 503 instead of 429 | Default limiter status or global overload | Configure status codes explicitly; separate overload from rate limits. |
| `limit_req_zone` not shared across two gateways | Shared memory is local to each instance | Coordinate via gateway cluster or shared backend store. |
| Direct origin traffic bypasses limits | Network path skips gateway | Block direct backend ingress via firewall/security groups. |
| Redis script increments count twice | Blindly retrying `INCR` after timeout | Design retry/idempotency and telemetry; never retry non-idempotent increments blindly. |
| User and tenant quotas fall out of sync | Sequential checks where second guard rejects | Document attempt-counting policy or use atomic multi-key admission. |
| Async reports exceed concurrency despite HTTP cap | Slot held only until `202` response | Hold concurrency slots across worker/job lifecycle, not just HTTP publisher. |
| Limiter itself spikes CPU/memory under attack | High key cardinality or lock contention | Edge caps, key caps, bounded data structures, limiter SLOs/HA. |

### 21.1. Boundary-by-Boundary Debugging Workflow

1. **Identify the source:** did 429 come from edge, gateway, Spring filter/`WebFilter`, or service quota? Different layers own different 429s.
2. **Inspect the actual key:** trusted IP, principal, API client, tenant, or operation? Are raw headers/URLs leaking in?
3. **Check algorithm and window:** capacity/refill, fixed-window TTL, burst, sliding window, or concurrency?
4. **Verify state scope:** per-thread, per-JVM, per-gateway, Redis cluster, or global DB?
5. **Check auth/authz ordering:** do 403/401 happen before 429 as designed?
6. **Verify `Retry-After` and rate headers:** units, rounding, and whether another bucket also rejected.
7. **Inspect infra/dependencies:** Redis timeouts, proxy real-IP config, bypass routes, gateway replication.
8. **Measure actual load:** active connections/jobs, CPU/heap/DB, temp disk, slow requests, cancellations.
9. **Check retries/batching:** are clients or workers amplifying traffic?
10. **Add a regression test** at the exact layer that failed: unit, Servlet/WebFlux integration, multi-node, or network/gateway.

Never "fix" every 429 by raising limits or disabling filters. When a system is overloaded, raising limits simply exhausts resources faster.

## 22. Production Checklist

### 22.1. Policy Design

- [ ] Inventoried all costly or abuse-prone endpoints: login, search, upload, report, export, OTP, webhooks.
- [ ] Distinguished rate limits, concurrency limits, byte quotas, storage quotas, and worker queues.
- [ ] Keys use trusted identifiers: operation + principal/API client/tenant/trusted IP as appropriate.
- [ ] Raw queries, full URLs, and unverified headers are never used as keys.
- [ ] Separate policies exist for anonymous vs. authenticated traffic.
- [ ] Burst, refill, and window sizes align with UX and real service capacity, not arbitrary guesses.
- [ ] Multi-dimensional policies (user + tenant + global) guard expensive operations.
- [ ] Retries, idempotency, chunked uploads, and multi-step flows are accounted for.
- [ ] Policies are documented: allowed rates, bursts, `Retry-After`, scope, and store-failure behavior.

### 22.2. Gateway and Network

- [ ] Edge/NGINX/WAF enforces per-route body, timeout, request, and connection caps.
- [ ] Origin nodes are not directly reachable publicly; no path bypasses gateway policies.
- [ ] Trusted-proxy chains and forwarded headers are tested against IP spoofing.
- [ ] Users behind NAT are not collapsed into one key when identity-level fairness is required.
- [ ] Multiple gateway instances are not mistaken for a shared counter when state is local.
- [ ] Load shedding, rate limits, and circuit breakers have explicit policies during true overload.
- [ ] Settings account for HTTP/2, WebSocket/gRPC, long polling, and health endpoints.
- [ ] Gateway limits do not accidentally mask or substitute for API domain quotas.

### 22.3. Servlet, WebFlux, and Data Layer

- [ ] Security chain/`WebFilter` order is verified by tests; limiters are not double-registered.
- [ ] Authenticated keys come from verified security principals/claims.
- [ ] Unauthenticated login/token traffic is throttled **before or during** authentication.
- [ ] No blocking Redis I/O runs on the Reactor event loop.
- [ ] Local maps enforce TTLs/caps; multi-node production uses shared state or explicitly documents per-node policies.
- [ ] Redis/limiter updates are atomic with intentional timeout, retry, and failover handling.
- [ ] Explicit fail-open, fail-closed, or degraded policies exist per route.
- [ ] Resource-creating actions use transactional quotas/reservations, not request counters alone.
- [ ] Worker queues and active jobs enforce concurrency caps, cancellation, recovery, and cleanup.
- [ ] Request, multipart, and file limits prevent any single request from exhausting resources.
- [ ] Logs never record raw auth tokens, API keys, sensitive PII, or full queries as metric labels.

### 22.4. API Responses, Tests, and Operations

- [ ] `429` follows a clear contract with `Retry-After` in proper units where estimable.
- [ ] `401`/`403`/`413`/`429`/`503` and their emitting layers are clearly separated.
- [ ] Clients use backoff + jitter, retry caps, and idempotency keys for unsafe operations.
- [ ] Unit tests verify algorithms with fake clocks and concurrency.
- [ ] MockMvc/WebTestClient tests check roles, `429`, key isolation, and absence of double-counting.
- [ ] Integration tests verify real Redis TTL/atomicity, multi-instance consistency, and failover behavior where required.
- [ ] Ingress/egress tests verify no direct-to-app bypass or forged forwarded IP works.
- [ ] Authorized staging load tests measure accepted/rejected rates, latency, CPU, and Redis metrics.
- [ ] Shadow rollouts, feature flags, tuning procedures, and rollback plans are ready.
- [ ] Alerts distinguish successfully blocked abuse from legitimate-user false positives.
- [ ] Runbooks exist for raising trusted-partner limits and monitoring downstream impact.

## 23. Practice Exercise: Protecting a Multi-Tenant Upload and Search System

**Context:** A Spring Boot app serves 100 tenants, each with many users. Search is usually light, yet complex queries burn heavy CPU; uploads cap at 5 MiB/file and 8 MiB/request; report exports run in a separate queue. The system runs two app nodes behind one NGINX gateway. Users in one office share a public IP. A tester finds they can evade rate limits by constantly changing the query string.

### 23.1. Tasks

1. Diagram Browser → NGINX → Spring Security (Servlet or WebFlux) → App limiter → DB/storage/jobs.
2. Specify **limit dimensions** for login, search, upload, and reports: IP, principal, tenant, operation, bytes, and active jobs.
3. Implement `LocalTokenBucket` (burst 5, refill 1/s) and test it with a fake clock and concurrent unit test.
4. Write a Servlet filter running after role authorization on `GET /api/search`, returning `429` + `Retry-After` without calling the controller when empty.
5. Write a Reactive `WebFilter` with the same policy, staying non-blocking and avoiding double chain execution on empty Publishers.
6. Write MockMvc/WebTestClient tests for missing roles, exceeded limits, and two users with isolated buckets.
7. Explain why two app nodes with local state **do not enforce a global cap**.
8. Design an atomic Redis Lua counter or suitable rate-limit store and test multiple clients incrementing one key concurrently.
9. Configure NGINX `limit_req_zone`/`limit_req` for `POST /api/login`, specifying trusted-real-IP rules and NAT caveats.
10. Send requests with forged `X-Forwarded-For` headers and verify the trusted-IP key cannot be spoofed.
11. Add per-tenant report quotas and **queue concurrency**, not just HTTP report-creation rate limits.
12. For uploads, retain file/request byte limits, temp-disk quotas, and in-flight caps instead of relying solely on request frequency.
13. Design the `401`/`403`/`413`/`429`/`503` error contract and client `Retry-After` + jitter handling.
14. Simulate a Redis outage: select fail policies for search vs. reports and measure latency/errors.
15. Route traffic across two app nodes: verify one principal cannot exceed global quotas while the shared store is healthy.
16. Run an **authorized staging-only** load test: observe 429s, DB saturation, Redis latency, fairness, and accepted rate.
17. Emit low-cardinality metrics keyed by policy/version without putting PII or raw API keys into labels.
18. Write a runbook for handling false positives under shared NAT or granting legitimate partner burst increases.

### 23.2. Grading Criteria

| Scenario | Expected Outcome |
| --- | --- |
| Alice sends 5 rapid search requests | Allowed when bucket starts full. |
| Alice sends 6th request immediately | `429` + `Retry-After`; search does not execute. |
| After 1 idle second | One token refills per policy. |
| Bob searches while Alice is throttled | Independent bucket when keyed per user. |
| Alice varies `q` continuously | Does not gain extra buckets because key excludes raw query. |
| User missing `ROLE_SEARCHER` | `403` or proper auth response; limiter does not bypass auth. |
| Alice hits two app nodes | Shared policy prevents doubling quota while datastore is healthy. |
| Forged `X-Forwarded-For` | Does not alter trusted client IP at gateway. |
| Users sharing NAT | Authenticated rate limits keep separate users distinct. |
| Redis timeout | Follows documented fail policy without hanging or blind retries. |
| Report queue full | Jobs rejected/deferred per policy without unbounded queue growth. |
| Single 20 MiB upload request | Blocked by request/file byte cap despite available rate tokens. |
| 100 clients retry simultaneously | Backoff/jitter and global safeguards contain spikes. |
| Direct gateway bypass | Network blocks direct-to-origin routes. |
| k6 / load test | Accepted/rejected counts, latencies, and state consistency are measured directly. |

**Passing criteria:** you can demonstrate with tests and diagrams **who each limit applies to, which operations, at which layer, across which app nodes, how state loss is handled, and which resource is actually protected**.

## 24. Summary

Five key principles:

1. **Rate limiting controls frequency/cost, not authentication, CSRF, or all resource exhaustion.** Every request still needs validation, authorization, and byte/time/CPU budgets.
2. **Enforce limits across appropriate layers.** Gateways drop coarse floods before Java; Spring Security and app code key by trusted principal/tenant; services and workers guard durable quotas and jobs.
3. **Algorithms and state scopes must match the contract.** Token buckets handle burst/refill, sliding windows bound rolling intervals, semaphores cap in-flight work, and transactional quotas govern capacity/credits. Per-JVM state is never global state.
4. **Identity keys and fail policies are security controls.** Never trust internet-supplied forwarded headers or raw URLs as keys, enforce TTLs and cardinality caps, and never let Redis outages become silent bypasses.
5. **Test at each boundary.** Fake clocks and concurrent unit tests verify local algorithms; MockMvc/WebTestClient verify chain/order/429; Redis, multi-node, network, and load tests verify distributed enforcement and operational impact.

The most useful review question is:

> **"If one legitimate customer sends traffic at the maximum allowed rate while an adversary spreads traffic across IPs and nodes, where does the authoritative state live and what rejects requests before expensive resources are consumed?"**

## References

- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): URL/method authorization and `AuthorizationFilter`.
- [Spring Security — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain and custom filter placement.
- [Spring Security — Reactive WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): authorization in WebFlux.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF token handling in browser apps.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and tokens.
- [Spring Framework — WebFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebFilter.html): Reactive filter contract.
- [Spring Framework — OncePerRequestFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): Servlet filters and async dispatch.
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `limit_req_zone`, `limit_req`, burst, and status codes.
- [NGINX — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): limits per connection key.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted source IPs and forwarded client addresses.
- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/): atomic script execution and caveats.
- [Redis — INCR command](https://redis.io/docs/latest/commands/incr/): atomic counters and rate-limiter patterns.
- [HTTP — RFC 6585, Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests`.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): `Retry-After` and status semantics.
- [IETF — RateLimit Fields for HTTP, RFC 9333](https://www.rfc-editor.org/rfc/rfc9333): HTTP rate-limit header fields (verify spec/version during implementation).
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource exhaustion and layered mitigations.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): throttling and login abuse prevention.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling and avoiding account enumeration.
- [OWASP — API Security 2023: Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): quotas, costs, and API resource limits.
- [Project Reactor — Reactor 3 Reference Guide](https://projectreactor.io/docs/core/release/reference/): Reactive cancellation, `doFinally`, and non-blocking pipelines.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): `WebTestClient` security mutators.
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): testing Spring Security Servlet filters.
