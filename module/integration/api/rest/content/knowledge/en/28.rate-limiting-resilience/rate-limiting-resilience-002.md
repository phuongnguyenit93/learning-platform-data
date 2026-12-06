# Scoping limits by user, tenant, IP, or operation

## 1. One requests/minute number does not solve everything

Suppose a retail platform REST API enforces **100 requests/minute**. The first question is not choosing Redis or an algorithm, but: **100 requests from whom, counted across which operations, and over what time window?**

- Counting **by IP** can cause hundreds of users sharing an office network/NAT to block one another.
- Counting **by account** allows a single customer to create multiple accounts to bypass infrastructure limits.
- Counting **by tenant** allows a large tenant's data-sync job to exhaust the budget for all other users in that same tenant.
- Counting **by operation** means `POST /v1/reports` taking several seconds of CPU/DB should not be treated identically to `GET /v1/health`.

~~~http
GET /v1/orders?status=PAID&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Accept: application/json

HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too Many Requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Rate limit exceeded for this operation; please try again later."
}
~~~

`429 Too Many Requests` indicates the request was rejected due to a **limit**, not invalid JSON or failed authentication. `Retry-After` gives the server-suggested wait time; clients still need deadlines, retry budgets, and idempotency. Never include tokens, another tenant's quota information, or internal storage keys in the error body.

This lesson belongs to the **Rate limiting and resilience** chapter of **INTEGRATION_API_REST**: designing REST APIs around resources/URIs/methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and Java/Spring testing. The focus is **choosing the right limit subject (scope) and counter key**; token buckets, Redis, and HTTP responses are merely enforcement mechanisms for that policy.

## 2. Separating five concepts before designing

| Concept | Question answered | Example |
|---|---|---|
| **Scope** | Which requests share a single budget? | user, tenant, API client, IP, operation |
| **Identity/key** | Which “budget owner” does this request belong to? | `(tenantId, subjectId)` from verified principal |
| **Policy** | How much is allowed, at what rate and burst? | 60 tokens/minute, max burst 20 |
| **Cost** | How many tokens does each request consume? | Cheap GET = 1; export creation = 10 |
| **Enforcement point** | Check at gateway, service, or both? | IP at ingress; user+tenant at API |

**Scope is not authorization.** A user allowed to view orders can still run out of quota; a user with remaining quota still cannot view another tenant's orders. Rate limiting does not replace authentication, resource ownership, or BOLA protection.

A single request can be bound **simultaneously by multiple policies**. For example, one `POST /v1/reports` may be subject to global, tenant, user, and export-operation budgets. Staying within *one* key's limit does not guarantee all remaining limits allow the request.

### 2.1. Three easily conflated goals

1. **Fairness:** prevent one user/tenant from starving others of resources.
2. **Abuse prevention:** curb brute-force, enumeration, spam, scraping, and mass account creation.
3. **Resilience/cost control:** protect CPU, DB, queues, downstream APIs, and operation costs.

Fairness may require soft quotas and plan tiers; brute-force needs identity combined with IP/device and behavioral detection; resilience needs **concurrency limits**, queue backpressure, and circuit breakers alongside requests/time. Do not expect a single IP-based token bucket to solve all three.

## 3. Scoping by user, tenant, IP, and operation

### 3.1. By authenticated user

**Suitable for:** interactive APIs, preventing one account from calling too fast, and ensuring each person gets a share of the budget. Typical keys are `(issuer, subject, tenant)` or a verified internal user ID; **never** use raw `Authorization` headers, JWT `jti`, or access-token strings as keys because tokens refresh and rotate continuously.

~~~text
scope=USER
key=(trustedTenantId, trustedSubjectId)
policy=100 requests / 60 seconds; burst=20        # illustrative numbers
~~~

Avoid using email as a key: emails can change, contain PII, and leak in metrics/Redis dumps. If multiple OAuth clients act under one user, consider adding `client_id` to partition budgets by app **when policy needs that distinction**; avoid accidentally resetting quotas merely because an access token was reissued.

**Limitation:** attackers creating multiple accounts can distribute load. Therefore, user limits usually need to pair with tenant/global limits or signup/login controls.

### 3.2. By tenant/organization

