# Testing Rate Limiting by IP and Identity

In the **API security assessment** chapter of the `SECURITY_API_SECURITY` module, rate limiting must be tested by both IP address and verified identity. IP-based limits curb anomalous traffic from a network source; identity-based limits protect fairness across users, API clients, service accounts, and tenants. Relying on a single dimension can leave security gaps or block legitimate users unfairly.

Rate limiting controls the number or cost of requests within a time window. It helps mitigate brute force, credential stuffing, scraping, enumeration, resource-intensive API abuse, and incidents triggered by runaway client retries. However, rate limits do not replace authentication, authorization, input validation, business quotas, or edge/network DDoS protections.

A sound test must demonstrate that limits apply to the right principal, route, and time window; behave consistently across multiple instances; cannot be bypassed via spoofed headers or IP rotation; and do not overly penalize users behind shared NAT.

## Why Combine IP and Identity?

Each limiting dimension protects a distinct class of resources:

| Limiting Dimension | Purpose | Weakness If Used Alone |
|---|---|---|
| IP | Limits network sources; protects public endpoints and unauthenticated requests | Multiple users may share NAT/proxies; attackers can distribute across many IPs |
| Identity | Limits authenticated users, API clients, service accounts, or tenants | Attackers can register many identities; unauthenticated requests lack trusted identity |
| Tenant/account | Protects shared budgets and prevents one member from exhausting quota | Tenants may contain multiple apps/routes with differing risk profiles |
| Route/operation | Protects sensitive or expensive endpoints | Does not bound a principal's aggregate traffic across the whole API |
| Global/service | Protects overall system capacity | Does not guarantee fairness among clients |

For example, a login endpoint may apply IP-based limits before knowing who the user is, and then apply limits by normalized account identifier to curb brute-force attacks targeting one account. A report-generation API may limit by user, tenant, and route so one user cannot trigger hundreds of expensive reports merely by changing IPs.

When combining dimensions, requests must satisfy all mandatory policies. For example, a request might still have tokens in its IP bucket while its identity bucket is exhausted; the request must still be rejected. Define ordering and token-consumption rules clearly so a rejection by one policy does not inadvertently drain another policy's budget.

## Determining Trusted Limiting Keys

Rate limiter effectiveness depends on the key used to group requests. If callers can manipulate the key, attackers can spin up endless fresh buckets to evade limits or blow up counter store cardinality.

### 1. Obtaining IPs from a Trusted Network Boundary

The peer address received by the server is the starting point. If the API sits behind a CDN, WAF, load balancer, or reverse proxy, the application may trust forwarding headers only when written by registered proxies.

Common headers include `Forwarded`, `X-Forwarded-For`, and edge-provider-specific headers. Never blindly take the first address in `X-Forwarded-For`. That header can carry multiple addresses, and the leading portion may be client-injected unless the edge strips or overwrites incoming headers.

Safe procedure:

1. Accept connections only from configured proxies/load balancers, or verify the peer address falls within trusted CIDRs.
2. Configure the edge to strip client-supplied forwarding headers and insert a fresh header, or append according to a documented convention.
3. Parse the proxy chain respecting hop count and trust boundaries; walk backward from the proxy closest to the server toward the client to locate the first address outside trusted proxy ranges.
4. Normalize IPv4, IPv6, and IPv4-mapped IPv6 before constructing keys.
5. If headers are missing, malformed, or arrive from an untrusted peer, fall back to the peer address or reject per policy; never trust arbitrary values.

Risk example:

```http
X-Forwarded-For: 198.51.100.10
```

If the application accepts Internet requests directly and trusts this header, an attacker can swap the IP on every request to allocate fresh buckets. IP-based rate limiting then becomes virtually ineffective.

Avoid writing custom proxy-chain parsers if the framework or gateway already provides standard trusted-proxy handling. Overly broad trusted-proxy configurations are also dangerous: trusting every source allows callers to spoof origin addresses. Verify both network ACLs and framework settings.

### 2. Normalizing IPs and Choosing Subnet Scopes

