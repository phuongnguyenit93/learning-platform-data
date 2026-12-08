# Burst, Distributed Traffic, and Bot Automation

An API can handle average traffic and still become overloaded when thousands of requests arrive within a few seconds. Attackers can also distribute requests across multiple IPs, accounts, or devices to evade limits based solely on source address. Bots can even mimic user action sequences, maintain valid sessions, and call endpoints strictly according to the API contract.

Therefore, protecting APIs from burst, distributed traffic, and bot automation requires multiple layers of control: rate limits, total quotas, concurrency limits, processing cost limits, principal identification, infrastructure protection, and behavioral analysis. Each layer addresses a different type of risk. IP-based rate limiting can block a single source sending too fast but cannot stop a botnet; user-based limits can be bypassed with multiple accounts; CAPTCHAs can raise automation costs but do not guarantee a request is legitimate.

In the `SECURITY_API_SECURITY` module, limits need to be tied to endpoints, data objects, and business flows. The system must determine who is calling, which operation is being performed, which resources are being consumed, and the impact of a single request. Then, apply appropriate limits at the gateway, service, and where side effects occur, while monitoring to balance abuse prevention with legitimate user experience.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between burst traffic, distributed traffic, bot automation, and volumetric DDoS.
- Select rate limiting algorithms suited to burst, fairness, and accuracy requirements.
- Design limits by IP, client, user, tenant, endpoint, resource, and global system capacity.
- Implement distributed rate limiting with shared state and atomic updates.
- Combine rate limits with concurrency limits, quotas, timeouts, backpressure, and load shedding.
- Detect bots using multiple signals and apply risk-based challenges.
- Properly handle proxy headers, IPv4/IPv6, key cardinality, and bypass paths.
- Test burst, distributed sources, race conditions, false positives, and rate-limit store failures.

## 1. Understanding Traffic Patterns to Protect Against

### 1.1. Burst Traffic

A burst is a large volume of requests arriving in a very short period. Bursts can originate from bots, synchronized client retries after an outage, flash sales, push notifications, or a misconfigured internal job.

For example, a mobile app regains connectivity after a network outage and tens of thousands of clients simultaneously call `GET /feed` within seconds. Even though every user is legitimate, the system can still exhaust connection pools, CPU, or cache capacity.

Bursts must be controlled through short-term limits, capacity planning, caching, queues, retry jitter, and concurrency limits. Not every burst is an attack; policies must distinguish legitimate events from abusive behavior when sufficient signals exist.

### 1.2. Distributed Traffic

Distributed traffic is traffic spread across multiple sources. Attackers can use proxies, botnets, cloud instances, multiple accounts, or multiple sessions. Each source may stay below its individual rate limit threshold while total traffic still causes overload or endpoint abuse.

If a limit is only 100 requests/minute/IP, 10,000 IPs can still generate one million requests/minute in total. Therefore, multiple limiting dimensions are needed: source network, client identity, user, tenant, endpoint, resource, and global capacity.

### 1.3. Bot Automation

Bot automation is the use of automated software to execute API operations or simulate client behavior. Bots can send requests very quickly, or operate slowly and steadily to evade simple thresholds. Some bots use real browsers, cookies, JavaScript, and registered accounts.

Goals may include probing credentials, harvesting data, scalping slots/tickets, sending spam, testing promo codes, generating costs, or exhausting quotas. Bots cannot be identified solely by a `User-Agent` header or an IP reputation score.

### 1.4. Volumetric DDoS and Application-Layer Abuse

Volumetric DDoS seeks to saturate bandwidth or network capacity with massive traffic volumes. Application-layer abuse focuses on endpoints and application processing costs, such as calling a CPU-intensive search API or generating numerous reports.

