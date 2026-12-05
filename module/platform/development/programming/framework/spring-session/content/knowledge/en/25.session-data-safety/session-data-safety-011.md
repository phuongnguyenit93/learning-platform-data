# Limiting Session Creation to Prevent Memory or Store Exhaustion

Spring Session lets multiple application instances persist `HttpSession` into a shared Redis or JDBC store. When logins spike, bots continuously trigger new sessions, or the application accidentally creates a session on every request, the session store can rapidly grow in key/row count and total volume. The result can be Redis hitting `maxmemory`, database disks filling up, or connection pools saturating—affecting legitimate logged-in users as well.

Limiting session creation requires layered design: create sessions only when genuinely needed, cap concurrent sessions per account, rate-limit session creation per client, set sensible timeouts, cap attribute sizes, and protect Redis/JDBC capacity. Spring Session provides repositories and session lifecycles; system-wide or per-tenant quota policies typically must be added by the application.

## 1. Why Can Sessions Exhaust Resources?

### 1.1. Growing Session Counts

A session is typically created when the application needs to retain state across multiple requests—such as after login, when storing a CSRF token, starting an OAuth2 authorization flow, or calling `request.getSession()`. If a public endpoint inadvertently creates a session on every request, crawlers or bots can spawn hundreds of thousands of sessions without logging in.

Session counts grow from multiple sources:

- Real users logging in across multiple devices/browsers.
- Anonymous sessions created before login or during shopping cart flows.
- Bots hitting session-creating endpoints.
- Clients dropping cookies so every request creates a brand-new session.
- Overly long session timeouts or failing cleanup tasks.
- Early session creation in filters/controllers even when a request needs no state.

### 1.2. Growing Individual Session Size

Session count is not the only factor. A single session can hold many objects or large object graphs:

- Product catalogs or full search results.
- JPA entities and loaded associations.
- DTOs containing images, large payloads, or duplicated data.
- `SecurityContext` with an oversized custom principal.
- Stale snapshots that are no longer used.

Larger sessions increase Redis memory, database disk usage, network bandwidth, and serialization/deserialization time. A seemingly simple request may write far more bytes than expected.

### 1.3. Impact on Redis and JDBC

| Session Store | Exhaustible Resources | Common Symptoms |
|---|---|---|
| Redis | `maxmemory`, RAM for keys/indexes, replication buffers, network, and connections | Write commands fail on OOM, eviction drops sessions, latency spikes |
| JDBC | Disk, transaction logs/WAL, indexes, connection pools, IOPS | Slow inserts/updates, protracted cleanup, lock contention, pool exhaustion |
| Both | Serialization/deserialization CPU, network, and concurrent session volume | Elevated p95/p99, request timeouts, users forced to log in again |

Spring Session does not automatically impose a global quota across Redis or a database. Application-level limits must be combined with capacity planning and storage-layer resource bounds.

## 2. Create Sessions Only When Genuinely Needed

### 2.1. Avoid Unconditional `getSession()` Calls

In the Servlet API:

- `request.getSession()` creates a new session if the request has none.
- `request.getSession(true)` behaves identically.
- `request.getSession(false)` retrieves only an existing session; returns `null` if none exists.

On endpoints that merely read login state or check whether a session exists, call `getSession(false)` instead of accidentally creating a new session.

```java
@GetMapping("/health/ping")
public String ping(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    return session == null ? "no-session" : "session-present";
}
```

Do not call `getSession()` inside a global filter on every request just for logging or timing. Doing so turns static traffic like CSS, images, favicons, and health checks into a massive source of session creation.

### 2.2. Set Spring Security's Session Creation Policy

`SessionCreationPolicy` controls how Spring Security uses `HttpSession`:

