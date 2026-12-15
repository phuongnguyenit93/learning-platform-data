# Rate Limit Overload

## 1. What Is Rate Limit Overload?

**Rate limit overload** is a condition in which request traffic exceeds what an authentication service can safely process, saturating resources or causing legitimate requests to slow down and fail. Rate limiting bounds the rate or count of requests; overload control protects remaining processing capacity through backpressure, admission control, and load shedding.

In authentication, a login request can consume far more resources than an ordinary read request. The server may need to normalize identifiers, read credential verifiers, run Argon2id/bcrypt, query a risk engine, generate an MFA challenge, call an IdP, or write a session. Attackers can exploit this cost to exhaust CPU, memory, database connections, thread pools, or SMS/push provider quotas.

Example: a bot sends tens of thousands of failed login attempts in a short period. If every request executes a high-cost password hash before load control kicks in, the authentication service's CPU can saturate. Legitimate users cannot sign in either, even though the attacker guesses no passwords correctly.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, rate limit overload is an availability control across credentials, MFA, tokens, sessions, and account recovery. The goal is to preserve sufficient capacity for legitimate users, curb the cost imposed by malicious requests, and prevent protective mechanisms from causing a self-inflicted denial of service.

## 2. Distinguishing Rate Limiting, Overload Control, and Account Lockout

These three mechanisms are frequently confused:

| Mechanism | Objective | Example |
| --- | --- | --- |
| **Rate limiting** | Cap request count or request cost per key and time window. | An account hint may only attempt a set number of tries within a time interval. |
| **Overload control** | Keep the system within capacity limits and prioritize critical work. | Reject requests before the KDF queue or connection pool saturates. |
| **Account lockout** | Temporarily block an account from logging in after a specific condition. | Temporary lock or cooldown after multiple failed authentication attempts. |

Rate limits typically apply to a source, principal, tenant, endpoint, or the global system. Overload control focuses on real resources such as CPU, memory, queue depth, and dependency latency. Account lockout acts directly on an account and can be weaponized by attackers to lock out victims' accounts.

Never rely solely on account lockout to protect a system from overload. Attackers can deliberately send wrong passwords for targeted accounts to disrupt service for legitimate users.

## 3. Why Is Authentication Prone to Overload?

Several steps in an authentication flow are expensive or depend on external services:

| Component | Cost or Constraint | Consequence When Overloaded |
| --- | --- | --- |
| Password hashing | CPU and memory; intentionally costly to resist offline guessing. | CPU saturation, memory pressure, and growing request queues. |
| Credential database | Connections, IOPS, locks, and query capacity. | Slow logins, pool exhaustion, or database failover. |
| Risk engine | CPU, feature store, and signal lookups. | Higher latency or missed risk evaluations. |
| MFA push/SMS | Provider quota, delivery cost, and callback capacity. | Prompt spam, rising cost, or delayed OTP delivery. |
| Email recovery | Provider quota, queue, and deliverability. | Slow password resets or bulk-sending abuse. |
| Token endpoint | Cryptographic signing, database, and grant processing. | Unable to issue or refresh tokens in time. |
| Session store | Read/write throughput and replication. | Unable to create, read, or revoke sessions. |
| Introspection/policy service | Network round-trips and backend queries. | Downstream APIs slow down alongside the dependency. |
| Logging/telemetry | Event volume, serialization, and ingest capacity. | Log pipeline stalls or adds latency to the request path. |

Password hashing is a prime example: high cost protects password verifiers if the database leaks, yet also makes every online attempt consume server resources. Attackers do not need the right password to burn CPU; they only need to send enough requests that reach hashing.

## 4. Threat Model and Availability Objectives

Attackers can:

- Send high request volumes from a single IP or distributed across many IPs/proxies.
- Try many usernames from one source or one username from many sources.
- Trigger floods of MFA challenges, SMS messages, email resets, or recovery requests.
- Send oversized request bodies, very long identifiers, or expensive-to-parse payloads.
- Flood token refresh, introspection, or federation endpoints.
- Exploit automatic retries from browsers, SDKs, gateways, and other services.
- Generate high concurrency to exhaust KDF workers, database pools, or queues.
- Use one tenant/client to degrade other tenants.

