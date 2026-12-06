# Performance Differences

## 1. Questions to answer when designing a Resource Server

When an API receives a request with an OAuth 2.0 access token, it must verify that the token is sufficiently trusted, still valid, and has appropriate permissions before returning data. There are two common models:

- **Opaque access token:** the token is a reference string; the Resource Server (RS) does not deduce authorization information from the string's contents on its own. In a common architecture, the RS calls the Authorization Server's (AS) **token introspection endpoint**, per RFC 7662, to query the token's state and attributes. The RS can also use cached introspection results or a trusted internal lookup mechanism.
- **JWT access token:** the token contains structured claims, typically signed by the AS using JWS. The RS can **verify the signature and claims locally** using appropriate keys; in common deployments, public keys are fetched and cached via JWKS. A JWT can also have its state checked remotely if required by the system.

In this lesson, “JWT” mainly refers to a **signed JWT access token verified locally by the RS**; “opaque” mainly refers to an **opaque token verified by the RS via introspection**. Those are the two architectures commonly compared for performance. **Token format and checking method are not an absolute coupled pair:** opaque can be verified via an internal state store, and JWT can call introspection or a revocation list. OAuth 2.0 does not require access tokens to be in JWT format.

Performance here is not only the speed of checking *one* token. One must consider simultaneously **per-request latency, throughput, CPU load, network traffic, caching, tail latency (p95/p99), revocation latency, and fault tolerance**. If an API is fast yet continues accepting a revoked token longer than the safety limit, that is not a successful design.

## 2. Costs incurred on the path of each API request

### 2.1. Opaque token: usually needs to query the AS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache introspection
    participant A as Authorization Server
    C->>R: GET /resource + Bearer opaque-token
    R->>K: Tra kết quả xác minh token
    alt Cache hit hợp lệ
        K-->>R: active + metadata còn hạn
    else Cache miss
        R->>A: POST /introspect (token)
        A-->>R: active, scope, aud, exp, ...
        R->>K: Cache theo TTL chính sách
    end
    R->>R: Kiểm tra hiệu lực, audience, scope, quyền dữ liệu
    R-->>C: Phản hồi API hoặc từ chối
```

If **there is no cache**, each request normally goes through a network call from the RS to the AS. Incurred costs include establishing or reusing TLS connections, sending request/response, queuing, introspection processing at the AS, looking up token state, and parsing the result at the RS. When the AS and RS sit in different network regions, the cost becomes even more noticeable.

If **caching is present**, a cache hit can skip the network call. However, the hit rate depends on token repetition rate, number of RS instances, traffic distribution, and TTL. A cache miss still requires introspection.

### 2.2. JWT: usually checked at the RS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant J as JWKS/khóa công khai cache
    participant A as Authorization Server
    C->>R: GET /resource + Bearer JWT
    R->>R: Parse header/payload an toàn
    R->>J: Tìm khóa tin cậy theo issuer và kid
    alt Đã có khóa hợp lệ
        J-->>R: Khóa xác minh
    else Chưa có khóa cần thiết
        R->>A: Lấy JWKS từ endpoint đã cấu hình
        A-->>R: Bộ khóa công khai
        R->>J: Cache khóa theo chính sách
    end
    R->>R: Xác minh chữ ký, exp, nbf, iss, aud, scope...
    R->>R: Kiểm tra quyền trên dữ liệu cụ thể
    R-->>C: Phản hồi API hoặc từ chối
```

Once verification keys are available, the RS does not have to contact the AS on each request. The main cost is reading/decoding the token, checking the cryptographic signature, and evaluating claims and business policies. Fetching JWKS typically occurs on startup, cache expiration, or key rotation; a misconfigured RS or poorly cached keys can still make network calls too frequently.

**Both models need to check resource access permissions.** For example, `scope=orders.read` does not by default allow the caller to view any customer's orders. That business permission-checking cost exists in both and should not be misattributed as an exclusive advantage of one token type.

## 3. Comparison across each performance dimension