| Policy | Spring Security Behavior | When Appropriate |
|---|---|---|
| `ALWAYS` | Always creates a session | Apps genuinely requiring a session on every request; evaluate cost carefully |
| `IF_REQUIRED` | Creates only when Security features require it | Traditional web apps using form login, request cache, or session-backed CSRF |
| `NEVER` | Never proactively creates a session, yet may use an existing one | Apps avoiding Security-initiated sessions while accepting sessions created elsewhere |
| `STATELESS` | Security neither creates sessions nor uses sessions for SecurityContext | APIs authenticated by bearer tokens, independent of `HttpSession` |

Example for a stateless API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt())
            .build();
    }
}
```

This example targets APIs using bearer JWTs; do not apply it blindly to cookie/session-based web UIs. `STATELESS` governs only how Spring Security stores authentication state. Application code or third-party libraries can still call `request.getSession()` and create sessions if left unchecked.

### 2.3. Separate Security Chains for APIs and Web UIs

A single application can serve both session-based web pages and stateless APIs. Separate `SecurityFilterChain` beans by matcher with explicit ordering. Sessionless APIs should never inadvertently inherit form login, request caches, or session-backed CSRF token repositories meant for the web UI.

Do not disable CSRF broadly just to reduce sessions. Cookie-authenticated apps still need proper CSRF handling. For bearer-token APIs that browsers do not attach automatically, choose a CSRF policy suited to how credentials are transmitted.

### 2.4. Components That Can Unintentionally Create Sessions

Audit these places:

- `HttpSessionRequestCache` saving the original request for post-login redirect.
- `HttpSessionCsrfTokenRepository` storing CSRF tokens in the session.
- OAuth2/OIDC authorization request repositories storing state in the session.
- Form login and session authentication strategies.
- Controllers or services calling `getSession()`.
- Filters storing flash messages or navigation metadata.
- Third-party libraries accessing `HttpSession`.

Not every component that creates a session is a bug. Identify which routes legitimately need sessions and prevent session creation on stateless public routes.

## 3. Configure Timeouts and Clean Up Expired Sessions

### 3.1. Choose an Appropriate `maxInactiveInterval`

Spring Session uses an inactivity timeout: a session expires when no active requests arrive within the configured interval. Longer timeouts result in more concurrent live sessions.

Example 30-minute configuration:

```yaml
spring:
  session:
    timeout: 30m
```

Or configure directly on the Redis Servlet repository:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class SessionConfiguration {
}
```

Timeout values must reflect business needs and security risk. Banking or admin applications may demand shorter timeouts; lengthy data-entry workflows should use durable draft persistence rather than extending sessions indefinitely.

### 3.2. Server-Side Timeout Differs from Cookie Lifetime

A session cookie can be a browser-session cookie while the repository enforces its own `maxInactiveInterval`. Clearing the cookie when closing the browser does not guarantee the server immediately deletes the session; conversely, a lingering cookie does not make an expired session valid again.

Never rely on cookie `Max-Age` as a store cleanup mechanism. The repository is the authority on whether a session remains valid. When budgeting storage, count sessions that have expired yet are awaiting physical cleanup.

### 3.3. Redis Expiration and Cleanup

Spring Session Redis sets TTLs on session-related keys. With indexed repositories, expiration keys and session hashes may be retained for an extra grace buffer to handle events and index cleanup. Consequently, observed key counts at any instant can exceed active valid session counts.

Monitor:

- Active session count per repository/index.
- Session key and expiration key counts in the namespace.
- TTL/expiration lag.
- Redis memory used, fragmentation, and eviction count.
- Session creation and deletion rates.

Never delete internal Spring Session keys via pattern scans in the request path. When anomalous cleanup is needed, use repository APIs or tested maintenance procedures.

### 3.4. JDBC Cleanup

With `JdbcIndexedSessionRepository`, `EXPIRY_TIME` marks expiration. The cleanup task deletes expired rows from `SPRING_SESSION`; foreign keys can cascade-delete matching attributes in `SPRING_SESSION_ATTRIBUTES`.