| Traffic Pattern | Common Bottlenecks | Appropriate Control Layers |
|---|---|---|
| Legitimate burst | Connection pools, cache, worker queues | Jitter, caching, queues, concurrency limits, autoscaling |
| Distributed flood | Bandwidth, gateway, CPU, database | CDN/WAF, upstream DDoS protection, global rate limits, network controls |
| Bot automation | Sensitive endpoints, business quotas, downstream resources | Identity-aware limits, behavioral detection, challenges, eligibility rules |
| Expensive API abuse | CPU, DB queries, search engines, third-party quotas | Per-operation cost budgets, timeouts, query limits, concurrency limits |
| Credential stuffing | Authentication service, account lockouts | Login-specific throttling, breached credential detection, MFA/risk controls |

Application-level rate limiting cannot replace network or infrastructure-provider DDoS protection. If traffic saturates the link before reaching the gateway, the application never gets the chance to process requests to return `429`.

## 2. Threat Model and Limit Placement

Before selecting an algorithm, determine which requests need limiting and their actual cost.

For each endpoint, document:

1. Possible principals: anonymous, API client, user, tenant, workload, or staff.
2. Average and peak request cost: CPU, memory, DB, network, queue, storage, and third-party calls.
3. Affected resources or business functions: login, search, export, OTP, checkout, upload, or payment.
4. Legitimate burst levels, steady-state rates, and concurrent requests the system can sustain.
5. Per-principal limits and global capacity.
6. Behavior when limits are exceeded, the rate-limit store fails, or downstreams are unavailable.
7. Alternative call paths: legacy API versions, internal endpoints, batching, GraphQL, WebSockets, or direct origin.

```mermaid
flowchart TD
    C[Client / Bot / Partner] --> E[CDN / DDoS Protection]
    E --> W[WAF / Edge Rate Limit]
    W --> G[API Gateway]
    G --> I[Authentication and Principal Resolution]
    I --> R[Identity-aware Rate Limit]
    R --> S[Service Authorization and Validation]
    S --> Q[Concurrency / Cost Budget]
    Q --> D[Database / Queue / Third-party]
    D --> O[Response and Telemetry]
```

These layers may be deployed within a single platform or across multiple products. What matters is knowing which layer protects which type of resource. The edge layer drops junk traffic early; the gateway understands routes and clients; the service understands users, tenants, objects, and business costs; the database protects invariants and atomicity.

## 3. Distinguishing Rate Limit, Quota, and Concurrency Limit

Three mechanisms are often lumped together as "rate limits" but serve different goals:

| Mechanism | What It Limits | Example |
|---|---|---|
| Rate limit | Number of requests or cost units within a time window | Maximum 60 requests/minute |
| Quota | Total usage over a longer period | Maximum 10,000 exports/month per tenant |
| Concurrency limit | Number of operations running simultaneously | Maximum 5 reports processing concurrently per tenant |

An export endpoint might receive only 2 requests/minute, yet each request runs for 10 minutes and consumes significant CPU. A rate limit would still allow 2 tasks to run simultaneously; only a concurrency limit controls the number of active tasks. Conversely, a cheap cache-read endpoint can handle high concurrency but needs a rate limit to prevent bursts.

For endpoints with varying costs, limiting by cost units is often more accurate than counting requests. For example, a small-page search costs 1 unit, whereas exporting one million records costs many more units. The cost model must have an upper bound so clients cannot send parameters causing a single request to consume unbounded resources.

## 4. Common Rate Limiting Algorithms

### 4.1. Fixed Window Counter

Fixed window divides time into fixed intervals, such as every minute. The counter is incremented for each request; when a new window starts, the counter resets.

```text
window = floor(currentTime / windowDuration)
key = principal + route + window
count = atomicIncrement(key)

if count <= limit:
    allow
else:
    reject
```

**Example limit of 100 requests/minute**

- 12:00:59: client sends 100 requests and they are accepted.
- 12:01:00: counter switches to the new window.
- 12:01:01: client sends another 100 requests.

The client can send nearly 200 requests within roughly two seconds around the window boundary. This is a boundary burst.

**Pros:** easy to implement, minimal state, and low cost. **Cons:** limits are not smooth across window boundaries. Suitable for simple quotas or coarse limits, but requires care for burst-sensitive endpoints.

