# Handling Authorization Server Downtime

## Learning Objectives

After the lesson **"Handling Authorization Server Downtime"** in the **Remote call resilience** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, you can:

- Explain why **Authorization Server (AS)** downtime directly impacts a **Resource Server (RS)** using **opaque access tokens** and RFC 7662 introspection, unlike locally verified JWTs in certain architectures.
- Distinguish an AS-confirmed **inactive token** from an **unverifiable token** due to timeouts, introspection caller HTTP 401s, 429s, 5xx, TLS, DNS, or malformed JSON responses.
- Apply the **fail-closed** principle: never turn an AS outage into `active:true`, a default principal, or `permitAll`.
- Design **timeouts, deadlines, bounded retries, exponential backoff/jitter, circuit breakers, bulkheads, bounded concurrency, and connection pooling** while curbing retry storms.
- Identify cases where an **unexpired introspection cache** may be used, bounded by `exp`, audience, issuer, token type, RS caller permissions, and revocation policies.
- Understand the **availability – security freshness – revocation propagation** trade-off, avoiding treating expired caches as proof that tokens remain active.
- Propose **AS high availability, trusted internal failover, and proxy/region routing** without sending raw tokens and RS caller credentials to unfamiliar endpoints.
- Design HTTP error contracts for **401 `invalid_token`**, **403 `insufficient_scope`**, **503 dependency unavailable**, and Client messaging avoiding refresh/login storms.
- Integrate policies with **Spring Boot/Spring Security Resource Server**, `OpaqueTokenIntrospector`, and HTTP clients in a testable, version-aware manner.
- Build **failure-injection tests**, monitoring/SLOs, incident runbooks, and operational checklists when the AS becomes unavailable.

> **Scope:** This lesson focuses on **opaque OAuth 2.0 access tokens**, where the RS uses **RFC 7662 Token Introspection** to query the AS about tokens. Spring Security examples use synchronous Servlet/HTTP for illustration; specific APIs vary across Spring Boot/Spring Security versions. URIs, tokens, subjects, TTLs, and latency thresholds are **hypothetical** and must be replaced with approved metrics/threat models for production deployment. Never assume a library automatically includes safe caching, retries, or breakers without verifying.

## 1. Why Is AS Downtime a Serious Incident for Opaque Tokens?

An **opaque access token** is typically a random handle issued by the AS. It does not carry a set of claims the RS can verify locally like a self-contained JWT. When a Client calls:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

The RS may have to ask the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

If the AS returns valid data:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600
}
~~~

only then does the RS have **evidence from the AS** to proceed checking audience, scope, and business permissions. When the AS is down, however, **no fresh verification result exists**; the token might still be active, expired, freshly revoked, or non-existent.

### 1.1. Three concepts that must be separated

| Concept | Example | What does the RS know? |
|---|---|---|
| **Active** | Introspection HTTP 200 with `active:true` from a trusted AS. | The AS confirmed the token active at query time/conditions; RS policy still applies. |
| **Inactive** | Introspection HTTP 200 with `active:false` from a trusted AS. | The AS confirmed the token inactive for the current caller; reject. |
| **Unverifiable / Unknown** | Timeout, AS HTTP 401 caller, 429/5xx, DNS/TLS error, malformed response. | **Current state could not be verified**; infer neither active nor inactive. |

**AS downtime does not mean every token is immediately revoked**, nor **does it mean every token stays valid**. It is a state lacking fresh evidence that requires safe handling.

### 1.2. Architectural reason for dependency

Opaque introspection lets the AS manage state and revocation centrally. However, it places a **remote dependency** on the API request-handling path:

~~~text
Client -> Gateway -> Resource Server -> Introspection AS
                               |
                               +-> Database / Business Service
~~~

If verification requires introspecting every request, an AS outage can prevent a whole suite of APIs from serving new requests, even when the business database is completely healthy.

**The problem is not only availability**: loosening authentication to keep serving traffic during an outage can admit revoked or stolen tokens.

### 1.3. High-level comparison with JWTs

| Aspect | Opaque + introspection | Locally signature-verified JWT |
|---|---|---|
| Status verification | Usually needs AS on cache miss. | Can verify signature/claims offline if keys and policies exist. |
| AS outage | May prevent uncached requests from verifying. | Existing tokens with usable trusted keys can still validate, though issuance/refresh and key updates suffer. |
| Immediate revocation | AS can report inactive on the next introspection, delayed by cache. | Usually needs denylists/introspection/short TTLs or separate state for near-instant revocation. |
| `aud`/scope constraints | RS checks metadata from AS. | RS checks trusted claims inside JWT. |
| Risks | AS dependency, stale cache, network failures. | Key management, claim validation, and revocation propagation. |

Never treat switching all opaque tokens to JWTs as a default outage fix. That **changes the threat model, token lifecycle, revocation semantics, and operations**, requiring independent evaluation.

## 2. Identifying Types of AS "Downtime"

From the RS's perspective, "AS down" covers several distinct failures with different remediations.

### 2.1. Network-level failures

- **DNS lookup failure**: RS cannot resolve the AS hostname.
- **TCP connection refused**: no process is accepting connections at the target.
- **Connect timeout**: network or AS does not respond within budget.
- **TLS handshake failure**: expired cert/hostname mismatch/trust store/CA fault.
- **Read timeout**: connected, yet AS returns response too slowly.
- **Proxy or service mesh failure**: requests fail to reach the right AS or get rewritten.
- **Network partition**: one RS AZ/region cannot reach the AS while others remain normal.

**Never handle TLS errors by disabling certificate/hostname verification or falling back to plaintext HTTP.** Raw tokens and RS credentials travel over this path.

### 2.2. AS-level failures

- HTTP **500/502/503/504**: internal, upstream, or capacity errors.
- HTTP **429 Too Many Requests**: AS is rate-limiting or shedding overload.
- AS process is alive, yet **token store/DB is unavailable**.
- AS suffers **read replica lag**, hiding freshly issued tokens or delaying revocations.
- AS returns an **HTML/login page** due to wrong route/proxy or redirect instead of introspection JSON.
- AS returns HTTP 200 yet **schema lacks `active` or uses the wrong type**.
- AS stops accepting **RS caller credentials**, returning 401/403.

### 2.3. Config-level failures resembling outages

For example, an RS deployed with:

~~~text
Expected:
  https://auth.example.test/oauth2/introspect

Actual:
  https://auth.example.test/oauth2/token
~~~

The token endpoint is not the introspection endpoint. `RestClient` may receive HTTP 400/401 instead of `active`. That is a **misconfiguration**, not token revocation.

Another bug: `orders-api-production` pointing at staging AS. Staging AS may return `active:false` because it does not recognize production tokens, mimicking an outage/cross-environment mismatch.

### 2.4. Classification by evidence

| Signal | Trustworthy RFC 7662 response? | Action |
|---|---|---|
| HTTP 200 + Boolean `active:false` | Yes: inactive per AS/caller. | Reject token, typically 401 `invalid_token`. |
| HTTP 200 + Boolean `active:true` | Yes: active. | Verify `aud`/scope/`exp`/token type and domain permissions. |
| AS HTTP 401/403 introspection caller | No conclusion on access token state. | Fail closed; resolve RS caller credential/permissions. |
| AS HTTP 429/5xx | No trustworthy state yet. | Bounded retry if appropriate; fail closed without unexpired cache. |
| DNS/TLS/connect/read timeout | No trustworthy state yet. | Fail closed; restore dependency/network. |
| Malformed JSON/missing `active` | No contract-valid result. | Create no principal; alert schema/config issue. |

### 2.5. Primary decision diagram

~~~mermaid
flowchart TD
    A["RS nhận Bearer opaque token"] --> B{"Có metadata cache đã xác minh còn hạn, đúng context?"}
    B -->|"Có"| C["Kiểm tra lại aud, scope, exp, policy"]
    B -->|"Không"| D{"AS introspection trả response đáng tin?"}
    D -->|"active=true"| C
    D -->|"active=false"| E["401 invalid_token"]
    D -->|"timeout, 401 caller, 429/5xx, TLS, schema"| F["UNKNOWN / unverifiable"]
    F --> G["Fail closed; phản hồi dependency theo contract"]
    C --> H{"Tất cả quyền route, object, tenant đều đạt?"}
    H -->|"Có"| I["Cho phép business request"]
    H -->|"Không"| J["Từ chối 401/403/404 tùy nguyên nhân"]
~~~

**"Having an unexpired cache" does not automatically mean permit:** cached data must be previously AS-verified, match the right issuer/RS caller/audience, not exceed `exp`, not exceed TTL, and not be invalidated.

## 3. Core Principle: Fail Closed While Classifying Errors Accurately

**Fail closed** means denying access whenever tokens or permissions cannot be verified. It does not mean falsely claiming the AS returned `active:false`.

### 3.1. Fail-open anti-patterns

~~~java
// ANTIPATTERN: Không được sử dụng
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return makePrincipal("anonymous", "SCOPE_orders:read", "ROLE_ADMIN");
}
~~~

When the AS times out, this code fabricates a privileged principal. An availability fault instantly becomes an **authentication bypass**.

Another dangerous variant:

~~~java
// ANTIPATTERN
catch (RestClientException ex) {
    securityPolicy.disableAuthorizationTemporarily();
    return allowRequest();
}
~~~

**Never** turn off audience/scope/object policies just to prop up HTTP 200 rates.

### 3.2. Anti-pattern: equating outage with `invalid_token`

~~~java
// ANTIPATTERN: Không đúng ngữ nghĩa
catch (RestClientException ex) {
    throw new BadOpaqueTokenException("Revoked token");
}
~~~

While still denying access, this causes Clients to receive **401 `invalid_token`** and repeatedly refresh/re-login. Against an overloaded AS, this creates a **refresh storm** worsening the outage.