**Suitable for:** multi-tenant SaaS, subscription tiers, downstream budgets, and “noisy neighbor” protection. The key is the **tenant ID bound to the principal via server-side policy**, not client-asserted `X-Tenant-Id` or `?tenantId=...` without membership verification.

~~~text
scope=TENANT
key=trustedTenantId
policy=1,200 requests / 60 seconds
~~~

A tenant with 200 employees can exhaust a shared budget; combining per-tenant with **per-user** balances fairness across tenants and within a tenant. If a tenant upgrades its plan, the policy resolver fetches entitlements from trusted data with explicit cache/versioning and TTLs; a client header claiming “plan=premium” must never grant higher quota.

When users can switch between multiple tenants, resolve the **active tenant** through an authenticated/authorized mechanism. Keys must be stable per tenant; never accidentally charge tenant A's traffic to tenant B or allow users to spoof tenant IDs to bypass quotas.

### 3.3. By IP address

**Suitable for:** anonymous requests, protecting login/signup, and a first edge layer to reduce abuse. IP can be a supplementary signal, but it is **not a user identity**: NAT, CGNAT, proxies, mobile networks, and IPv6 privacy addresses cause IP sharing and rotation.

~~~text
scope=IP
key=canonicalClientIpFromTrustedEdge
policy=30 requests / 60 seconds for anonymous login  # illustrative numbers
~~~

Behind a reverse proxy/CDN, the TCP peer address may just be the proxy. Only read `Forwarded`, `X-Forwarded-For`, or provider-specific headers from **proxies in a trusted chain**, after ingress has **stripped/overwritten client-supplied headers**. Never blindly take the first IP in `X-Forwarded-For`; attackers can spoof a different IP per request to evade quotas or lock out victims.

Canonicalize IPv4/IPv6 and avoid expensive reverse hostname lookups; IPv6 prefix policies (e.g., `/64`) are an operational trade-off since they can group innocent devices. Do not retain raw IPs indefinitely in logs/metric labels; enforce access controls and retention under personal data policies.

### 3.4. By operation (operation/route group)

**Suitable for:** APIs with uneven cost and risk. `POST /v1/exports` generates large files, `POST /v1/auth/login` carries brute-force risk, and `GET /v1/orders/{id}` is typically cheaper. **Define operations by route template and HTTP method**, not raw URLs with variable IDs.

~~~text
operation=orders.read
route=GET /v1/orders/{id}

operation=reports.export.create
route=POST /v1/exports
cost=10 tokens
~~~

Never use raw `/v1/orders/o-42` as its own operation key: every ID would get a fresh budget and attackers would just change IDs. Do not lump every `POST` into one operation because login, export, and checkout require distinct policies. For GraphQL or batch endpoints, cost must reflect **actual work** (query complexity, item count), not just a single URI.

### 3.5. Quick decision table

| Scenario | Primary scope | Secondary scope / rationale |
|---|---|---|
| Logged-in user GET order | USER + TENANT | Read operation if queries are expensive |
| Large report export | TENANT + USER + OPERATION | Global concurrency, weighted cost |
| Unauthenticated public search | IP + OPERATION | Global cap, bot detection; accept NAT trade-offs |
| Username/password login | IP + normalized ACCOUNT identifier | Progressive delays, anti-enumeration, risk detection |
| OAuth client credentials (machine-to-machine) | CLIENT_ID + TENANT | No human `sub`; scope/audience per client |
| Inbound partner webhook | PARTNER_ID + OPERATION | Verify signature before trusting identity; IP only assists |
| Health/readiness probes | Separate infrastructure | Never let public user quotas kill health checks |

**Principle:** scope must reflect who drives load, who pays the cost, and who needs protection; designs vary by endpoint and threat model, with no single “one-size-fits-all key.”

## 4. Combining multiple scopes into a tiered policy

### 4.1. Why tenant-only or user-only limits fall short

Consider tenant T with two users: U1 runs a script at 1,000 requests/minute, while U2 is checking out. Limiting only T to 1,200/minute lets U1 eat nearly the whole quota; limiting only per-user to 100/minute allows 100 users together to send 10,000 requests/minute and overload the DB.

A tiered policy for `GET /v1/orders` might look like:

~~~text
Global API:               20,000 requests/min
Tenant T:                  1,200 requests/min
Each user in tenant T:       100 requests/min
Operation orders.search:      30 requests/min/user
Export create:                 5 requests/10 min/tenant
Running exports:           max 2 jobs/tenant
~~~