### 4.2. Sliding Log

Sliding log stores the timestamp of each request and counts requests within a sliding interval, such as the last 60 seconds.

```text
remove timestamps older than now - window
if count(timestamps in window) < limit:
    append now
    allow
else:
    reject
```

**Pros:** accurate over a sliding window, avoiding fixed-window boundary bursts. **Cons:** stores one timestamp per request, consumes memory, and requires atomic operations when concurrent requests arrive. Suitable for critical quotas where traffic and cardinality are controllable.

### 4.3. Sliding Window Counter

Sliding window counter combines the current window counter and the previous window counter, estimating requests in the sliding window via time-weighted overlap.

```text
estimated = currentWindowCount
          + previousWindowCount * previousWindowOverlap

allow if estimated < limit
```

**Pros:** reduces boundary bursts with less state than sliding log. **Cons:** it is an approximation; accuracy depends on window splitting and request distribution. Often suitable for distributed rate limiting with low state overhead.

### 4.4. Token Bucket

A token bucket has a maximum token capacity. Tokens are refilled at a fixed rate; each request consumes a number of tokens according to its cost. If enough tokens remain, the request is accepted.

```mermaid
flowchart LR
    T[Token refill over time] --> B[(Bucket: capacity)]
    R[Incoming request] --> C{Enough tokens?}
    B --> C
    C -- Yes --> A[Deduct tokens and allow]
    C -- No --> X[Reject or delay]
```

For example, a bucket with capacity 20 and refill rate of 2 tokens/second. A client can send a burst of up to 20 requests when the bucket is full, then receive an average of 2 tokens every second. An expensive request can consume more tokens than a normal one.

**Pros:** allows bounded bursts while maintaining an average rate; fits APIs with uneven traffic. **Cons:** requires atomic token and timestamp updates; must handle clock, TTL, and distributed state.

### 4.5. Leaky Bucket

Leaky bucket places requests into a queue and processes them at a steady rate. If the queue is full, new requests are rejected or delayed per contract.

**Pros:** smooths traffic to downstreams, useful for workers or rate-capped integrations. **Cons:** increases latency and requires bounds on queue size, wait time, task cancellation, and backpressure. If the queue is unbounded, the system merely shifts overload from CPU to memory and wait times.

### 4.6. Comparison and Selection

| Algorithm | Burst | Window Accuracy | State/Cost | Best Fit |
|---|---|---|---|---|
| Fixed window | Large bursts possible at boundaries | Low at boundaries | Low | Simple quotas, coarse limits |
| Sliding log | Strictly controlled per window | High | High | Sensitive operations, moderate traffic |
| Sliding window counter | Reduces boundary bursts | Approximate | Medium/low | High-traffic APIs needing cost balance |
| Token bucket | Burst up to capacity | Enforces average rate | Low/medium | Interactive APIs, uneven traffic |
| Leaky bucket/queue | Smooths output | By processing rate | Queue state | Downstreams requiring steady rate |

There is no single best algorithm for every endpoint. You can combine token bucket at the gateway, concurrency limits inside the service, and business quotas in the database.

## 5. Designing Multi-Dimensional Limit Keys

### 5.1. Selecting Appropriate Principals

Do not rely solely on IP. A policy can combine multiple buckets:

| Dimension | Key Example | Purpose |
|---|---|---|
| Source network | `ip:203.0.113.10` or normalized network prefix | Block a single source sending too fast |
| Client identity | `client:partner-a` | Limit an integration or API key |
| User identity | `user:1842` | Limit activity per authenticated account |
| Tenant | `tenant:42` | Protect quotas and fairness across organizations |
| Route/action | `route:POST:/payments` | Limit sensitive operations |
| Resource | `event:summer-2026` | Protect a specific event or scarce resource |
| Global | `global:payment-provider` | Keep total traffic below downstream capacity |

A request is processed only when it satisfies all mandatory buckets. A user may be permitted 30 requests/minute while their tenant has only 100 requests of quota left; subsequent requests must comply with both policies.