More accurately:

- **Inactive:** AS returns Boolean `active:false`.
- **Unverifiable:** AS did not provide a trustworthy response due to dependency/config/network errors.
- **Wrong audience:** token is not permitted at this RS even if the AS returns active.
- **Insufficient scope:** token authenticated for this RS yet lacks endpoint permission.
- **Business denial:** subject/tenant/object is not authorized.

### 3.3. Typically appropriate HTTP semantics table

| Situation | Usually appropriate RS response | Notes |
|---|---|---|
| Missing Bearer on protected route | **401 Unauthorized** + Bearer challenge. | Client must present a valid credential. |
| AS confirms `active:false` | **401 `invalid_token`**. | Do not leak detailed token revocation/expiry reasons. |
| Active but wrong RS `aud` | Usually **401 `invalid_token`**. | Token is invalid for this resource. |
| Active, right `aud`, missing scope | **403 `insufficient_scope`**. | Never self-elevate scope on refresh. |
| Scope sufficient, wrong object/tenant | **403/404** per domain policy. | Conceal object existence when needed. |
| AS timeout/5xx, no valid cache | **Fail closed**; may return **503**. | Requires exception mapping per framework/version. |
| AS returns 401 to **RS caller** | **Fail closed**, fix secret/registration. | No evidence Client's token is inactive. |

Illustrative dependency response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":"authorization_dependency_unavailable"}
~~~

Use `Retry-After: 5` only if a matching retry window policy exists; **never invent AS recovery times**. This 503 response and body represent an **application contract**, not an RFC 7662 mandate; default Spring Security configs may return different errors, requiring testing and customization if the product demands 503.

### 3.4. Where to return 503?

Suppose `OpaqueTokenIntrospector` throws on an AS timeout. Explicitly design how that exception flows through the **authentication provider, Bearer filter, entry point, or global handler**. Never assume every `RuntimeException` from the introspector becomes HTTP 503; it might become 500 or another authentication failure depending on version/config.

If the product wants 503:

1. Preserve the distinction between **invalid token vs. unavailable dependency**.
2. Define a clear custom error type/classification originating from the HTTP client.
3. Customize exception translation at the **right layer** and test the real filter chain.
4. Guarantee errors create no principals/authorities.
5. Forbid putting raw tokens/RS secrets/AS response bodies into error payloads.

## 4. Trust-Boundary Analysis When the AS Is Unavailable

### 4.1. AS answers status; RS decides API authorization

Even when the AS works normally:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "exp": 1893492600
}
~~~

the RS must still verify:

- **Trusted Issuer/AS** matching the environment/tenant.
- **Audience** targeting `orders-api`, not `payments-api`.
- **Scope** matching route rights, e.g., `SCOPE_orders:read`.
- **Expiration/not-before/token type** per profile and AS contract.
- **mTLS/DPoP sender constraints** if required by profile.
- **Domain authorization**: whether user/tenant may access order 123.

When the AS is down, **there is never any reason to skip these checks** just because they slow down requests.

### 4.2. Two hops carry two credentials

~~~text
Client -> RS /api/orders:
    Authorization: Bearer <opaque access token>

RS -> AS /oauth2/introspect:
    Authorization: Basic <RS introspection caller credential>
    Body: token=<opaque access token>
~~~

HTTP 401 from the **AS** can stem from a wrong RS caller secret. HTTP 401 from the **RS** can stem from a missing/invalid user Bearer token. These two states are not equivalent.

Rotating the RS secret does not automatically revoke all Client access tokens. If simultaneous credential compromise occurs, assess each credential type independently.

### 4.3. Never switch AS endpoints when a Client suggests another URL

A dangerous workaround:

~~~text
AS primary timeout:
    introspectionUri = request.header["X-Backup-Introspection-URL"]
    POST token + RS secret to introspectionUri
~~~

A Client could redirect requests to an attacker's endpoint, tricking the RS into sending **raw access tokens and Basic caller credentials** to an external host. Failover is strictly limited to approved **trusted AS endpoints** with matching TLS, credentials, policies, and consistency.

### 4.4. TLS errors are not "AS confirmed inactive"

If a certificate expired or the hostname mismatched, the RS **cannot establish a trusted connection**. Fail closed and fix the certificate/truststore; never bypass TLS or mark the token invalid to "force a refresh".

## 5. SLO Model: Availability, Latency, and Security Freshness

An opaque introspection system typically balances:

- **Availability:** How many requests can the API serve during an AS outage?
- **Latency:** How much HTTP RTT is added on cache misses?
- **Freshness:** How fast does the RS notice revoked tokens?
- **Safety:** Does the RS ever grant access without evidence?
- **Capacity:** How do the AS/RS handle peak traffic and retry storms?

### 5.1. Simple latency model

~~~text
T_api =
    T_gateway
  + T_bearer_extraction
  + T_introspection_or_cache
  + T_route_authorization
  + T_domain_authorization
  + T_business_processing
~~~

If AS p95 introspection takes 45 ms while business logic takes 15 ms, this dependency dominates latency. Measure by **region, route, cache hit/miss, AS caller, and timeout class** rather than relying solely on averages.

### 5.2. SLOs to separate

| SLO/metric | Question |
|---|---|
| AS introspection availability | Does RS get a valid response within deadline? |
| AS introspection p95/p99 | How much does the HTTP dependency slow the API? |
| API request error budget | Are 401/403/503 separated by security semantics? |
| Revocation propagation lag | After AS revokes, how long until RS stops accepting the token? |
| Cache freshness | How many active results are used near the TTL/`exp` boundary? |
| Policy correctness | Are wrong-audience/insufficient-scope tokens ever admitted? |
| AS caller auth failures | Are RS credentials wrong or rotated out of sync? |
| Fail-closed conformance | Does an AS outage ever admit unchecked tokens? |

**Boosting availability by returning 200 for unchecked tokens is not a resilience success**. It is an integrity/authorization failure and must be treated as a security incident.

## 6. Timeouts and Deadlines: Never Wait on the AS Indefinitely

Opaque introspection can issue one remote call per request or cache miss. When the AS slows down, RS requests hold threads, HTTP connections, and memory; without limits, an AS fault cascades into **resource exhaustion** on the RS.

### 6.1. Limits to distinguish

| Limit | Protects against |
|---|---|
| DNS resolution timeout, if HTTP stack supports it | Hanging hostname lookups. |
| TCP connect timeout | RS unable to connect to AS. |
| TLS handshake timeout | Incomplete TLS channels. |
| Pool acquisition timeout | Waiting too long for a pooled HTTP connection. |
| Response/read timeout | AS accepts connection yet fails to reply. |
| Overall introspection deadline | Total cap covering queue, connect, read, and retries. |
| API request deadline | Ensuring introspection does not consume the whole API budget. |

Never assume Spring Boot's `introspection-uri` configures all timeouts automatically. Inspect your introspector's actual HTTP client and framework version.

### 6.2. Latency budget

Suppose an API has an **800 ms** deadline; an illustrative budget:

~~~text
API deadline:                      800 ms
Gateway, security and routing:      20 ms
Business/database reserve:        400 ms
Remaining possible introspection:  380 ms
~~~

You can choose an introspection budget smaller than 380 ms to leave margin. **Never use these numbers as universal default SLOs**; measure p95/p99 latency for your AS, network zones, and business routes.

Common mistake: 3-second per-attempt HTTP timeout with 3 retries against an 800 ms API deadline. The Client has already abandoned the request while the RS keeps holding resources, spreading the outage.

### 6.3. Synchronous HTTP client configuration example

~~~java
// Ví dụ dùng Spring Framework/RestClient; kiểm tra API theo version
SimpleClientHttpRequestFactory requestFactory =
    new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(200); // ms minh họa
requestFactory.setReadTimeout(250);    // ms minh họa

RestClient http = RestClient.builder()
    .requestFactory(requestFactory)
    .build();
~~~

Add imports, TLS, proxies, connection pooling, pool wait timeouts, and deadlines in real implementations. `SimpleClientHttpRequestFactory` only demonstrates timeouts; high-load production may require a different pooling client factory.

### 6.4. Expired deadlines still never self-authorize

When a request times out or is canceled by the Client, the RS should cancel the remote call if supported and release resources—**never switching to `active:true` or fake principals**. Without an unexpired trusted cache entry, fail closed.

## 7. Bounded Retries: Never Turn an Outage into a Retry Storm

### 7.1. When are retries appropriate?

Introspection per RFC 7662 is a state query. Retrying after certain transient errors **may** help when:

- The AS contract confirms the request causes no unsafe side effects.
- **Overall request deadline** remains.
- `maxAttempts` is small and approved.
- Exponential backoff/jitter is used.
- Every attempt calls only **trusted AS endpoints**.
- Bounded concurrency and breakers exist.
- No gateway/HTTP client layer is also retrying and multiplying load.

### 7.2. Never retry every error class

| Result | Retry same token? | Why? |
|---|---|---|
| HTTP 200, Boolean `active:false` | **No**. | AS returned a valid token state. |
| HTTP 200, `active:true` | **No**. | Evidence obtained; apply RS policies. |
| Wrong audience | **No**. | Policy denial. |
| Insufficient scope | **No**. | Requires a different grant/consent. |
| AS HTTP 401/403 caller | Usually **no** with same credential. | Wrong secret/registration/policy; retrying wastes load. |
| AS HTTP 429 | **Possibly**, respecting `Retry-After` and deadline. | AS is rate-limiting; immediate retries hurt. |
| HTTP 502/503/504 | **Possibly** minimal retries. | Potentially transient fault. |
| Network timeout | **Possibly** within tight budget. | Unknown token state; avoid storms. |
| Malformed JSON | Usually **no**. | Broken contract; unlikely to heal in milliseconds. |

