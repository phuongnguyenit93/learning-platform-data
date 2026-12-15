# Per-Client Rate Limiting in HMAC HTTP Request Authentication

## 1. Context: multiple clients sharing one HMAC API

Suppose an API accepts order-creation commands from three partners:

```text
Client A (merchant-a) -- K1 / Key ID A1 --+
                      -- K2 / Key ID A2 --+-- API Gateway
Client B (merchant-b) -- K3 / Key ID B1 --+        |
Client C (merchant-c) -- K4 / Key ID C1 --+    HMAC Verifier
                                                   |
                                           Per-client limiter
                                                   |
                                               Business API
```

Client A may hold **two simultaneously accepted credentials** during a key rotation. B and C are independent clients. If A sends thousands of requests per second, the system must protect resources **without accidentally draining B's and C's budgets**. At the same time, an attacker could send millions of requests carrying a valid Key ID with a **bad HMAC** to burn CPU before the system even knows who the real caller is.

**Per-client rate limiting** is the mechanism for limiting request frequency or cost based on the **server-verified client identity**, according to a published quota and time window or accumulation mechanism. In an HMAC model, what matters is not merely picking token bucket vs. sliding window, but choosing the **right moment to identify the client**, the **right quota partition key**, and the **right scope across servers/regions**.

The lesson **Per-client rate limiting** belongs to the **Multi-client** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module's scope is designing HTTP request authentication using **HMAC with a shared secret**, signing a canonical request consisting of method, URI, signed headers, and/or body; practicing signature verification, replay protection with timestamps/nonces, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**. This lesson connects rate limiting into that verification pipeline rather than treating rate limiting as an isolated counter.

### Learning objectives

- Distinguish **rate limits**, **long-term quotas**, **concurrency limits**, **replay protection**, and **idempotency**.
- Assign quotas using the **verified client/principal ID from the server-side credential registry**, never trusting an unverified Key ID or `X-Client-Id`.
- Design a **two-tier defense**: pre-authentication flood protection and **post-HMAC-verification** identity-based rate limiting.
- Understand token buckets, refills, bursts, time windows, request costs, key rotation, quota hierarchies, and cross-client fairness.
- Design atomic/shared limiters across multiple JVMs and regions; handle outages, TTLs, evictions, and over-budget traffic.
- Define semantics for HTTP `429`, `Retry-After`, retries with fresh timestamp/nonce/HMAC signature, and a stable idempotency key.
- Practice a Java 17 example and an integration test matrix covering gateways, timeouts, concurrency, rotation, and authorization.

## 2. Rate limiting is not authentication, authorization, or anti-replay

| Mechanism | Question it answers | Unit / basis |
| --- | --- | --- |
| **HMAC authentication** | Does the caller know the shared secret matching a valid credential, and is the signed request intact? | Exact Key ID → secret + canonical bytes + MAC. |
| **Credential lifecycle** | Is the credential ACTIVE, valid for audience/route/version, and neither revoked/suspended/expired? | Server-side credential registry. |
| **Timestamp + nonce** | Is the signed HTTP attempt still fresh and not previously admitted? | Time window and atomic replay cache per credential/nonce. |
| **Authorization** | Does the verified principal have permission for the operation on the specific resource? | Principal, role/scope, resource ownership, and active policy. |
| **Per-client rate limit** | How many resources may a verified client consume within a time interval? | Verified client ID, operation/cost, and quota policy. |
| **Idempotency** | Do multiple HTTP attempts for the same business intent produce duplicate side effects? | Verified principal + logical operation + idempotency key/fingerprint. |
| **Concurrency limit** | How many requests or jobs may a client have **in flight simultaneously**? | Active slots/leases, released upon completion. |
| **Long-term quota** | How many calls per day or units per month may a client consume? | Billing/usage period, durable ledger or counter. |

A request can have a **valid HMAC**, **fresh timestamp**, **unused nonce**, and **full permissions**, yet still be rejected with **`429 Too Many Requests`** because the client exhausted its rate budget. Conversely, a request with a **bad HMAC** does not become authenticated merely because the token bucket still has capacity.

**Never use a rate limiter to replace a replay cache.** Suppose a client is limited to 100 requests/second. An attacker replaying a valid payment request once can still cause duplicate business effects if nonces/idempotency are skipped. A rate limiter counts rate; it **does not verify a nonce has never been used**.

## 3. Which identity is “Client” when there are multiple keys?

In HMAC, `X-Key-Id` is a **public lookup hint**; it helps the server locate the right shared secret. The `clientId` used as the quota key must be determined **only after** the server verifies the credential, signature, and policy.

Example registry:

```text
Credential A1:
  keyId: kid_a1
  principalId: merchant-a
  verifiedClientId: integration-merchant-a
  state: ACTIVE

Credential A2:
  keyId: kid_a2
  principalId: merchant-a
  verifiedClientId: integration-merchant-a
  state: ACTIVE  # rotating

Credential B1:
  keyId: kid_b1
  principalId: merchant-b
  verifiedClientId: integration-merchant-b
  state: ACTIVE
```

The strings `kid_a1` here are **diagram labels**, not strings conforming to the Key ID grammar of the Java example below.

If the goal is a quota **per logical client**, Key IDs A1 and A2 must share **the same bucket**:

```text
rate:v1:integration-merchant-a:POST:/v1/orders
```

If using `rate:v1:<X-Key-Id>`, A could **double its budget** by rotating to A2 or provisioning extra credentials. Keying a quota namespace by Key ID is sometimes intentional (a per-API-key limit), yet must be explicitly documented as a **per-credential limit**, not a **per-client limit**.

### Distinguishing principal, client, tenant, and credential

| Identifier | Trusted source | When to include in rate key? |
| --- | --- | --- |
| **Key ID** | Unverified header; becomes an exact credential only after lookup/MAC. | When the API contract intentionally limits **per credential**. |
| **Verified client ID** | Server metadata bound to the credential after valid HMAC. | Default choice for **per-client rate limiting**. |
| **Verified principal ID** | Principal/identity confirmed by the credential store. | When multiple integrations belong to one caller and must share a budget. |
| **Verified tenant/account ID** | Server-side tenant mapping and policy; never trust self-asserted strings. | For tenant-wide hierarchical quotas alongside per-integration quotas. |
| **Source IP** | Remote peer or forwarding chain strictly from trusted ingress. | Suitable for **pre-auth**/network abuse tier; never replaces client identity. |
| **Route/operation** | Route reliably resolved by ingress/backend. | Used for per-endpoint budgets or weighted costs. |

**Never directly trust** `X-Client-Id: merchant-b`, `X-Tenant: premium`, or `X-Rate-Plan: unlimited` from the request to assign quotas: attackers can alter them. Even when a field is HMAC-signed, a client-supplied value is **only trusted if server policy binds it to the verified credential**.

## 4. Two tiers of rate limiting: pre-auth and post-auth

If traffic is controlled only after completing HMAC verification, an attacker can claim millions of random Key IDs to overload parsers, the credential store, SHA-256 body hashing, HMAC computation, and the replay cache. Yet if counting by Key ID **before the MAC matches**, an attacker can send bad-HMAC requests with merchant B's Key ID to **drain B's quota**.

The solution is **two tiers using two distinct identity sources**:

```mermaid
flowchart TD
    A["Network / HTTP ingress"] --> B["Cheap pre-auth admission: IP, connection, global caps"]
    B --> C{"Pre-auth capacity available?"}
    C -->|No| R0["Drop / overload policy; DO NOT invoke HMAC"]
    C -->|Yes| D["Bounded parse + credential lookup + status"]
    D --> E["Verify HMAC, timestamp, nonce atomically"]
    E --> F{"Authentication passed?"}
    F -->|No| R1["401 / 400 / 503 depending on cause"]
    F -->|Yes| G["Verified clientId + principalId"]
    G --> H["Authorization / scope policy"]
    H --> I{"Authorized?"}
    I -->|No| R2["403 / policy denial"]
    I -->|Yes| J["Atomic per-client rate limit admission"]
    J --> K{"Budget available?"}
    K -->|No| R3["429 + Retry-After; no business effect"]
    K -->|Yes| L["Idempotency + business transaction"]
```

### Tier 1: pre-auth protection

Place **coarse limits** on signals available before verifying the caller: connections per IP, request rate per IP, header/body sizes, global CPU budget, lookup timeouts, body streaming limits, and edge DoS protection. Use IP across the proper trust boundary: Internet-supplied `X-Forwarded-For` can be spoofed unless the gateway strips it and establishes a trusted chain.

**Fairness note:** multiple legitimate clients may sit behind the **same NAT, proxy, or mobile network**. Overly tight IP limits can lock out the whole group; pre-auth policy should act as an anti-abuse layer with reasonable capacity, not a replacement for identity-aware quotas.

### Tier 2: post-auth per-client budget

Only after credential/MAC/freshness/nonce pass does the verifier emit **`VerifiedClient`** containing registry-verified `clientId`, `principalId`, and scopes. The rate limiter deducts budget by that identity and operation, independent of the current Key ID. Bad-MAC requests **must never deduct tokens from the budget of a merchant whose Key ID was spoofed**.

In some systems, **authorization and rate limiting may swap order** based on the threat model—for instance, counting all authenticated requests (including unauthorized ones) in a separate budget to curb brute-forcing business IDs. This lesson places **authorization before per-client business budgets**, while keeping pre-auth protection and optionally a separate **authenticated-abuse limiter** for unauthorized requests. What matters is stating clearly which request types charge which budget.

## 5. Per-client rate limiting and key rotation

During secret rotation, `merchant-a` has both credentials ID1/K1 and ID2/K2 allowed. The client may switch keys between two HTTP attempts:

```text
Attempt #1: X-Key-Id=ID1, HMAC(K1, ...), verifiedClient=merchant-a
Attempt #2: X-Key-Id=ID2, HMAC(K2, ...), verifiedClient=merchant-a
```

If the bucket keys on **`verifiedClient=merchant-a`**, both requests consume from **the same budget**. If keyed by Key ID, there are two budgets, letting a merchant exceed its published rate limit simply by creating multiple API keys.

An API may deliberately assign per-credential quotas to isolate independent workloads. In that case, enforce **two limits**: a per-credential bucket and an overall verified client/tenant bucket. Never let key rotation accidentally expand a customer's total quota.

### Suspension/revocation and quotas

- **SUSPENDED/REVOKED** credentials must be rejected at authentication, **never** allowed past the rate limiter just because quota tokens remain.
- Resuming a credential **does not automatically grant a fresh client bucket** if the client identity is unchanged.
- Rotating to ID2 **does not reset client quotas** or business idempotency state.
- When account-level suspension applies, enforce a **principal/tenant policy gate**; rate limiters do not replace access revocation.
- Plan/quota changes must come from **approved server-side configuration**, versioned and audited, never from client headers.