Defenses must:

1. Limit requests before expensive processing steps begin.
2. Protect both per-caller quotas and the aggregate capacity of each dependency.
3. Maintain fairness so one tenant or source cannot consume all capacity.
4. Preserve paths for emergency admins and legitimate users per policy.
5. Return safely retryable errors without encouraging retry storms.
6. Avoid leaking account state, internal quotas, or bot-detection signals.
7. Preserve authentication/MFA/authorization requirements under degradation.

Availability does not mean every request must be accepted. When a system nears overload, rejecting a portion of requests early can keep the service operational for the rest.

## 5. Enforcing Limits Across Multiple Layers

A single limiting layer is easy to bypass or prone to false positives. Architecture should combine:

| Layer | Example Keys or Signals | Purpose |
| --- | --- | --- |
| Edge/WAF | IP, network prefix, connection, endpoint, bot signals | Block bursts and junk traffic before reaching the app. |
| API gateway | Client, tenant, route, request cost | Partition quotas and protect backends. |
| Authentication service | Account hint, device/session, auth flow | Bound credential and challenge attempts. |
| KDF worker pool | Concurrent hash jobs, CPU/memory budget | Prevent password hashing from exhausting resources. |
| Dependency client | IdP, MFA, email, SMS, database pool | Protect each dependency and provider quota. |
| Global service | Total requests, concurrency, and queue depth | Keep the system within tested capacity. |

Edge limits filter blatantly abnormal traffic, but do not replace per-account quotas. Per-account limits curb brute force, but do not stop password spraying across many accounts. Global limits protect the service, yet require fairness so one tenant cannot consume the entire quota.

## 6. Multi-Dimensional Rate Limiting

For authentication, consider these dimensions:

- **Per source:** IP, network prefix, or edge-verified source.
- **Per account hint:** normalized identifier, even when the account does not exist.
- **Per device/session:** device signals or securely created pre-auth sessions.
- **Per tenant/client:** load bounds for an organization or application.
- **Per endpoint/flow:** login, token, MFA, password reset, recovery, enrollment.
- **Per challenge/factor:** attempt counts for OTP, push, or recovery codes.
- **Global:** overall auth service, KDF pool, and each dependency.

Do not rely solely on IP: many employees share a NAT/VPN, while attackers rotate IPs. Device fingerprints can also be inaccurate or spoofed; use them only as combined signals.

### 6.1. Account Hints and Privacy

Systems often need to rate-limit by username/email before knowing whether the account exists. Normalize the identifier per login rules and derive a counter key via HMAC with a server-side secret.

Conceptual example:

~~~text
normalized = normalize(accountIdentifier, tenant)
counterKey = HMAC(rateLimitKey, tenant || normalized)
~~~

This avoids storing raw emails/usernames in the rate limit store. Manage HMAC key rotation and avoid changing normalization rules in ways that unexpectedly split counters for one account.

Apply quotas to nonexistent account hints too, preventing differences or free passes for enumeration requests. Never return an "account rate limited" status in a way that reveals whether an account exists.

## 7. Rate Limiting Algorithms

Common algorithms:

| Algorithm | How It Works | Considerations |
| --- | --- | --- |
| Fixed window | Counts requests within fixed intervals. | Simple, but allows bursts across window boundaries. |
| Sliding window | Counts requests over a rolling time interval. | More accurate, but can require more state or compute. |
| Token bucket | Tokens refill at a steady rate; each request consumes tokens. | Allows bounded bursts while controlling average rate. |
| Leaky bucket | Processes requests at a steady rate. | Smooths load, but needs queue or reject policies. |
| Concurrency limit | Caps requests executing simultaneously. | Protects workers, connections, and dependencies from exhaustion. |
| Cost-based quota | Requests consume weighted resource units. | Useful when endpoints differ sharply in cost. |

No single algorithm fits every endpoint. Login/password verification needs concurrency and KDF budget protection; SMS delivery needs send-count and cost quotas; JWKS refreshes need single-flight; introspection needs concurrent call limits.

### 7.1. Token Bucket