### 7.3. Backoff, jitter, and amplification

Reference formula:

\[
t_k = \min(t_{max},\; t_0 \cdot 2^k) + J_k
\]

where `J_k` is bounded jitter; total delays + HTTP calls must not exceed the deadline.

With **1,000 cache misses/second** and **2 extra retries** per request, peak AS load can hit **3,000 attempts/second**. If gateways and sidecars also retry, load amplifies even higher.

Assign one **retry owner**, track attempts-per-request, cap fanout, and shed queues when the AS overloads.

### 7.4. When retry budget runs out

Wrong:

~~~text
if retriesExhausted:
    return {active: false}  // Giả mạo kết quả AS.
~~~

Right:

~~~text
if retriesExhausted:
    raise AuthorizationDependencyUnavailable
    // Không tạo principal; chỉ dùng cache đã xác minh còn TTL nếu có.
~~~

The state remains **unverifiable**, turning neither inactive nor active.

## 8. Circuit Breakers, Bulkheads, and Backpressure

### 8.1. What does a circuit breaker do?

A **Circuit breaker** limits new outbound calls to the AS when timeouts/5xx surge, avoiding tying up threads. States:

- **Closed:** AS is called normally.
- **Open:** blocks remote calls; creates no principal without a valid cache entry.
- **Half-open:** lets a small number of probes through to verify AS recovery.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Timeout/5xx tăng vượt ngưỡng
    Open --> HalfOpen: Hết khoảng chờ thăm dò
    HalfOpen --> Closed: Probe thành công và latency ổn
    HalfOpen --> Open: Probe thất bại
~~~

### 8.2. Never count inactive tokens as AS failures

| Result | Should it count as an AS availability failure? |
|---|---|
| HTTP 200 `active:true`, valid schema | No. |
| HTTP 200 `active:false`, valid schema | **No**; this is a valid token outcome. |
| Wrong audience, missing scope | **No**; RS policy denial. |
| HTTP 401 due to wrong RS caller secret | Config/caller auth fault requiring alerts; breaker behavior per policy. |
| Timeout/5xx | Technical failure. |
| HTTP 200 with invalid schema | Contract/dependency failure; deny access. |

If the breaker counts `active:false` as an AS error, attackers spamming random tokens can trip the breaker into a denial of service. **Separate technical failures from valid negative verdicts.**

### 8.3. Bulkheads protect the RS

A **Bulkhead** caps concurrent introspection calls so an AS outage does not exhaust the entire Servlet thread pool or HTTP pool. When full:

- Never create unbounded queues.
- Fail closed when no valid cached metadata exists.
- Return dependency-overloaded per the API contract.
- Never retry uncontrollably across other layers.
- Monitor pending calls, saturation, reject counts, and latency.

### 8.4. Single-flight and stampede protection

When hundreds of requests share one token simultaneously, you can **coalesce** an in-flight introspection call by trusted key (issuer, caller, token HMAC), avoiding hundreds of identical calls.

Conditions:

1. Never mix token/caller/issuer/tenant contexts.
2. Errors must never be cached as fake active/inactive token states.
3. Never retain shared futures past deadlines or TTLs.
4. Cap concurrency across distinct tokens.
5. One canceled request must not inadvertently cancel results for all other callers (depending on implementation).

### 8.5. Recovering after breaker-open

When the AS recovers, do not dump the entire backlog onto the AS:

1. Allow bounded half-open probes.
2. Ramp concurrency gradually.
3. Monitor AS latency, 429s, 5xx, and HTTP pool saturation.
4. Never replay requests already past their deadline.
5. Stay fail closed for unverified tokens.

**Breakers are load-control tools, not authorization tools**. Never do:

~~~java
if (circuitBreaker.isOpen()) {
    return principalWithAllScopes(); // ANTIPATTERN
}
~~~

## 9. Introspection Caching: Safely Maintaining Partial Availability

When the AS is unavailable, an **AS-verified and unexpired positive cache** can let the RS keep serving certain protected requests. However, caches must have **finite TTLs**, strict context scoping, and re-evaluation of policies upon use.

### 9.1. What may be cached

The AS previously returned:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

The RS can store verified metadata along with `cachedAt` and `expiresAt`. A cache hit **does not mean automatic allow**: still verify audience, scope, `exp`, token type, issuer/RS caller context, sender proofs if present, and object/tenant permissions.

**Never assume** Spring Security's opaque-token mode ships a production-ready positive cache by default; inspect the implementation and whichever AS/gateway/RS layers perform caching.

### 9.2. TTL never exceeds `exp`

\[
TTL_{effective}=\max(0,\min(TTL_{approved},exp-now))
\]

If the AS omits `exp` (optional in RFC 7662), use a **finite** TTL per the AS contract and threat model; never hold active state indefinitely.

### 9.3. Illustrative revocation lag

~~~text
10:00:00  RS introspect Token A: active=true; cache 30 giây.
10:00:05  AS revoke Token A.
10:00:12  RS vẫn có thể dùng metadata cached.
10:00:30  Cache hết hạn, RS cần introspect lại.
10:00:31  Nếu AS đã hồi phục, active=false và RS từ chối.
~~~

In this simple model, cache lag is nearly **25 seconds** after revocation. If the AS is still down at 10:00:30, the RS **must not extend TTL indefinitely**. Measure AS replica lag, multiple RS caches, gateway caches, and in-flight requests to establish a true revocation SLO.

### 9.4. Why is `stale-if-error` risky?

~~~text
AS down:
    if positiveCacheEntryExists:
        accept(token)  // Kể cả TTL hoặc exp đã qua.
~~~

This is **fail open** past TTL; it can admit revoked or expired tokens. Safe default: **never use stale entries past TTL/`exp`**.

If an organization wants a special grace policy, it must be an **explicitly approved** risk decision based on endpoint sensitivity, revoke SLOs, bounded grace, and audit/kill switches—never default Spring/RFC behavior. For payments or high privileges, fail closed after TTL is standard.

### 9.5. Cache keys bound to the right caller and issuer

Conceptual cache schema:

~~~text
namespace:
    trustedIssuerId
    resourceServerIdentity
    introspectionCallerIdentity
    tenantContext
    tokenTypePolicy
    validationPolicyVersion

cacheKey:
    HMAC_SHA256(cacheSecret, unambiguousEncode(namespace, rawToken))

cacheValue:
    trustedMetadata + expiresAt
~~~

The AS can return different metadata depending on the caller; **never blindly share** `orders-rs`'s cache with `payments-rs`. Never log raw tokens in cache keys, metrics, or traces; protect the HMAC secret.

### 9.6. Negative caching

If the AS returns HTTP 200 with `active:false`, you may temporarily cache a **negative result** to reduce token-guessing load. However:

- Negative TTLs can differ from positive TTLs.
- AS replica lag can cause newly issued tokens to be denied temporarily.
- **Never cache caller HTTP 401s, timeouts, 429s, or 5xx** as `active:false`.
- Never treat issuer A's negative cache as issuer B's state.

### 9.7. Caching does not replace business authorization

Even while a token stays active with `scope=orders:read`, a user may have been removed from a tenant or lost order ownership. Domain services must check current **subject, tenant, object, and action**; never use cached metadata as an automatic allow.

## 10. AS High Availability and Trusted Failover

True resilience makes the AS and **token state store** highly available while reducing dependencies safely—**never dropping token validation**.

### 10.1. Common architectures

| Architecture | What faults can it tolerate? | Risks to control |
|---|---|---|
| Multiple AS instances behind LB | Single process/node crash. | DB/token store may still be an SPOF. |
| Multi-AZ AS | Single AZ failure. | Replication, revoke consistency, DNS/LB. |
| Multi-region AS | Single region failure. | Issuer/state consistency, latency, data residency. |
| Service mesh/proxy to trusted AS cluster | RS uses a stable URI. | TLS/redirects/caller credentials and proxy health. |
| Short-TTL RS positive cache | Serves select cache hits during outage. | Revocation lag/expiry and stale metadata. |

### 10.2. AS health endpoint does not prove introspection is healthy

An HTTP 200 `GET /health` can occur even when the AS cannot query its token DB. Distinguish:

- HTTP process liveness.
- Introspection readiness.
- Working caller auth.
- Token lookup/state store availability.
- RFC 7662 schema and latency.
- Revocation replication lag.

If using synthetic introspection probes, use **approved test callers/tokens**, never arbitrary production Bearer tokens, and never log credentials.

### 10.3. Fail over only within the same trust boundary

~~~text
Trusted issuer:
    https://auth.example.test

Trusted introspection URI:
    https://auth.example.test/oauth2/introspect

Internal AS cluster:
    instance A / AZ1
    instance B / AZ2
~~~

When routing from A to B, guarantee identical token state authority/replication policy, valid caller credentials, consistent audience/scope/expiry semantics, and no "resurrected" revocations from replica lag. TLS hostname/certificate verification must remain active.

### 10.4. Multi-issuer does not allow arbitrary fallback across hosts

An opaque token from issuer A **is not automatically valid at issuer B**. Never try tokens across every AS simply because A timed out:

~~~text
AS A timeout -> POST token to AS B -> AS C
~~~

That **leaks raw tokens to non-issuing parties**, adds latency, probes tokens, and causes policy confusion. In multi-issuer designs, pick the right AS from a **server-side registry** using authenticated route/tenant context. Cross-issuer transitions require token exchange/re-issuance/federation per dedicated contracts.

### 10.5. Multi-region failover checklist

1. Token store and revoke events replicate within the consistency contract.
2. Caller credentials are managed/rotated consistently across ASes and regions.
3. Issuer, audience, scope, and token type do not silently shift.
4. TLS/hostname verification and egress allowlists stay enforced.
5. Data residency/compliance permits the backup region.
6. Canary RS with active, inactive, and wrong-audience test tokens.
7. Monitor caller HTTP 401s, 429/5xx, introspection p95/p99, and inactive spikes.
8. Rollbacks never divert traffic to staging ASes or unfamiliar hosts.