A single client address can be formatted in multiple ways. Normalize to prevent one source from generating multiple equivalent keys:

- Normalize IPv4 to binary or canonical form.
- Normalize IPv6; decide explicitly whether to aggregate by prefix or track individual addresses.
- Handle IPv4-mapped IPv6 consistently.
- Never use reverse DNS as client identity.
- Do not automatically lump all addresses sharing an ISP or ASN into one bucket without evaluating impact.

With IPv6, an attacker can vary the interface identifier inside an assigned prefix. Some systems limit by prefix, such as `/64`, to curb address rotation; however, this can group legitimate devices or users together. Measure real traffic, threat models, and network traits before choosing a prefix size.

### 3. Obtaining Identity from Verified Credentials

Identity keys must be constructed after authentication succeeds. Valid choices include:

- User: `issuer + subject` or a stable internal principal ID.
- OAuth client credentials: `issuer + client_id` or service principal ID.
- API key: registered key ID—never the API key secret.
- Workload identity/mTLS: verified workload principal or certificate identity.
- Tenant: tenant ID obtained from verified principal/context relationships—never directly from request headers/bodies.

Never use raw JWTs, access tokens, cookies, passwords, or API key secrets as rate-limit keys. Tokens rotate on refresh, carry sensitive values, and could leak via key stores. If isolating identities across issuers or environments, include that namespace in the key to prevent collisions.

Example logical keys:

```text
ip:{environment}:{routeGroup}:{normalizedIp}
identity:{issuer}:{principalId}:{routeGroup}
tenant:{tenantId}:{routeGroup}
```

When storing keys in Redis or telemetry, you may use a keyed HMAC of the identifier for pseudonymization. Never use unkeyed hashes for easily guessable IDs if logs/key stores might be accessed outside narrow bounds.

### 4. Unauthenticated Requests

Before authentication, the system has no trusted identity. Public or login endpoints require limits by IP, route, and potentially additional verified risk signals. After authentication, enforce identity-based limits as well.

Never use caller-supplied usernames directly as identity keys without normalization. For login, buckets can be keyed by canonicalized and HMACed account identifiers to avoid storing raw usernames/emails; bound input lengths and normalize Unicode/case following the application's identity rules. Otherwise, attackers can generate variants to evade limits or inflate key counts.

## Designing Policies by Route and Business Flow

A policy should never simply state "100 requests/minute API-wide." Identify which endpoints require protection and which requests consume more resources.

| Endpoint Group | Suggested Limiting Dimensions | Goal |
|---|---|---|
| Login, password reset, OTP | IP + account reference + appropriate device/risk signals | Defend against brute force and credential stuffing |
| Public search/catalog | IP + route + global capacity | Curb scraping and excessive load |
| User-scoped read APIs | Identity + tenant + IP risk | Ensure fairness and prevent resource monopolization |
| Write/transactional APIs | Identity + tenant + route + idempotency | Protect business logic and avoid duplicate retries |
| Heavy exports/reports/searches | Identity + tenant + cost budget + concurrency | Protect CPU, DB, workers, and storage |
| Inbound webhooks | Verified provider identity post-signature + endpoint/global | Bound repeated deliveries or partner bursts |
| Service-to-service | Workload identity + service/route + global | Prevent bugs or compromised services from exhausting capacity |

Policies should record owner, scope, limit, burst, window duration, cost weight, exceptions, and expiration date. Configurations must be versioned, reviewed, and deployed in a controlled manner.

## Rate Limiting Algorithms

No single algorithm fits every scenario. Choice depends on burst tolerance, accuracy, state footprint, and traffic distribution.

### 1. Fixed Window Counter

Divides time into fixed intervals, such as each minute. Counters increment per request; once the limit is reached, requests are rejected until the next window begins.

The advantage is simplicity and minimal state. The drawback is boundary bursts: a client can send nearly its full quota at the end of one minute and immediately send nearly its full quota at the start of the next. Request volume over a short span can approach double the intended limit.