### 5.2. IP Addresses and Trusted Proxies

If the application sits behind a CDN or reverse proxy, `RemoteAddr` may be the proxy's IP. Headers like `X-Forwarded-For` or `Forwarded` are trustworthy only when requests arrive from configured trusted proxies and the proxy strips/rewrites client-supplied headers.

Do not blindly take the first element of `X-Forwarded-For`. Attackers can forge this header if the edge does not overwrite it; different proxies append addresses in different orders. Configure a trusted proxy list, define the algorithm for selecting the client IP from the hop chain, and ignore forwarded headers from untrusted sources.

With IPv6, a client can rotate addresses within a prefix. Limiting by network prefix can be used in some scenarios, though overly broad prefixes can impact many legitimate users; choose based on real traffic data and network policies. Normalize IPv4-mapped IPv6 and address formatting so a single source is not represented as multiple distinct keys.

### 5.3. Avoiding Unbounded Key Cardinality

Do not create buckets directly from arbitrary client-supplied values like `X-Request-ID`, arbitrary query strings, or an unverified `deviceId`. Attackers can generate millions of keys to exhaust Redis or memory.

Use only normalized dimensions with bounded cardinality; set TTLs for inactive state; limit new keys per source; avoid putting raw URLs/queries into keys when they can be normalized into route templates. For anonymous traffic, apply network keys and edge controls before creating per-session state.

### 5.4. Order of Evaluating Multiple Buckets

If a request must check IP, client, user, tenant, and global buckets, token deduction must be consistent. If deducting from the IP bucket succeeds but the tenant bucket rejects, define whether consumed tokens are kept or refunded. For critical limits, check and update multiple buckets in an atomic operation or design clear reservation/commit semantics. Do not let retries deduct quota multiple times unintentionally.

## 6. Distributed Rate Limiting

### 6.1. Why Local Counters Are Not Enough

Suppose an API has 4 instances and each allows 100 requests/minute per user. If a user distributes requests evenly across the 4 instances, the effective total limit becomes 400 requests/minute. Autoscaling also causes the effective limit to fluctuate with the instance count.

For quotas requiring consistency, instances must use shared state or a centralized rate-limiting service. Options include Redis, databases, API gateway shared policies, or a dedicated rate-limit service.

### 6.2. Counter Updates Must Be Atomic

Two concurrent requests can both read a count of 99, increment it to 100, and both get accepted even though the limit is 100. Use atomic increments, transactions, scripts, or appropriate synchronization primitives. Checking then updating in two independent commands is a race condition bug.

Example pseudocode for a token bucket using shared state:

```text
atomic operation for bucket key:
    now = trustedCurrentTime()
    state = read(tokens, lastUpdated)
    elapsed = max(0, now - lastUpdated)
    tokens = min(capacity, tokens + elapsed * refillRate)

    if tokens >= requestCost:
        tokens = tokens - requestCost
        allowed = true
    else:
        allowed = false

    save(tokens, now, withTTL)
    return allowed, tokens
```

Reading, calculating tokens, deciding, and writing state must execute atomically for a given bucket. Clocks must be consistent; prefer time from the state store itself or use a clear clock-skew strategy. TTLs must be long enough to retain necessary state without leaving state alive indefinitely.

### 6.3. Redis and Distributed Limiters

Redis is commonly used for counters and token buckets thanks to atomic commands, Lua scripts, and TTLs. When implementing:

- Use scripts/transactions to combine read-modify-write.
- Namespace keys with route templates and normalized principal IDs.
- Use TTLs to clean up inactive buckets.
- Define behavior on Redis timeouts, failovers, or data loss.
- Avoid global hot keys causing contention; shard or use local pre-limits combined with global caps.
- With Redis Cluster, keys updated within the same script/transaction must adhere to cluster hash slot requirements.
- Monitor latency, evictions, memory, key cardinality, and replication lag.

Do not assume Redis is a perfect counter under all failure modes. Failover can lose some recent updates depending on durability/replication settings; policies must tolerate slight drift or use stronger mechanisms for financial/business quotas.