## 6. Quota policy: scope, rate, burst, and cost

A quota needs at least five attributes: **subject (who)**, **operation (what)**, **rate (sustained pace)**, **burst capacity (short-term spikes)**, and **cost (consumption per attempt)**. It also has **effective validity, policy version, and enforcement scope**.

Example API policy:

| Check scope | Rate | Burst | Meaning |
| --- | ---: | ---: | --- |
| System-wide | 2,000 req/s | 4,000 | Protects overall capacity; does not replace per-client fairness. |
| Tenant merchant-a | 100 tokens/s | 200 | All integrations under the tenant share an overall budget. |
| Client integration-a | 10 tokens/s | 20 | One client cannot starve the tenant's resources. |
| Client integration-b | 5 tokens/s | 10 | Another integration in the tenant has its own policy. |
| Client integration-a, `POST /v1/payments` | 2 tokens/s | 3 | Financial commands are capped separately. |
| Pre-auth ingress by source | Custom anti-abuse policy | IP/NAT dependent | Never keyed on unverified Key IDs. |

**These numbers are illustrative only**, not universal capacity recommendations. Real values depend on SLOs, business costs, traffic shapes, valid client counts, and infrastructure capacity.

### Defining the rate-limit key

```text
rate:<policyVersion>:<verifiedTenantId>:<verifiedClientId>:<operationId>
```

The key above illustrates **partitioning logic**, not advice to concatenate strings arbitrarily. In production, components can contain `:`, Unicode, or client-influenced characters. Use **structured tuples/binary encoding, length prefixes**, or unambiguous escaping, and accept only **verified IDs from server metadata**.

A multi-tier policy may check `tenantBucket`, `clientBucket`, and `operationBucket` together. If the contract requires **one admission to deduct tokens from all buckets or none**, use an atomic multi-key transaction/script or a decision service guaranteeing consistency. Never do:

```text
consume tenant token -> SUCCESS
consume client token -> SUCCESS
consume route token  -> DENIED
```

and treat the three steps as “atomic”. That drains tenant/client tokens even though the operation was denied. Some APIs **intentionally charge attempts before checking downstream limits**; when so, that is an explicitly published semantic, not accidental non-atomicity.

### Weighted request cost

Not every request costs the same:

```text
GET /v1/orders/{id}         cost = 1
POST /v1/orders/search      cost = 2
POST /v1/reports/export     cost = 10
```

**Cost must be determined by the server** from trusted route/policy metadata. Accepting a client's `X-Request-Cost: 0` lets an attacker invoke expensive requests for free. If cost depends on body size/row count, cap the input, validate the request snapshot, and bound worst-case cost, never trusting a body parsed differently from the signed bytes.

Explicitly specify whether budgets count **request count** or **weighted tokens**. A rate of `10 tokens/s` with request cost 5 does not allow 10 requests/s.

### Fairness and “hot” clients

One global limit protects CPU, yet does not ensure fairness. If `merchant-a` saturates the 2,000 req/s global limit, `merchant-b` can still get 429s despite spare individual quota. Combine **per-client rate limits**, **weighted fair queueing**, priority tiers, concurrency caps, and global overload control. Never promise “every client is always guaranteed its full quota” when shared infrastructure is exhausted.

## 7. Algorithms: fixed window, sliding window, token bucket, and GCRA

| Algorithm | Principle | Pros | Caveats to remember |
| --- | --- | --- | --- |
| **Fixed window counter** | Counts requests in a window, e.g., 10:00:00 to 10:01:00. | Simple to implement, cheap storage, easy TTL. | Can admit nearly 2× quota across the boundary of two adjacent windows. |
| **Sliding window log** | Stores each request timestamp within a rolling window. | Fairly accurate counting, easy to explain. | High storage/cleanup cost at high QPS. |
| **Sliding window counter** | Blends current and previous windows with weights. | Less storage than log, smoother than fixed window. | Approximation error and boundary effects. |
| **Token bucket** | Accumulates tokens at rate `r` up to max `B`; requests consume `cost`. | Supports bursts while enforcing long-term average rate. | Needs atomic updates and accurate time/refill handling. |
| **Leaky bucket / GCRA** | Tracks theoretical next-allowed timestamp. | Smooths traffic well with minimal state. | Requires understanding tolerance, clock, and retry-wait semantics. |
| **Concurrency semaphore** | Caps active in-flight commands; acquires and releases slots/leases. | Protects against slow downstream dependencies or long jobs. | Does not directly limit req/s; needs timeouts/fencing to avoid leaked slots. |

This lesson chooses **token bucket** to illustrate rate limiting per verified client because it expresses **sustained rate** and **burst** intuitively.

### Token bucket formula

Notation:

- `B`: maximum capacity (burst capacity), in tokens.
- `r`: refill rate, in tokens/second.
- `t_last`: timestamp of the previous update.
- `tokens_old`: tokens remaining at `t_last`.
- `c`: request cost, tokens required.

When a request arrives at `t_now`, compute:

```text
elapsedSeconds = max(0, t_now - t_last)
refilled       = min(B, tokens_old + r * elapsedSeconds)

if refilled >= c:
    ACCEPT
    tokens_new = refilled - c
else:
    REJECT (429)
    tokens_new = refilled
```

If `r > 0`, the earliest time until sufficient tokens accumulate is:

```text
waitSeconds = max(0, (c - refilled) / r)
```

If `c > B`, the request **can never** be admitted by that bucket; reject per policy rather than advising an infinite `Retry-After`. When multiple buckets or daily quotas apply, the real retry wait comes from **all relevant constraints**, not dividing one bucket alone.

### Hand-worked example

Take `B=3` tokens, `r=1` token/s, each request cost `c=1`; bucket starts full at 10:00:00:

| Timestamp | Tokens before decision | Decision | Tokens after |
| --- | ---: | --- | ---: |
| 10:00:00.000, request A | 3.0 | Accept | 2.0 |
| 10:00:00.000, request B | 2.0 | Accept | 1.0 |
| 10:00:00.000, request C | 1.0 | Accept | 0.0 |
| 10:00:00.000, request D | 0.0 | **429** | 0.0 |
| 10:00:00.500, request E | 0.5 | **429**; short 0.5 token | 0.5 |
| 10:00:01.000, request F | 1.0 | Accept | 0.0 |
| 10:00:03.000, request G | 2.0 | Accept | 1.0 |

The bucket allows up to **3 immediate requests** after being idle, then settles to an average of **1 request/second** under sustained traffic. Do not confuse `B=3` with `3 requests/s`: the sustained rate is `r=1`.

### Clocks and rounding precision

Inside one JVM, use **monotonic elapsed time** (e.g., `System.nanoTime()` for deltas) so NTP backward steps do not break math. Across multiple servers sharing a limiter, `nanoTime()` values from different JVMs cannot be compared directly. Redis/scripts or a decision service should read time from **one unified clock inside the storage/authority**, or apply tested clock-skew rules.

For exact quotas, avoid arbitrary floating point when rounding matters; production can use **fixed-point integer units**, bounded `elapsed`, saturating arithmetic, and atomic state transitions. The Java demo below uses `double` for readability, with its limits explicitly noted.

## 8. Ordering HMAC, replay, authorization, quota, and idempotency

No single processing order fits every API; however, the system must ensure **no business side effects occur before required protections pass**. This lesson uses an **illustrative order**:

```text
1) Ingress: size/connection/IP limits, safe HTTP parsing
2) Look up credential by Key ID, verify status/scope/profile
3) HMAC-SHA256 over exact canonical request bytes
4) Check timestamp freshness; atomically claim nonce
5) Build verified principal/client/tenant from registry
6) Authorization per action/resource
7) Atomic rate-limit admission by verified client + route
8) Business idempotency lookup/reservation
9) Execute business transaction or return stored result
```

### Does a request receiving 429 “burn” its nonce?

**Yes, in this profile.** The nonce-claim step runs **before** the rate-limit decision. A request with a valid HMAC that gets a 429 has already used the nonce for that attempt; replaying the exact same request will be blocked by the replay cache, **not automatically permitted once the bucket refills**.

```text
Attempt #1:
  idemKey=I1, timestamp=T1, nonce=N1, signature=S1
  HMAC/freshness/nonce=PASS; per-client rate limit=429

Attempt #2 (after Retry-After/backoff):
  idemKey=I1, timestamp=T2, nonce=N2, signature=S2
  HMAC/freshness/nonce=PASS; per-client rate limit=ALLOW
  business layer handles I1 once
```

Never try to “refund a nonce” on 429, as that opens replay of a request already admitted past authentication. If a design checks rate budgets **before claiming the nonce**, it must resolve attribution, races, retries, and replay semantics consistently; never use an unverified `X-Key-Id` to charge a customer's quota.

**Replay-cache memory trade-off:** when nonces are claimed **before** business rate limits, a client holding a valid secret can keep sending requests with **fresh nonces** even after exhausting its quota; those 429 requests still insert replay entries. Capacity-plan the nonce store for **authenticated attempt rate**, not just admitted business requests. Maintain pre-auth/global admission caps, per-credential authenticated-abuse protection, anti-flood quotas, and replay-store resource limits; if the nonce store cannot guarantee protection, sensitive endpoints must **fail closed**. An alternative profile might use **MAC + freshness → verified identity → authenticated rate limit → nonce claim → business** to cut replay-cache writes, yet must document that a 429 attempt **did not claim its nonce**, redefine replay/retry semantics, and test races. Never reorder steps just for latency without updating the contract.

### Should 429 requests consume rate budget?

In the **illustrative token bucket**, requests rejected for lacking tokens **do not consume additional tokens**, yet still increment `rate_limit_denied_total` metrics and may consume pre-auth network budget. Some products count **every attempt**, including 4xx/5xx, or charge a minimum cost for invalid/expensive requests to deter abuse. Publish that decision explicitly.

### Retries and idempotency

When an HTTP POST succeeds in processing a payment yet the response is lost, a valid client retry uses the **old idempotency key** with a new nonce/timestamp/HMAC. If the limiter sits **before** the idempotency lookup, this retry also consumes budget and may get 429 **before reading the stored outcome**. This matches the “every authenticated/authorized attempt costs a token” policy, though it can delay the client learning the completed state.

An API can offer a low-cost **status lookup endpoint** or a reduced-cost idempotency-result lookup **after authentication and authorization**, while protecting that endpoint against request floods and cache enumeration; never bypass quotas merely because a caller sent an `Idempotency-Key`.

### Valid authentication, failed authorization

If `merchant-a` has an ACTIVE credential and valid HMAC yet tries to fetch `merchant-b`'s order, **authorization must deny**. In this profile, that request does not consume the **valid route's business quota**, yet still consumes its nonce, pre-auth/network resources, and optionally a separate authenticated-abuse quota. Never let a rate limiter return 429 to mask a policy violation or allow unauthorized data reads.