A token bucket has two main parameters:

- **Refill rate:** tokens added per second.
- **Burst capacity:** maximum tokens that can accumulate.

A request proceeds only if the bucket holds enough tokens. Once the burst is spent, the system admits requests only at the refill rate.

Token buckets fit scenarios needing small legitimate bursts, such as users signing in together at the start of a work shift. Choose burst capacity from capacity tests and overall quotas, never guesswork.

### 7.2. Cost-Based Limiting

One request can consume far more resource units than another. Examples:

- A session cache hit check has low cost.
- Password hash verification has high CPU/memory cost.
- Sending an SMS OTP incurs provider cost.
- Token exchange may call the authorization server and sign tokens.

Instead of charging every request one token, weight operations by cost. Calibrate weights from real benchmarks and never let clients self-report cost.

## 8. Protecting Password Hashing and KDF Workers

Password hashing must be slow enough to deter offline cracking, yet unbounded requests must not exhaust CPU/memory. Key controls:

1. Validate body size and account/password length before deep processing.
2. Normalize and validate input format cheaply.
3. Enforce source/account/tenant/global quotas before running KDF.
4. Use a bounded worker pool and cap password hashing concurrency.
5. Never enqueue unbounded requests waiting for KDF.
6. Enforce admission control based on CPU, memory, and queue depth.
7. Measure latency and cost for deployed algorithm/cost parameters.
8. Never automatically lower password hashing cost just because the system is overloaded.

If the KDF worker pool is full, the server should reject early with an appropriate temporary response. Letting requests wait too long ties up connections, memory, and threads, worsening overload.

Never run a faster dummy hash for nonexistent usernames. Besides timing side-channels, account-miss branches must also be charged against budgets and rate limits.

## 9. Protecting MFA, OTP, and Recovery from Spam

MFA/recovery flows can be abused to burn quotas or harass users:

- Push fatigue: repeatedly sending prompts to users.
- SMS pumping: sending OTPs to high-cost phone numbers or expensive regions.
- Email bombing: triggering floods of password reset messages.
- OTP guessing: brute-forcing codes against one challenge.
- Recovery abuse: flooding support requests or guessing recovery codes.

Controls:

- Limit challenges created per account, source, device, and tenant.
- Cap SMS/email sends per time window and budget.
- Apply cooldowns and deduplicate rapid user clicks.
- Bind OTPs to challenge, purpose, principal, and expiry.
- Limit attempts per challenge and consume valid codes once.
- Provide cancel/deny on push prompts and alert on uninitiated prompts.
- Never auto-open weaker fallbacks when the primary factor fails.
- Monitor costs and volumes by provider, tenant, and destination pattern.

Never reveal whether an account exists in OTP send responses. For nonexistent accounts, return a generic message without sending an actual message.

## 10. Avoiding Denial of Service via Account Lockout

Hard-locking an account after a few failed attempts lets attackers lock out victims at will. To mitigate risk:

- Prefer progressive throttling and time-bounded cooldowns.
- Combine account limits with source/device/global signals.
- Never let an untrusted source permanently lock an account.
- Allow legitimate users to recover through verified channels.
- Use step-up or CAPTCHA as an extra signal, not the sole defense.
- Separate per-source rate limits from global account status.
- Track false positives and maintain safe support procedures.

If policy requires temporarily suspending an account under high risk, require clear triggers, expiry, appropriate messaging, and a verified unlock workflow. Never impose indefinite lockouts solely from failed requests.

## 11. Overload Control: Admission, Backpressure, and Load Shedding

Quota-based rate limiting alone is insufficient if concurrent legitimate requests exceed capacity. Overload control tracks real resources and decides whether to admit more work.

- **Admission control:** accept requests only when sufficient capacity or quota remains.
- **Backpressure:** slow producers or signal consumers to back off.
- **Load shedding:** reject a fraction of requests early to keep the rest of the system alive.
- **Bulkhead:** isolate worker/connection pools per dependency or task group.
- **Circuit breaker:** halt calls to continuously failing dependencies.
- **Queue bound:** cap count and wait time of queued work.