### 6.4. Local Limits Combined with Global Limits

A common pattern is a local token bucket on each instance to stop fast bursts, paired with a global limiter to enforce total quotas. Local limits reduce round trips and protect instances; global limits enforce system-wide caps.

If allocating static quotas per instance, handle autoscaling and uneven distribution. If caching tokens locally, account for oversubscription when multiple instances dispense tokens simultaneously. Do not use local limits as the source of truth for financial limits or "once-only" conditions.

### 6.5. When the Rate-Limit Store Is Unavailable

No single fail-open/fail-closed policy fits every endpoint:

- Low-risk public endpoints can fall back locally with tight limits and short durations.
- Endpoints sending OTPs, incurring costs, processing payments, or performing admin actions typically must fail closed or degrade safely when quotas cannot be verified.
- For global capacity, load shed to protect the system rather than allowing unlimited traffic.
- Measure and alert whenever fallback activates; never let fallback become a permanent operating mode.

Decisions must weigh the impact of false blocks against the impact of allowing excess traffic. Never silently disable all rate limiting when Redis errors occur.

## 7. Concurrency Limits, Backpressure, and Load Shedding

Rate limits cap the rate of new requests, not the number of requests actively running. If a request takes 30 seconds, 20 requests/second can accumulate hundreds of concurrent requests.

### 7.1. Concurrency Limits

Limit active operations per service, tenant, principal, or downstream. When the threshold is reached, reject early or enqueue into a bounded queue.

Examples:

- Maximum 20 concurrent report exports system-wide.
- Maximum 2 concurrent exports per tenant.
- Maximum 50 concurrent requests to a payment provider.

Semaphores/worker pools must release permits on every exit path, including exceptions and timeouts. Permits should have leases/TTLs in case processes crash while holding them; avoid having leases expire while long tasks are still running, which leads to exceeding limits.

### 7.2. Backpressure and Queues

Backpressure signals upstreams to slow down when downstreams cannot keep up. Queues only absorb temporary bursts; queues must have max sizes, TTLs, per-tenant limits, and rejection policies when full.

Do not enqueue every request into an unbounded queue. Doing so increases latency, exhausts memory/storage, and leaves users waiting without knowing whether their request was accepted. For async APIs, return `202 Accepted` only after the task is durably recorded with clear status lookup.

### 7.3. Load Shedding

When a service nears overload, shed low-priority requests or expensive operations early to protect core functions. Rules must be fair and transparent: for instance, protect health/authentication or in-flight transactions, shed reports/exports, and throttle tenants consuming disproportionate resources.

Load shedding should use signals such as queue depth, CPU, memory, latency, connection pools, and downstream saturation. Do not wait until the process runs out of memory before shedding load.

### 7.4. Timeouts, Retries, and Circuit Breakers

Set timeouts for the entire request and each dependency. Retry only on recoverable errors and safe/idempotent operations; use exponential backoff, jitter, and a cap on total retries. Retry storms can multiply traffic severalfold while a downstream is failing.

Circuit breakers temporarily stop calling failing dependencies; bulkheads isolate pools so one dependency cannot consume all threads/connections. These complement rate limiting rather than replacing quotas and authorization.

## 8. Detecting and Mitigating Bot Automation

### 8.1. Using Multiple Signals Instead of a Single Indicator

Bot detection should combine contextual signals:

| Signal Group | Examples | Limitations to Understand |
|---|---|---|
| Request behavior | Rate, bursts, request cadence, endpoint sequences, error rates | Legitimate users can also act fast or repetitively |
| Session/account | Account age, login history, verification status, session consistency | Real accounts can be hijacked or automated |
| Network | IP reputation, ASN, proxy/VPN, datacenter origin | NAT, corporate VPNs, and mobile networks share IPs |
| Client signals | Header consistency, JavaScript capability, cookies/sessions | Can be spoofed; not cryptographic proof |
| Device signals | Device consistency or browser characteristics | Privacy implications and false positives |
| Business outcome | Checkout, cancel, claim, failed payment rates, scrape volume | Must tie to business objectives and baselines |