## 9. HTTP responses when limits are exceeded

After successful authentication and authorization, if the per-client bucket lacks tokens, the API can return:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{"type":"about:blank","title":"Rate limit exceeded","status":429}
```

`Retry-After: 2` here means **wait roughly 2 seconds** from receiving the response before retrying, per API contract/policy; this is an **illustrative value** only. HTTP `Retry-After` can also use an **HTTP-date**, though delta-seconds is easier for clients in examples. Do not treat `Retry-After` as a guarantee of acceptance at that time: concurrent requests from the same client may consume tokens first.

### What should not be exposed externally

- Never return Key IDs/secrets, expected MACs, full canonical messages, credential registry contents, or secret store states.
- Never leak details about other clients' budgets, other tenants, or global overload policies.
- Never emit `RateLimit-Remaining` headers driven by an **unverified claimed Key ID**; rate-policy details can be abused to enumerate credentials.
- Never cache a `429` response for client A and serve it to client B because the URL matches. Use `Cache-Control: no-store` where appropriate and ensure CDNs never bypass authentication.

Quota informational headers (if used by the API) need clear **version and scope definitions**: is the quota per-client, per-route, or global? When multiple limits apply, which bucket's remaining count is reported? **Never treat `X-RateLimit-*` headers as a universal mandatory standard** or promise clients will receive them on unauthenticated requests.

### Client retry guidance

Clients should implement:

- **Overall retry deadline** and maximum attempt count; never loop endlessly on 429.
- **Exponential backoff + jitter**, honoring `Retry-After` within policy bounds.
- **Fresh nonce, fresh UTC timestamp, and fresh HMAC** on every attempt; keep the same business payload and **idempotency key** for the same operation.
- Protections against **retry storms** when a pool of workers simultaneously receives 429s, such as client-side queues/budgets or adaptive concurrency.
- Monitoring for clock skew, expiration, credential suspension, and signature profiles. A `401` due to an invalid HMAC **cannot be fixed by 429 retry logic**.
- For payments with unknown outcomes, query the business outcome via operation ID/idempotency contract rather than creating a new payment.

When requests originate from multiple processes of one client, a **retry coordinator** or client-side token bucket reduces load and smooths traffic. Yet client-side limiters are **performance/UX optimizations**, not enforcement: the server must always enforce authenticated quotas.

## 10. Distributed rate limiters: why in-memory buckets are not enough

Suppose an API runs three server replicas, each independently giving client A bucket `B=20, r=10/s`:

```text
Replica 1: accepts 20 burst requests for client A
Replica 2: accepts 20 burst requests for client A
Replica 3: accepts 20 burst requests for client A
TOTAL:     accepts 60 burst requests, despite global contract B=20
```

This **multiplies quota by the replica count**, the same pitfall as local replay caches. Sticky sessions do not solve failover, autoscaling, regional load balancing, or an attacker actively rotating routes.

### Atomic admission via a shared store

One implementation uses **Redis with an atomic Lua script/function** to update a client's token bucket:

```text
KEY = structuredKey(policyScope, verifiedClientId, operation)

atomic check-and-update:
  state = GET(KEY) or FULL_BUCKET
  now = trusted/store time
  tokens = refill(state.tokens, now, rate, burst)
  if tokens >= cost:
      SET(KEY, tokens - cost, now, ttl)
      return ALLOWED + remaining
  else:
      SET(KEY, tokens, now, ttl)
      return DENIED + retryAfter
```

This is **conceptual pseudocode**, not a ready-to-run Redis script. Production requires verifying clock mechanisms, integer precision, TTLs, Redis Cluster key slots, replication/failover, and the real atomicity guarantees of the chosen system.

**Important:** atomicity **on a single Redis primary** does not automatically equal **strict global consistency across multiple regions** using asynchronous replication. A client sending concurrently to regions A and B can be admitted by both before state replicates. If the contract demands **strict global `10/s`**, use a consistent authority/partition, route by verified client, or use storage supporting strongly consistent conditional writes.

### Multi-region strategies and trade-offs

| Strategy | Benefit | Risk and requirements |
| --- | --- | --- |
| **Single shared authority** per client/budget | Clear global admission. | Cross-region latency, availability, and authority capacity. |
| **Shard by verified client ID**; one home region | Efficient local traffic, owner-pinned state. | Routing/failover must transfer ownership safely without resetting buckets on region moves. |
| **Regional quota budgets** (e.g., 10/s split 5+5) | Reduces cross-region coupling. | Under-utilizes capacity under skewed load; total quota stays strict only if partitions never over-issue. |
| **Eventually consistent local buckets** | Low latency and partition tolerance. | Allows overshoot during replication lag; use only when product accepts approximate limits. |
| **Durable conditional-write DB** | Can keep policy/usage stricter with uniqueness/transactions. | Must design for performance, contention, clock semantics, and hot keys; not automatically suited for high QPS. |

**Never describe an approximate limiter as “never exceeds N requests”**. The guarantee level and allowed overshoot must be stated explicitly: per-node, per-region, or global; strict or eventual; outage behavior as fail closed, fail open, or degraded.

### Fail-open or fail-closed?

When the limiter store is unavailable, two common options are:

- **Fail closed:** reject or return `503`/service error on sensitive operations, preventing outages from stripping all limits. Suitable when quotas serve security/risk controls.
- **Controlled degraded/fail-open:** temporarily accept traffic capped by a separate **emergency capacity guard**, approved in risk policy, with metrics/alerts and an expiry. May fit low-sensitivity read endpoints prioritizing availability; **never silently fall back to a full local bucket and call it the original quota**.

The choice depends on the endpoint, overload risk, business impact, and recovery capability. The Java demo chooses **fail closed** when a shared quota decision cannot be determined.

### TTL, eviction, and memory amplification

If a bucket sees no traffic for a long period, state can be evicted after an idle TTL **long enough for the bucket to refill to full**; a fresh full bucket after idle time matches token-bucket semantics. However, evicting state **sooner than refill time** lets clients reset quotas or trigger memory evictions.

For an empty bucket, time to refill is `B / r` seconds. Idle TTL should at least cover full refill time plus a margin/clock policy. **Long-term daily/monthly quotas** cannot rely on token-bucket idle TTLs; they need a separate durable ledger/counter.

A verified client ID is issued by the registry, yet if the key incorporates **client-varied routes/raw queries/idempotency keys**, each request can allocate new state and overflow the limiter. Never use full URLs with arbitrary query strings as bucket keys; use only **normalized trusted-router operation IDs**.

## 11. Java 17: HMAC authentication before verified-client quotas

The Java 17 example below is a **self-contained** program that can be saved as `PerClientRateLimitDemo.java`. It demonstrates:

1. **Simulated provisioning** generating separate Key ID/secrets per credential. Client A holds two distinct credentials sharing the same `verifiedClientId`; client B uses an independent bucket.
2. Client signer generates **fresh timestamp and nonce**, signing HMAC-SHA256 over a canonical request containing method, target, audience, signed headers, and SHA-256 of body.
3. Verifier looks up the **exact Key ID** in the registry, validates state/scope, full 32-byte MAC, time window, and replay nonce before emitting a trusted `VerifiedClient`.
4. API handler checks **authorization**, then calls `PerClientTokenBucket` using **`ConcurrentHashMap.compute`** for atomic decisions **within one JVM**.
5. Demo cases prove **A1/A2 share a bucket**, **B has an isolated bucket**, forged Key IDs with bad MACs do not consume A's quota, replays are blocked, retries work after refill, and store errors fail closed.

**Not a production template:** the demo's registry and replay/rate stores are **in-memory within one JVM only**, lacking shared atomic state, retention cleanup, durable key lifecycles, failover, or multi-region coordination. `RequestSnapshot` models data extracted by trusted HTTP ingress from HTTP field lines, raw target, and body bytes; real applications must also handle request smuggling, header folding, duplicate field lines prior to merging, `Content-Encoding`, request body limits, TLS, and signed payload consistency.

### Illustrative signing profile: HMAC-MULTICLIENT-V1

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-multiclient-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64 lowercase hex chars>

{"orderId":"O-42","amount":90000}
```

`kid_A...` and the all-A nonce are **syntactically valid placeholders with insufficient entropy**; the code generates real random values.

Canonical bytes are constructed from UTF-8 lines joined by **LF (0A)**, with no trailing LF:

```text
HMAC-MULTICLIENT-V1
POST
https://api.example.test
/v1/orders
content-type:application/json
idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-multiclient-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<lowercaseHex(SHA-256(bodyBytes))>
```