~~~mermaid
flowchart TD
    A["Authentication request"] --> B["Edge quota"]
    B --> C["Gateway tenant/client limit"]
    C --> D["Auth service admission control"]
    D --> E{"KDF capacity available?"}
    E -->|No| F["Early reject / Retry-After"]
    E -->|Yes| G["Bounded KDF worker pool"]
    G --> H["MFA / token / session dependencies"]
    H --> I["Authentication result"]
    F --> J["Metrics and abuse telemetry"]
    I --> J
~~~

Queues are not infinite holding pens. Huge queues merely delay overload while inflating memory, latency, and work on already-timed-out requests. For interactive logins, early rejection is usually better than long queue waits.

## 12. Distributed Rate Limiting

When an auth service runs across multiple instances, per-instance in-memory counters cannot enforce global quotas. Attackers can spread requests so each node sees only part of the traffic.

Options:

| Design | Advantages | Trade-offs |
| --- | --- | --- |
| Shared atomic counter | Consistent quotas across instances. | Counter store can become a hot dependency. |
| Gateway centralized limiter | Single policy enforcement point for many services. | Requires gateway HA and capacity. |
| Sharded counters | Distributes load by key. | Must account for variance and hot keys. |
| Local emergency limiter | Protects each instance when shared store fails. | Does not enforce global quotas. |
| Hierarchical quota | Combines global, tenant, and local budgets. | More complex policy and accounting. |

With shared counters, updates must be atomic so two instances do not read remaining quota simultaneously and both admit past the limit. TTLs clean up stale state. Bound key cardinality so attackers cannot create millions of keys with random usernames.

A local limiter can act as an emergency guard when the shared store fails, but must never report that global quotas remain enforced. Explicitly log the active mode and approximate limits.

## 13. When the Rate Limiter Fails

The rate limiter is itself a dependency and can time out, disconnect, or return stale results. Define behavior per endpoint type:

| Endpoint | When Shared Limiter Is Unavailable |
| --- | --- |
| Login/password | Use local emergency budget and conservative concurrency caps; if KDF capacity cannot be protected, temporarily reject. |
| MFA/SMS send | Never send unbounded messages; use local/provider budget quotas or temporarily reject. |
| Password reset/email | Keep local limits and queue budgets; never open email floods. |
| Token/introspection | Use approved caches/limits; protect dependencies and never skip token validation. |
| Public metadata | May serve cached responses if non-sensitive and unexpired. |

There is no single fail-open/fail-closed answer for every endpoint. Decisions must weigh request cost, abuse risk, and fallback capacity. If even a local limiter cannot protect KDF or providers, controlled rejection beats unbounded processing.

## 14. Fairness and Traffic Prioritization

One tenant or caller group must not consume the entire authentication service's capacity. Approaches include:

- Dedicated quotas per tenant/client.
- Global reserves for essential traffic.
- Weighted fair queuing across request classes.
- Separate concurrency budgets for login, tokens, MFA, and recovery.
- Admission policies for admin/break-glass under emergency procedures.
- Per-tenant dashboards and alerts to spot noisy neighbors.

Prioritization must never become an authentication bypass. Break-glass or admin traffic still requires credentials, factors, approval, and audit per policy; it may receive reserved capacity only after authenticating the right source/flow.

Never trust a client-sent `X-Priority` header to prioritize requests. Priority must be assigned by an authoritative gateway or policy engine from verified identity and work class.

## 15. HTTP Responses and Retry Guidance

Status codes should distinguish quotas from overload where appropriate:

| Situation | Common Response | Meaning |
| --- | --- | --- |
| Caller exceeds own quota | `429 Too Many Requests` | Request throttled per policy. |
| Service overloaded, cannot accept work | `503 Service Unavailable` | Temporarily out of capacity. |
| Dependency timeout or transient error | Possibly `503` or appropriate gateway error | Request could not complete due to dependency. |
| Wrong credentials | Generic authentication failure response | Do not confuse with quota/overload. |

`Retry-After` can indicate when to retry if a reasonable estimate exists. Never leak secret quota thresholds, account status, or risk scores. On login endpoints, response bodies must avoid account enumeration.

Clients should:

- Respect `Retry-After` when present.
- Use exponential backoff and jitter.
- Never fire duplicate login requests concurrently.
- Never retry wrong-credential errors as if they were network failures.
- Bound total time and retry attempts.
- Avoid automatically triggering new MFA challenges when the prior request outcome is ambiguous.

## 16. Preventing Retry Storms from Clients and Services

When a service returns errors, browsers, SDKs, or downstream services may retry simultaneously. If every layer retries multiple times, one initial request can multiply into many downstream requests.

Measures:

1. Assign a single retry owner per dependency.
2. Use exponential backoff with jitter.
3. Enforce retry budgets per client/tenant and dependency.
4. Use idempotency keys for operations with side effects.
5. Bound overall request duration.
6. Stop retrying when circuit breakers are open or quotas are exhausted.
7. Never retry invalid credentials, invalid signatures, or wrong audiences.
8. For ambiguous token exchange or refresh timeouts, follow protocol/provider semantics.

Never blindly retry sending an SMS or generating a reset token after a timeout. The provider may already have executed the side effect; use idempotency or check state before resending.

## 17. Monitoring Capacity and Overload

Track both traffic and resources:

- Request rate, concurrent requests, and rejected requests per endpoint.
- Rates of 429, 503, timeouts, and p50/p95/p99 latency.
- CPU, memory, GC, KDF worker utilization, and queue depth.
- Password hash verification counts and processing time by algorithm/cost.
- Database connection pools, query latency, lock waits, and error rates.
- MFA/SMS/email volume, provider quotas, and costs.
- Per-tenant quota consumption and noisy-neighbor signals.
- Shared limiter latency, error rate, key cardinality, and local fallback mode.
- Retry counts, circuit breaker states, and request shed rates.
- Login successes/failures to separate attacks from legitimate traffic.

Correlate multiple signals in alerts. High CPU alone could be legitimate peak traffic; rising password failures combined with KDF saturation and many new account hints warrants investigation.

Never log passwords, OTPs, recovery codes, API keys, tokens, or session cookies in metrics/logs. Use pseudonymous identifiers or HMAC keys when analyzing per principal.

## 18. Pseudocode Example: Login Admission Control

~~~ts
async function handleLogin(request) {
  validateBodySize(request);
  validateIdentifierAndPasswordLength(request);

  const keys = buildRateLimitKeys({
    tenantId: request.tenantId,
    accountHint: request.account,
    trustedSource: request.edgeVerifiedSource,
    deviceKey: request.preAuthDeviceKey
  });

  const decision = await limiter.consumeAtomically(keys, {
    operation: "password-login"
  });

  if (!decision.allowed) {
    return genericThrottledResponse(decision.retryAfter);
  }

  const slot = await kdfAdmission.tryAcquire();
  if (!slot) {
    return serviceOverloadedResponse();
  }

  try {
    return await verifyCredentialsAndContinue(request);
  } finally {
    slot.release();
  }
}
~~~

This is illustrative pseudocode. `trustedSource` must come strictly from a trusted proxy/edge; never trust client-supplied forwarding headers. The `limiter` must enforce quotas across tenant, principal hint, source, and global budgets. `kdfAdmission` must cap concurrency without unbounded queuing. Responses must preserve generic semantics to avoid leaking account existence.

## 19. Example: Bot Exhausting KDF Capacity

A login portal runs four instances. Every failed password attempt runs Argon2id. A distributed bot sends many random usernames and drives CPU up; legitimate users begin hitting timeouts.

**Response:**

1. The edge applies burst limits per source/network and drops abnormally sized requests.
2. The gateway enforces per-tenant/client quotas and a global request budget.
3. The authentication service normalizes account hints, uses HMAC counters, and applies per-principal limits even for nonexistent accounts.
4. The KDF worker pool caps concurrency to benchmarked CPU/memory capacity.
5. When the KDF pool is full, requests are rejected early with a temporary response instead of queuing indefinitely.
6. If the shared limiter fails, local emergency limiters kick in with conservative budgets and alert on degraded mode.
7. MFA and password reset enforce separate quotas so attackers cannot pivot to secondary endpoints.
8. Clients receive bounded retry guidance using backoff and jitter.
9. The SOC monitors sources, tenants, account-hint cardinality, and login success/failure ratios to scope the attack.
10. As traffic subsides, the system gradually restores concurrency and checks latency, queue depth, and provider health.