### 2. Sliding Window Log

Stores timestamps of individual requests within a rolling window. On each new request, prune expired timestamps, count remaining entries, and decide.

The advantage is window accuracy. The drawback is high memory usage and write overhead under heavy traffic; attackers creating many keys also cause rapid state growth.

### 3. Sliding Window Counter

Combines counters from the current and previous windows using time ratios to estimate request volume across a sliding window. This reduces state compared to sliding logs and smooths boundary bursts, at the trade-off of approximate counts.

### 4. Token Bucket

Token bucket allows bounded bursts while enforcing an average rate. A bucket has maximum capacity `B`, refill rate `r` tokens/second, and each request consumes `c` tokens.

When a request arrives:

1. Compute elapsed time since the last update.
2. Refill tokens by `elapsed × r`, capped at `B`.
3. If remaining tokens are at least `c`, deduct tokens and allow the request.
4. Otherwise, reject and calculate the wait time required for sufficient tokens.

For example, `B = 20`, `r = 2 tokens/second`, `c = 1` permits bursts up to 20 requests and sustains an average of 2 requests/second once depleted and refilling.

Token bucket fits many APIs because it governs both bursts and average rates. When requests vary in cost, assign route/operation weights instead of treating every request as one token.

### 5. Leaky Bucket and Concurrency Limits

Leaky bucket smooths processing rates by queuing requests or emitting them at a fixed rate. It helps pace downstream load yet requires bounded queue sizes and timeouts; otherwise, queues accumulate requests unboundedly.

Rate limits alone do not control concurrent execution. A report endpoint receiving only 5 requests/second where each runs for 2 minutes still consumes many connections. Combine rate limits with concurrency limits, timeouts, queue bounds, and quotas for long-running work.

## Combining Multiple Buckets Without Race Conditions

A single request may traverse multiple buckets: IP, identity, tenant, route, and global. Checking and updating buckets through separate operations lets concurrent requests exceed limits or consume tokens inconsistently.

Buggy example:

```text
if ipCounter < ipLimit:
    increment(ipCounter)
    if identityCounter < identityLimit:
        increment(identityCounter)
        allow()
```

Two concurrent requests can both read the counter before incrementing and both succeed. One request might also consume an IP token yet get blocked at the identity check, leading to unpredictable outcomes.

With Redis, Lua scripts or appropriate atomic primitives can read and update all buckets in one logical operation. When spanning multiple shards/cluster slots, verify keys can be processed atomically under your topology; never assume keys across arbitrary slots execute in a single transaction.

A sound rule is **check all limits first, and deduct tokens only when every limit permits**. If a policy explicitly requires debiting one bucket even when another denies (such as an IP abuse counter), define it explicitly and test it separately. Ensure limiter retries never double-charge buckets.

### Distributing Across Multiple Instances

Per-instance in-memory counters are insufficient for multi-replica deployments. If each pod allows 100 requests/minute, 10 pods can allow roughly 1,000 requests/minute for the same identity.

Common options include:

- Shared Redis/cache using atomic operations and key TTLs.
- Centralized API gateway or edge rate limiting.
- Distributed quota services for cross-tenant or system-wide budgets.
- Local token buckets backed by a global budget to reduce latency, while accounting for error bounds and overshoot.

Clocks and refill timestamps must be consistent. For distributed token buckets, use store time or atomic server-side clocks; avoid relying on individual pod clocks if drift could over-refill tokens.

## Handling IP and Identity in Stages

A typical pipeline:

```mermaid
flowchart TD
    A[Request arrives at edge] --> B[Trusted proxy / IP normalization]
    B --> C[Pre-auth IP + route limiter]
    C -->|Allowed| D[Authentication]
    C -->|Exceeded| X[429 / reject]
    D -->|Invalid| E[Record auth failure]
    E --> U[401 / unauthorized]
    D -->|Valid| F[Build verified principal key]
    F --> G[Identity + tenant + route limiter]
    G -->|Allowed| H[Authorization and business validation]
    G -->|Exceeded| X
    H --> I[Execute request]
```