Do not treat `User-Agent`, `Referer`, `Origin`, or any client-sent header as reliable proof of a user or device. These signals can assist risk scoring but must be combined with identity and behavior.

### 8.2. Progressive Friction

Instead of blocking every suspicious request immediately, escalate friction based on risk:

1. Low risk: process normally with baseline quotas.
2. Elevated risk: slow down, limit page counts, or require login.
3. Medium risk: require a CAPTCHA/challenge or additional verification.
4. High risk: pause sensitive operations, require step-up authentication, or send to review.
5. Confirmed abuse: lock credentials/sessions or block the source per response procedures.

Challenges must be bound to session/request context, time-limited, and verified server-side. Do not let clients send `captchaPassed=true` without the server validating the challenge token. CAPTCHA does not replace rate limits, authorization, or business eligibility.

### 8.3. Protecting Authentication Endpoints

Login, password reset, OTP, and account recovery need dedicated policies because attackers can probe many usernames, passwords, or OTP destinations. Controls may include:

- Rate limits by normalized account identifier, source network, and client/session.
- Not disclosing whether an account exists in responses.
- Cooldowns and limits on verification attempts, OTP resends, or resets.
- MFA/step-up and credential stuffing detection.
- Account lockout abuse protection: prevent attackers from easily locking out victim accounts via repeated requests.
- Monitoring success/failure ratios and source clusters with identical behavior.

Do not limit solely by IP because botnets are distributed; nor solely by username because attackers can send requests across many usernames and cause denial of service to victims.

### 8.4. Fairness and Privacy

Bot mitigation can impact legitimate users, especially those sharing NAT, shared devices, mobile networks, or assistive technologies. Ensure you:

- Measure false positives and challenge failure rates.
- Provide support paths or alternative verification for legitimate users.
- Minimize collection of fingerprints and device data to what is necessary.
- Define purpose, access permissions, and retention periods for risk signal data.
- Avoid using a single weak signal to permanently lock accounts.

## 9. Protecting Call Paths and Preventing Bypass

Rate limiting is only effective if all related access paths are controlled. Review:

- Legacy API versions, route aliases, and different HTTP methods.
- Direct origin access bypassing the CDN or gateway.
- Internal endpoints callable by unauthorized workloads.
- Batch endpoints capable of bundling hundreds of operations in a single request.
- GraphQL queries capable of requesting high depth, node counts, or resolver costs.
- WebSockets or streaming connections holding long-lived resources.
- File uploads, downloads, exports, and background jobs requiring dedicated quotas.
- API keys/client IDs shared across multiple applications.

For GraphQL, limit request rate, query depth, complexity/cost, alias count, batch size, and resolver concurrency. For WebSockets, limit connection count, message rate, frame size, and idle time. For batch endpoints, limit item count and total cost, not just HTTP request count.

Origin servers should only accept traffic from authorized edge/gateway nodes or enforce an independent authentication layer; if attackers call the origin directly, edge rate limits can be bypassed. Network ACLs must be maintained alongside service-level authentication.

## 10. HTTP Responses and Contracts When Limits Are Exceeded

When a client exceeds rate limits, responses typically use `429 Too Many Requests`. Include `Retry-After` if the server knows an appropriate retry time. For system-wide overload or unavailable dependencies, `503 Service Unavailable` may be more appropriate.