These numbers are **illustrative examples only**, not universal benchmarks or recommendations. Derive limits from SLOs, baseline traffic, p95/p99 latency, DB capacity, tenant counts, legitimate bursts, endpoint traits, and anti-abuse needs.

### 4.2. Identity and policy resolution flow

~~~mermaid
flowchart TD
    A["HTTP request arrives at edge"] --> B["Resolve client IP via trusted proxy"]
    B --> C["IP/global admission for coarse anti-abuse"]
    C --> D["Authentication & JWT/API key verification"]
    D --> E["Trusted principal + tenant membership"]
    E --> F["Match HTTP method + route template"]
    F --> G["Resolve plan, user, tenant, operation policy"]
    G --> H{"All quotas sufficient?"}
    H -->|No| I["429 + Retry-After + Problem Details"]
    H -->|Yes| J["Reserve quota and run authorization/domain"]
    J --> K["Response per REST contract"]
~~~

**Authentication and quotas can live at different layers:** edge IP policies run before user identification to block bots; user/tenant quotas run **after identity verification**. On failed login there is no principal—only an IP and an *unauthenticated* account string for abuse detection; normalize and protect PII on that account string, and never grant access based on it.

Never use `sub` alone if multiple issuers can emit the same subject ID; include **issuer/tenant/realm** in the key per your threat model. For OAuth machine-to-machine, distinguish an IdP-verified `client_id` from a client-supplied query string. If API keys authorize access, resolve key ID/version to account/tenant **after verifying the secret**, rather than using token prefixes as user keys.

### 4.3. Multi-quota rule: clarify “all-or-nothing” semantics

If a request consumes 1 tenant token and then discovers the user is out of quota, the request is rejected yet the tenant lost quota. This is an undesirable **partial reservation** that can create intra-tenant denial-of-service.

There are three implementation options, whose trade-offs must be documented:

1. **Atomic reserve all:** evaluate and deduct buckets in a single transaction/script in the same store; if any policy fails, **deduct none**. Practical when all keys share a shard or support atomic execution.
2. **Two independent admission layers:** edge IP limits and app user/tenant limits run separately. Requests may be blocked by the app after consuming edge quota; accept and measure this overhead as pre-layer defense cost, **without calling it end-to-end atomic**.
3. **Reservation/refund:** if a later check fails, refund earlier tokens while handling races, timeouts, and double-refunds; more complex and not guaranteed exact across every failure mode.

With Redis Cluster, multi-key scripts/transactions usually require keys in the **same hash slot**. Forcing all tenants into one hash tag for atomicity creates hot spots and breaks scaling; if strict global fairness is required, consider a dedicated admission service or clear partitioning.

## 5. Designing policies with token bucket, fixed/sliding window, and cost

Algorithms answer **when quota may be spent**, while scope answers **whose quota it is**:

| Algorithm | Pros | Caveats |
|---|---|---|
| **Fixed window counter** | Simple, cheap | Allows bursts near window boundaries |
| **Sliding window log** | Tracks exact request counts in a rolling window | Stores many timestamps; memory-heavy at high traffic |
| **Sliding window counter** | Relatively smooth, cheaper than log | Approximate; precision must be defined |
| **Token bucket** | Supports bounded bursts and continuous refill | Must update time/bucket state atomically |
| **Leaky bucket / queue** | Smooths processing rate | Can add latency/queuing; requires capacity and timeouts |
| **Concurrency limit** | Protects in-flight work | Not requests/min; must release leases on completion/cancel |

### 5.1. Token bucket: essential formula

Let `B` be token capacity, `r` be refill rate (tokens/second), and `t` be evaluation time:

\[
T_{\text{new}}=\min(B,\ T_{\text{old}}+r\cdot(t-t_{\text{last}}))
\]

A request with cost `c` is accepted only if `T_new >= c`, leaving `T_new - c` tokens. If insufficient, the theoretical minimum wait time is:

\[
\operatorname{wait}\approx \frac{c-T_{\text{new}}}{r}
\]

For example, `B=20`, `r=1 token/second`: can accept a burst of 20 cost-1 requests when full, then averages 1 request/second. **Burst capacity does not automatically equal “60 requests/minute”**; specify capacity and refill separately. Use monotonic clocks or unified storage time to avoid cross-node clock drift.