Ordering may vary by gateway and architecture, but must ensure:

- Pre-auth limiters never depend on unverified identities.
- Post-auth limiters use verified principals—never unchecked claims/headers.
- Authentication failures do not leak account info or credentials into keys/logs.
- Authorization still executes independently after rate limiting.
- Rate-limited requests never produce business side effects.

Normal authentication failures still return the contractual auth status, typically `401`; do not turn every wrong credential into `429`. Return `429` when a rate-limit policy is actually exceeded. On login endpoints, buckets keyed by IP and normalized account reference curb password guessing while responses still avoid revealing whether accounts exist.

Avoid indefinite account lockouts solely due to failed login thresholds: attackers can intentionally lock out legitimate users. Prefer time-bounded throttling, progressive delays, step-up verification, or safe recovery flows. IP limits must also account for NAT and shared networks.

## Responses When Limits Are Exceeded

When clients exceed request limits within a window, APIs typically return `429 Too Many Requests`. Responses should be consistent and help clients know when to retry.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Request limit exceeded. Retry after the indicated delay."
}
```

`Retry-After` can express delay seconds or an HTTP date. If publishing `RateLimit` fields per RFC 9333, `limit`/`remaining`/`reset` values must accurately reflect the enforced policy without disclosing unintended internal details. Never expose raw Redis keys, identity keys, shard layouts, or secret rules.

Key principles:

- Never return `200` with a rate-limit error inside the body.
- Never return `429` after side effects have already run; the limiter must run before protected logic.
- If requests exceed global capacity due to service overload, `503 Service Unavailable` may be more appropriate than client-specific `429`.
- Clients should honor `Retry-After`, apply exponential backoff with jitter, and avoid synchronized retry storms.
- For write operations, use idempotency keys so retries after timeouts do not create duplicate transactions.

## Rate Limiting, Quotas, and DDoS Protection

These controls are related but serve different goals:

| Mechanism | Controls |
|---|---|
| Rate limit | Request velocity over short or medium windows |
| Quota | Total usage per day/month/plan or contract |
| Concurrency limit | Simultaneously executing requests/jobs |
| Payload/resource limit | Body size, item counts, page sizes, CPU, or processing cost |
| DDoS protection | Volumetric attack traffic at network/edge/WAF and absorption capacity |

Application-layer rate limiters cannot protect network links or TLS termination from volumetric DDoS. Edge/CDN/WAF layers, network protections, connection limits, and autoscaling are required. Conversely, the edge sees only IPs and request patterns and cannot replace application-level identity/tenant policies.

For APIs with varying costs, use weighted costs. For instance, `GET /health` costs 1, search costs 3, and report exports cost 20. Determine costs empirically and bound budgets so expensive routes cannot saturate CPU/DB at low request counts.

## Testing Rate Limiting by IP and Identity

Tests must confirm limits per dimension and test common bypasses. Use test/staging environments, synthetic data, and thresholds low enough to execute quickly while faithfully reflecting production semantics.

### 1. Testing IP-Based Limits

- Send requests from one IP up to threshold: requests within quota succeed.
- Exceed threshold: subsequent requests receive `429` and a sensible `Retry-After`.
- Wait through window/refill: requests are permitted again per algorithm.
- Send requests from the same IP across multiple application instances: aggregate quota matches policy.
- Send spoofed `X-Forwarded-For` headers from untrusted connections: limiter does not shift keys to attacker-supplied values.
- Send through trusted proxies: IP resolves according to the configured chain.
- Test IPv4, IPv6, IPv4-mapped IPv6, and prefix policies.

### 2. Testing Identity-Based Limits

- One identity sends up to threshold: requests succeed.
- That identity exceeds threshold: receives `429` even when changing IPs or devices.
- Same identity across multiple pods/regions: limits obey published consistency bounds.
- Two distinct identities sharing an IP: remain isolated in separate identity buckets.
- Multiple users in one tenant: tenant quota enforces independently if configured.
- Token refresh or rotation for the same principal: does not spawn a fresh bucket when limiting by principal.
- Tokens from different issuers or clients: do not collide when namespace policies distinguish them.
- API key rotation: key ID and principal mappings follow defined rules.

### 3. Testing Combined IP and Identity

| Scenario | Expected Result |
|---|---|
| IP has quota, identity has quota | Allowed |
| IP over quota, identity has quota | Denied by IP policy |
| IP has quota, identity over quota | Denied by identity policy |
| Both IP and identity over quota | Denied; internal reason identifies prioritizing policy |
| Shared NAT, multiple valid identities | Identity buckets stay independent; IP policy does not block prematurely |
| One identity rotating multiple IPs | Identity limit still blocks |
| One IP creating multiple identities | IP/pre-auth/global limit still takes effect |
| One tenant with multiple identities | Tenant aggregate limit applies if configured |
| Unauthenticated requests | Uses only trusted pre-auth keys, e.g., IP/route |
| Spoofed forwarded headers | Does not bypass or inject arbitrary keys |

### 4. Testing Algorithms and Concurrency

- Test fixed-window boundary bursts to verify whether near-double bursts are accepted.
- For token buckets, confirm bursts do not exceed capacity and refill rates match configuration.
- Send concurrent requests near the threshold; allowed requests stay within defined tolerances.
- Verify multi-bucket updates are atomic; rejections on one dimension do not drain other buckets contrary to policy.
- Verify key TTL cleanup prevents unbounded state growth.
- Simulate high counts of IPs/identities to evaluate cardinality-abuse resilience.
- Test Redis or rate-limit service failover/restart; limits must not unexpectedly drop completely.

### 5. Testing Business Impact

- Requests receiving `429` create no records, messages, charges, or downstream calls.
- Retried writes with idempotency keys cause no duplicate side effects.
- Clients honor `Retry-After` and backoff without causing retry storms.
- Long-running requests are governed by dedicated concurrency limits/timeouts.
- Health/readiness endpoints and critical callbacks have dedicated policies so user limiters do not disrupt them unexpectedly.
- Login/password reset never disclose account existence via response or timing; account-level throttles never create permanent lockouts exploitable for DoS.

## Automated Testing Example in Java

An integration test can send multiple requests for the same identity and assert status codes past the threshold. The example below assumes the test application configures a small limit and `/api/profile` requires an authenticated principal:

```java
@Test
void limitsRequestsByVerifiedIdentity() throws Exception {
    String token = tokenForSubject("user-123");

    for (int i = 0; i < 5; i++) {
        mockMvc.perform(get("/api/profile")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk());
    }

    mockMvc.perform(get("/api/profile")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isTooManyRequests())
        .andExpect(header().exists("Retry-After"));
}
```

This illustrative test assumes the test policy permits 5 requests in the active window. In real projects, reset limiter state between tests, inject controllable clocks, or wait deterministically. Avoid long `sleep` calls when a clock or rate-limiter test fixture can be injected.

IP tests must accurately simulate trusted proxy setups. Do not merely set arbitrary `X-Forwarded-For` headers in MockMvc and declare the system safe; test untrusted peers as well as real requests traversing a test ingress/proxy.

## Handling Rate Limiter Failures

Rate limiters backed by external stores or services can encounter timeouts, network partitions, connection exhaustion, or lost state. Decide fail-open vs. fail-closed per endpoint risk.

| Endpoint/Flow | Suggested Failure Policy |
|---|---|
| Login, password reset, OTP | Prioritize safe throttling; on store failure, apply bounded edge fallback and alert rather than dropping all limits |
| Light public reads | Short-lived local fallback with low capacity may be acceptable after risk review |
| Payments, transfers, privilege changes | Never allow unchecked traffic; fail closed or rely on designed durable quotas/reservations |
| Health/readiness | Decouple from business limiters so infrastructure probes are never throttled |
| Internal service-to-service | Dedicated policies per workload identity plus global capacity protection |

Never apply a single global fail-open flag. Per-pod local fallbacks scale aggregate quota by replica count; if used, compute total ceilings, fallback durations, and error bounds. Upon store recovery, avoid mis-accumulating state in ways that keep users locked out unnecessarily.

## Monitoring and Alerting

Track metrics with bounded cardinality:

- Allowed/rejected requests by route template, policy ID, and dimension type (`ip`, `identity`, `tenant`).
- `429` rates and top routes hitting limits frequently.
- Limiter store timeouts/errors and check/consume operation latency.
- Token bucket utilization, remaining quotas, and active concurrency.
- New keys created per minute to spot cardinality abuse.
- Rate of requests with unknown IPs or invalid forwarding chains.
- Retries after `429`, clients ignoring `Retry-After`, and retry storms.
- Discrepancies between request counts at edge, gateway, and application.

Never place raw IPs, user IDs, API keys, or tokens into metric labels due to cardinality and privacy. Pseudonymous references may go into access-controlled security logs for investigation, while metrics aggregate by route, policy, dimension, and status.

Alerts must distinguish legitimate traffic surges, overly tight limits, credential abuse, and distributed attacks. For example, many `429`s from one IP may indicate a buggy client; many distinct IPs targeting one identity may indicate credential abuse; many identities from one IP may reflect NAT or automation. Correlate context before blocking accounts or subnets.

## Common Mistakes

- Limiting by IP alone, enabling attackers to rotate proxies to bypass quotas.
- Limiting by identity alone, letting unauthenticated requests or fake identities consume resources.
- Trusting `X-Forwarded-For` from any source, permitting IP spoofing.
- Using raw tokens as identity keys or log keys.
- Using per-pod local counters while advertising a system-wide limit.
- Checking and incrementing counters non-atomically, allowing concurrent bursts past thresholds.
- Ignoring NAT/shared IPs and blocking legitimate users indiscriminately.
- Failing to normalize IPv6 or assess prefix rotation.
- Applying identical thresholds to health, login, search, and export endpoints.
- Treating rate limits as a substitute for quotas, concurrency limits, or DDoS protection.
- Returning `429` after side effects have already occurred.
- Leaving key counts unbounded, letting attackers exhaust memory/state.
- Failing open system-wide whenever Redis or the gateway limiter errors.
- Neglecting client retry behavior and idempotency.

## Assessment Checklist

- [ ] IPs derive from configured peer/trusted proxy chains; spoofed forwarding headers cannot bypass the limiter.
- [ ] IPv4, IPv6, and prefix policies are normalized and tested.
- [ ] Identity derives from verified principals; raw tokens and caller-supplied IDs are never used.
- [ ] Pre-auth limits by IP/route and post-auth limits by identity are enforced where appropriate.
- [ ] Tenant, route, global, or weighted-cost policies cover sensitive/expensive endpoints.
- [ ] Algorithms fit burst, fairness, accuracy, and state-cost requirements.
- [ ] Multi-bucket checks/consumption are atomic or have explicitly defined error bounds.
- [ ] Limiters behave consistently across instances/regions within published scope.
- [ ] Key TTLs, cardinality, and memory consumption are bounded.
- [ ] `429`, `Retry-After`, and `RateLimit` headers reflect actual policies without exposing internals.
- [ ] Client retries use backoff/jitter; write operations enforce idempotency.
- [ ] Concurrency limits, payload/resource limits, and DDoS protections exist at appropriate layers.
- [ ] Fail-open/fail-closed policies are chosen individually by endpoint risk.
- [ ] Tests cover NAT, IP rotation, identity rotation, proxy spoofing, multi-pod behavior, and race conditions.
- [ ] Metrics/alerts avoid high-cardinality raw identities/IPs as labels.

Testing rate limiting by IP and identity must prove both abuse resistance and fairness for legitimate clients. Derive IPs from established trust boundaries, derive identities from verified credentials, combine policies by route/tenant, and test atomicity system-wide. Only when responses, retries, fallbacks, and telemetry are verified as well does a rate limiter become an operable, assessable layer of defense.