| Situation | Common Status | Expected Client Behavior |
|---|---|---|
| Exceeded client/user/tenant limit | `429` | Respect `Retry-After`, slow down, and avoid immediate retries |
| Service overloaded or under maintenance | `503` | Retry with backoff and jitter if the operation is safe |
| Payload exceeds allowed size | `413` | Reduce request size; do not retry the same payload |
| Failed authentication | `401` | Re-authenticate according to the auth flow |
| Authenticated but unauthorized | `403` | Do not retry to bypass permissions |

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "detail": "Request limit exceeded. Retry later."
}
```

Responses should not leak internal thresholds, bot detection algorithms, or information about other principals. Quota/reset headers can be helpful for trusted clients if permitted by the contract; avoid exposing sensitive operational details.

Clients must retry in a controlled manner. If many clients receive `429` and retry immediately when `Retry-After` expires, they can create a new burst. Use jitter and retry caps to spread out retry timing.

## 11. Example API Policy Design

Suppose a system has three endpoints:

| Endpoint | Cost/Risk | Illustrative Limits |
|---|---|---|
| `GET /catalog` | Cheap, cacheable | Token bucket by IP/client and global edge limit |
| `POST /reports/export` | High CPU, DB, and storage cost | Per-tenant quota, max 2 concurrent tasks, cost budget, and bounded queue |
| `POST /auth/otp` | Generates SMS cost and affects others | Limits by account/destination, IP/client, cooldown, and global provider budget |

A policy can combine checks:

```text
request = normalizeRouteAndPrincipal(httpRequest)

applyEdgeLimit(request.sourceNetwork)
applyClientLimit(request.clientId, request.route)

if endpointRequiresUser:
    user = authenticate(request)
    applyUserLimit(user.id, request.route)
    applyTenantLimit(user.tenantId, request.route)

applyGlobalCapacity(endpoint, estimatedCost(request))
acquireConcurrencyPermit(endpoint, principal)