The final line must be **replaced by the actual body digest**, without signing `<`/`>`. The contract supports only `POST /v1/orders`, trusted audience `https://api.example.test`, `Content-Type: application/json`, UTF-8 JSON body up to 1 MiB, and **no `Content-Encoding`**. Every signed header must appear on **exactly one field line**, opaque Key ID is `kid_` + canonical unpadded Base64URL of 16 random bytes, nonce is 24 CSPRNG bytes in unpadded Base64URL (32 chars), and timestamp is UTC to second precision. `X-Signature` is full HMAC-SHA256 in **64 lowercase hex**, excluding the signature field itself.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PerClientRateLimitDemo {
    private static final String VERSION = "hmac-multiclient-v1";
    private static final String AUDIENCE = "https://api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String TYPE = "application/json";
    private static final String OPERATION = "POST /v1/orders";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration MAX_FUTURE = Duration.ofSeconds(30);
    private static final Duration NONCE_TTL = Duration.ofSeconds(360);
    private static final Set<String> SIGNED_NAMES = Set.of(
            "content-type", "idempotency-key", "x-key-id",
            "x-signature-version", "x-timestamp", "x-nonce",
            "x-signature");

    public record FieldLine(String name, String value) {}

    public record RequestSnapshot(
            String method, String rawTarget, String trustedAudience,
            List<FieldLine> headers, byte[] body) {
        public RequestSnapshot {
            headers = List.copyOf(headers);
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record ClientCredential(String keyId, byte[] secret) {
        public ClientCredential {
            secret = secret.clone();
        }
        @Override public byte[] secret() { return secret.clone(); }
    }

    // Verified identity comes from server metadata, NOT HTTP caller.
    public record CredentialRecord(
            String keyId, String credentialId, String clientId,
            String principalId, byte[] secret, boolean active,
            Instant notBefore, Instant expiresAt,
            String audience, Set<String> routes, Set<String> versions) {
        public CredentialRecord {
            secret = secret.clone();
            routes = Set.copyOf(routes);
            versions = Set.copyOf(versions);
        }
        @Override public byte[] secret() { return secret.clone(); }
    }

    public record VerifiedClient(
            String clientId, String principalId, String credentialId,
            String operation, String idempotencyKey) {}

    // On rotation: issue new credential while KEEPING clientId stable.
    public static final class Registry {
        private final ConcurrentHashMap<String, CredentialRecord> keys =
                new ConcurrentHashMap<>();

        public ClientCredential provision(
                String clientId, String principalId,
                SecureRandom random, Instant notBefore, Instant expiresAt) {
            if (clientId == null || principalId == null
                    || random == null || notBefore == null
                    || expiresAt == null
                    || !notBefore.isBefore(expiresAt)) {
                throw new IllegalArgumentException("Invalid provisioning");
            }
            for (int retry = 0; retry < 8; retry++) {
                byte[] rawId = new byte[16];
                byte[] secret = new byte[32];
                random.nextBytes(rawId);
                random.nextBytes(secret);
                String id = "kid_" + Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(rawId);
                CredentialRecord record = new CredentialRecord(
                        id, id, clientId, principalId, secret, true,
                        notBefore, expiresAt, AUDIENCE,
                        Set.of(OPERATION), Set.of(VERSION));
                if (keys.putIfAbsent(id, record) == null) {
                    return new ClientCredential(id, secret);
                }
            }
            throw new IllegalStateException("Key ID collision");
        }

        public CredentialRecord exactLookup(String keyId) {
            return keyId == null ? null : keys.get(keyId);
        }
    }

    private static boolean canonicalBase64(
            String text, int expectedBytes) {
        if (text == null
                || !text.matches("[A-Za-z0-9_-]+")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(text);
            return decoded.length == expectedBytes
                    && text.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(decoded));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("kid_[A-Za-z0-9_-]{22}")
                && canonicalBase64(keyId.substring(4), 16);
    }

    private static boolean validNonce(String nonce) {
        return nonce != null
                && nonce.matches("[A-Za-z0-9_-]{32}")
                && canonicalBase64(nonce, 24);
    }

    private static Instant parseTimestamp(String raw) {
        if (raw == null || !raw.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Invalid UTC time format");
        }
        try {
            Instant parsed = Instant.parse(raw);
            if (parsed.getNano() != 0
                    || !parsed.toString().equals(raw)) {
                throw new IllegalArgumentException("Noncanonical time");
            }
            return parsed;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException("Invalid UTC time", invalid);
        }
    }

    private static String stripOws(String value) {
        int start = 0, end = value.length();
        while (start < end && (value.charAt(start) == ' '
                || value.charAt(start) == '\t')) start++;
        while (end > start && (value.charAt(end - 1) == ' '
                || value.charAt(end - 1) == '\t')) end--;
        return value.substring(start, end);
    }

    // HTTP adapter must preserve field lines before merging duplicates.
    private static Map<String, String> parseSignedHeaders(
            List<FieldLine> rawLines) {
        Map<String, String> result = new HashMap<>();
        for (FieldLine h : rawLines) {
            if (h == null || h.name() == null || h.value() == null
                    || !h.name().matches("[A-Za-z0-9-]{1,128}")) {
                throw new IllegalArgumentException("Bad header");
            }
            String name = h.name().toLowerCase(Locale.ROOT);
            // Demo only accepts these signed headers + Host.
            if (!SIGNED_NAMES.contains(name) && !"host".equals(name)) {
                throw new IllegalArgumentException("Unknown header");
            }
            String value = stripOws(h.value());
            for (int i = 0; i < value.length(); i++) {
                char ch = value.charAt(i);
                if (ch < 0x20 || ch > 0x7e) {
                    throw new IllegalArgumentException(
                            "Non-ASCII or control header value");
                }
            }
            if (SIGNED_NAMES.contains(name)
                    && result.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Duplicate signed header");
            }
        }
        if (!result.keySet().equals(SIGNED_NAMES)) {
            throw new IllegalArgumentException("Missing signed headers");
        }
        return Map.copyOf(result);
    }

    private static boolean validSignedValues(
            Map<String, String> f) {
        return TYPE.equals(f.get("content-type"))
                && f.get("idempotency-key").matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                && validKeyId(f.get("x-key-id"))
                && VERSION.equals(f.get("x-signature-version"))
                && validNonce(f.get("x-nonce"))
                && f.get("x-signature").matches("[0-9a-f]{64}");
    }

    private static byte[] canonicalBytes(
            RequestSnapshot r, Map<String, String> f)
            throws GeneralSecurityException {
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-MULTICLIENT-V1",
                r.method(),
                AUDIENCE,
                r.rawTarget(),
                "content-type:" + f.get("content-type"),
                "idempotency-key:" + f.get("idempotency-key"),
                "x-key-id:" + f.get("x-key-id"),
                "x-signature-version:" + f.get("x-signature-version"),
                "x-timestamp:" + f.get("x-timestamp"),
                "x-nonce:" + f.get("x-nonce"),
                bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmacSha256(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    // Signer: a new request attempt has a new nonce and timestamp.
    public static RequestSnapshot sign(
            ClientCredential client, byte[] body,
            String idempotencyKey, Instant time, SecureRandom random)
            throws GeneralSecurityException {
        if (client == null || !validKeyId(client.keyId())
                || client.secret().length < 32 || random == null
                || time == null || body == null
                || body.length == 0 || body.length > 1_048_576
                || idempotencyKey == null
                || !idempotencyKey.matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")) {
            throw new IllegalArgumentException("Invalid signer input");
        }
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);
        String timestamp = time.truncatedTo(
                ChronoUnit.SECONDS).toString();

        List<FieldLine> lines = new ArrayList<>(List.of(
                new FieldLine("Content-Type", TYPE),
                new FieldLine("Idempotency-Key", idempotencyKey),
                new FieldLine("X-Key-Id", client.keyId()),
                new FieldLine("X-Signature-Version", VERSION),
                new FieldLine("X-Timestamp", timestamp),
                new FieldLine("X-Nonce", nonce)));
        RequestSnapshot unsigned = new RequestSnapshot(
                "POST", TARGET, AUDIENCE, lines, body);
        Map<String, String> signed = Map.of(
                "content-type", TYPE,
                "idempotency-key", idempotencyKey,
                "x-key-id", client.keyId(),
                "x-signature-version", VERSION,
                "x-timestamp", timestamp,
                "x-nonce", nonce);
        String signature = HEX.formatHex(hmacSha256(
                client.secret(), canonicalBytes(unsigned, signed)));
        lines.add(new FieldLine("X-Signature", signature));
        return new RequestSnapshot(
                "POST", TARGET, AUDIENCE, lines, body);
    }

    private record ReplayKey(
            String credentialId, String nonce) {}

    public static final class ReplayStoreUnavailable extends Exception {
        public ReplayStoreUnavailable(String message) {
            super(message);
        }
    }

    public interface ReplayStore {
        boolean claim(
                String credentialId, String nonce, Instant now,
                Duration ttl) throws ReplayStoreUnavailable;
    }

    // Demo atomic replay store WITHIN ONE JVM, not distributed.
    public static final class LocalReplayStore implements ReplayStore {
        private final ConcurrentHashMap<ReplayKey, Instant> used =
                new ConcurrentHashMap<>();

        @Override public boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) {
            AtomicBoolean fresh = new AtomicBoolean(false);
            used.compute(new ReplayKey(credentialId, nonce),
                    (key, priorExpiry) -> {
                if (priorExpiry == null
                        || !priorExpiry.isAfter(now)) {
                    fresh.set(true);
                    return now.plus(ttl);
                }
                return priorExpiry;
            });
            return fresh.get();
        }
    }

    // Return identity ONLY AFTER key policy, MAC, freshness, and replay.
    public static final class HmacVerifier {
        public static java.util.Optional<VerifiedClient> verify(
                RequestSnapshot r, Registry registry,
                ReplayStore replay, Clock clock)
                throws GeneralSecurityException, ReplayStoreUnavailable {
            if (r == null || registry == null || replay == null
                    || clock == null || r.body() == null
                    || r.method() == null || r.rawTarget() == null
                    || r.trustedAudience() == null
                    || r.headers() == null) {
                return java.util.Optional.empty();
            }
            if (!"POST".equals(r.method())
                    || !TARGET.equals(r.rawTarget())
                    || !AUDIENCE.equals(r.trustedAudience())
                    || r.body().length == 0
                    || r.body().length > 1_048_576) {
                return java.util.Optional.empty();
            }

            Map<String, String> fields;
            Instant timestamp;
            try {
                fields = parseSignedHeaders(r.headers());
                if (!validSignedValues(fields)) {
                    return java.util.Optional.empty();
                }
                timestamp = parseTimestamp(fields.get("x-timestamp"));
            } catch (IllegalArgumentException malformed) {
                return java.util.Optional.empty();
            }

            CredentialRecord credential =
                    registry.exactLookup(fields.get("x-key-id"));
            Instant now = clock.instant();
            if (credential == null || !credential.active()
                    || !fields.get("x-key-id").equals(credential.keyId())
                    || credential.clientId() == null
                    || credential.principalId() == null
                    || !AUDIENCE.equals(credential.audience())
                    || !credential.routes().contains(OPERATION)
                    || !credential.versions().contains(VERSION)
                    || now.isBefore(credential.notBefore())
                    || !now.isBefore(credential.expiresAt())) {
                return java.util.Optional.empty();
            }
            byte[] secret = credential.secret();
            if (secret.length < 32) {
                return java.util.Optional.empty();
            }
            byte[] expected = hmacSha256(
                    secret, canonicalBytes(r, fields));
            byte[] received = HEX.parseHex(fields.get("x-signature"));
            if (expected.length != 32 || received.length != 32
                    || !MessageDigest.isEqual(expected, received)) {
                return java.util.Optional.empty();
            }
            if (timestamp.isBefore(now.minus(MAX_AGE))
                    || timestamp.isAfter(now.plus(MAX_FUTURE))) {
                return java.util.Optional.empty();
            }
            // Claim here before business quota; 429 requests still burn nonce.
            if (!replay.claim(credential.credentialId(),
                    fields.get("x-nonce"), now, NONCE_TTL)) {
                return java.util.Optional.empty();
            }
            return java.util.Optional.of(new VerifiedClient(
                    credential.clientId(), credential.principalId(),
                    credential.credentialId(), OPERATION,
                    fields.get("idempotency-key")));
        }
    }

    public record RateDecision(
            boolean allowed, double remaining, long retryAfterSeconds) {}

    public static final class RateStoreUnavailable extends Exception {
        public RateStoreUnavailable(String message) { super(message); }
    }

    public interface RateBudget {
        RateDecision check(
                VerifiedClient client, int cost, Instant now)
                throws RateStoreUnavailable;
    }

    private record BucketKey(String clientId, String operation) {}
    private record BucketState(double tokens, long lastMillis) {}

    // Token bucket demo: B=3 tokens, r=1 token/s, shared by
    // verified clientId + operation, NOT by keyId.
    public static final class PerClientTokenBucket implements RateBudget {
        private final double capacity;
        private final double refillPerSecond;
        private final ConcurrentHashMap<BucketKey, BucketState> buckets =
                new ConcurrentHashMap<>();

        public PerClientTokenBucket(
                double capacity, double refillPerSecond) {
            if (!Double.isFinite(capacity)
                    || !Double.isFinite(refillPerSecond)
                    || capacity <= 0 || refillPerSecond <= 0) {
                throw new IllegalArgumentException("Invalid rate policy");
            }
            this.capacity = capacity;
            this.refillPerSecond = refillPerSecond;
        }

        @Override public RateDecision check(
                VerifiedClient client, int cost, Instant now) {
            if (client == null || client.clientId() == null
                    || client.operation() == null || now == null
                    || cost < 1 || cost > capacity) {
                throw new IllegalArgumentException("Invalid cost/scope");
            }
            BucketKey key = new BucketKey(
                    client.clientId(), client.operation());
            long nowMillis = now.toEpochMilli();
            AtomicReference<RateDecision> result = new AtomicReference<>();

            buckets.compute(key, (k, old) -> {
                double available = capacity;
                long updatedAt = nowMillis;
                if (old != null) {
                    long elapsedMillis = Math.max(
                            0L, nowMillis - old.lastMillis());
                    available = Math.min(capacity,
                            old.tokens() + refillPerSecond
                                    * elapsedMillis / 1000.0);
                    updatedAt = Math.max(
                            nowMillis, old.lastMillis());
                }
                if (available >= cost) {
                    double left = available - cost;
                    result.set(new RateDecision(true, left, 0L));
                    return new BucketState(left, updatedAt);
                }
                double missing = cost - available;
                long seconds = Math.max(1L, (long) Math.ceil(
                        missing / refillPerSecond));
                result.set(new RateDecision(
                        false, available, seconds));
                return new BucketState(available, updatedAt);
            });
            return result.get();
        }
    }

    public record ApiResult(
            int httpStatus, String outcome, long retryAfterSeconds) {}

    // Demo application pipeline. Authorization is a separate policy.
    public static ApiResult handle(
            RequestSnapshot request, Registry registry,
            ReplayStore replay, RateBudget budget, Clock clock) {
        final java.util.Optional<VerifiedClient> auth;
        try {
            auth = HmacVerifier.verify(
                    request, registry, replay, clock);
        } catch (ReplayStoreUnavailable | GeneralSecurityException failure) {
            return new ApiResult(503, "SECURITY_DEPENDENCY_UNAVAILABLE", 0L);
        }
        if (auth.isEmpty()) {
            return new ApiResult(401, "AUTHENTICATION_FAILED", 0L);
        }
        VerifiedClient verified = auth.get();

        // Example only: permission policy lives on the server.
        // Production must also check resource ownership, scopes, plan...
        if (!Set.of("merchant-a", "merchant-b")
                .contains(verified.principalId())) {
            return new ApiResult(403, "AUTHORIZATION_DENIED", 0L);
        }

        final RateDecision decision;
        try {
            decision = budget.check(verified, 1, clock.instant());
        } catch (RateStoreUnavailable unavailable) {
            return new ApiResult(503, "RATE_STORE_UNAVAILABLE", 0L);
        }
        if (!decision.allowed()) {
            // HTTP adapter will emit Retry-After in seconds.
            return new ApiResult(
                    429, "RATE_LIMIT_EXCEEDED",
                    decision.retryAfterSeconds());
        }

        // Admission only: DO NOT charge card/create order in demo.
        // Production proceeds to business idempotency + transaction.
        return new ApiResult(200, "ADMITTED_TO_BUSINESS", 0L);
    }

    private static RequestSnapshot tamperBody(RequestSnapshot source) {
        byte[] body = source.body();
        body[body.length - 1] ^= 1; // bytes differ from signed signature
        return new RequestSnapshot(
                source.method(), source.rawTarget(),
                source.trustedAudience(), source.headers(), body);
    }

    private static RequestSnapshot duplicateKeyId(
            RequestSnapshot source) {
        List<FieldLine> lines = new ArrayList<>(source.headers());
        for (FieldLine h : source.headers()) {
            if (h.name().equalsIgnoreCase("X-Key-Id")) {
                lines.add(new FieldLine("x-key-id", h.value()));
                break;
            }
        }
        return new RequestSnapshot(source.method(), source.rawTarget(),
                source.trustedAudience(), lines, source.body());
    }

    private static void require(
            boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static void expect(
            String caseName, ApiResult actual, int expectedHttpStatus) {
        if (actual.httpStatus() != expectedHttpStatus) {
            throw new AssertionError(caseName + ": expected "
                    + expectedHttpStatus + " but got " + actual);
        }
        System.out.println(caseName + ": " + actual);
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        Registry registry = new Registry();
        ReplayStore replay = new LocalReplayStore();
        RateBudget limiter = new PerClientTokenBucket(3.0, 1.0);
        Instant t0 = Instant.parse("2026-11-28T10:00:00Z");
        Clock clock0 = Clock.fixed(t0, ZoneOffset.UTC);

        ClientCredential a1 = registry.provision(
                "integration-a", "merchant-a", random,
                t0.minus(Duration.ofDays(1)),
                t0.plus(Duration.ofDays(1)));
        ClientCredential a2 = registry.provision(
                "integration-a", "merchant-a", random,
                t0.minus(Duration.ofDays(1)),
                t0.plus(Duration.ofDays(1)));
        ClientCredential b1 = registry.provision(
                "integration-b", "merchant-b", random,
                t0.minus(Duration.ofDays(1)),
                t0.plus(Duration.ofDays(1)));
        require(!a1.keyId().equals(a2.keyId()),
                "Rotation credentials have different Key IDs");

        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":90000}")
                .getBytes(StandardCharsets.UTF_8);

        // Two Key IDs A1/A2 share verifiedClientId=integration-a.
        RequestSnapshot ar1 = sign(
                a1, body, UUID.randomUUID().toString(), t0, random);
        RequestSnapshot ar2 = sign(
                a2, body, UUID.randomUUID().toString(), t0, random);
        RequestSnapshot ar3 = sign(
                a1, body, UUID.randomUUID().toString(), t0, random);
        // This operation will hit 429 and retry after 1 second.
        String retryOperationKey = UUID.randomUUID().toString();
        RequestSnapshot ar4 = sign(
                a2, body, retryOperationKey, t0, random);

        expect("Client A credential #1",
                handle(ar1, registry, replay, limiter, clock0), 200);
        expect("Client A credential #2 (rotation)",
                handle(ar2, registry, replay, limiter, clock0), 200);
        // Attacker knows Key ID A1 without secret, alters body of
        // signed request: authentication must fail.
        expect("Spoofed A with invalid HMAC",
                handle(tamperBody(ar3), registry,
                        replay, limiter, clock0), 401);
        // Bad MAC request does not spend A's business budget token.
        expect("Third valid A admission",
                handle(ar3, registry, replay, limiter, clock0), 200);
        ApiResult denied = handle(
                ar4, registry, replay, limiter, clock0);
        expect("Fourth A request exceeds shared bucket", denied, 429);
        require(denied.retryAfterSeconds() == 1L,
                "A must wait one second for a token");

        // Replay of an accepted request is blocked at nonce store,
        // even if rate limiter later has tokens.
        expect("Replay old A attempt",
                handle(ar1, registry, replay, limiter, clock0), 401);

        // B has a different verifiedClientId, does not spend A's tokens.
        RequestSnapshot br1 = sign(
                b1, body, UUID.randomUUID().toString(), t0, random);
        expect("Independent client B",
                handle(br1, registry, replay, limiter, clock0), 200);

        // One second later, A refills one token, but must create a
        // fresh timestamp/nonce/HMAC to retry the same operation.
        Instant t1 = t0.plusSeconds(1);
        RequestSnapshot arRetry = sign(
                a2, body, retryOperationKey, t1, random);
        expect("A after one-second refill",
                handle(arRetry, registry, replay, limiter,
                        Clock.fixed(t1, ZoneOffset.UTC)), 200);

        // Valid HMAC yet quota store unavailable -> fail closed.
        RateBudget quotaUnavailable = (client, cost, now) -> {
            throw new RateStoreUnavailable("Shared quota DB unavailable");
        };
        RequestSnapshot anotherB = sign(
                b1, body, UUID.randomUUID().toString(), t1, random);
        expect("Quota storage outage",
                handle(anotherB, registry, replay, quotaUnavailable,
                        Clock.fixed(t1, ZoneOffset.UTC)), 503);

        // Duplicate signed header case-insensitive -> reject.
        RequestSnapshot duplicate = sign(
                b1, body, UUID.randomUUID().toString(), t1, random);
        expect("Duplicate X-Key-Id",
                handle(duplicateKeyId(duplicate), registry, replay,
                        limiter, Clock.fixed(t1, ZoneOffset.UTC)), 401);

        // Concurrency unit test: 12 requests to a fresh bucket
        // at the same instant; exactly 3 tokens consumed.
        PerClientTokenBucket concurrent =
                new PerClientTokenBucket(3.0, 1.0);
        VerifiedClient v = new VerifiedClient(
                "concurrent-test-client", "merchant-a",
                "test-credential", OPERATION,
                UUID.randomUUID().toString());
        int concurrency = 12;
        java.util.concurrent.CountDownLatch ready =
                new java.util.concurrent.CountDownLatch(concurrency);
        java.util.concurrent.CountDownLatch start =
                new java.util.concurrent.CountDownLatch(1);
        java.util.concurrent.ExecutorService pool =
                java.util.concurrent.Executors.newFixedThreadPool(
                        concurrency);
        java.util.concurrent.atomic.AtomicInteger passed =
                new java.util.concurrent.atomic.AtomicInteger();
        java.util.List<java.util.concurrent.Future<?>> futures =
                new java.util.ArrayList<>();
        for (int i = 0; i < concurrency; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                if (concurrent.check(v, 1, t0).allowed()) {
                    passed.incrementAndGet();
                }
                return null;
            }));
        }
        ready.await();
        start.countDown();
        for (java.util.concurrent.Future<?> future : futures) {
            future.get(); // surfacing worker exceptions
        }
        pool.shutdown();
        require(passed.get() == 3,
                "Exactly three admissions in concurrent burst");
        System.out.println("Concurrent bucket (12 callers): "
                + passed.get() + " admitted, 9 denied");
    }
}
```

### Interpreting the demo output

| Scenario | Expected result | What is proved |
| --- | --- | --- |
| A uses credential A1, first request | `200 ADMITTED_TO_BUSINESS` | Identity A verified and has quota. |
| A uses credential A2 during rotation | `200` | A1/A2 share bucket `integration-a`. |
| Request claims A1 yet body altered, HMAC mismatches | `401 AUTHENTICATION_FAILED` | Self-asserted Key ID does not spend A's quota. |
| A's third valid request | `200` | Earlier bad-HMAC request did not deduct A's business token. |
| A's fourth request at the same instant | `429`, `Retry-After=1` | Burst capacity of 3 exhausted across two Key IDs. |
| Resend old request A1 | `401` | Nonce already claimed → replay blocked before rate limiter. |
| Client B with different credential, concurrently | `200` | B has an independent verified-client bucket. |
| A signs a new attempt after 1 second | `200` | Token bucket refilled 1 token. |
| Quota store unavailable | `503` | Demo fails closed before business logic. |
| Two `X-Key-Id` headers with different case | `401` in illustrative adapter | Never silently pick one field line; products may map malformed headers to 400. |
| 12 callers race for a fresh bucket (initially full at 3 tokens) | Exactly 3 admissions | `compute` is atomic **within one JVM**, does not prove distributed atomicity. |

**How to read statuses:** The demo returning `200 ADMITTED_TO_BUSINESS` means only that it passed the illustrative admission layer, **not that an order was created**. In a real application, rate admission is followed by idempotency, transactions, side effects, and the proper business response.

**Sample code limitations:** `PerClientTokenBucket` uses wall-clock `Instant`, milliseconds, and `double`, with no idle eviction, policy versioning, or capacity protection; it is strictly for teaching the algorithm. Production needs monotonic timing or a shared time authority, fixed-point arithmetic, a shared atomic store/failover, and real benchmarking. `HmacVerifier` uses a local replay store unsuitable for multi-node deployments. Do not infer `401` for every authentication error; 400/401/503 need careful mapping in the HTTP adapter.

## 12. Defending against abuse and limiting at each infrastructure layer

Even a properly designed per-client limiter can be attacked with **pre-authentication** traffic or work **after tokens are granted**. Secure design requires defense in depth.

### Scenario 1: attacker spoofs a valid client's Key ID

```text
Attacker:
  X-Key-Id: <public Key ID of merchant-a>
  X-Signature: <invalid MAC>