The goal is to preserve capacity for valid requests and stop KDF queues from growing unboundedly. Never lower password hashing cost to solve overload, as doing so weakens offline cracking protection.

## 20. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Rate limiting by IP alone | Distributed bots bypass limits; NATs get falsely blocked. | Combine principal, source, tenant, device, and global budgets. |
| Counting requests without cost | KDF/SMS endpoints burn far more resources than reads. | Cost-based quotas and per-dependency concurrency limits. |
| Running password hash before admission control | Junk requests still burn CPU/memory. | Cheap validation and quotas before KDF. |
| Unbounded KDF queues | Memory/threads exhausted and latency grows infinitely. | Bounded worker pools, bounded queues, and early rejection. |
| Lowering password hash cost on overload | Weakens password verifier protection. | Throttle admission and capacity; keep cost per security policy. |
| Hard-locking accounts after a few failures | Attackers can DoS victims. | Progressive throttling, cooldowns, and safe recovery. |
| No rate limits on MFA/recovery | SMS pumping, push fatigue, and email bombing. | Dedicated quotas by challenge, account, destination, tenant, and provider. |
| Counters only in per-instance RAM | Global quotas exceeded across distributed requests. | Shared atomic limiter or hierarchical quotas. |
| Failing completely open when limiter fails | Attackers can exhaust KDF/providers. | Local emergency budgets, concurrency caps, or controlled rejection. |
| Automatic retries across multiple layers | Retry storms amplify overload. | Single retry owner, budgets, backoff, jitter, and idempotency. |
| Trusting client priority headers | Attackers elevate their own priority. | Derive priority from verified identity/policy. |
| Monitoring CPU alone | Unclear which endpoint, tenant, or dependency caused load. | Correlate traffic, queues, KDF, providers, limiters, and login outcomes. |

## 21. Rate Limit Overload Checklist

Before deploying an authentication service to production, check:

1. Are there dedicated capacity budgets for login, KDF, tokens, MFA, recovery, sessions, and introspection?
2. Are requests validated for size/format before expensive steps?
3. Is rate limiting multi-dimensional: source, account hint, device, tenant, endpoint, challenge, and global?
4. Are account hints normalized and protected in counters with HMAC/pseudonymous keys?
5. Do quotas apply to nonexistent accounts to prevent enumeration and abuse?
6. Do KDF workers have concurrency limits, memory budgets, bounded queues, and early rejection?
7. Do cost-based quotas reflect password hashing, SMS, email, and token exchange costs?
8. Do MFA/OTP/recovery enforce challenge, resend, retry, and one-time-use limits?
9. Do account lockouts prevent attackers from triggering denial of service?
10. Does the shared limiter have atomic updates, HA, TTLs, and key cardinality controls?
11. Are local emergency limiters and clear policies defined for shared limiter failures?
12. Are admission control, backpressure, load shedding, bulkheads, and circuit breakers placed properly?
13. Do queues cap item counts, wait times, and duplicate message handling?
14. Do `429`/`503` and `Retry-After` have clear semantics without leaking account state?
15. Do clients/services enforce retry budgets, exponential backoff, jitter, and idempotency?
16. Are tenant fairness and capacity reserves configured for essential work per policy?
17. Do metrics track KDF utilization, queue depth, provider quotas, limiter health, and `429`/`503` rates?
18. Have distributed bots, shared NATs, hot keys, shared limiter outages, KDF saturation, SMS spam, and retry storms been tested?

**Conclusion:** Handling rate limit overload in authentication requires combining multi-dimensional quotas with admission control and real resource bounds. Protect KDF workers, MFA/recovery providers, token endpoints, and databases before they saturate; use bounded queues, load shedding, fairness, and retry budgets to preserve availability. Never use hard account lockouts or full fail-open behavior as primary solutions. Under overload, early controlled rejection is safer than admitting requests beyond capacity and letting the entire authentication flow collapse.