If cleanup is disabled, failing, or lagging, expired rows keep consuming disk and index space. Monitor expired row counts, cleanup duration, rows deleted per run, and query plans on `EXPIRY_TIME`. For large tables, batched cleanup or a dedicated job tuned to database capacity may be needed.

## 4. Limit Concurrent Sessions per Account

### 4.1. Use Spring Security Concurrent-Session Control

Spring Security can limit concurrent sessions per principal. When running Spring Session across multiple instances, use `SpringSessionBackedSessionRegistry` paired with a repository implementing `FindByIndexNameSessionRepository` so the registry queries sessions from the shared store.

Example capping at three sessions per account:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
public class ConcurrentSessionConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http, SessionRegistry sessionRegistry) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .formLogin(form -> form.permitAll())
            .sessionManagement(session -> session
                .maximumSessions(3)
                .sessionRegistry(sessionRegistry))
            .build();
    }
}
```

When the limit is exceeded, the default behavior can mark the oldest session expired so its next request is handled by `ConcurrentSessionFilter`. To reject the new login instead of invalidating the old session, use `maxSessionsPreventsLogin(true)` in supported Spring Security versions.

### 4.2. Requirements for the Principal Index to Work

The repository must store the principal name in the session. `PrincipalNameIndexResolver` can extract the name from `SecurityContext` or the principal index attribute. If your application uses custom authentication, verify `findByPrincipalName(username)` returns all expected sessions.

Never use a local `SessionRegistryImpl` for cluster-wide limits when different instances can handle logins. Local registries undercount sessions created on other nodes.

### 4.3. Per-Account Limits Are Not Global Quotas

`maximumSessions(3)` caps sessions for a single principal. It does not cap total anonymous sessions, total logged-in accounts, or total bytes in Redis/JDBC. A bot can still create vast numbers of anonymous sessions prior to authentication if the application allows it.

Therefore, combine per-principal quotas with IP/device rate limits, anonymous session caps, and global capacity guards when workload demands it.

## 5. Admission Control and Session Creation Quotas

### 5.1. Restriction Layers

A typical design combines:

| Layer | Quota Key | Goal |
|---|---|---|
| Edge/WAF/API gateway | IP, subnet, route, client identity | Block bots and bursts before requests reach the app |
| Application pre-session creation | IP, device token, or anonymous flow | Prevent public endpoints from spawning unbounded sessions |
| Spring Security | Principal/account | Cap authenticated sessions per account |
| Distributed admission control | Tenant, whole app, or user group | Keep session count within budgeted capacity |
| Redis/JDBC | Memory, disk, connections, query capacity | Protect storage infrastructure when app quotas fail or overflow |

No single limit replaces every layer. For instance, IP rate limiting cannot stop one user from spawning sessions across many IPs; per-principal limits cannot stop an anonymous session flood.

### 5.2. Setting Global and Per-Tenant Quotas

Suppose the system has a hard budget of 200,000 active sessions. Set an operational quota lower—say 150,000—to keep headroom for growth, rolling deployments, and auxiliary keys. Large tenants can receive dedicated quotas, provided the sum of tenant quotas cannot overrun global capacity.

A quota table might look like:

| Scope | Example Quota | When Exceeded |
|---|---:|---|
| Global application | 150,000 sessions | Reject non-essential new session creation, raise alerts |
| Single tenant | 20,000 sessions | Return tenant-specific quota error |
| Single principal | 3 authenticated sessions | Apply concurrent-session policy |
| Single IP | 30 creations/logins in 5 minutes | Rate limit or require challenge |

Numbers are illustrative only. Real quotas must derive from measured payloads, RAM/disk, key/row counts, and peak traffic.

### 5.3. Admission Checks Must Precede Session Creation/Save

If quotas are checked after calling `request.getSession()` or after the repository saves the session, the system has already spent resources before rejecting. Place the admission gate before session creation in login flows or before endpoints creating anonymous sessions.

For Servlet authentication, integrate per-principal checks into the session authentication strategy or login orchestrator. For anonymous sessions, place a filter/handler ahead of code calling `getSession()` and scope it only to routes that genuinely need sessions. Ensure alternative session-creation paths are governed too.

### 5.4. Avoid Non-Atomic Check-Then-Act

This pattern is unsafe under concurrent load:

```text
if (countSessions() < limit) {
    createSession();
}
```

Two nodes can simultaneously observe one remaining slot and both create sessions, overshooting the quota. This is a race condition between check and write.

Instead, perform an atomic slot reservation in a shared store—for example, a Redis Lua script, a JDBC transaction/row lock, or a dedicated quota service. Create the session only after reservation succeeds. If session creation fails, release the reservation; if a process crashes between reserve and create, reservations need leases/TTLs to self-expire.

### 5.5. Lease-Based Reservation Model

An admission service can expose an API:

```java
public interface SessionAdmissionService {