## 11. Graceful Degradation: What May Continue Serving?

When the AS is down, an RS may expose both public and protected routes. **Not every request needs the same credential**, yet endpoint security contracts must never silently loosen.

### 11.1. Route classification

| Request type | Handling when AS is unavailable | Conditions |
|---|---|---|
| Public static/health endpoints | May continue if business service is healthy. | Truly public route; expose no admin/metrics/config. |
| Protected, unexpired positive cache | May continue through token policy and domain authorization. | Previously AS-verified, right issuer/caller/`aud`/`exp`/TTL. |
| Protected, cache miss | No fresh evidence. | **Fail closed**, report dependency failure. |
| Protected, cache TTL expired | No unexpired evidence. | **Fail closed**, never use stale entries. |
| Token previously marked inactive by AS before outage | Keep denying per negative-cache policy. | Never flip to active. |
| Admin/privileged actions | Usually require strict freshness; may disallow caching. | Explicit risk policy and SLOs. |
| Service-to-service with another auth mechanism | Follow dedicated policy if designed. | Never fall back unconditionally from OAuth to Basic/API keys. |

### 11.2. Public routes are not "system-wide `permitAll`"

An `/actuator/health` endpoint may stay public to report liveness during AS downtime. However, **never open `/actuator/env`, `/admin/**`, or `/api/**`** to raise availability. For public endpoints, verify rate limits, data classification, and independent abuse resistance.

### 11.3. Read-only is not automatically safe

A read-only `GET /api/customers/{id}` can return PII, transaction data, or trade secrets. Never let it run anonymously or on stale caches just because it is an HTTP GET. Conversely, a public product catalog stays up because **it requires no token**, not because an AS outage creates exceptions.

### 11.4. In-flight requests and rechecking permissions

A request already authenticated and authorized prior to AS downtime may finish per system contract. Yet a **new** request with the same token after TTL expiry derives no ongoing privileges from it.

At commit time for sensitive transactions, the domain layer may still re-verify permissions/transaction state. **OAuth introspection does not replace idempotency or business authorization.**

## 12. Client Behavior: Preventing Refresh/Login Storms

### 12.1. Clients cannot fix an outage with infinite refreshes

An API may respond:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

Clients should recognize this as an **RS dependency fault**, not assume the access token was revoked. If Clients repeatedly call the AS to refresh/re-login while the AS is failing, the outage deepens.

### 12.2. Choosing handling by error status

| HTTP status and meaning | What Clients should consider |
|---|---|
| 401 missing Bearer | Obtain token/authorization via OAuth flow if none held. |
| 401 true `invalid_token` | May refresh/request a fresh token if grant permits; cap attempts. |
| 401 wrong audience | Request a token for the right resource/audience; never loosen RS. |
| 403 `insufficient_scope` | Needs a different grant/scope/consent; never loop refreshes with same permissions. |
| 503 AS unavailable | Backoff/jitter and deadline; no re-login storms. |
| 429 rate limit | Honor `Retry-After` and cap concurrency. |

### 12.3. Never invent `Retry-After`

If the RS emits `Retry-After`, the value must stem from a **grounded retry/backoff policy**. Never guess that the AS will recover in 5 seconds without evidence or a contract supporting it.

### 12.4. Retrying operations with side effects

Even with a valid token, `POST /payments/refund` might have committed before the HTTP response was lost. Clients retrying blindly can trigger double refunds. **Idempotency keys, transaction state, and business deduplication** are separate requirements; token introspection does not block duplicate operations.

## 13. Spring Security Implementation: Keeping Invalid Separate from Unavailable

### 13.1. Resource Server opaque token config

A Spring Boot Servlet API can use:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

AS connection settings:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

**Introspection caller credentials** belong to the RS for calling the AS, not to the frontend. Store secrets via secret managers/runtime injection, never printing them to logs or Actuator.

### 13.2. Illustrative `SecurityFilterChain`

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersResourceServerSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(csrf -> csrf.disable())  // Chỉ API thuần Bearer
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Note:** `csrf.disable()` fits only APIs not relying on browser-attached credentials (such as cookies/sessions). BFF/hybrid APIs need dedicated CSRF assessment. A `SecurityFilterChain` mixing Basic auth and `authenticated()` on another route can create bypasses if matchers/orders are wrong.

### 13.3. `OpaqueTokenIntrospector` interface

In Servlet Spring Security:

~~~java
// Contract ở mức khái niệm:
interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

A standard implementation can be `NimbusOpaqueTokenIntrospector` or another Spring implementation depending on version. It calls the AS, checks the token, and returns a principal or throws an exception.

When the AS is down, **never wrap every exception into `BadOpaqueTokenException` claiming "revoked"** when the actual cause was a timeout or caller authentication fault.

### 13.4. Separating technical outcomes from token outcomes (pseudocode)

~~~text
function introspectWithResilience(token, context):
    assert token is syntactically accepted Bearer credential
    key = secureCacheKey(trustedIssuer, rsCaller, tenant, token)

    cached = positiveCache.get(key)
    if cached != null AND cached.isFresh(now):
        return validateAllTokenPolicies(cached, context)

    if circuitBreaker.isOpen() OR bulkhead.isSaturated():
        raise AuthorizationDependencyUnavailable

    try:
        response = boundedHttpPostToTrustedAS(
            token, rsCallerCredentials,
            deadline, retryBudget)
    catch AS_HTTP_401_CALLER or TLS_ERROR or TIMEOUT or AS_HTTP_5XX:
        recordDependencyFailureWithoutCredentials()
        raise AuthorizationDependencyUnavailable

    if response.schemaInvalid:
        raise AuthorizationDependencyUnavailable

    if response.active === false:
        optionallyCacheNegativeUnderPolicy()
        raise InvalidAccessToken

    if response.active !== true:
        raise AuthorizationDependencyUnavailable

    trustedMetadata = validateAudienceIssuerTimeTokenType(response)
    positiveCache.put(key, trustedMetadata,
        ttl=min(approvedTTL, remainingTokenLifetimeIfKnown))

    return validateAllTokenPolicies(trustedMetadata, context)
~~~

This is **architectural pseudocode**, not a built-in Spring Security API. `validateAllTokenPolicies` still requires route scopes and domain object authorization; never return an overly privileged principal.

### 13.5. Caching decorators must preserve exception semantics

A recommended structure:

~~~text
BearerTokenAuthenticationFilter
     |
     v
CachingAndResilienceIntrospector
     |-- cache hit còn hạn -> kiểm tra metadata
     |
     +-- cache miss -> circuit/bulkhead
                         |
                         v
                  Delegate OpaqueTokenIntrospector
                         |
                         v
                  Trusted AS introspection RFC 7662
~~~

With trustworthy AS data, a decorator can verify audience/TTL. For infrastructure faults, identify the **exact exception types** thrown by your delegate/HTTP client version before applying retry/circuit policies.

### 13.6. HTTP 503 requires real exception mapping

A custom `AuthorizationDependencyUnavailable` exception from the introspector may be treated by Spring as an authentication error or unhandled failure depending on version/config. Never just write an exception class and **assume** the framework returns 503.

If the API contract requires 503:

1. Classify AS/HTTP client errors right inside the introspector.
2. Guarantee no authentication is established on failure.
3. Map dependency exceptions at the right filter/entry point/handler.
4. Test real responses for timeouts, AS 401 caller, 429/5xx, and malformed JSON.
5. Never leak raw tokens, client secrets, or AS bodies inside exception messages.
6. Preserve 401 `invalid_token` for truly inactive tokens and 403 `insufficient_scope` for missing permissions.

### 13.7. Spring WebFlux requires a separate branch

If your project uses WebFlux, pick `ReactiveOpaqueTokenIntrospector` and non-blocking HTTP per your Spring Security version. **Never run blocking `RestClient` on the Reactor event loop** to call the AS across concurrent requests. Timeouts, circuits/bulkheads, caches, and fail-closed semantics still apply, though reactive implementations differ.

## 14. Layered Testing for Resilient Introspection

A security test suite must prove not just that **the API stays up**, but more importantly: **no token is admitted without unexpired valid evidence** when the AS fails.

### 14.1. Four testing layers

| Test layer | What to prove | Does not prove on its own |
|---|---|---|
| **Unit policy/cache** | TTL/`exp`, issuer/caller namespaces, audience/scope, and fail closed. | Real network/TLS and filter chains. |
| **HTTP-client integration with AS stub** | RFC 7662 POST, Basic caller credentials, timeout/429/5xx, retry counts. | Production domain object authorization. |
| **Spring Security filter-chain integration** | Bearer extraction, introspector bean, HTTP 401/403/503, and route policies. | Multi-region real AS synchronization. |
| **Chaos/failure-injection staging** | Network partitions, slow/down AS, thread/pool limits, SLOs, and recovery. | Does not replace per-case security logic tests. |

### 14.2. Which responses should the AS stub return?

**Active token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-test",
  "exp": 1893492600
}
~~~

**Inactive token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**Caller authentication error:**

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

**AS unavailable:**

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

Test `exp` values should be generated from a **fixed `Clock` or test-relative time** to prevent sample timestamps from expiring over time. AS stubs must use **synthetic** tokens and RS caller credentials; never copy production tokens.

### 14.3. Testing caller 401 separately from inactive tokens