| Dimension | Opaque + introspection | JWT + local verification |
| --- | --- | --- |
| **Latency when uncached** | Usually adds a network round trip to AS, plus AS processing time | Usually no network call needed, but costs CPU to verify signature and claims |
| **Latency on cache hit** | Only needs cache lookup and policy check; can be very fast | Cached JWKS keys avoid network calls; still must verify signature unless check results are cached |
| **CPU load at RS** | Parses metadata and policy; has network/cache overhead | Adds signature verification cost, depending on algorithm and hardware |
| **Load at AS** | Can grow with cache misses and request volume; must serve introspection | Mainly related to token issuance, keys/JWKS, and any extra state mechanisms |
| **Token bytes sent over network** | Usually short, being only a reference identifier | Usually longer due to header, claims, and signature |
| **Horizontal scalability of RS** | Each instance can add introspection load; distributed or local cache must be considered | New RS instances can verify independently once keys are obtained |
| **Revocation latency** | Can reflect fresh AS state quickly upon re-query; caching can slow it down | Issued JWTs usually remain valid until `exp` if only checking signatures; separate revocation mechanisms add cost |
| **AS dependency during AS outage** | Cache misses cannot be verified, must fail safely | RS with matching keys can keep verifying unexpired tokens |
| **Operational complexity** | Introspection, caching, AS SLA, failure handling, load limits | JWKS management, key rotation, signing algorithms, claims, revocation strategy |

The table describes architectural trends, **not an absolute speed ranking**. With well-cached introspection results, an opaque check can have lower local cost than a JWT signature verification. Conversely, when many tokens are used only once, introspection caching is less effective and network cost can dominate.

## 4. Average latency and p95/p99 do not tell the same story

Let:

- `L_local`: time to read local introspection cache and process metadata.
- `L_remote`: time to complete introspection on a cache miss, including network and AS.
- `h`: cache hit ratio, in the range 0–1.
- `L_jwt`: time to check JWT with cached keys, including parsing the token, verifying the signature, and checking claims.

Approximate model for the **token-checking portion**:

```text
E[L_opaque] ≈ h × L_local + (1 − h) × L_remote
E[L_JWT]    ≈ L_jwt
```

This is an intuitive model. Actual latency is also affected by distributed caches, contention, queuing, business checks, network connections, and JWKS cache miss cases. Do not use the average formula to directly deduce p95/p99.

**Hypothetical example, solely to illustrate the calculation:** in a specific environment, suppose:

| Quantity | Assumed value |
| --- | ---: |
| Introspection cache hit `h` | 95% |
| Opaque cache lookup `L_local` | 0.10 ms |
| Introspection cache miss `L_remote` | 15 ms |
| Local JWT verification `L_jwt` | 0.50 ms |

Then:

```text
E[L_opaque] = 0,95 × 0,10 + 0,05 × 15 = 0,845 ms
E[L_JWT]    = 0,50 ms
```

The example above shows JWT having lower average latency under **this set of assumptions**. However, if the cache hit rate is near 100%, or JWT verification is slower on the hardware in use, the result can reverse. The numbers above **are not benchmarks, not OAuth 2.0 standard thresholds**, and must not be applied verbatim to production environments.

An easily overlooked point is **tail latency**: with a 5% cache miss rate, a notable fraction of requests must wait for introspection. Thus p99 of the opaque check portion can be dominated by network and AS latency, even though most requests only spend cache-lookup time. If the AS becomes congested, p99 can spike sharply even when average latency still looks acceptable.

## 5. Throughput: how many checks go to the Authorization Server?

Suppose the RS receives `R` requests/second and the introspection cache hit ratio is `h`. Ignoring retries or extra introspections, the request volume sent to the AS is approximately:

```text
introspection_RPS ≈ R × (1 − h)
```

Example at **10,000 API requests/second**:

| Introspection cache hit | Introspections to AS (estimated) | Significance |
| ---: | ---: | --- |
| 0% | 10,000 requests/second | AS must shoulder nearly all verification traffic |
| 90% | 1,000 requests/second | Significantly reduces AS load, yet remains a service on the hot path |
| 95% | 500 requests/second | AS bears lower load; cache misses still affect latency |
| 99% | 100 requests/second | Small AS load; must verify TTL still meets revocation requirements |

**Do not infer cache hit rate solely from “the token is not yet expired”.** A system with 100,000 users each sending one request in a short interval behaves very differently in cache from a system with 100 service tokens reused continuously. The same token hitting multiple RS instances can also cause repeated misses if caches are separate.

With locally verified JWTs, each RS instance mainly bears CPU cost proportional to the requests it serves. The AS usually does not receive 10,000 introspections/second when only verifying JWTs locally, yet the RS must still process signatures and mandatory checks **on every request**. As traffic grows, CPU cores, signing algorithm, cryptographic library, and application configuration will limit throughput.