### 5.2. Weighted cost prevents expensive APIs from becoming loopholes

Example:

~~~text
GET /v1/orders/{id}           cost = 1
GET /v1/orders?limit=100      cost = 3
POST /v1/exports              cost = 10
POST /v1/exports/{id}/cancel  cost = 1
~~~

Cost is a **resource allocation policy**, not monetary pricing. Still cap query complexity/`limit`/upload size alongside quotas; letting clients self-report cost=1 lets attackers extract huge payloads. Compute cost server-side from route, validated request parameters, and real estimates; for job creation, also cap **running jobs**.

Counting by request vs. by outcome is a separate policy decision: most accepted requests **consume budget** even if they end in 4xx to curb abuse, yet attackers should not be able to burn a victim's quota by triggering `401`s. Cached responses may have different policies than DB-hitting requests depending on what is being protected. If refunding on 5xx, prevent double-refunds and avoid encouraging retry storms.

## 6. HTTP contract when hitting limits

### 6.1. 429 and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 8
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too Many Requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Request exceeds the current limit."
}
~~~

`Retry-After` may be a non-negative **delay-seconds** integer or an **HTTP-date** (RFC 9110). With a token bucket, you can approximate refill time; when global/tenant/operation policies also apply, the returned value must match the **actual blocking condition**, not overpromise. Clients must handle clock skew, apply max backoff, jitter, and deadlines, and never retry infinitely just because the server suggested a wait.