Incorrect design:
  bucket[Key ID merchant-a] -= 1   <- merchant-a runs out of quota
  then verify HMAC -> reject

Correct design:
  bounded pre-auth/IP/global admission
  verify HMAC -> reject
  NEVER deduct authenticated merchant-a business budget
```

**Do not let a pre-auth limit keyed by unverified Key ID** become a “client lockout” mechanism under an attacker's control. Key ID can serve as a **controlled telemetry signal** during investigations, never as an identity whose customer quota gets deducted on a bad MAC.

### Scenario 2: valid client mints many Key IDs

If the server issues 20 API keys to the same principal and each Key ID gets its own bucket, the client gains **20× burst/rate** over the advertised “per-client” quota. Provisioning caps (keys per tenant) help, yet the core enforcement remains **bucketing by stable verified client ID**. For clients genuinely running multiple integrations, explicitly separate subjects/scopes and an overall tenant budget.

### Scenario 3: cost asymmetry

A complex report-generation request consumes far more CPU than a small GET. Capping requests/s alone lets a client saturate CPU with few requests. Use **weighted tokens per operation**, concurrency caps, and job queues. If cost varies with body size, check **max cost before starting side effects**, block oversized payloads, and never let clients self-declare cost.

### Scenario 4: bursts and connection pools

A token bucket allows burst B, yet downstream DB/PSP infrastructure may sustain only **K concurrent tasks**. If B is large, one client can fire a spike of expensive queries within 1 ms. Pair rate buckets with **concurrency semaphores/worker queues**, timeouts, and circuit breakers; release slots even when requests fail or cancel to prevent deadlocks/leaks.

### Scenario 5: limiter store timeout

An `ALLOW` decision may commit in the atomic store while the API node **never receives the reply** due to a timeout:

```text
T0: client HMAC request accepted; nonce claim succeeded
T1: RATE_STORE check + deduct token sent
T2: network timeout; result UNKNOWN
T3: API fails closed, does not call business handler
```

Never assume whether the token was deducted. Retrying with a **fresh nonce/timestamp/HMAC** may consume another token if the prior write committed. This is an availability/cost-attribution trade-off that policy must accept and monitor. Never turn timeouts into `ALLOW` merely to avoid losing a token on sensitive operations.

## 13. Gateways and parsers: avoiding misattribution across clients

In a multi-client HMAC architecture, a proxy typically receives requests first, and rate limiting can sit at the edge or at the backend. Each placement has pros and cons:

| Decision point | Pros | Requirements to stay safe |
| --- | --- | --- |
| **CDN / L4 / WAF pre-authentication** | Stops floods, connection exhaustion, and IP abuse early. | Never treat unverified Key ID or `X-Client-Id` as client quota identity; forwarded IPs must be trusted. |
| **API gateway performing HMAC** | Knows verified client early, easily applies shared limiters and per-route policies. | Gateway must hold registry/key status, canonical bytes, shared timestamp/nonce stores, and trusted identity enforcement. |
| **Backend performing HMAC** | Logic sits close to business policy and uses verified context directly. | Gateway must preserve signed target/headers/body without mutating content or dropping duplicate field lines. |
| **Service mesh / sidecar** | Enforces shared distributed budgets across multiple services. | Verified client identity must cross an authenticated channel; sidecar must distrust self-asserted metadata. |

### Differences that can break signed requests or quotas

| Proxy scenario | Risk | Testing and protection |
| --- | --- | --- |
| HTTP/1.1 → HTTP/2 converts `Host` to `:authority`. | Canonical audience/target inconsistent; wrong lookup/route scope. | Use trusted logical audience/route and golden fixtures across hops. |
| Two field lines `X-Key-Id` / `x-key-id`. | Gateway uses first, backend uses last; quota charged to wrong client. | Reject duplicates before merging; HTTP header names are case-insensitive. |
| Proxy lowercases Key ID **value**. | Different credential lookup or HMAC mismatch. | Preserve case-sensitive Key IDs; never normalize opaque IDs. |
| Gateway rewrites URL/query or auto-decodes paths. | Client signs URI A, verifier computes URI B; rate key varies on raw path. | Sign consistent canonical targets, while limiters key on **trusted route IDs**. |
| Client sends `X-Client-Id: merchant-b`. | If quota keys directly on the header, client A shifts budgets. | Ignore self-claims; use verified identity from the HMAC-matched registry. |
| Client sends spoofed `X-Forwarded-For`. | Pre-auth IP limits bypassed or NAT users wrongly blocked. | Ingress strips untrusted forwarded headers and pins a trusted proxy chain. |
| Proxy decompresses or re-serializes JSON. | Body digest differs or handler sees different bytes than MAC verified. | Verify over exact contracted body snapshot; never silently mutate. |
| Gateway verifies HMAC while backend accepts `X-Verified-Client` directly from Internet. | Client spoofs identity to get higher quota plan or read data. | Block direct backend access, strip identity headers, use mTLS or verified internal context. |
| Edges in regions A and B use separate limiters. | Global quota doubles. | Use global authority/routing/partition budgets or state limits as per-region only. |
| CDN caches `429`/private responses by URL across clients. | Client B receives A's status; potential data leak. | Proper Vary/cache policy or `Cache-Control: no-store` on sensitive responses. |
| Key rotation changes ID1→ID2. | Bucket resets if quota keyed on Key ID. | Limit by stable verified client/tenant ID; integration-test across rotation. |

If the gateway verifies HMAC, the backend must consume a **trusted verified context** and still enforce resource-level authorization. If the backend verifies, per-client limiters must run **after** backend authentication. Regardless of placement, never let one hop pick a different identity/plan than another from unverified client metadata.

## 14. Quota governance, policy-change permissions, and capacity planning

### Quotas are server-side policies with a lifecycle

Never accept `rate=100/s` from a client-sent `X-Rate-Limit: 100`. Quota policies should come from a **trusted configuration/control plane** holding:

```text
quotaPolicy:
  policyVersion: "rate-policy-v3"
  verifiedTenantId: "tenant-merchant-a"
  verifiedClientId: "integration-a"
  trustedOperationId: "POST /v1/orders"
  maxBurstTokens: 20
  refillTokensPerSecond: 10
  costWeightsByOperation:
    "POST /v1/orders": 1
  validFromUtc: "..."
  validUntilUtc: "..."
  updatedBy: "<authorized operator>"
  approvalReference: "<change ticket>"