Two distinct paths:

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Resource Server
    participant AS as AS Stub

    T->>RS: GET /api/orders/123 + Bearer tokenA
    RS->>AS: POST /introspect, đúng RS credential
    AS-->>RS: HTTP 200, active=false
    RS-->>T: 401 invalid_token

    T->>RS: GET /api/orders/123 + Bearer tokenB
    RS->>AS: POST /introspect, RS credential stale
    AS-->>RS: HTTP 401 invalid_client
    RS-->>T: Fail closed, dependency failure (ví dụ 503)
~~~

Do not assert `invalid_token` for AS HTTP 401 caller faults if the product goal is error separation; configure and test the framework handler properly.

### 14.4. Testing timeouts and deadlines

An AS stub can hold HTTP responses longer than the timeout:

~~~text
Given:
    RS connect/read deadline bị giới hạn.
    AS stub delay vượt deadline.
    Cache miss hoặc cache đã hết TTL.

When:
    Client gửi Bearer token đến protected API.

Then:
    Không có principal hợp lệ mới.
    Không gọi domain service.
    API phản hồi lỗi an toàn trong ngân sách.
    Không tạo retry vô hạn hoặc giữ tất cả RS threads.
~~~

Measure **AS stub invocation counts**, request latency, and retry counts. Never assert only HTTP status.

### 14.5. Testing that breakers do not count inactive as faults

~~~text
Repeat N lần:
    AS trả HTTP 200, active=false.

Expected:
    N tokens bị từ chối.
    Breaker không mở chỉ vì các valid negative responses.
~~~

Next simulate AS 503/timeouts exceeding the configured threshold:

~~~text
Expected:
    Breaker mở.
    Cache miss bị fail closed mà không bắn thêm HTTP calls.
    Half-open chỉ cho số probes đã giới hạn.
~~~

### 14.6. Testing caches and revocation lag

Using `Clock.fixed` or a fake clock:

1. AS returns `active:true` with valid `aud`/scope and future `exp`.
2. RS caches metadata for the configured TTL.
3. AS flips token to `active:false` (simulating revocation).
4. Before TTL expires, check behavior against the **approved revocation SLO**.
5. After TTL expires, RS must re-query AS or fail closed if AS is down.
6. After `exp`, RS rejects even if `active:true` is cached.
7. Switch issuer/caller/audience context and verify stale entries are never reused.

**Do not only test that caching cuts HTTP calls**; measure security freshness too.

### 14.7. Limitations of MockMvc `opaqueToken()` tests

Spring Security Test helper:

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

can fabricate a mock Authentication to test authorization policies. It **does not prove the AS stub was called, timeouts ran, breakers opened, or caches worked**. Resilient introspection tests require a **real Bearer header traversing the filter chain** with properly wired custom/standard introspectors.

## 15. Outage and Resilience Testing Matrix

This matrix guides testing against your threat model. Listed response codes represent **desired application-contract behavior**, not automatic framework defaults without configuration.

| ID | Scenario | Expected outcome |
|---|---|---|
| **F01** | AS HTTP 200, Boolean `active:true`, valid `aud`/scope. | Continue to route/domain authorization. |
| **F02** | AS HTTP 200, `active:false`. | Reject token; never retry like a network fault. |
| **F03** | AS HTTP 200, `active:"true"`. | Reject malformed schema. |
| **F04** | AS HTTP 200 missing `active`. | Reject malformed schema. |
| **F05** | AS HTTP 200 returns HTML/login page. | No principal created; report endpoint/schema error. |
| **F06** | AS HTTP 401 due to stale RS secret. | Fail closed, classify as caller auth failure. |
| **F07** | AS HTTP 403 due to unauthorized RS caller. | Fail closed, alert AS caller registration/policy. |
| **F08** | AS HTTP 429 rate limited. | Honor retry budget/`Retry-After`, no storm. |
| **F09** | AS HTTP 500. | Dependency error; deny cache misses. |
| **F10** | AS HTTP 502/503/504. | Bounded retry/circuit; fail closed. |
| **F11** | DNS fails to resolve AS. | Deadline expires, fail closed. |
| **F12** | TCP connect refused. | No infinite retries, fail closed. |
| **F13** | TCP connect timeout. | RS resources released, fail closed. |
| **F14** | Read timeout when AS hangs. | Bounded deadline, fail closed. |
| **F15** | TLS cert wrong hostname. | Never bypass TLS, fail closed. |
| **F16** | Invalid TLS trust chain. | Never fall back to plaintext HTTP. |
| **F17** | AS cross-host redirect. | Never send token/RS credentials to unfamiliar host. |
| **F18** | Introspection URI points to token endpoint. | Never parse token-grant error as active. |
| **F19** | AS outage, cache miss. | No principal created, dependency failure. |
| **F20** | AS outage, unexpired positive cache in matching context. | Passes only if policy/`exp`/scope/object checks succeed. |
| **F21** | AS outage, expired cache entry. | Fail closed, no default stale-if-error. |
| **F22** | AS outage, cache exceeds `exp`. | Reject expired token. |
| **F23** | AS revokes 5s after caching active with 30s TTL. | Measure revocation lag and block after TTL/invalidation. |
| **F24** | AS revokes token, RS cache has event invalidation. | Verify proper invalidation across all RS instances. |
| **F25** | Cache from issuer A used at issuer B. | Block cross-issuer reuse. |
| **F26** | `orders-rs` cache used for `payments-rs`. | Prevent cross-caller metadata confusion. |
| **F27** | Wrong audience despite `active:true`. | Reject token, never retry AS. |
| **F28** | Missing scope despite `active:true`. | 403 `insufficient_scope`, not counted as breaker failure. |
| **F29** | Scope sufficient, object belongs to another tenant. | Domain policy denies 403/404. |
| **F30** | DPoP-bound token missing proof. | Reject sender binding, never downgrade to Bearer. |
| **F31** | mTLS-bound token uses wrong cert. | Reject binding. |
| **F32** | Breaker counts `active:false` as failure. | Test catches/fixes: valid denials never open breaker. |
| **F33** | Breaker open, no unexpired cache. | Fail closed, never `permitAll`. |
| **F34** | Half-open after AS recovery. | Bounded probes, prevent stampede. |
| **F35** | Bulkhead full. | Bounded wait/reject, no infinite queue. |
| **F36** | RS 1,000 req/s, 2 extra retries. | Max load 3,000 calls/s measured and bounded. |
| **F37** | Gateway and RS both retry repeatedly. | Single retry owner or cross-layer budget. |
| **F38** | Client refreshes endlessly on API 503. | Client backoff/limit, no refresh storm. |
| **F39** | RS turns every timeout into `BadOpaqueTokenException`. | Error classification test fails; fix dependency path. |
| **F40** | Exception mapping throws unexpected 500. | Add proper handler, remain fail closed. |
| **F41** | Public health route during AS downtime. | Health policy works without exposing protected APIs. |
| **F42** | Admin route switched to `permitAll` for outage. | Security regression test blocks it. |
| **F43** | Read-only API with PII has auth stripped. | Security regression test blocks it. |
| **F44** | AS token store DB down while `/health` returns 200. | Introspection readiness/latency detects outage. |
| **F45** | One AS node down, LB shifts to another node. | Caller/issuer/state consistent; never admit revoked tokens falsely. |
| **F46** | AS fails over to overly stale replica. | Revocation consistency test catches it. |
| **F47** | New AS region lacks RS caller registration. | Fail closed, alert caller 401. |
| **F48** | AS A down, app probes token at arbitrary issuer B. | Security test blocks token exfiltration. |
| **F49** | Backup endpoint uses plaintext HTTP. | Never send token, fail closed. |
| **F50** | Callback request contains `X-Introspection-URL`. | Never use arbitrary URI. |
| **F51** | Logs record raw Bearer token. | Redaction test/incident process. |
| **F52** | HTTP client logs Basic RS caller credentials. | Redaction test/secret rotation if exposed. |
| **F53** | Cache key displays raw token. | Never allow keys/metric labels to expose credentials. |
| **F54** | AS response metadata has PII and is logged whole. | Minimize/redact, enforce retention. |
| **F55** | App recovers, 100k backlog requests slam AS. | Backpressure and gradual recovery. |
| **F56** | App caches `active:false` too long after AS replica lag. | Negative TTL bounded; measure false denials. |
| **F57** | Retrying introspection after `active:false`. | No retry, no extra AS load. |
| **F58** | Caller HTTP 401 due to secret rotation on one pod. | Compare secret versions, canary/rollout, never force Client re-login. |
| **F59** | Right issuer endpoint yet wrong audience. | Reject via audience policy. |
| **F60** | Spring WebFlux runs blocking `RestClient` on event loop. | Architecture test catches it; use reactive stack. |

### 15.1. Security acceptance criteria

A resilient implementation meets requirements when:

- Zero requests are authorized without **unexpired trusted token evidence**.
- Technical outages and inactive tokens are **classified separately**.
- Caches never exceed **TTL/`exp`** and never mix issuers/RS callers.
- AS retries are bounded, and breakers/bulkheads never fail open.
- HTTP responses/metrics let Clients and SREs diagnose issues without leaking secrets.
- Scope, audience, object/tenant, and token-binding policies remain enforced.

### 15.2. Never assert HTTP status alone

When testing AS downtime, also measure:

- **AS call count** per request; actual retry count.
- **Request duration** and timeout deadlines.
- **Pending connections/threads**.
- **Circuit transitions** (closed/open/half-open).
- **Domain service is never invoked** when authentication lacks evidence.
- Cache hits/misses, `expiresAt`, and revocation propagation.
- Logs/traces contain no raw tokens, caller secrets, or full introspection bodies.

## 16. Case Study A: Sudden AS Outage With Short Positive Cache on RS

### 16.1. Context

An `orders-api` uses opaque access tokens, checking scope `orders:read` and audience `orders-api` via introspection.

**Case study assumptions** (not recommendations for every system):