Some systems emit headers like `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, or `RateLimit` per a specific contract; header names/semantics and standardization depend on the gateway, version, and API agreement. **Do not assume these headers always exist or share identical semantics across products.** You may omit remaining counts if exposing them reveals tenant plans, another user's quota, or helps attackers probe limits.

### 6.2. Distinguishing 429 from other errors

| HTTP status | When appropriate | Do not confuse with |
|---|---|---|
| **401 Unauthorized** | Missing/invalid credentials | Do not use 429 instead of authentication |
| **403 Forbidden** | Valid credentials lacking permission | Quota does not grant extra permissions |
| **409 Conflict** | Business state conflict | Not a request-rate limit |
| **429 Too Many Requests** | Subject hits rate/quota policy | Server is not necessarily down |
| **503 Service Unavailable** | System temporarily unable to serve due to overload/maintenance | May include `Retry-After`; do not mislabel as per-user quota |
| **504 Gateway Timeout** | Gateway did not receive upstream response in time | Not a quota error |

**Never return 200 with body `{"error":"rate_limit"}`**, as clients, caches, monitoring, and retry middleware will misinterpret the HTTP state. Also, if a load balancer/ingress returns 429 before reaching the app, the Spring handler will **not be invoked**; standardize the response contract at the actual enforcement points.

### 6.3. Preventing quota enumeration in error bodies

Do not expose `tenantId`, internal Redis keys, victim usernames, organization user counts, or another tenant's `maxAllowedForPremiumAccount`. If customers need to view their own usage, design a quota management API with **proper authorization and scoped projections**. Public 429 responses may contain only standardized status/code/Retry-After/request ID.

## 7. Java/Spring MVC: enforcing policies at the right pipeline stage

A Spring Boot 3 / Java 17 API can enforce limits via a gateway and a Spring MVC `HandlerInterceptor`. Interceptors run **after handler mapping**, so they have access to the route template; in typical configurations, the Spring Security filter chain has already authenticated the caller before MVC receives the request.

### 7.1. Defining an algorithm-independent quota gate and policy

~~~java
// Application data types; keys are hashed/normalized in the resolver layer.
record QuotaRule(
    String storageKey,
    int capacity,
    double refillTokensPerSecond,
    int cost
) {}

record Admission(boolean allowed, Duration retryAfter) {}

interface QuotaGate {
    // Contract: for rules in the same store, reserve all-or-nothing.
    Admission reserveAll(List<QuotaRule> rules);
}

interface RequestQuotaPolicy {
    List<QuotaRule> resolve(
        Authentication auth, String httpMethod, String routeTemplate);
}
~~~

`QuotaGate` is an **illustrative interface**, not a built-in Spring/Bucket4j class. Production implementations must guarantee atomicity or document approximate semantics, clocks, key TTLs, Redis outage handling, and metrics. `storageKey` must be stable, namespaced/policy-versioned, and free of raw tokens or PII. If no rules apply, `reserveAll(emptyList)` is defined to return allowed.

### 7.2. Illustrative policy resolver using Spring Security identity

~~~java
@Component
class OrderQuotaPolicy implements RequestQuotaPolicy {
    @Override
    public List<QuotaRule> resolve(
            Authentication auth, String method, String route) {
        String operation = method + " " + route;

        // Public/anonymous endpoints have separate edge/IP policies.
        if (auth == null || auth instanceof AnonymousAuthenticationToken
                || !auth.isAuthenticated()) {
            return List.of();
        }
        // Non-JWT principals require their own resolver; do not bypass quota.
        if (!(auth instanceof JwtAuthenticationToken jwt)) {
            throw new AccessDeniedException("Unsupported principal for quota");
        }

        String subject = jwt.getToken().getSubject();
        URI issuerUri = jwt.getToken().getIssuer();
        String tenant = jwt.getToken().getClaimAsString("tenant_id");
        if (issuerUri == null || subject == null
                || tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException("Missing trusted identity scope");
        }
        String issuer = issuerUri.toString();

        // stableOpaqueKey uses HMAC or internal mapping;
        // never put raw JWTs, emails, or API keys in Redis keys.
        String userKey = stableOpaqueKey(issuer, tenant, subject);
        String tenantKey = stableOpaqueKey(issuer, tenant);

        var rules = new ArrayList<QuotaRule>();
        rules.add(new QuotaRule("tenant:" + tenantKey, 1200, 20.0, 1));
        rules.add(new QuotaRule("user:" + userKey, 100, 100.0 / 60, 1));

        if (operation.equals("GET /v1/orders")) {
            rules.add(new QuotaRule(
                "search:" + userKey, 30, 0.5, 1));
        }
        if (operation.equals("POST /v1/exports")) {
            rules.add(new QuotaRule(
                "export:" + tenantKey, 5, 5.0 / 600, 1));
        }
        return rules;
    }
}
~~~

**This is an example of scope selection, not a complete production policy.** `stableOpaqueKey(...)` is a helper that must be implemented via HMAC with a protected secret or a stable anonymous ID; routine security imports/DTOs are omitted. `issuer` comes from a token **verified by the resource server**; validate audience and tenant membership/entitlements as well. `tenant_id` cannot be trusted from an unverified client-decoded JWT. For sessions or API keys, build corresponding resolvers rather than skipping quotas for that principal type.

Note: the demo adds dedicated search and export quotas, without showing global caps or IP edge caps. For `POST /v1/exports`, cost=1 in the export bucket **counts jobs** rather than the 10-token CPU weight of a general bucket; concurrent job counts require a separate limiter. Production policies should come from version-controlled configuration rather than hard-coding every number in Java.

### 7.3. HandlerInterceptor returning a safe 429

~~~java
@Component
class RateLimitInterceptor implements HandlerInterceptor {
    private final RequestQuotaPolicy policies;
    private final QuotaGate quota;
    private final ObjectMapper json;

    RateLimitInterceptor(
            RequestQuotaPolicy policies,
            QuotaGate quota, ObjectMapper json) {
        this.policies = policies;
        this.quota = quota;
        this.json = json;
    }

    @Override
    public boolean preHandle(
            HttpServletRequest req,
            HttpServletResponse res,
            Object handler) throws IOException {
        Object matched = req.getAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        if (!(matched instanceof String route)) {
            // Unknown route: edge/global controls still protect;
            // do not build keys from raw URIs.
            return true;
        }

        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();
        Admission admission = quota.reserveAll(
            policies.resolve(auth, req.getMethod(), route));
        if (admission.allowed()) return true;

        long seconds = Math.max(1,
            (admission.retryAfter().toMillis() + 999L) / 1000L);
        res.setStatus(429);
        res.setContentType("application/problem+json");
        res.setHeader("Retry-After", Long.toString(seconds));
        res.setHeader("Cache-Control", "no-store");
        json.writeValue(res.getOutputStream(), Map.of(
            "type", "https://api.example.com/problems/rate-limit",
            "title", "Too Many Requests",
            "status", 429,
            "code", "RATE_LIMIT_EXCEEDED"));
        return false;
    }
}
~~~

Register via `WebMvcConfigurer.addInterceptors(...)` on the routes to enforce; avoid applying user policies to login endpoints before an identity exists. In Spring MVC, an interceptor conveniently exposes the route template, but it **does not replace web security filters**. In Spring WebFlux, use an appropriate `WebFilter`/handler filter and never block the event loop with a synchronous Redis client.

**Limitations of this example:** it does not handle negative/null/huge `retryAfter` values, servlet/container response buffering, shard hash-tags, configuration caching, or quota-store exception classification. Production must validate policies, upper-bound Retry-After, and define storage-failure behavior. To standardize all 429s via `ProblemDetail`, reuse an error renderer; never emit raw exceptions containing storage keys or tenant IDs.

### 7.4. Distinguishing rate limits from authorization in responses

If an endpoint requires `orders.read` and a token lacks that permission, a policy might block before the controller and emit 429 instead of 403 once quota is spent. **Evaluation order** must be consistent with your threat model:

- Edge blocks **IP/global** before authentication to cut the cost of anonymous attacks.
- Security filters authenticate and check route-level permissions, followed by MVC quota **by verified user/tenant**.
- The service still enforces **object-level authorization** and business invariants; quota does not prove permission.

If 403 must always take precedence over 429 when lacking resource permission, the service must check visibility first or orchestrate explicitly—though hitting the DB before rate limiting can open an abuse vector. Do not promise one strict order across all endpoints; document semantics and test that no branch leaks resources.

## 8. Distributed quota: multiple instances must share one budget

Using `ConcurrentHashMap<key, counter>` inside each Pod allows three Pods to grant each user triple the intended quota, shifting further with autoscaling. In-memory limiters remain useful for **local protection** (capping each instance), but **cannot enforce accurate cluster-wide quotas**.

A shared store like Redis can hold bucket state and update it via **atomic commands/Lua/functions**. For one bucket, the store must read tokens, compute refill, check cost, write updated state, and set TTL as **one atomic operation** so two concurrent requests cannot both spend the last token. For multi-policy reservations, see the shard/hash-slot constraints in Section 4.

~~~text
quota:v3:{tenantHash}:user:{userHash}:orders.search
  tokens = 4.5
  lastRefill = timestamp
  policyVersion = 3
  expireAfterIdle = bounded TTL
~~~

**The sample key only illustrates grouping; do not blindly copy this hash-tag into every cluster.** TTL must be long enough to retain bucket state during refill, yet bounded so user/IP keys do not live forever. Cap cardinality for attacker IPs, keep emails and raw bearer tokens out of keys, and review Redis memory/eviction policies. If state is evicted, quotas may reset prematurely: evaluate fairness impacts.

### 8.1. Quota store failures: fail-open or fail-closed?

| Operation | When Redis/quota service fails | Reason |
|---|---|---|
| Cheap catalog reads | Can **fail-open with monitoring** + local emergency cap | Preserve availability while still protecting infrastructure |
| Login, password reset, OTP | Typically **fail-closed** or strict fallback | Prevent brute force if protection is lost |
| Expensive exports, payment-like actions | Typically fail-closed/bounded fallback | Prevent overload, cost spikes, and abuse |
| Internal health checks | Separate policy | Do not break readiness probes due to user quota issues |

This is a **design trade-off**, with no mandatory rule for every organization. Unbounded fail-open risks overload cascades; fail-closed without fallbacks can cause broad outages. Metrics should distinguish `allowed`, `denied`, `store_error`, `fallback_used`, and `quota_latency` by **scope/route group**, never raw user IDs or tokens.

### 8.2. Combining concurrency limits, queues, and circuit breakers

If `POST /v1/exports` accepts 5 requests/minute but each job runs 30 minutes, rate limiting alone still allows 150 queued jobs. Add **max queued/running jobs**, queue capacity, cancellation, deadlines, and `202 Accepted` with operation status. Circuit breakers protect when downstream fails; bulkheads/concurrency limits protect thread/connection pools; rate limits protect arrival rate. They operate along **different axes**.

## 9. Key security and preventing quota evasion

- **Trusted IP:** proxies/CDNs must define a trusted chain, strip spoofed headers, and normalize IPv4/IPv6. If trusted proxy configuration is wrong, attackers can rotate `X-Forwarded-For` per request.
- **Trusted identity:** verify JWT signature, issuer, audience, expiry, and tenant membership; do not trust unverified `sub`/`tenant` claims. Use dedicated scopes for OAuth client credentials.
- **Do not build quota keys from raw URLs:** `/orders/o-1` and `/orders/o-2` must share the operation budget; query filters can scale cost based on validated values.
- **No PII leaks:** Redis keys and metric labels use governed stable pseudonymous IDs/HMACs; 429 logs record request ID, scope class, route template, and reason code—never raw tokens.
- **Do not lock out innocent accounts:** login-failure policies can combine IP, account hash, and abuse detection; an attacker who knows a username must not easily burn a victim's quota for long periods. Enforce IP caps and recovery/alert mechanisms.
- **Do not use limits as authorization:** for cross-tenant callers, endpoints must still return neutral 404/403 per visibility policy; 429 messages must never reveal another tenant's resources or plan details.

**Rate limiting is an evolving security and business decision.** Version policies and document changes, use feature flags/canaries for major quota shifts, watch 429 rates on legitimate customers, and support authorized, audited, TTL-bound emergency overrides. Avoid permanent “VIP whitelists” that disable all defenses.

## 10. Testing limit scopes and HTTP responses

### 10.1. Required test matrix

| Test | Setup | Must prove |
|---|---|---|
| R01 | User A exceeds `orders.search` limit | **429** + `Retry-After`; controller/service does not run |
| R02 | User A out of quota, user B has quota | User B is still served if tenant quota remains |
| R03 | Multiple users in tenant A call together | Blocked at tenant cap even while user caps remain |
| R04 | Tenant A out of quota, tenant B has quota | Tenant B is not mistakenly blocked |
| R05 | Same user rotates access token/JWT `jti` | User quota is not reset |
| R06 | Anonymous request spoofs `X-Forwarded-For` | No new IP key is created from untrusted headers |
| R07 | Two different order IDs on same route template | Share one operation bucket, not split by raw ID |
| R08 | `POST /exports` vs. `GET /orders` | Applies per-operation cost and burst; separate job concurrency |
| R09 | Two concurrent requests with one token left | At most one request is accepted |
| R10 | Multi-scope check: user exhausted, tenant available | Does not consume tenant token if promising all-or-nothing |
| R11 | Redis/quota store timeout | Fail-open/fail-closed and fallback match policy |
| R12 | 429 body and headers | Safe Problem Details, no user/tenant/token/key leaks |
| R13 | `401/403` + quota | Auth is not bypassed; security errors do not turn into 429 |
| R14 | Valid burst followed by refill over time | Burst accepted within cap, refilled accurately per clock and TTL |

### 10.2. Unit testing the Spring MVC interceptor

~~~java
@ExtendWith(MockitoExtension.class)
class RateLimitInterceptorTest {
    @Mock RequestQuotaPolicy policies;
    @Mock QuotaGate quota;
    RateLimitInterceptor interceptor;

    @BeforeEach
    void setup() {
        interceptor = new RateLimitInterceptor(
            policies, quota, new ObjectMapper());
    }

    @Test
    void overQuotaReturns429AndRetryAfter() throws Exception {
        var req = new MockHttpServletRequest(
            "GET", "/v1/orders/o-42");
        req.setAttribute(
            HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE,
            "/v1/orders/{id}");
        var res = new MockHttpServletResponse();
        var rules = List.of(new QuotaRule(
            "user:opaque", 100, 100.0 / 60, 1));
        when(policies.resolve(
            any(), eq("GET"), eq("/v1/orders/{id}")))
            .thenReturn(rules);
        when(quota.reserveAll(rules))
            .thenReturn(new Admission(false, Duration.ofSeconds(7)));

        boolean proceed = interceptor.preHandle(req, res, new Object());

        assertFalse(proceed);
        assertEquals(429, res.getStatus());
        assertEquals("7", res.getHeader("Retry-After"));
        assertTrue(res.getContentAsString()
            .contains("RATE_LIMIT_EXCEEDED"));
        assertFalse(res.getContentAsString().contains("user:opaque"));
        verify(quota).reserveAll(rules);
    }
}
~~~

This example uses JUnit 5, Mockito, Spring MockHttpServletRequest/Response, and Jackson; add the required imports and Spring Test lifecycle setup. It tests **the interceptor's 429 path**, not actual JWT/tenant policies. Add `@SpringBootTest + @AutoConfigureMockMvc` to verify security filters and interceptor registration over HTTP; `jwt()` from Spring Security Test only **mocks the principal** and does not test JWT signatures.

### 10.3. Concurrency and protecting real users

Mocked quota store unit tests do not prove Redis atomicity. Run integration tests against production-like Redis: fire N concurrent requests when a bucket has one token left, assert exactly one succeeds, remaining tokens stay non-negative, and no double-refunds occur; test multi-instance/shard behavior and key TTLs. For fail-open/fail-closed, simulate quota store timeouts rather than merely throwing exceptions in controllers.

Also test NAT (multiple users behind one IP), IPv6, spoofed proxy headers, anonymous login, caching, and tenant plan upgrade/downgrade transitions. When tracking false-positive 429s, aggregate by anonymized **route group/scope/plan**, never placing bearer tokens or PII in metric labels.

## 11. Exercise: designing quotas for a multi-tenant SaaS

**Prompt:** An API has routes `GET /v1/orders/{id}`, `GET /v1/orders`, `POST /v1/exports`, and `POST /v1/auth/login`. Tenant A has 200 employees and Tenant B has 5 employees; both sit behind corporate NAT. Workers run across 3 Pods. Choose scopes, keys, enforcement mechanisms, and limit-exceeded status codes.

**Reference solution:**

| Route | Scope/identity | Enforcement |
|---|---|---|
| GET detail | USER + TENANT, shared read operation | Security-verified principal, shared quota store, scoped query |
| GET collection | USER + TENANT + `orders.search` | Cost based on validated query/limit; cap sort/page |
| POST export | TENANT + USER + `exports.create` | Weighted/job bucket quota + max concurrent jobs; server returns 202 if accepted |
| POST login | Trusted IP + account hash; global edge | Brute-force protection pre-auth; responses do not reveal account existence |

Do not rely solely on IP limits for employees because NAT causes false lockouts. Each user gets an individual quota while the tenant shares an overall ceiling. Distributed Redis/limiters maintain cluster-wide quotas; local caches serve only as secondary guards. Return `429` with `Retry-After` on quota exhaustion, and `503` if downstream is overloaded. Only retry export commands when an idempotency contract prevents duplicate jobs.

**Follow-up question:** U1 exhausts their user quota while the tenant still has quota left. If the code deducts the tenant bucket first and then checks the user bucket, does that violate fairness? **Yes**, if the contract promises rejected requests do not consume tenant quota; use atomic reserve-all or choose tiered semantics and document the trade-off.

## 12. Design checklist and references

- [ ] Every route has **scope/key/quota/cost/burst** defined for fairness, abuse prevention, or resilience.
- [ ] User, tenant, and OAuth client identities come from trusted auth; IP comes from a trusted proxy chain, not self-asserted headers.
- [ ] Operations are **method + route template/group**, not raw URIs/IDs.
- [ ] Combine user and tenant/global controls to prevent noisy neighbors and multi-account bypass.
- [ ] Multi-bucket reservation semantics are explicit; do not deduct quota when another branch rejects.
- [ ] Distributed stores update atomically with TTL/cardinality bounds, metrics, and fail-open/fail-closed policies.
- [ ] Rate limits are kept distinct from concurrency limits, queue capacity, circuit breakers, and authorization.
- [ ] 429 returns the right HTTP status, valid `Retry-After`, and Problem Details without leaking internals.
- [ ] Client retries enforce deadlines/jitter/budgets; POST retries safely only with guaranteed idempotency.
- [ ] Tests cover MockMvc/security, Redis concurrency, NAT/IP spoofing, multiple tenants, policy changes, and store outages.

**References:** [RFC 6585 — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585), [RFC 9110 — HTTP Semantics/Retry-After](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [Spring MVC HandlerInterceptor](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/interceptors.html), [Spring Security Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html), [OWASP API Security Top 10](https://owasp.org/API-Security/).

**Conclusion:** The most important question in rate limiting is **“whose budget is this and what does it protect?”** User limits create individual fairness, tenant limits protect organizations and the system, IP limits assist against anonymous abuse, and operation limits guard expensive routes. Combining scopes around **verified** identities, defining atomicity/failure modes, returning contractual HTTP 429s, and testing multi-tenancy and concurrency will make your REST API both fair and resilient.