```

This is an **illustrative structure**, not a mandatory config schema. Quotas change on plan upgrades, incidents, region moves, or capacity scaling; they require auditing, canaries, and version convergence across nodes. Clients cannot self-upgrade plans via signed headers: **commercial entitlements and quotas remain server-controlled**.

### Changing quotas while buckets are partially full

Suppose a client has `B=20`, `r=10/s`, and an operator lowers it to `B=3`, `r=1/s`. If node A holds the old policy while node B gets the new policy, quotas diverge. Version bucket state or **cap existing tokens down to the new capacity**, publish reset/migration semantics, and avoid letting stale caches honor old quotas for too long.

Conversely, upgrading a plan/rate **does not necessarily** refill the bucket immediately if the contract specifies gradual refill. Document transition triggers, effective times, and rollback steps in runbooks.

### Estimating memory and counter volume

Suppose there are `N` active verified clients, each with `R` operation buckets:

```text
activeBucketCount ≈ N * R
```

This estimates **state record count**, not exact byte memory. Measure key metadata, allocator/hash-table overhead, networking, replication, Redis memory fragmentation, peak concurrency, policy versions, and TTLs. If a few clients call 100,000 distinct query values, never allocate a separate bucket per query value.

Cleanup must match the algorithm: for token buckets, if a bucket has been idle long enough to guarantee a full refill, deleting state matches initializing full; premature cleanup lets clients regain bursts early. For daily quotas, never delete counters mid-day merely due to idle periods.

### SLOs and performance testing

Rate limiters sit on the **critical path**. Measure p50/p95/p99 decision latency, store timeouts, hot-key contention, failover behavior, global overshoot, quota fairness, and failed-request impact. Protecting the limiter store with connection pools, deadlines, and circuit breakers **does not mean skipping the limiter** under overload.

## 15. Metrics, observability, and operational response

| Signal / metric | Meaning | Security/operational note |
| --- | --- | --- |
| `rate_limit_admitted_total` | Requests admitted past authenticated rate limit. | By client tier/route with controlled label cardinality. |
| `rate_limit_denied_total` | 429 decisions, split by policy ID and operation. | Distinguish normal bursts from retry storms. |
| `rate_limit_remaining_tokens` | Budget state of sampled buckets. | Never expose all IDs in public metrics; avoid label explosion. |
| `rate_limit_decision_latency` | p50/p95/p99 store latency and queueing time. | Hot keys and unavailable backends spike latency. |
| `rate_limit_store_errors_total` | Timeouts, unavailability, unknown commit outcomes. | Alert and verify fail-closed/degraded policy. |
| `preauth_dropped_total` | Traffic dropped before HMAC by IP/global cap. | Never attribute customer identity from claimed Key ID alone. |
| `hmac_bad_mac_total` | Bad MAC; must not deduct authenticated client budget. | Monitor brute-force/key spoofing; restrict external details. |
| `hmac_replay_rejected_total` | Reused nonce blocked before quota. | Misbehaving SDK retries or replay attacks. |
| `verified_requests_by_client_tier` | Valid traffic by policy tier. | Use server metadata, never `X-Rate-Plan` headers. |
| `quota_policy_version_skew` | Nodes still enforcing older policy versions. | Requires canaries and propagation SLOs. |
| `global_rate_overshoot` | Global budget overshoot relative to contract. | Never label eventual consistency a strict global limit. |
| `idempotency_retry_after_429` | Frequency of retries for the same logical operation after 429. | Verify clients reuse old key/fresh nonce without duplicate side effects. |

Metrics should use **anonymized internal identifiers**, normalized route IDs, and bounded-cardinality tenant tiers. Never log **raw HMAC secrets, expected MACs, full signatures, payment bodies**, or unnecessary Key IDs/PII. Key IDs are public identifiers yet still disclose customers/rotation flows.

### Distinguishing response causes

| Check outcome | Typical response | Is it per-client rate limiting? |
| --- | --- | --- |
| Malformed HTTP, duplicate signed headers, oversized body. | `400` or `413` per API contract. | No. |
| Unknown/revoked credential, bad MAC, bad timestamp, replay. | Authentication failure, usually `401`; store errors may be `503`. | No. |
| Authenticated principal lacks resource permission. | `403` or policy-specific denial. | No; may charge a separate authenticated-abuse budget. |
| Authenticated/authorized client exhausted bucket. | **`429`**, optionally with `Retry-After`. | **Yes**. |
| Shared rate store unavailable, uncertain decision. | `503`/service error per fail-closed policy. | Never “pretend” tokens remain. |
| Global overload or edge pre-auth cap. | May drop/429/503 per operating layer. | Not necessarily a **per-client** quota. |

Never state “`429` is always per-client” if the API also has global overload or edge rate limiters. Use internal reason codes, authorized dashboards, and safe logging for investigations.

## 16. Test matrix for per-client rate limiting with HMAC

A meaningful integration test needs **at least two verified clients**, **two Key IDs for one client**, and a bad-signature request. Testing `GET` with arbitrary `X-Client-Id` without HMAC proves nothing about proper attribution.

### Golden fixture per attempt

```text
testClient:
  verifiedClientId
  verifiedTenantId
  verifiedPrincipalId
  credentialId / KeyId / secretBytes   # TEST secret, never production
  credentialState + route/audience policy