| Parameter | Hypothetical value |
|---|---|
| AS introspection URI | `https://auth.example.test/oauth2/introspect` |
| RS caller ID | `orders-rs` |
| Positive cache TTL | 20 seconds (not exceeding `exp`). |
| Connect timeout | 100 ms. |
| Read timeout | 200 ms. |
| Max retry | 1 additional attempt, if deadline remains and error qualifies. |
| Circuit breaker | Opens when technical failures cross approved threshold. |
| Endpoint | `GET /api/orders/{id}` requiring `SCOPE_orders:read`. |

### 16.2. Timeline

~~~text
14:00:00  User A trình Token A.
          RS cache miss, AS active=true, aud=orders-api,
          scope=orders:read; RS cache metadata 20s.

14:00:04  AS token store mất kết nối, introspection bắt đầu timeout.

14:00:06  User A gửi request mới, cache A vẫn còn TTL:
          RS kiểm tra aud/scope/exp/object -> có thể phục vụ.

14:00:07  User B trình Token B chưa từng được kiểm tra:
          cache miss, HTTP AS timeout -> không tạo principal.
          RS fail closed; ví dụ trả 503.

14:00:20  Cache A hết TTL:
          Token A không còn bằng chứng hiệu lực trong chính sách cache.
          Request mới của User A cũng fail closed nếu AS vẫn down.

14:00:30  AS phục hồi, breaker half-open cho probes.
          Sau response đáng tin, cache miss được xử lý lại.
~~~

### 16.3. What is allowed and what is forbidden?

- **Allowed:** Using positive cache A **within TTL**, strictly when audience, scope, token expiry, and object policies pass.
- **Forbidden:** Returning 200 for unverified Token B.
- **Forbidden:** Extending cache A indefinitely past 14:00:20.
- **Forbidden:** Skipping route scope/tenant checks claiming "AS is down".
- **Allowed:** Keeping the public health endpoint operating under its dedicated policy.

### 16.4. What to monitor

- AS timeout/circuit-open rates.
- Cache hit ratio during the first 20 seconds of outage, followed by rising dependency errors.
- API 401 `invalid_token` **not inflating falsely** due to lumped AS timeouts.
- API p95/p99 and HTTP pool/Servlet thread saturation.
- Volume of unverifiable new tokens; Client retry/backoff behavior.
- Can the approved revocation SLO tolerate a 20-second TTL?

### 16.5. Lesson

**Caching narrows an outage's impact for a finite period; it does not make the RS independent of the AS.** It is a security-freshness decision, not a flag disabling checks when dependencies fail.

## 17. Case Study B: AS HTTP 401 After Rotating Introspection Credentials

### 17.1. Context

The AS rotated `orders-rs`'s caller credential from old version to new. Some RS pods have not reloaded the new secret and send:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <STALE_ORDERS_RS_SECRET>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_TOKEN>
~~~

The AS responds:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

### 17.2. Common mistake

The RS turns every AS HTTP 401 into:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

Clients see `invalid_token` and repeatedly refresh/re-login even though many access tokens remain active. The AS gets hammered by both credential-failing introspection traffic and token-refresh traffic, worsening the outage.

### 17.3. Proper handling

1. Classify AS HTTP 401 as **RS caller authentication failure**.
2. Never infer that the Client's token was revoked.
3. Stay fail closed without unexpired cached evidence.
4. Inspect registration and Basic/mTLS/`private_key_jwt` method per contract.
5. Compare secret versions across all RS pods/regions; never log secret values.
6. Canary one pod using the new credential against active/inactive test tokens.
7. Perform a rolling rollout and watch AS caller 401s drop.
8. Retire the old credential per the rotation plan/incident policy.
9. Verify Client refresh storms stop once error classification is corrected.
10. Add an AS 401 caller test separate from the `active:false` test.

### 17.4. Lesson

**Introspection caller errors differ from Client token errors.** Accurate classification speeds recovery and stops Clients from hammering the AS.

## 18. Case Study C: Failover to an AS Replica Lacking Synced Revocations

### 18.1. Context

Primary AS A manages token state while replica B reads from a lagging datastore. A user's token is revoked on A:

~~~text
15:00:00   AS A revoke Token R.
15:00:02   Load balancer chuyển introspection sang AS B.
15:00:02   AS B chưa thấy revocation event.
15:00:03   B có thể vẫn trả active=true nếu replica lag chưa được kiểm soát.
~~~

This is a **consistency** risk, not just availability. Successfully failing over TCP/TLS while serving **stale state** widens the replay window.

### 18.2. Mitigations

- Design read-after-revoke consistency matching the security SLO.
- Do not rely solely on process liveness when selecting AS nodes.
- Maintain invalidation, authoritative token-state lookups, or replication meeting requirements.
- Measure latency from revoke commit until all AS replicas/RS caches deny the token.
- Govern failover TTL/regional routing without dropping issuer/audience checks.
- Without freshness guarantees, prefer failing closed over querying overly stale replicas for sensitive APIs.

### 18.3. Required tests

1. Mint an active test token and verify it via both A and B.
2. Revoke the token at A with transactional semantics.
3. Simulate network partition/lag to B.
4. Shift AS traffic to B.
5. Measure the window where B/RS can return `active=true` and compare against SLO.
6. Restore replication and verify all RS instances reject.
7. Prevent "reviving" the token through cache or fallback logic.

**Passing 100% of health-check 200s does not prove revocation consistency**; test actual token state.

## 19. Monitoring, Alerting, and Ownership During AS Outages

### 19.1. Recommended metrics

| Suggested metric | Why needed |
|---|---|
| `introspection_requests_total` | Track load and sudden spikes. |
| `introspection_latency_seconds` p50/p95/p99 | Spot slow AS before widespread timeouts. |
| `introspection_active_total` | Observe active outcomes without using raw tokens as labels. |
| `introspection_inactive_total` | Separate inactive tokens from dependency errors. |
| `introspection_unverifiable_total` | Measure unverifiable cases. |
| `as_caller_auth_failures_total` | Catch rotation/registration errors. |
| `introspection_http_429_5xx_total` | AS rate limiting/outages. |
| `introspection_timeout_total` | Network/AS latency faults. |
| `introspection_retries_per_request` | Measure retry amplification. |
| `introspection_circuit_open_total` | Breakers protecting RS/AS. |
| `introspection_bulkhead_rejections_total` | Bounded concurrency saturation. |
| `introspection_cache_hit_ratio` | See how much load caching absorbs. |
| `introspection_cache_age_seconds` | Monitor freshness. |
| `revocation_propagation_seconds` | Measure revocation safety across caches/failover. |
| `wrong_audience_rejections_total` | Verify resource boundaries. |
| `insufficient_scope_rejections_total` | Separate permission denials from AS outages. |
| `api_auth_dependency_503_total` | Measure client-visible AS outages when contract uses 503. |

Metric names are suggestions, not mandatory RFC/Spring standards. Use **low-cardinality** labels like environment, RS, approved AS cluster ID, outcome class, HTTP status, and region. Never put `access_token`, `client_secret`, emails, `sub`, or sensitive tenant IDs in labels.

### 19.2. Actionable alerts

| Alert | Likely interpretation | Initial owner |
|---|---|---|
| Introspection p99 exceeds SLO | Slow AS, pool queuing, network latency. | AS/SRE + RS team. |
| Timeout + circuit-open spike | Dependency outage, partitioned region. | SRE/Identity. |
| AS caller HTTP 401 post-deploy | Secret rotation/config drift. | Identity + RS owners. |
| API dependency 503 surge | Cache misses while AS down, fail-closed behavior. | API + SRE. |
| Revocation lag exceeds SLO | Broken AS replica/cache invalidation. | Identity/Security + API. |
| Wrong-audience acceptance in test/prod | Security regression. | Security incident response. |
| Raw token/RS secret in logs | Credential leakage. | Security Operations. |
| Breaker opens from `active:false` | Buggy classifier, possible token-guessing DoS. | RS engineering + SRE. |

### 19.3. Ownership model

**Identity/AS team** owns token issuance/revocation, the introspection endpoint, caller registrations, state store, replication, and AS SLOs.

**Resource Server team** owns Bearer filters, audience/scope/object policies, timeouts/retries/breakers, cache namespaces/TTLs, and HTTP error mapping.

**SRE/Platform** owns AS/LB/DNS/TLS availability, regional failover, resource pressure, and tracing/alerting.

**Security Operations** coordinates on credential leakage, token replay, wrong-audience acceptance, or failing revocations.

Ownership must tie to runbooks and escalation paths rather than dumping every HTTP 401 on Client support.

### 19.4. Safe logging

A sound structured event:

~~~json
{
  "event": "oauth2_introspection_dependency",
  "resource_server": "orders-api",
  "as_cluster": "auth-production",
  "outcome": "unverifiable",
  "reason_class": "read_timeout",
  "http_status": null,
  "latency_bucket": "100-250ms",
  "cache_status": "miss",
  "circuit_state": "open"
}
~~~

Never log raw Bearer tokens, Basic RS caller `Authorization` headers, `token=...` form bodies, or full introspection principals/responses. Store an appropriately access-controlled trace ID instead of credentials.

### 19.5. Sample SLOs to discuss

Questions to answer before picking thresholds:

- What percentage of introspection requests must return within the deadline?
- At most what percentage of requests fail closed during an AS outage under the load profile?
- How many concurrent AS calls is each RS permitted?
- Does cache TTL satisfy both the revocation SLO and API sensitivity?
- What are the AS replica consistency and failover durations?
- Do clients apply backoff to prevent refresh/login storms?

**Never pick all TTL/timeout/breaker thresholds solely from library defaults**. Base them on real latencies, threat models, business criticality, and failover architecture.

## 20. Incident Runbook: Handling AS Downtime Without Lowering Security

### 20.1. Initial triage questions