    Reservation reserve(String scope, String requestId);

    void confirm(Reservation reservation, String sessionId);

    void release(Reservation reservation);
}
```

Flow:

1. `reserve` atomically checks the quota and issues a short-TTL reservation.
2. The application creates and saves the session in the Spring Session repository.
3. `confirm` binds the reservation to the session ID or increments the confirmed counter.
4. If saving the session fails, `release` the reservation.
5. A reconciliation job expires stale leases and compares quotas against actual sessions.

`requestId` makes retries idempotent. Never hold reservations indefinitely if requests cancel or nodes crash.

### 5.6. Redis Lua Example for Atomic Quotas

For a simple quota, a Redis counter and script can check and increment in one atomic step:

```lua
-- KEYS[1]: quota counter key
-- ARGV[1]: maximum allowed reservations
-- ARGV[2]: reservation TTL in seconds
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local maximum = tonumber(ARGV[1])

if current >= maximum then
    return 0
end

local nextValue = redis.call('INCR', KEYS[1])
if nextValue == 1 then
    redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
end
return 1
```

This only illustrates a TTL-backed reservation counter, not a complete production quota service. A TTL on the shared counter itself can reset quotas improperly when reservations have varying lifetimes; releases must also be idempotent and never decrement twice. Production quotas typically store individual reservation IDs in a Redis Set/Hash or use Lua scripts managing per-reservation leases alongside a reconciliation job.

Redis Cluster requires all keys touched by a Lua script to reside in the same hash slot. Design keys by tenant/scope with appropriate hash tags, and test scripts against the real topology.

## 6. Rate-Limiting Session Creation and Stopping Session Floods

### 6.1. Edge Rate Limiting

A WAF or API gateway can rate-limit requests by IP, route, and client fingerprint before requests reach the application. Apply tighter limits to session-creating endpoints such as login, cart initialization, OAuth2 authorization initiation, or CSRF token issuance endpoints.

Do not treat IP as a unique user identifier because NAT/VPNs aggregate many real users behind one IP. Combine IP, account, non-sensitive device cookies, and request behavior while avoiding excessive fingerprinting or storing unneeded identifying data.

### 6.2. Application-Level Rate Limiting

When rate limiting depends on authentication state, use distributed buckets such as a Redis token bucket or sliding window. Counters must be shared across nodes; an in-instance `ConcurrentHashMap` cannot enforce a cluster-wide quota.

Rate limiters should return `429 Too Many Requests` with `Retry-After` when appropriate. Never create a session merely to store rate-limit counters; doing so makes the anti-flood control generate even more sessions.

### 6.3. Handling Clients That Drop Cookies

A client might discard cookies after every response, causing the server to miss the old session ID and mint a new session on the next request. Monitor new-session rates relative to client/request counts and missing-cookie rates. For legitimate browsers, inspect Domain, Path, Secure, SameSite, reverse proxies, and CORS before concluding a client intentionally discards cookies.

Never enable unconditional session creation on all requests as a workaround for cookie bugs. Doing so can amplify a session flood.

## 7. Limiting Session Size

### 7.1. Store Minimal Data

Sessions should hold small, essential data linking state across requests. Instead of storing an entire order or entity graph, store the ID and query durable storage when needed.

Example:

```java
// Avoid: storing an entire entity graph or large result list.
session.setAttribute("order", orderEntity);