authorize(userOrWorkload, action, resource)
validateRequestAndBusinessRules(request)
executeWithTimeoutAndAudit()
releaseConcurrencyPermit()
```

This pseudocode illustrates ordering. In real systems, not every bucket is needed for every endpoint. Select dimensions based on risk and ensure principals are authenticated before using their IDs as keys. For anonymous requests, use only sources safely identifiable at the edge.

If multiple buckets must be updated together, design an atomic operation or clear debit/rollback semantics. Concurrency permits must be released even when validation, downstreams, or responses throw exceptions.

## 12. Testing Rate Limits and Bot Mitigation

Testing should not merely confirm that one client sending too fast receives `429`. Simulate multiple instances, multiple sources, proxies, legitimate users, and infrastructure failures.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Burst | Sending tightly clustered requests and around fixed-window boundaries | Bursts are bounded per selected algorithm |
| Sustained traffic | Maintaining traffic over an extended period | Average does not exceed refill/quota |
| Distributed sources | Same principal calling across multiple IPs/instances | Per-principal limit remains enforced |
| Shared NAT | Multiple legitimate users sharing an IP | All users are not blocked solely due to shared IP |
| Proxy spoofing | Client sends forged `X-Forwarded-For` | IP is resolved via trusted proxy chain |
| IPv6 | One source rotates addresses within a prefix | Normalization and prefix policies work as designed |
| Multi-bucket | IP bucket allows but tenant/global bucket rejects | Mandatory buckets are not exceeded; state updates consistently |
| Concurrency | Slow requests exceed concurrent task limit | Permits cap concurrency and release properly |
| Distributed race | Multiple instances increment counter concurrently | Atomic updates prevent exceeding thresholds beyond defined tolerances |
| Key cardinality | Sending millions of random IDs/headers | Does not create unbounded state or fill the limiter store |
| Limiter outage | Redis timeout/failover | Fallback follows policy; sensitive endpoints do not silently drop limits |
| Bot behavior | Automation rotates IPs, user-agents, or cadence | Combined risk signals detect; does not depend on one header |
| Challenge | Forged, expired, or replayed challenge tokens | Server rejects invalid/replayed challenges |
| Retry storm | Multiple clients retry after `429`/`503` | Backoff/jitter spreads out requests |
| Bypass | Calling legacy API version or direct origin | Same limit and authorization layers apply |
| Cost abuse | One request triggers many DB/third-party calls | Cost budgets, timeouts, and concurrency protect downstreams |

Load testing should include multiple profiles: steady state, short bursts, repeated bursts, distributed traffic, and mixed traffic with expensive requests. Measure p50/p95/p99 latency, `429` rate, queue depth, CPU, memory, DB pool, Redis latency, and downstream costs. Define thresholds beforehand to avoid mistaking load tests for production traffic.

## 13. Logging, Metrics, and Incident Response

### 13.1. Metrics to Track

- Request rates by route, client, tenant, and status outcome.
- Number of throttled requests per policy and bucket.
- Token balances/refills or counter utilization in aggregate.
- Concurrent requests, queue depth, wait times, and canceled tasks.
- Redis/rate-limit latency, timeouts, errors, memory, evictions, and cardinality.
- Challenge rates, completion rates, false positives, and accounts/sessions flagged for risk.
- Downstream latency, retry counts, circuit breaker states, and cost units.
- Traffic reaching the origin directly without passing through edge/gateway.

### 13.2. Contextual Logs Without Data Exposure

Logs should record policy ID, route template, normalized client/user/tenant ID, source network at the necessary granularity, allow/deny decision, cost estimate, and correlation ID. Do not log tokens, API keys, cookies, challenge secrets, or sensitive payloads. Apply sampling for high-volume traffic while preserving detailed logs for critical security events.

### 13.3. When Abnormal Traffic Occurs

1. Identify affected endpoints, sources, principals, and resources.
2. Distinguish volumetric traffic, legitimate bursts, bot automation, and client retry bugs.
3. Tighten protections at the edge/gateway; constrain policies for affected routes or principals.
4. Protect downstreams with concurrency limits, timeouts, circuit breakers, and load shedding.
5. If business abuse occurred, audit quotas, reservations, transactions, and created side effects.
6. Preserve access for legitimate users; avoid blocking entire NATs or tenants based on a single signal.
7. Post-incident, tune thresholds using telemetry, add regression tests, and update capacity plans.

Do not arbitrarily alter system-wide limits during an incident without understanding the impact on other endpoints. Each policy should have an owner, scope, default values, and rollback procedure.

## 14. Pre-Release Checklist

- [ ] Burst, distributed traffic, bot automation, and volumetric DDoS are distinguished.
- [ ] Each endpoint has an appropriate cost model, burst allowance, and capacity limit.
- [ ] Rate limits, quotas, and concurrency limits are defined separately.
- [ ] Algorithms are chosen based on burst behavior, accuracy, state, and cost.
- [ ] Limits exist by source network, client, user, tenant, route, resource, and global capacity where needed.
- [ ] Forwarded IPs are trusted only from configured proxies/CDNs; forged headers are stripped.
- [ ] Key dimensions are normalized, have TTLs, and do not produce unbounded cardinality.
- [ ] Distributed counters update atomically; limiter store failure modes are defined.
- [ ] Local and global limits do not cause oversubscription beyond acceptable levels.
- [ ] Expensive endpoints have concurrency limits, queue bounds, timeouts, backpressure, and load shedding.
- [ ] Bot detection combines multiple signals, applies progressive challenges, and measures false positives.
- [ ] Login, OTP, recovery, and cost-incurring operations have dedicated policies.
- [ ] Legacy API versions, batching, GraphQL, WebSockets, direct origin, and internal routes cannot bypass policies.
- [ ] `429`/`503` responses and `Retry-After` have clear contracts; clients use backoff/jitter.
- [ ] Tests cover bursts, distributed sources, NAT, IPv6, race conditions, Redis outages, key cardinality, and bypasses.
- [ ] Metrics/logs suffice for investigation without leaking credentials or sensitive data.

## Conclusion

Burst, distributed traffic, and bot automation must be controlled across multiple layers because individual sources or requests may look valid while aggregate traffic overloads or abuses the API. Choose rate-limiting algorithms matching endpoint characteristics, combine per-principal limits with global capacity, update distributed state atomically, protect concurrency and downstreams, and use multiple signals to detect bots. Proper trusted proxy handling, bounded key cardinality, failure policies, fairness, and distributed testing are essential for limits to work effectively in production.