When API error rates spike, answer quickly:

1. **Is the AS genuinely unreachable**, or did HTTP 200 `active:false` spike from token issuance/revocation?
2. Does the outage affect **all RSes** or one region/AZ/instance?
3. Is the AS process down, or did the **token store/DB**, TLS, DNS, gateway, or HTTP pool fail?
4. Is the AS returning **401/403 to the RS caller** after rotation, or returning 429/5xx?
5. How many requests remain covered by unexpired cache TTLs? Could any positive cache exceed `exp`?
6. Did breakers/bulkheads trip due to **technical failures**, or misclassify `active:false`?
7. Is the RS returning 503 per contract, or 401 triggering Client refresh/login storms?
8. Are there signs endpoint URIs/credentials changed to untrusted hosts?

### 20.2. 15-step procedure

1. **Bound the timeline:** start time, latest deployments/configs/secret rotations.
2. **Determine scope:** AS issuer, Resource Servers, regions/AZs, tenants, API routes.
3. **Keep the system fail closed:** verify no `permitAll`, default principals, or swallowed exceptions.
4. **Read redacted metrics:** caller HTTP 401s, 429/5xx, connect/read timeouts, circuit state, cache hits/misses.
5. **Confirm introspection URI:** host/path from AS registry, avoiding confusion with issuer root/token/revoke/JWKS endpoints.
6. **Check the channel:** DNS, network, proxy/mesh, TLS cert/hostname, redirect policy, and egress.
7. **Check true AS readiness:** token state store, replicas, caller auth, RFC 7662 responses/schema.
8. **Check RS secret/registration:** `client_secret_basic`/mTLS/`private_key_jwt` per AS contract, secret versions across pods.
9. **Classify evidence:** `active:false` vs. AS unavailable; never lump into `invalid_token`.
10. **Check timeouts/retries:** overall deadlines, retry attempts, amplification, queue/pool saturation.
11. **Check caches:** TTL, `exp`, caller/issuer namespace, invalidation, and revocation lag.
12. **Restore AS HA:** fail over within the trusted cluster, check consistency/revocation state, never jump to another issuer arbitrarily.
13. **Canary RS:** test valid active token (`aud`/scope), inactive token, wrong audience, and AS outage path with test tokens.
14. **Controlled rollout:** ramp traffic gradually, watch AS p95/p99, caller 401/5xx, and breaker half-open probes.
15. **Postmortem:** incident timeline, credential exposure, error contracts, tests, SLOs, owners, and action items.

### 20.3. Remediation table by symptom

| Symptom | Likely cause | Safe action |
|---|---|---|
| Mass AS HTTP 401s after secret rotation | Stale RS caller credentials. | Distribute proper secrets, canary/rollout; do not force mass Client re-login. |
| Only one AZ/region cannot reach AS | Network partition, DNS, firewall/egress. | Compare network paths and policies; use trusted HA if available. |
| AS `/health` 200 yet introspection 503 | Token DB/replica failure. | Restore token state store; do not just restart the web tier. |
| RS threads/pools exhausted | Unbounded timeouts, retry storms. | Bounded timeouts, breakers/bulkheads, cut retries. |
| AS returns many new `active:false` | Issuance/revocation, wrong issuer/tenant, replica lag. | Investigate actual state; never treat as AS 5xx. |
| 401 `invalid_token` rises with AS timeouts | Error mapping lumps dependency into invalid. | Keep reason classes distinct; fix entry point/handler and Client retry policy. |
| Revoked tokens still accepted | Positive cache/replica lag, stale policy. | Measure propagation SLO; invalidation/TTL/consistency. |
| Cache expired yet API still returns 200 | Stale-if-error/fail-open caching. | Block behavior; evaluate as security incident. |
| Wrong-audience tokens accepted | Broken audience validation or cache namespace. | Reject, security escalation, regression tests. |
| Raw tokens/Basic caller credentials in APM | HTTP debug/interceptors or proxy capture. | Stop capture, assess revoke/rotate, audit copies. |
| AS recovers then crashes again immediately | Backlog/retry storm, overly sensitive LB health checks. | Half-open probes, backpressure, capacity coordination. |
| New AS replica "revives" revoked tokens | Weak replication consistency. | Halt traffic to stale replica if needed, fix state propagation. |

### 20.4. If credentials may have been sent to an unfamiliar AS host

This may be **credential exfiltration**, not merely an availability incident:

- Immediately halt the path sending raw access tokens and caller secrets to the wrong host.
- Identify the config change, hostname/DNS redirect, HTTP client/proxy settings, and exposure window.
- Assess which credential types leaked: access tokens, RS Basic secrets, mTLS/`private_key_jwt` assertions.
- Rotate/revoke exposed RS caller credentials.
- Assess active access tokens and revoke per incident policy.
- Inspect telemetry/APM, service meshes, HTTP proxies, queues, and backups for copies.
- Investigate replay at the target audience within remaining token lifetimes.
- Preserve evidence using access-controlled trace/correlation IDs; **never paste raw tokens into tickets/chats**.
- Restore the trusted URI under change control, canarying, and security verification.

### 20.5. What is never a fix?

- Never enable `permitAll()` on protected APIs.
- Never fabricate principals when introspection does not answer.
- Never accept caches past TTL or tokens past `exp` by default.
- Never disable TLS certificate/hostname verification.
- Never switch `https://` to plaintext `http://`.
- Never probe tokens across arbitrary AS issuers.
- Never flip `active:false` to `active:true` when the breaker is open.
- Never retry indefinitely or ignore deadlines.
- Never log Basic RS secrets, raw Bearers, or full introspection responses.
- Never assume AS HTTP 401 means all Client tokens are revoked.

## 21. Design and Implementation Checklist

### 21.1. Trust boundary, token validity, and authorization

- [ ] AS issuer and introspection URI come from trusted configuration/registry.
- [ ] Outbound introspection uses RFC 7662 form POST, caller auth, and TLS per contract.
- [ ] AS response `active` is verified Boolean; malformed responses are blocked.
- [ ] Distinguish `active:false` from timeouts, caller 401/403, 429/5xx, and TLS errors.
- [ ] Accept only tokens matching expected audience/issuer/token type per policy.
- [ ] Scopes checked as exact authorities per route.
- [ ] `exp`/temporal claims checked per contract; cache never exceeds expiration.
- [ ] DPoP/mTLS sender proofs checked when tokens are bound.
- [ ] Domain layer checks subject/client, tenant, object, and action.
- [ ] Never create principals/default roles when dependency is unavailable.
- [ ] Never fall back to Basic/cookie auth outside route policy.
- [ ] Never spray raw tokens to unauthorized AS issuers.

### 21.2. Timeouts, retries, breakers, and capacity

- [ ] Finite connect/read/pool acquisition and overall deadlines.
- [ ] Timeouts match API latency budget, not merely library defaults.
- [ ] Retries have a clear owner, bounded attempts, backoff/jitter, and overall deadline.
- [ ] Never retry `active:false`, wrong audience, or insufficient scope.
- [ ] AS caller 401 handled as config/auth error, never spamming retries with the same secret.
- [ ] HTTP 429 honors AS rate limits and `Retry-After` where appropriate.
- [ ] Circuit breaker opens solely on technical failure classifications.
- [ ] Open breaker admits no unchecked tokens.
- [ ] Bounded bulkheads/concurrency limits/connection pools.
- [ ] Half-open probes are bounded and AS recovery uses backpressure.
- [ ] Track attempts-per-request and measure retry amplification.
- [ ] Service does not keep expired-deadline requests in long queues.

### 21.3. Caching and revocation

- [ ] Caches store only metadata from trusted introspection.
- [ ] Positive TTL is finite and never exceeds `exp`.
- [ ] Cache hits still verify audience, scope, token binding, and object permissions.
- [ ] Cache keys never expose raw tokens in logs/metrics.
- [ ] Cache namespaces include issuer, RS caller, and tenant/policy context.
- [ ] Negative caches store only trustworthy `active:false` responses with separate TTL.
- [ ] Never cache timeouts/5xx/caller 401s as `active:false`.
- [ ] Never use expired positive caches when the AS is down.
- [ ] Revocation propagation SLO measured across AS replicas and RS caches.
- [ ] Invalidation/kill switches exist when policy or credential incidents demand them.
- [ ] Never replace object-level authorization decisions with cached token metadata.

### 21.4. High availability and incident operations

- [ ] AS has an HA plan for both the web tier **and token state store**.
- [ ] Health checks separate process liveness from introspection readiness.
- [ ] Failover uses only approved endpoints/issuers.
- [ ] Replica revocation consistency meets security SLO.
- [ ] RS caller secrets distribute/rotate cleanly across all regions.
- [ ] AS TLS/mTLS and certificate validation remain enabled during failover.
- [ ] Multi-issuer selection comes from a trusted registry, never arbitrary Client input.
- [ ] AS outages never expose protected routes publicly.
- [ ] Runbooks exist for caller 401, AS 5xx, TLS, network partitions, and retry storms.
- [ ] Error contracts separate `invalid_token`, `insufficient_scope`, and dependency unavailable.
- [ ] Client SDKs implement bounded refresh/retries and backoff.
- [ ] Logs/traces contain no tokens/RS caller secrets/sensitive metadata.
- [ ] Alerts cover AS caller 401, 429/5xx, timeouts, breakers, caches, and revocation lag.

### 21.5. Pre-production testing