If checking JWTs by **calling the AS on every request**, the advantage of fewer network calls disappears. If opaque tokens are checked against trusted state in the same cluster or via cache, their cost also differs completely from a cross-region introspection model.

## 6. CPU, token size, and wire cost

### 6.1. CPU for JWT signature checking

Signed JWTs typically contain three parts `header.payload.signature`. The RS must verify the signature using an allowed algorithm (e.g., RSA, ECDSA, or EdDSA, depending on the system), then check `iss`, `aud`, `exp`, `nbf`, permissions, and other constraints. Verification speed depends on the algorithm, key size, cryptographic library, CPU, JSON parsing, and concurrent load.

Do not conclude “JWT is always faster” based on eliminating one round trip: on an in-memory opaque cache hit, cache lookup time can be lower than JWT signature verification cost. When a JWT has an uncached key or needs a remote denylist check, it also incurs I/O.

Signature checking must not be skipped just to increase throughput. Caching JWT verification results per token, if implemented, requires strict design around `exp`, issuer, audience, fresh policy, and revocation; do not treat cache as permanent proof.

### 6.2. Bearer token size

An opaque token can usually be a relatively short string, while a JWT carries claims and a signature and can be hundreds to thousands of characters long, depending on the number of claims and algorithm. The token is sent repeatedly in the `Authorization` header across requests.

The impact is often worth measuring when:

- Clients send very many small requests and headers account for a large share compared to the payload.
- Traffic traverses multiple proxies, gateways, or services with header size limits.
- Mobile or cross-region connections have significant bandwidth, latency, and data-transfer costs.
- The JWT contains many rarely used claims, inflating size unnecessarily.

HTTPS/HTTP/2/HTTP/3 and header compression mechanisms can alter actual wire transmission cost; handling of sensitive headers varies by protocol and stack. Therefore **measure actual bytes transferred on the real path**, instead of extrapolating from token string length alone. Do not put tokens into URLs or logs for “convenient checking”, as doing so increases leakage risk.

## 7. Caching makes opaque faster but makes revocation slower

A prominent security advantage of introspection is that the AS can reflect revocation, Client lockout, expiration, or permission changes when the RS queries again. If an `active: true` response is cached, the RS may not see the new state for as long as the cache remains valid.

For example, an opaque token is revoked at time `t0`, and the RS cached a valid result with a 20-second TTL right before that. Without an invalidation mechanism, the RS may continue using the stale result until the TTL expires. **A 20-second TTL is an example configuration limit, not a guarantee of detecting revocation in exactly 20 seconds in every distributed architecture.** Actual latency also depends on refresh schedules, clocks, multi-tier caches, synchronization, and whether invalidation succeeds.

A basic TTL calculation:

```text
remaining = exp - now                 # nếu AS trả về exp
ttl = min(
    configured_max_ttl,
    remaining,
    other_security_limits
)

if active != true or remaining <= 0:
    reject
else:
    cache_positive_response_for(ttl)
```

In case the AS does not provide `exp`, the RS must rely on the security contract agreed with the AS, apply a conservative TTL, and not assume infinite token validity. Caches need to distinguish issuer/AS, tenant, or verification subject when multiple trust domains exist; avoid exposing raw tokens through logs or monitoring metrics.

**A JWT checked locally by signature alone** does not automatically know the token was revoked mid-flight. Typically, short-lived tokens, denylists, session state, revocation event pushes, or supplemental introspection are needed depending on risk. Each revocation mechanism brings **I/O, memory, synchronization, and operational costs**, changing the performance comparison.

Therefore, one cannot optimize purely for cache hits. For example, increasing TTL from 10 seconds to 10 minutes can drastically cut introspection calls, yet lengthens the time AS and RS can disagree over revoked permissions. Choosing TTL must start from **acceptable revocation latency**, and only then optimize traffic.

## 8. Availability and behavior when the Authorization Server fails

Opaque introspection puts the AS on the check path of **cache misses**. If the AS is slow, has connection errors, or is overloaded, the RS can lose the ability to verify tokens lacking valid cached results. Impact can be reduced by:

1. **Bounded timeouts** and few retries with backoff/jitter where appropriate, avoiding adding load to a failing AS.
2. **Connection pooling** and safe connection reuse to the introspection endpoint.
3. **Valid caching with an intentionally short TTL**, plus invalidation if supported by the AS.
4. **Coalescing concurrent checks for the same token** so multiple instances/threads do not hit the AS simultaneously on a cache miss (*cache stampede*).
5. **Rate limiting and concurrency limits** at the RS, while scaling the AS/introspection accordingly.
6. **Tracking p95/p99, timeouts, cache hits, AS request counts, and rejection errors** without logging raw access tokens.

When unable to verify a token and no valid cache remains, the RS must **not grant access** for that request. It may return `503 Service Unavailable` or an error code matching the API contract to separate infrastructure outages from genuinely invalid tokens. Do not treat network errors as equivalent to `active: true`; also do not automatically extend cache TTL after expiration.

JWTs have an availability advantage when the RS has already cached trusted keys and can still check unexpired tokens: a temporary AS outage does not necessarily fail existing requests. However, when the AS stops issuing new tokens, Clients cannot obtain new access tokens; when keys rotate and the RS has not yet fetched the new JWKS, some JWTs will also fail verification. Information about permission changes or revocations normally does not propagate immediately if relying on signatures alone.

### Safety rules that cannot be sacrificed for performance

Whether using opaque or JWT, the RS must check policy on every request and **fail closed when valid evidence is missing**. With introspection, an `active: true` answer is only one condition; one must also check `aud`, `scope`, expiration, issuer (if applicable), Client/subject, and resource permissions. With JWT, one must check signature, allowed algorithms, issuer, audience, expiration, and application constraints; keys must only be loaded from configured trusted sources, not following arbitrary URLs supplied by the token.

## 9. Choosing a design based on product requirements

| Scenario | Design direction worth considering | What must be measured or controlled |
| --- | --- | --- |
| API needs fast reflection of revocation or permission changes | Opaque with introspection and short TTL, or JWT with state checking | Limit revocation latency and AS load during peak hours |
| API has very high traffic, strict latency, and independent verification capability | Locally verified short-lived JWT | Verification CPU, p99, handling key rotation and revocation |
| Many requests repeat the same token within seconds | Opaque with local or shared introspection cache | Per-token cache hit, TTL, invalidation, and cache stampede |
| Many unique tokens, low reuse | JWT or high-throughput introspection design | Actual cache miss rate, QPS to AS |
| Expensive network links, tight header limits | Compact opaque can have an advantage | Actual bytes on the wire and introspection cost |
| Unreliable AS or weak cross-region connectivity | Locally verified JWT can reduce hot-path dependency | JWKS cache, key rotation, token lifetime, fallback |
| Data inside the token should not be directly exposed to the Client | Opaque can reduce direct claim exposure | Protecting introspection endpoint and cached data |

There is no “fastest” choice for all systems. Total cost across **RS, AS, gateway, cache, network, and revocation workflows** must be calculated. If security requirements force JWTs to query remote state on every request, the local verification advantage no longer holds as in the basic comparison table.

## 10. Benchmarking properly: what to measure and which scenarios to test?

To evaluate a real OAuth 2.0 system, test under the same **workload and authorization policy**:

| Experiment | Variables to vary | Metrics to record |
| --- | --- | --- |
| Uncached opaque | Unique token per request; AS near or far from RS | Introspection time, p50/p95/p99, AS RPS, errors |
| Cached opaque | Short/long TTL; repeated tokens; multiple RS instances | Cache hit, cache-miss p99, AS call frequency, revocation delay |
| Locally verified JWT | Signing algorithm, claim size, hardware, concurrency | Verify time, CPU, throughput, p99, token size |
| Key rotation | JWT with new `kid`, JWKS cache miss or endpoint error | Verification success rate, key update delay, errors |
| Token revocation | Revoke while requests continue arriving | Time from revocation until RS rejects |
| Slow or unavailable AS | Timeouts, `5xx` rate, unreachable AS | API errors, latency, cache behavior, retry load |

Recommended measurement process:

1. **Define targets**: e.g., p99 for token checking, target RPS, maximum revocation delay, error threshold during AS outage.
2. **Lock experimental variables**: same API, same record permission check, same machine class and concurrency; separate token verification time from database or business logic time.
3. **Realistic token distribution**: measure distinct token count and reuse frequency; use both “heavily repeated tokens” and “frequently new tokens” datasets.
4. **Appropriate warm-up**: measure both warm cache **and** cold cache; simulate cache loss, new deploys, scaling out RSs, and key rotation.
5. **Measure multiple load levels**: low load, target load, and overload; record p50/p95/p99 along with error rates instead of taking averages alone.
6. **Test failures and revocation**: measure safe rejection when AS loses connectivity, when tokens expire, and when permissions are withdrawn mid-session.