// Prefer: storing a small reference and querying data when needed.
session.setAttribute("currentOrderId", orderId);
```

Never store `HttpServletRequest`, `DataSource`, services, repositories, streams, file handles, or node-bound objects. They serialize poorly, bloat payloads, or break compatibility across releases.

### 7.2. Enforce a Byte Budget per Session

Applications can define budgets—for example, under 16 KB for standard sessions and under 64 KB for special workflow sessions. This is an application policy, not a Spring Session default limit. Measure serialized payload sizes in tests and production using safe metrics.

Avoid serializing the entire session solely to measure size on every request, as measurement itself adds CPU and memory overhead. Measure at save points, sample a fraction of requests, or use a serializer wrapper tracking byte counts.

### 7.3. Cap Attribute and Collection Counts

Never let clients submit unbounded arrays and store them directly into the session. Validate element counts, string lengths, nested object counts, and graph depth. For large data, use databases/object storage and keep only references in the session.

## 8. Protecting Redis from Memory Exhaustion

### 8.1. Capacity Planning

Estimate memory with:

\[
M_{sessions} \approx N_{active} \times (S_{payload}+S_{key/index}+S_{overhead})
\]

Where:

- `N_active`: existing sessions, including expired sessions awaiting cleanup.
- `S_payload`: average serialized attribute size.
- `S_key/index`: session keys, expiration keys, and auxiliary indexes if any.
- `S_overhead`: Redis metadata, allocator, fragmentation, and data-structure overhead.

For example, 100,000 sessions with an average 8 KB payload already amount to roughly 800 MB of raw payload alone. Actual memory is higher due to keys, object overhead, fragmentation, replication, and buffers. Benchmark with representative workloads instead of merely multiplying JSON sizes.

### 8.2. Choose `maxmemory` and Eviction Policy Deliberately

Redis provides `maxmemory` and eviction policies. Because sessions hold critical authentication state, automatic eviction of session keys can randomly log users out. Evaluate policies against your architecture:

- Dedicated session Redis prevents business caches from consuming the session budget.
- `noeviction` fails new writes when hitting the limit instead of silently dropping keys; the application must monitor and handle write errors.
- `allkeys-*` policies can evict non-TTL keys too; `volatile-*` selects only among keys with expirations yet can still evict TTL-backed sessions.
- Never treat eviction as a proper business session cleanup mechanism.

Pick a policy matching availability and security requirements, and test behavior when Redis reaches `maxmemory`. Alert well before limits are hit rather than waiting for write failures.

### 8.3. Separate Session Redis from Ephemeral Caches

If caches are regenerable while sessions are non-recoverable, separate them into distinct instances/clusters or at least isolated resource budgets and policies. Sharing one Redis with a cache eviction policy risks session keys getting evicted under memory pressure.

### 8.4. Monitor Memory and Evictions

Track `used_memory`, `used_memory_peak`, `maxmemory`, `mem_fragmentation_ratio`, `evicted_keys`, `expired_keys`, rejected writes, connected clients, and latency. Exact metric names vary by exporter. Alert on growth trends and time-to-capacity.

## 9. Protecting JDBC from Unbounded Growth

### 9.1. Cleaning Up Expired Sessions

The JDBC repository stores sessions and attributes in two tables. Each session attribute is typically one row in the attributes table. If the application spawns many sessions or stores many attributes, `SPRING_SESSION_ATTRIBUTES` can grow faster than the session table itself.

Ensure the cleanup job runs, the `EXPIRY_TIME` index exists, and the database has sufficient room for tables, indexes, transaction logs/WAL, and backups. Monitor expired row counts and cleanup latency.

### 9.2. Batched Cleanup and Database Load

Deleting too many sessions in a single transaction can cause locks, large WAL spikes, and impact normal requests. At high scale, consider batched jobs bounded by expiry ranges with per-batch commits. When overriding default cleanup queries, preserve exact semantics, attribute cascades, and compatibility with your database vendor.

### 9.3. Connection Pools When Scaling Out

With 10 instances each opening a 30-connection pool, total potential connections reach 300 before counting jobs, admin tools, and other services. Sum connection budgets across the entire cluster and cap per-node pools. When the database slows down, pool exhaustion can time out requests and trigger retry storms.

## 10. Managing Anonymous Sessions and Login Flows

### 10.1. Anonymous Sessions Should Not Live Forever

Some applications require pre-login carts or OAuth2 state. Set shorter timeouts for anonymous flows when architecture permits, cap creation per IP/device, and move cart data to appropriate persistent storage when longer lifetimes are required.

Never create a fresh anonymous session on every page view. Reuse valid session cookies and create sessions only when the flow truly requires them.

### 10.2. Merging Anonymous Sessions After Login

After login, an application may transfer an anonymous cart to the account. Verify data ownership, rotate the session ID per session fixation protection, and delete or mark merged legacy anonymous data. Avoid retaining two oversized sessions unnecessarily.

### 10.3. Prevent Login Retries from Creating Multiple Reservations/Sessions

Clients may retry logins on timeout. Use request correlation/idempotency for admission reservations and authentication handling so retries do not claim multiple quota slots or create duplicate sessions. Release reservations if authentication fails or session saving errors out.

## 11. Testing Limits and Load Pressure

### 11.1. Testing Zero Unintended Session Creation

Send repeated requests to health checks, static resources, public read-only endpoints, and stateless APIs. Verify repository session counts do not climb. Audit `getSession(false)` usage and `SessionCreationPolicy` across every security chain.

### 11.2. Testing Per-Principal Quotas

1. Configure `maximumSessions(3)`.
2. Log into the same account across three browsers/clients.
3. Attempt logging in on a fourth client.
4. Verify the configured policy applies: expiring the oldest session or rejecting the new login.
5. Repeat with logins routed across different instances.

### 11.3. Testing Global Admission Quotas

Have multiple nodes concurrently request session creation when only one quota slot remains. Only one request may reserve successfully. Verify release when session creation fails, lease expiration when a node crashes, and idempotent retries using the same request ID without double-counting quota.

### 11.4. Testing Session Floods

Run load tests spawning anonymous sessions across varied IPs/clients, cookie-dropping clients, and login bursts. Track new sessions/sec, active sessions, memory/disk, cleanup lag, evictions, and latency. Verify rate limiters return `429` or appropriate responses without creating extra sessions.

### 11.5. Testing Oversized Payloads

Create sessions with DTOs within budget and exceeding budget. Verify the application rejects or trims data prior to saving. Measure serialization time, bytes written, and repository latency.

### 11.6. Testing Storage Saturation

In an isolated test environment, simulate Redis near `maxmemory` or a database near disk/pool limits. Confirm pre-threshold alerts fire, write failures are handled safely without falling back to local sessions, and existing users are not granted access based on default fallback state.

## 12. Monitoring and Alerting

| Metric | Meaning | Alert When |
|---|---|---|
| Session create rate | Rate of new session creation | Spikes sharply above baseline |
| Active session count | Number of live sessions | Approaches quota or climbs continuously |
| Average/max payload bytes | Session size | Increases after a release or breaches budget |
| Session save failures | Repository write errors | OOM, timeout, or serialization errors appear |
| Redis memory/headroom | Remaining capacity | Falls below configured operational threshold |
| Redis evicted keys | Keys evicted | Any unexpected eviction in the session store |
| JDBC expired row backlog | Expired rows awaiting cleanup | Backlog grows or cleanup lag exceeds threshold |
| JDBC pool active/pending | Connection pressure | Pending count rises, pool nears exhaustion |
| Admission rejected | Requests denied by quota | Spikes suddenly or a tenant exceeds normal levels |
| Session lookup misses | IDs missing sessions | Spikes abnormally after deploy or failover |

Never log or emit raw session IDs, cookies, access tokens, or full session attributes in logs/metrics. Use normalized tenant IDs or buckets, request IDs, and outcomes; avoid high-cardinality metric labels.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Redis keys grow steadily despite few logins | Public endpoint creates sessions per request or clients drop cookies | Inspect `getSession()`, cookies, and session create rate |
| Anonymous session flood | Bots hit pre-auth session-creating routes | Rate-limit at WAF/gateway and add pre-creation admission filters |
| Redis OOM under traffic spike | Missing quotas, large payloads, or long TTLs | Apply capacity planning, quotas, smaller payloads, and tuned timeouts |
| Users randomly logged out when Redis fills | Eviction policy drops sessions or unmonitored writes/expirations | Use intentional eviction policy, dedicated Redis, and eviction alerts |
| JDBC tables grow endlessly | Cleanup job disabled/failing or query skips index | Check cron, `EXPIRY_TIME`, query plans, and batch cleanup |
| One principal exceeds session limit | Local registry or concurrent login race condition | Use `SpringSessionBackedSessionRegistry` and test multi-node |
| Global quota still exceeded | Non-atomic check-then-act | Use atomic reservations via Redis script/DB transaction |
| Quota leaks after node crash | Reservations lack leases or release logic | Use TTL leases, idempotency, and reconciliation |
| `STATELESS` still spawns sessions | App code or libraries call `getSession()` | Find all call sites and audit filter chains |
| Session payload balloons after release | Added object graphs or heavy principals | Measure bytes, store IDs instead of entities, and set budgets |
| Login retries spawn duplicate sessions | Non-idempotent retries | Use correlation/idempotency keys and stateful reservations |

## 14. Rollout Process for Session Creation Limits

1. Measure baseline: session create rate, active count, payload size, TTL, and storage headroom.
2. Identify which routes genuinely need sessions; use `getSession(false)` for read-only checks.
3. Separate stateless APIs from web sessions using appropriate `SessionCreationPolicy`.
4. Audit request caches, CSRF, OAuth2, and filters capable of creating sessions.
5. Tune `maxInactiveInterval` and verify Redis TTL/JDBC cleanup works.
6. Use `maximumSessions` with `SpringSessionBackedSessionRegistry` to cap per-principal sessions.
7. Enforce IP/route rate limits and admission gates on anonymous/session creation.
8. When global/tenant quotas are needed, implement atomic reservations, leases, idempotency, and reconciliation.
9. Cap session size and attribute counts; store IDs instead of large object graphs.
10. Capacity-plan Redis/JDBC, connection pools, indexes, eviction policies, and cleanup.
11. Test bursts, cookie-dropping clients, concurrent logins, node crashes, and storage saturation.
12. Monitor quotas, session create rates, payload bytes, evictions, cleanup lag, and write failures.

Effective session creation limiting begins by not creating sessions unnecessarily, then capping sessions per principal and rate-limiting at the edge. When systems require global or per-tenant quotas, use atomic admission reservations that recover cleanly from crashes. Combining timeouts, payload budgets, Redis/JDBC capacity planning, and observability enables Spring Session to scale across many instances without session floods or bloated payloads exhausting the shared store.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — Redis Configuration and Expiration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration and Cleanup](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session API — FindByIndexNameSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FindByIndexNameSessionRepository.html)
- [Spring Session — Spring Security Integration](https://docs.spring.io/spring-session/reference/spring-security.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Data Redis — RedisTemplate, Serialization and Connection](https://docs.spring.io/spring-data/redis/reference/redis/template.html)
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis — Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