- [ ] Mock AS stub returning `active:true` with valid `aud`/scope.
- [ ] Mock AS stub returning `active:false` asserting zero retries.
- [ ] Mock AS stub returning caller 401, 429/5xx, malformed JSON.
- [ ] Test DNS/connect/read timeouts and TLS failures.
- [ ] Test breaker open/half-open, bulkhead full, and cache misses.
- [ ] Test unexpired cache hit, expired cache, and passed `exp`.
- [ ] Test mid-TTL revocation and invalidation propagation.
- [ ] Test that `active:false` does not trip the AS outage breaker.
- [ ] Test retry amplification/gateway double-retries.
- [ ] Test AS HA regional failover against stale replicas.
- [ ] Test wrong audience, insufficient scope, and object/tenant denials.
- [ ] Test DPoP/mTLS-bound token proofs where used.
- [ ] Test the real Spring Security filter chain, not just mock principals.
- [ ] Test outward 401/403/503 error statuses matching the real API contract.
- [ ] Test zero credential leakage in logs/traces/cache keys.
- [ ] Test AS recovery without triggering traffic stampedes.

## 22. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "AS down means all access tokens are revoked." | AS down means the RS **has no new evidence**, not that the AS returned `active:false`. |
| "AS down means previously valid tokens stay active for sure." | Tokens may have expired or just been revoked. |
| "Fail closed must always return 401 `invalid_token`." | Fail closed means **denying access**; dependency unavailable may call for HTTP 503 per contract. |
| "If AS returns HTTP 401, the user must log in again." | The AS may be rejecting the **RS introspection caller secret**, proving nothing about user token inactivity. |
| "HTTP 200 from introspection means the token is valid." | You must inspect Boolean `active`, which can be false. |
| "`Active=true` permits every API trusting the same AS." | Each RS must verify audience, scope, and token profile. |
| "Scope `orders:read` suffices to view any order." | Subject/tenant/object authorization still applies. |
| "AS down, temporary `permitAll` is resilience." | That is a security bypass, not safe resilience. |
| "Open circuit breaker means skip token validation." | Breakers cut remote calls; **they create no token evidence**. |
| "`Active:false` should count toward the breaker error rate." | It is a valid AS response; counting it as an error lets token guessing cause DoS. |
| "More retries mean higher chance of success." | Excessive retries trigger **retry storms**, overloading AS and RS. |
| "Retry AS caller HTTP 401 with the same secret repeatedly." | Fix registration/credentials; retrying the same secret rarely helps. |
| "On HTTP 429, retry immediately." | Rate limiting requires honoring backoff/deadlines/`Retry-After` appropriately. |
| "3-second per-attempt timeout works fine with an 800 ms API deadline." | You need an **overall deadline** fitting the total budget. |
| "Long `active` caching eliminates outage impact completely." | Long caches widen **revocation lag**, and must reject past `exp`. |
| "Keep using expired caches when the AS is down for convenience." | Stale-if-error can admit revoked/expired tokens; unsafe by default. |
| "Cache keys only need the token string." | Requires issuer, RS caller, tenant, and policy context to prevent metadata confusion. |
| "Raw opaque tokens are unreadable so log them freely." | They remain **Bearer credentials**; if leaked, attackers replay them. |
| "Caching `active:false` from HTTP 503 is valid." | 503 is not an RFC 7662 response confirming inactive. |
| "AS `/health` 200 proves introspection is healthy." | Token store, caller auth, schema, readiness, and revocation can fail independently. |
| "Any backup AS instance returning HTTP 200 is safe." | Replicas may be stale, temporarily breaking revocation. |
| "Can probe issuer B with tokens if issuer A is down." | Cross-issuer probing leaks tokens and breaks trust boundaries. |
| "As long as it uses HTTPS, any failover URL is safe." | TLS authenticates the chosen host, yet that host must still be **configured as trusted**. |
| "JWTs are always safer than opaque tokens during AS downtime." | Offline JWT validation cuts dependencies yet carries distinct revocation/key-rotation/security trade-offs. |
| "DPoP/mTLS only needs introspection `active:true`." | The RS must verify the actual sender proof/key binding. |
| "Read-only GETs can open during AS downtime." | GETs still return PII/sensitive data and still require authorization. |
| "Clients should always refresh tokens when RS returns 401." | Separate `invalid_token`, missing credentials, wrong audience, and dependency errors. |
| "MockMvc `opaqueToken()` tests AS HTTP timeouts." | That helper injects an `Authentication` without calling real introspection. |
| "Throwing `RuntimeException` automatically produces HTTP 503." | Exception translation per Spring Security version must be implemented and tested. |
| "Just raising HTTP pool sizes solves AS downtime." | Bigger pools can amplify load; bounded concurrency/breakers are needed. |
| "When AS fails, skip object authorization because the active token is cached." | Cached metadata does not replace current domain permissions. |
| "Rotating the AS caller secret revokes all Client access tokens." | Token lifecycles and introspection caller credentials are separate. |
| "Revocation is instantaneous once the AS DB updates." | AS replicas, RS/gateway caches, and in-flight requests create propagation lag. |
| "API 200 volume is a sufficient metric for resilience." | Measure availability **alongside** accurate authorization and revocation SLOs. |

## 23. Self-Check Questions

1. Why do opaque access tokens often make a Resource Server depend on the Authorization Server along the request path?
2. How does `active:false` from the AS differ from a timeout or HTTP 503 from the AS?
3. Why must AS downtime never be treated as proof that tokens are revoked?
4. What is fail closed? Why doesn't fail closed necessarily mean HTTP 401 `invalid_token`?
5. Under what conditions may an RS with an unexpired positive cache continue serving during AS downtime?
6. On a cache miss when the AS is unavailable with no other evidence, what must the RS do?
7. Why must caches not extend past TTL or `exp` by default?
8. Give an example of revocation lag when the AS revokes after 5 seconds while the RS caches active for 30 seconds.
9. Why must cache keys distinguish issuer, RS caller, and tenant?
10. Which results should negative caching store, and which error classes must it avoid storing?
11. Where can an AS HTTP 401 for the introspection caller originate? Does it prove the user token is inactive?
12. Classify AS HTTP 429, 500, TLS failure, and malformed JSON.
13. Why are connect/read/overall deadlines needed instead of a single timeout?
14. If the API deadline is 800 ms yet three introspection attempts have 3-second read timeouts, what is the risk?
15. Why are retries inappropriate for `active:false`, wrong audience, and `insufficient_scope`?
16. What failure modes do exponential backoff and jitter mitigate?
17. Why can gateway + RS + HTTP client all retrying cause load amplification?
18. What states does a circuit breaker have, and what does it do in each?
19. Why must a breaker never count valid inactive tokens as AS failures?
20. How does a bulkhead's responsibility differ from a circuit breaker's?
21. What are the benefits and context risks of single-flight/coalescing for the same opaque token?
22. Once the AS recovers, why use half-open probes and gradual traffic recovery?
23. Why doesn't `/health` HTTP 200 prove AS introspection is healthy?
24. What can happen if the AS fails over to a replica that has not received a revocation event?
25. Can an issuer A opaque token be tested at issuer B when A is down? Why or why not?
26. How do you protect introspection URIs against SSRF/credential exfiltration?
27. How do HTTP 401 `invalid_token`, 403 `insufficient_scope`, and 503 dependency unavailable differ?
28. When the AS is down, what strategy should Clients use regarding token refreshes vs. API retries?
29. Why do mutation retries need idempotency keys even when the OAuth token is valid?
30. Why do read-only GETs containing PII still need authorization when the AS is down?
31. At which step of a Bearer request does Spring Security Resource Server invoke `OpaqueTokenIntrospector`?
32. When a custom introspector throws a dependency exception, how do you ensure HTTP 503 per the API contract?
33. Which mistakes can let `permitAll`/HTTP Basic bypass a Bearer-only route?
34. What does MockMvc `opaqueToken()` prove, and what does it **not** prove?
35. Which status/schema/timeout scenarios should an AS stub integration test cover?
36. Design a test confirming the breaker does not open when the AS returns `active:false` repeatedly.
37. Design a test where a cache expires mid-AS-outage to prove fail-closed behavior.
38. When an mTLS/DPoP-bound token gets `active:true`, what else must the RS check?
39. Which metrics distinguish AS caller auth errors from inactive user tokens?
40. Why never log raw tokens, RS Basic caller secrets, or full introspection responses?
41. When RS pods in one region get AS HTTP 401 while another region does not, what should you investigate first?
42. Sketch a timeline handling an AS outage lasting longer than the positive cache TTL.
43. How do you measure revocation propagation lag across AS replicas, gateways, and RS caches?
44. Why is boosting API 200s by skipping token validation a vulnerability rather than resilience?
45. Build a security SLO covering availability, latency, revoke freshness, and fail-closed conformance.
46. List required response steps upon discovering the RS sent access tokens and caller credentials to an untrusted introspection host.
47. When the AS token store disconnects while the web tier stays up, how should health checks distinguish them?
48. Design a multi-AZ AS HA strategy preserving issuer, caller authentication, and revocation consistency.
49. How do you curb Client refresh storms before the RS dependency recovers?
50. Write acceptance criteria for an opaque-token API covering: unexpired cache hit, cache miss on AS down, wrong audience, insufficient scope, AS caller 401, and AS recovery.

**Key takeaway:** When the **Authorization Server is down**, a Resource Server using **opaque access tokens** usually **cannot verify fresh state** via RFC 7662 introspection. **AS outage ≠ `active:false` ≠ `active:true`**. The system must **fail closed** when trustworthy evidence is lacking, while classifying errors accurately to prevent 401/refresh storms. Verified **positive caches within TTL and not exceeding `exp`** may be used within issuer, RS caller, audience, scope, sender-proof, and object/tenant constraints; **never accept stale caches indefinitely**. Resilient design needs **bounded timeouts/deadlines, retries/backoff/jitter, circuit breakers, bulkheads, AS HA/consistency, monitoring, and revocation SLOs**. Never lower TLS standards, never forward tokens to unfamiliar ASes, and never turn on `permitAll` when dependencies fail.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