A decision matrix can be filled using the system's own measurements:

| Metric | System target | Opaque + introspection (measured) | Local JWT (measured) |
| --- | --- | --- | --- |
| Token-check p99 | Per SLA/SLO | Not yet measured | Not yet measured |
| API throughput | Per peak load | Not yet measured | Not yet measured |
| RS CPU at peak load | Per CPU budget | Not yet measured | Not yet measured |
| RPS to AS | Per AS capacity | Not yet measured | Not yet measured |
| Maximum revocation delay | Per data classification | Not yet measured | Not yet measured |
| Error rate during 1-minute AS outage | Per availability requirement | Not yet measured | Not yet measured |

Do not slap labels like “JWT is 10x faster” or “opaque adds 20 ms” without measuring on the corresponding environment. In particular, distinguish **average processing time**, **tail latency**, **revocation time**, and **total resource consumption**: these four metrics can lead to four different conclusions.

## 11. Decision example for an orders API

An e-commerce system has `orders-api`, a centralized AS, and three traffic groups:

- **Mobile app:** each user usually calls the API in bursts; many distinct tokens, fluctuating network connectivity.
- **Reporting service:** a few service tokens are reused at high frequency.
- **Admin app:** low traffic but sensitive operations, needing quick reflection of permission revocation.

If choosing the same opaque cache policy for all of them, the reporting service may achieve high hits while the mobile app generates many cache misses; a long cache to raise hits could conflict with the admin app's fast revocation requirement.

The option to evaluate is using **token and verification policies by sensitivity level and access pattern**: for instance short-lived JWTs for an API group needing local verification, opaque introspection for permissions needing tight revocation control, or opaque with a short cache TTL for internal services repeating tokens many times. This is a **design suggestion to be validated**, not a mandatory rule. Whichever is chosen, `orders-api` still needs to check matching `aud` for the API, appropriate `scope`, expiration, and permissions on each order.

## 12. Wrong conclusions to avoid

1. **“Opaque is always slow because it has to call the AS.”** Not necessarily: caching or internal state verification can sharply cut I/O; measure the real miss rate.
2. **“JWT never makes network calls.”** JWKS keys may need downloading; checking revocation or dynamic policy may also require I/O.
3. **“Longer caching is always more optimal.”** Caching extends the duration stale metadata is used and can delay revocation detection.
4. **“Only throughput and average latency need measuring.”** Must measure p95/p99, outages, cache misses, key rotation events, and revocation delay.
5. **“Signed JWTs do not need audience/scope checks.”** A valid signature does not guarantee the token is intended for the current API or has sufficient operational rights.
6. **“Opaque tokens are more secure in every case.”** Both forms risk abuse if a bearer token is stolen; security also depends on issuance, transport, storage, verification, and revocation.

## 13. Self-check questions

1. Why does a JWT that already has JWKS keys in cache usually avoid a network call on the token-checking path?
2. With 20,000 API requests/second and a 98% introspection cache hit rate, roughly how many introspections/second occur (ignoring retries)?
3. Why can p99 of opaque introspection be high even when 95% of requests are cached?
4. A system reduces introspection from 1,000 down to 100 requests/second by increasing TTL. What must be verified before calling that a good optimization?
5. When the AS goes down, how do JWTs with cached keys and opaque cache misses differ in availability risks?
6. If JWTs must call a remote denylist on every request, how does the performance comparison with opaque change?
7. Why must an API check permissions on each individual order even when the token is valid, has the right audience, and has sufficient scope?

**Remember:** The prominent performance difference between **opaque access tokens via introspection** and **locally verified JWT access tokens** lies in where the RS performs verification work: *network I/O to the AS or cryptographic operations at the RS*. Caching can dramatically reduce opaque costs but creates a trade-off on revocation latency; JWT reduces per-request AS dependency but requires key management and solutions for permission changes before token expiration. The right choice must rest on measurements of **latency, p99, throughput, CPU, AS RPS, availability, and revocation time** under real operating conditions.