signedAttempt:
  rawMethod, rawRequestTarget
  trustedAudience
  signedHeaderFieldLines              # preserve duplicates/case
  bodyBytesHex                        # exact snapshot bytes, not just JSON object
  canonicalBytesHex
  expectedHmacHex
  issuedAtUtc
  nonce
  idempotencyKey

rateState:
  policyVersion
  bucketScope = (verifiedClientId, trustedOperationId)
  capacity, refillPerSecond, cost
  existingTokens, lastUpdatedAt
  expectedAuthVerdict, expectedRateVerdict, expectedHttpStatus
```

For integration tests, pin the server `Clock`, send two concurrent requests into the **shared limiter**, and inspect state post-decision. Fixtures use dedicated test credentials; never copy production secrets/tokens into docs or logs.

| Test case | Expected result |
| --- | --- |
| Client A signs valid HMAC, ACTIVE, fresh timestamp, new nonce. | Yields verifiedClient A; quota charged only after authentication. |
| Independent client B, valid HMAC, same route. | Yields verifiedClient B with a separate bucket. |
| A uses ID1/K1, then ID2/K2 during rotation. | **Same verifiedClient A bucket**; ID2 does not reset burst. |
| A has 3 tokens, sends 3 attempts of cost 1 at same server timestamp. | All 3 accepted, remaining=0. |
| A sends 4th attempt at same timestamp with fresh nonce. | **429**, remaining=0; zero business side effects. |
| B sends while A is receiving 429s. | B is still accepted if B's bucket has tokens and global capacity permits. |
| A waits exactly 1 second with r=1/s, signs fresh attempt. | Refills 1 token; cost-1 attempt accepted. |
| A resends the **exact HTTP attempt that got 429**. | Per profile, nonce already claimed → replay rejected **before rate check**. |
| A retries same logical operation with fresh nonce/time/HMAC and old idempotency key. | HMAC/replay pass; rate bucket decides; idempotency blocks duplicate effects. |
| A sends bad MAC while claiming B's Key ID. | Never deducts B's authenticated bucket; auth rejects. |
| A sends `X-Client-Id: B` signed with A's secret. | Limiter still binds **A** or rejects unrecognized/unsigned field per contract; never shifts quota to B. |
| Attacker sends 10,000 random Key IDs with bad MACs. | Pre-auth capacity protection/rate limiting applies; never allocates unbounded per-client business buckets. |
| Credential is SUSPENDED, secret still yields valid MAC. | Authentication rejects; never spends business quota or calls handler. |
| Credential K1 revoked during rotation. | K1 cannot bypass via remaining quota; K2 uses its own policy while sharing verified client if same principal. |
| Authenticated client tries to read another tenant's data. | Authorization rejects without returning data; charges only authenticated-abuse quota if policy configures it. |
| Raw target altered without re-signing HMAC. | HMAC mismatch; never assigns quota using untrusted URL. |
| Signed `X-Key-Id` altered to another key keeping MAC. | Exact lookup/HMAC rejects. |
| Two `X-Key-Id` headers with different case in one HTTP request. | Rejects duplicate prior to merge, never picks first/last. |
| `X-Signature` header has invalid hex/length. | Format reject; neither claims nonce nor deducts authenticated client quota. |
| Timestamp older than 300s or >30s in future. | Freshness reject; does not charge business quota. |
| Same valid request replayed verbatim. | Atomic replay cache rejects nonce before per-client rate admission. |
| Replay cache unavailable or claim outcome unknown. | **Fail closed**; never calls limiter/business as if authenticated. |
| Rate store unavailable while HMAC/freshness/nonce pass. | Per demo, **503 fail closed** without calling business handler. |
| Rate store deducted token yet API timed out before receiving decision. | Handle unknown outcome without assuming allow; emit metrics for cost ambiguity. |
| Authenticated client out of quota generates millions of fresh nonces. | Under claim-before-rate profile, replay cache grows; verify memory/capacity guards, fail-closed, and authenticated-abuse limits. |
| Two threads in one JVM race for a 3-token bucket at the same instant. | Exactly 3 `ALLOW`, rest `DENY` via atomic compute. |
| Two JVMs use two separate `ConcurrentHashMap`s. | Test catches **quota multiplying by JVM count**, never claiming strict global limit. |
| Two JVMs use shared atomic Redis decision. | Same client/bucket has no double-spend within tested consistency scope. |
| Two async-replicated regions receive concurrent requests. | Test measures overshoot; never claim strict global limit when both admit past quota. |
| Rolling deploy changes `policyVersion` or `routeId`. | No unexpected bucket/namespace reset; policy migration tested. |
| Client calls multiple routes, each with a separate bucket. | Cost comes from trusted route ID; never allocates a new bucket per raw query string. |
| Cost=2 request arrives with 1 token left. | Deny, compute appropriate retry wait; tokens never go negative in this profile. |
| Request cost exceeds burst capacity. | Never admittable by that bucket; clear policy error without infinite retry advice. |
| 100 requests cluster right across a fixed-window boundary. | Fixed window can admit double rate across a sliding interval; test confirms algorithm limit. |
| Token bucket receives 3 instant requests then one more immediately. | Burst=3 admits 3, then 429 until enough refill accrues. |
| JVM clock jumps backward due to NTP. | Limiter never adds negative tokens; uses monotonic elapsed time/appropriate authority. |
| Rate state key evicted after 50ms before full refill. | Test detects premature bucket reset allowing burst overshoot. |
| Client idle longer than `B/r`, state expires TTL and re-initializes full. | Equivalent to refilling to full under token-bucket semantics. |
| Daily usage quota wiped by idle bucket TTL. | Test catches bug: daily quotas need a separate durable ledger/counter. |
| Global limit 1,000/s exhausted while client B still has bucket tokens. | May still get overload denial; per-client budget does not guarantee shared capacity. |
| Clients A and B sit behind one NAT. | Never merge authenticated buckets by IP; tune pre-auth thresholds to avoid false lockouts. |
| Client spoofs another IP in `X-Forwarded-For`. | Ingress distrusts it; pre-auth rules cannot be bypassed. |
| Proxy swaps `Host`/`:authority` on HTTP/1.1→2. | Consistent trusted audience/canonical target or safe rejection. |
| Gateway verifies then backend accepts forged identity header from Internet. | Test catches spoofing; block direct backend and strip untrusted headers. |
| CDN caches 429 by URL across different clients. | Test catches false 429/data leakage; set proper no-store/cache scope. |
| Client gets 429 and 100 workers retry simultaneously. | Backoff+jitter/queue prevents synchronized retry storms; never rely on retry behavior as a security control. |
| Payment commits yet response is lost, retry hits 429. | No duplicate payment created; idempotency/status lookup resolves uncertain outcome. |

### Minimal test harness with a simulated shared limiter

Beyond `main` in the Java demo, a minimal integration test sends **the same `clientId`** to **two real instances**:

```text
Instance A -> rateStore.claim(client="integration-a", cost=1)
Instance B -> rateStore.claim(client="integration-a", cost=1)
At the same logical time:
    total successful deductions <= available tokens
```

Inspect **final state** at the authority; do not merely count HTTP 429s, since some requests may fail 400/401 before the limiter or drop on the network after token deduction. To prove a multi-region global limit, the test must inject concurrency/partitions across regions, not just hit two replicas inside one region.

### Verdict table following the lesson's decision order

| HMAC + credential | Freshness + nonce | Authorization | Rate bucket | Outcome |
| --- | --- | --- | --- | --- |
| Fail | Not evaluated | Not evaluated | **Does not charge client budget** | Authentication reject. |
| Pass | Fail | Not evaluated | **Does not charge client budget** | Stale/replay reject. |
| Pass | Pass | Fail | Does not charge business budget (may charge separate abuse budget) | Authorization reject. |
| Pass | Pass | Pass | Insufficient tokens | **429**, nonce already claimed. |
| Pass | Pass | Pass | Sufficient tokens | Admission succeeds, proceed to idempotency/transaction. |
| Pass | Pass | Pass | Store timeout/unknown | **Fail closed**, no side effects executed. |

## 17. Scenario-based hands-on exercises

### Exercise A — Choosing the right identity for rate limiting

A merchant is issued two credentials:

```text
ID1 -> clientId="integration-a", principal="merchant-a"
ID2 -> clientId="integration-a", principal="merchant-a"
ID3 -> clientId="integration-b", principal="merchant-a"
```

Product requirement: **each integration** gets 10 requests/s, and the **entire merchant** gets at most 15 requests/s. Do the following:

1. Define the keys for the **client bucket** and **principal bucket**.
2. Explain why ID1 and ID2 must share `integration-a`'s budget.
3. Design an atomic check across both budgets or specify charge-on-attempt semantics.
4. If the merchant rotates ID1 to ID4, which budget states must be preserved?

**Guided answer:** use verified `clientId` for the integration bucket and verified `principalId` for the principal budget; never split by raw Key ID and never take client ID from headers.

### Exercise B — Hand-calculating a token bucket

Bucket B=5, refill r=2 tokens/s, initially full. Requests:

```text
T=0.000s: cost 3
T=0.000s: cost 2
T=0.200s: cost 1
T=0.500s: cost 1
T=1.000s: cost 2
```

Compute **remaining tokens** after each request and the wait time for any denied request. Distinguish rate `2 tokens/s` from burst `5 tokens` and cost `2`. If a request has cost=6, why can it never be admitted with B=5 regardless of how long it waits?

### Exercise C — Key-ID spoofing draining another client's quota

An attacker lacks merchant-b's secret yet knows public Key ID B1. They send 1,000 requests with `X-Key-Id: B1` and bad MACs. Diagram the **wrong** flow (deducting B's business quota before HMAC) and the **right** flow (pre-auth protection then HMAC, only afterward per-client rate admission). Describe a test proving **merchant-b's remaining tokens do not drop** during the forged flood.

### Exercise D — Retry after 429 and anti-replay

A client initiates logical payment I1:

```text
Attempt 1: idem=I1, timestamp=T1, nonce=N1, signature=S1
  -> authenticated, nonce claimed, rate=429
```

After `Retry-After`, which attempt should the client send?

- **A:** resend the exact request `(I1,T1,N1,S1)`.
- **B:** keep I1/body, generate new `T2,N2,S2`.
- **C:** generate a new idempotency key I2 for the same payment.

Explain why **B** matches the lesson profile, whereas A is blocked by the replay cache and C risks duplicate business effects if the first request had already processed along another path.

### Exercise E — Two instances and race conditions

A limiter requires B=3 tokens/s, yet two API nodes each instantiate `new ConcurrentHashMap<>()` and separate buckets. Send six concurrent requests across both nodes. Show why all six can be admitted despite the **global burst 3** contract. Design a test and fix using a shared atomic store/routing, noting failover and multi-region consistency.

### Exercise F — Clients A and B behind a shared NAT

Two independent companies exit through the same public IP. The gateway pre-auth IP limiter starts returning 429 to both, while client B has a valid HMAC and unused business quota. Explain why pre-auth rate caps are still needed against abuse yet must pick **thresholds/conditions based on network risk**, never equating IP with identity. Propose metrics to monitor false positives.

### Exercise G — Multi-region and strict global quotas

A contract specifies client A gets at most **100 requests/s globally**. Regions APAC and EU run **eventually consistent** Redis replicas, each checking token buckets locally. An attacker sends 100 requests concurrently to each region.

Identify:

1. The risk when both regions see a full bucket.
2. The difference between **strict global** and **approximate per-region** guarantees.
3. Two approaches: sharding the client to a home region or partitioning budgets per region.
4. Behavior when the home region is unavailable: fail closed or use a degraded capacity guard, under what risk policy?

### Exercise H — Weighted cost and concurrent jobs

A report-export endpoint has `cost=10` tokens, `B=20`, `r=2 tokens/s`, yet downstream supports only **1 running export job at a time**. Analyze why a token bucket alone allows a burst of **two simultaneous jobs**; add a concurrency limit/queue and lease cleanup on worker crashes.

### Exercise I — Gateway with signed target and trusted route

A client signs `POST /v1/orders?trace=xyz`. The gateway normalizes the query and forwards to the backend. Meanwhile, the rate limiter uses the **full raw query string** as its bucket key. Analyze two bugs: canonical MAC mismatch and quota cardinality explosion. Propose a raw target contract for HMAC and a stable **trusted operation ID** for quotas.

### Exercise J — Quota store timeout after token deduction

The rate store processed `ALLOW`, yet the response to the API gateway was lost. Decide:

- May the gateway let the operation proceed anyway?
- Should it “refund the token” when it does not know whether the deduction committed?
- Which nonce/signature must the retry use?
- What metrics/audits detect token charges diverging from executed business operations?

## 18. Per-client rate limiting implementation checklist

### Identification and authentication

- [ ] Rate-limit identity is chosen **after HMAC verification**, from registry-supplied `verifiedClientId` or `principalId`, never from unverified headers.
- [ ] Clearly define **per-credential, per-integration, per-principal, per-tenant, and per-operation** quotas; pick the right scope for the product.
- [ ] Key rotation ID1→ID2 for the same verified client **neither resets the bucket nor doubles quota**.
- [ ] Never let clients raise quotas via self-asserted `X-Rate-Plan`, `X-Client-Id`, or tenant, even when signed if not server-authorized.
- [ ] Ingress enforces pre-auth IP/connection/global protection, evaluates NAT impact, and trusts forwarded IPs only from trusted proxies.
- [ ] Key ID is only a public lookup hint; verifier checks exact credential/secret, ACTIVE/notBefore/expiry, route/audience/version, and HMAC.
- [ ] Consistent canonical request covers method, URI, signed headers, Key ID, timestamp, nonce, and body digest; compare fixed-length HMAC-SHA256 bytes.
- [ ] Signed headers are neither missing nor duplicated; verify HTTP framing, body size/encoding, and raw target before routing to business handlers.
- [ ] Timestamp lies in window and nonce is **atomically claimed** in a shared replay cache with sufficient TTL; rate limiters do not replace anti-replay.
- [ ] Client retries after 429 use a **fresh timestamp/nonce/HMAC**, keeping idempotency key/payload for the same logical operation.

### Quota policy and algorithms

- [ ] Quota contract specifies **sustained rate, burst, request cost, subject, operation, and regional scope**.
- [ ] Weighted cost comes from **trusted route/policy**, never client-asserted token counts.
- [ ] Select fixed/sliding/token bucket/GCRA based on traffic profile; understand boundary bursts, accuracy, and memory trade-offs.
- [ ] Token buckets update **atomically per bucket**, ensuring concurrent calls cannot overspend available tokens.
- [ ] When multiple quota tiers apply, document and test atomic multi-bucket admission or charge-on-attempt semantics.
- [ ] Dedicated concurrency caps/queues/circuit breakers protect slow jobs or expensive endpoints.
- [ ] Clocks/refills use monotonic deltas or a unified time authority; guard against wall-clock rollbacks and numeric overflow/precision bugs.
- [ ] TTL/eviction never resets token buckets **earlier than full refill time**, and never replaces durable daily/monthly usage quotas.
- [ ] Policy updates/plan changes are versioned, audited, canaried, and migrate bucket state; stale policies never persist past SLO.

### Distributed runtime and infrastructure failures

- [ ] Define the limiter as **per-node, per-region, or global** and strict/approximate; never promise zero overshoot with eventual replication.
- [ ] Multi-instance deployments use a shared atomic store or proven partitioning/routing; never assume a local `ConcurrentHashMap` is global.
- [ ] Multi-region deployments define home-region, partitioned-budget, or consistent-authority strategies matching business risk.
- [ ] Behavior on rate-store timeout/unavailability is explicit: fail closed for sensitive operations or an approved degraded policy; never silent fallback.
- [ ] Redis/DB failovers, replication lag, hot client IDs, and store evictions are tested; avoid arbitrary TTLs.
- [ ] Never include raw queries, random nonces, or idempotency keys in rate keys to prevent state explosion.
- [ ] Gateway/backend pass verified identity metadata over an authenticated internal channel, blocking direct backend bypass and spoofed forwarded headers.
- [ ] CDNs/gateways never serve one client's cached 429/private response to another client; configure cache policies properly.

### HTTP contract and operations

- [ ] Responses match the exact error class: malformed, invalid HMAC, insufficient rights, `429` authenticated rate limit, `503` dependency unavailable; never conflate them.
- [ ] When returning `Retry-After`, document delta-seconds/HTTP-date and backoff+jitter guidance; never promise admission after the wait.
- [ ] Clients implement retry deadlines, fresh request signing, circuit breakers/queues, and idempotency/status lookups when business outcomes are uncertain.
- [ ] Metrics track admissions, denials, latency, store errors, pre-auth drops, key rotation, policy version skew, and quota overshoot with controlled label cardinality.
- [ ] Logs never contain secrets, expected MACs, full signatures, payment data, or unauthorized identity mappings.
- [ ] Tests cover **bad MAC spoofing Key ID**, 2 keys/1 client, 2 independent clients, burst/refill, concurrent races, distributed multi-region, gateway parsing, cache loss, quota store outages, and idempotency retries.
- [ ] Authentication, authorization, replay protection, idempotency, rate limiting, and global resource protection are tested **as distinct yet cooperating layers**, never substituting for one another.

## 19. Summary

**Per-client rate limiting** in a multi-tenant HMAC system cannot simply be a `Map<KeyId, Counter>`. A caller-sent Key ID is **unverified**, and a client may hold multiple keys during rotation. Per-client quotas must therefore bind to the **verified client/principal identity** retrieved from the credential registry **after verifying HMAC, timestamp, and nonce**.

A sound design combines **pre-auth protection** for network/crypto resources, **post-auth per-client/tenant/operation quotas**, token-bucket policies with explicit rates and bursts, atomic admission across the deployment scope, and appropriate HTTP `429` + `Retry-After` retries. Every retry of the same logical business operation requires a **fresh nonce, timestamp, and HMAC signature** while keeping the **same idempotency key**.

**Key takeaway:** **Never deduct a customer's quota using a self-asserted Key ID before the MAC matches.** Limit by the **verified client**, keep quotas stable across key rotation, and state your limiter's exact guarantee in distributed deployments. Rate limits curb resource abuse; **HMAC authenticates requests, nonces stop replays, authorization checks permissions, and idempotency prevents duplicate business execution**.
