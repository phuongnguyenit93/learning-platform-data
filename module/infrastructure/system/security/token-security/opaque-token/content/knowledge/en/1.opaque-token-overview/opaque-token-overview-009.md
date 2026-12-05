# Limitations of Opaque Tokens

> **Lesson scope:** Chapter **Opaque Token Overview** in module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The module focuses on opaque access token mechanisms in OAuth 2.0, differences from JWT, introspection at the Resource Server, scope, audience, expiration, revocation, caching, and fault tolerance. This lesson dives into **the limitations and costs that must be accepted when choosing opaque tokens**, along with how to control them in real systems.

## 1. What Do Opaque Tokens Solve, and Where Do the Limitations Begin?

An **opaque access token** is a value whose internal structure the recipient must not rely on to self-infer identity, permissions, or expiration time. An illustrative value like **R7Pq9...** only has meaning after being confirmed by the token-issuing system. It can be a random string or a proprietary format of the Authorization Server (AS); the *opaque* property lies in the usage contract: **the Resource Server (RS) treats the token as data it cannot self-interpret**.

In OAuth 2.0, the Client sends an access token when calling an API. The RS needs to know whether the token is still valid and permitted for the requested API, operation, and resource object. With the common opaque token architecture, the RS calls the AS's **token introspection endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), or queries a trusted state store controlled by the system. Introspection usually returns the **active** field along with metadata such as **scope**, **aud**, **sub**, **client_id**, **iss**, **exp**; beyond **active**, these fields are not all required to be present under RFC 7662.

For example, an introspection response might be:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

The information above is only valuable when coming from a **trusted AS or verification component**, over a protected connection, for the exact token and permitted lookup context. The RS must also apply its own policy: is the audience suitable for this API, is the scope sufficient for the action, does the user have permission on the specific record?

**Core limitation:** the flexibility of opaque tokens in revocation and centralized governance usually trades off against server-side state queries, operational overhead, and explicit decisions when verification connectivity fails. Opaque tokens are **not automatically** safer than all JWTs, nor do they automatically guarantee that revocation takes effect immediately.

## 2. Major Limitations and Impacts

| Limitation | Direct consequence | Control measure |
|---|---|---|
| Cannot self-validate solely from token string | RS depends on introspection, API Gateway, or a trusted state store | Design a resilient verification path, authenticate RS during introspection |
| Network latency on request processing path | Every cache miss can increase API response time | Bounded caching, connection reuse, budgeted timeouts |
| Dependency on verification service availability | AS or network failures may force the API to reject requests | AS HA, load limiting, circuit breakers, fail-closed rules |
| Cache can hold stale state | Revoked tokens remain accepted within the cache window | Risk-based short TTLs, invalidation if available, measure revocation lag |
| Metadata and permissions must be returned/looked up | Knowing only **active = true** is insufficient to grant access | Check audience, scope, and resource permissions; reject when required data is missing |
| Centralization point for infrastructure and secrets | Introspection misconfiguration can impact numerous APIs | Endpoint authorization, secret rotation, HA, monitoring |
| Opaque does not prevent bearer token theft | Anyone holding a valid token can replay it within its lifetime | TLS, token protection, scope restriction, consider sender-constrained tokens |
| Hard to inspect token value and origin directly | Debugging, testing, and incident analysis must rely on AS tools | Filtered metadata logs, safe traces, verification status metrics |

These points depend on system scale and goals. An internal API may verify tokens via a local data store; that model does not mandate sending HTTP introspection on every request, yet still must solve state synchronization, store access authorization, and verification failures.

## 3. Dependency on Introspection and Processing Latency

### 3.1. No Data for the RS to Self-Check Offline

A properly signed JWT access token can allow the RS to check signature, issuer, audience, expiry, and claims locally if it holds the required keys and policies. Conversely, with an opaque token, looking at the token string cannot verify those attributes. The RS needs an information source outside the token string.

Example: the **orders-api** service receives a token from a web app. If the token has been revoked, the opaque string itself at the API remains identical to before revocation. Only state data from the AS or a trusted store can reflect the change.

This limits architectures requiring **completely offline verification**, such as systems running in network zones frequently disconnected from the AS. If an architecture mandates offline validation, another format and mechanism must be evaluated, or a trusted state store synchronized to that zone—along with synchronization limits—must be accepted.

### 3.2. Introspection Becomes a Step on the API Response Path

On a cache miss, the API must perform an extra I/O round trip. Total response time is then affected by connection establishment or reuse time, network latency, AS-side queuing, and introspection processing time.

Suppose **orders-api** receives 1,000 requests/second:

- **No cache:** can generate nearly 1,000 introspections/second if every request requires HTTP verification.
- **20-second cache; 200 token/context pairs used evenly:** in steady state, checks may drop to roughly 200 / 20 = **10 calls/second**, if tokens are reused continuously.
- **1,000 distinct new tokens every second:** caching barely reduces initial checks. If many entries expire simultaneously, there is also a risk of load spikes.

These numbers are only an illustrative model, **not a performance guarantee**. Token repetition rate, tenant, audience, cache key design, lifetime, and request distribution determine real effectiveness.

During design, estimate **introspection QPS**, p95/p99 latency, cache miss rate, and AS overload cost. If introspection has 40 ms latency, a cache miss can noticeably lengthen the request processing path; the impact on systems requiring low p99 is usually greater than the impact on average speed.

### 3.3. Risk of Centralized Bottlenecks

Multiple RSs calling one AS simultaneously can create pressure on the same endpoint. An outage or overload at the AS can cascade to other APIs even when their business logic remains healthy.

Typical measures include high-availability AS deployment, load distribution for introspection, connection pooling, explicit timeouts, rate limiting, appropriate quota allocation, and separately monitoring **verification errors** versus **business errors**. Cache duration should not be extended indefinitely to mask bottlenecks, as doing so increases how long revoked tokens remain accepted.

## 4. Fault Tolerance: What If the AS Is Slow or Disconnected?

The difference between an **invalid token** and **unable to verify token** is crucial:

- **Invalid token:** AS returns **active = false**, or verified data shows the token is expired, has the wrong audience, or lacks permissions.
- **Unable to verify:** introspection timeout, connection loss, 5xx error, TLS error, or broken endpoint auth configuration. There is not yet proof of whether the token is valid.

For systems protecting data, the safe default handling is **fail closed**: when unable to verify and no policy-valid cached result exists, the RS denies access. The API may return **503 Service Unavailable** or an appropriate infrastructure error code when the verification system is temporarily unavailable; do not turn every AS error into **401 Unauthorized** as that misleads callers into thinking the token is wrong.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server

    C->>R: GET /orders (Bearer opaque token)
    R->>K: Tra cứu trạng thái theo token và ngữ cảnh
    alt Cache hit, entry còn hợp lệ
        K-->>R: Metadata đã xác minh
    else Cache miss hoặc entry hết hạn
        R->>A: POST /introspect (RS xác thực với AS)
        alt AS trả phản hồi hợp lệ
            A-->>R: active và metadata
            R->>K: Cache có TTL theo chính sách
        else Timeout / lỗi hạ tầng
            A--xR: Không có kết quả đáng tin cậy
            R-->>C: 503 / lỗi tạm thời (fail closed)
        end
    end
    opt Có metadata hợp lệ
        R->>R: Kiểm tra active, exp, aud, scope, quyền dữ liệu
        R-->>C: 200 hoặc 401/403 theo kết quả
    end
~~~

**Do not use fail open** in the manner of “if the AS errors, let all requests through”, because attackers using forged, expired, or revoked tokens can exploit the exact moment verification is disrupted. If business architecture has an exception to use stale state, that must be an explicit risk decision: limiting operation types, maximum grace duration, alerting conditions, and approving authority. For sensitive operations like money transfers or permission changes, prioritize rejecting when valid verification evidence is absent.

Configure timeouts lower than the API's response time budget, bounded retries with backoff where appropriate, circuit breakers to avoid piling load, and mechanisms preventing multiple concurrent requests from re-introspecting **the same cache key** (single-flight). Unbounded retries can overload a weakened AS further.

## 5. Token Revocation and the Caching Paradox

### 5.1. “Revocable” Does Not Mean “Blocked Instantly”

Opaque tokens are often chosen when wanting the AS to change token state or revoke before **exp**. However, if the RS has cached **active = true**, the RS may continue accepting the stale result without knowing the AS just revoked it.

Example:

| Time | Event | State at RS |
|---|---|---|
| 12:00:00 | Introspection returns **active = true**; RS caches 30 seconds | Cache valid until 12:00:30 |
| 12:00:03 | User logs out; AS revokes token | RS cache still holds pre-revocation record |
| 12:00:10 | Token holder sends request | RS may accept if relying solely on unexpired cache |
| 12:00:30 | Cache expires; next check returns **active = false** | RS rejects |

In the example, the post-revocation acceptance window is roughly **27 seconds**. In practice, there can also be update lag across AS nodes, multi-tier caches, and clock skew. Therefore, a requirement to “revoke within at most 5 seconds” must be measured and verified **end-to-end**, and cannot be inferred solely from using opaque tokens.

### 5.2. Setting TTL According to Risk Budget

A pragmatic rule for positive caching (**active = true**) is:

~~~text
effective_TTL = min(
    TTL_tối_đa_theo_chính_sách,
    thời_gian_còn_lại_đến_exp_nếu_có
)
~~~

Account for clock skew and never cache past **exp**. If the response lacks **exp**, use a short TTL and explicit policy, never assuming the token lives indefinitely. The **exp** field in RFC 7662 is optional, so the RS must determine which data is mandatory for its access control policy.

- **Low-risk tasks:** can use short TTLs up to a few dozen seconds if that revocation delay is acceptable.
- **Very sensitive tasks:** may require fresh verification or near-zero TTL, while accepting increased load and AS dependency.
- **Need fast revocation:** consider proactive cache deletion upon revocation, but must prove reliable delivery; if events are lost, the system still needs TTL as a fallback bound.

**Negative caching** for **active = false** can reduce repeated queries for invalid tokens, yet also needs short TTLs, cache abuse protection, and must not let old false states affect newly issued tokens that collide in a weakly designed system. Do not store raw bearer token strings in readable cache keys or logs.

### 5.3. Correctness of the Cache Key

Cache keys must distinguish both the token and the verification context. An illustrative design might combine an **HMAC of the token with an internal key**, trusted AS/issuer ID, requesting RS or audience, policy version, and tenant if applicable. Do not use a token prefix or the first few characters as a key: this risks collisions, data leaks, and returning wrong permissions.

**Verified introspection results** can be cached, followed by **checking authorization policy for each request**. Never mistakenly cache the decision “allowed to read order 123” and apply it to order 456. Across multiple RSs or tenants, prove that an introspection response is never reused beyond the scope permitted by the AS.

## 6. Missing or Misaligned Context Metadata: active Is Not Enough to Grant Access

**active = true** only indicates that the AS confirms the token is active per AS logic and the introspection context. It does not prove the Client is allowed to perform every action on every API.

Consider a verified token having:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Some correct conclusions:

1. **GET /orders** may be allowed when API policy requires **orders:read**, the token is unexpired, audience matches, and the caller has permission to read those specific orders.
2. **POST /orders** must be denied if **orders:write** is required while the token only carries **orders:read**.
3. **GET /payments** must not use this token if **payments-api** is not in the permitted audience, even with **active = true**.
4. Even with **orders:read**, **user-42** must not be allowed to read someone else's order if resource-level permissions forbid it.

**Scope** usually represents the types of operations granted to the token; **audience** represents where the token is intended to be accepted; **per-record permissions** usually still need business policies (RBAC/ABAC, ownership, tenant isolation). These check layers complement each other.

Per RFC 7662, many metadata fields such as **scope**, **aud**, **iss**, and **exp** are optional. If the system requires audience but the introspection endpoint does not provide **aud**, the RS needs another trusted binding, such as a protected endpoint configured by the AS to only return active status for tokens issued to that exact RS. Without that guarantee, **audience checking must not be bypassed by default**. Similarly, missing scope must not be interpreted as “all permissions”.

It is also necessary to specify **which AS is trusted**. Do not send arbitrary tokens to an introspection URL specified by the Client, or trust an unauthenticated response simply because the JSON contains **active = true**.

## 7. Opaque Does Not Solve Every Security Risk

### 7.1. Stolen Tokens Can Still Be Replayed

Most default access tokens in OAuth 2.0 are **bearer tokens**: whoever holds a valid token value can use it within the granted scope. Opaque tokens help hide metadata content from anyone inspecting the string, yet **do not prevent replay** when a token leaks via logs, browsers, compromised devices, or unprotected transport.

Measures to consider:

- Use HTTPS/TLS for Client–RS and RS–AS paths; do not place bearer tokens in URLs or logs.
- Issue narrow scopes and audiences, appropriate lifetimes, protect tokens on the Client, and revoke on incidents.
- For high replay risk, consider **sender-constrained access tokens**, such as **mTLS** per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) or **DPoP** per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449). The RS must verify the corresponding binding proof; merely introspecting the token is insufficient.

### 7.2. “Unreadable” Does Not Mean “Unpredictable”

Opaque tokens must still be generated by a suitable cryptographic random source or a design with equivalent forgery resistance. Sequential tokens, system timestamps, or predictable identifiers can be brute-forced even if users cannot read and understand the content. For random reference tokens, **at least around 128 bits of unpredictable entropy** is usually a reasonable design baseline; systems with higher requirements can use 256 bits and apply rate limiting against guessing.

When the AS must store tokens for lookup, protect the store, manage lifecycles, and avoid exposing raw values unnecessarily. Depending on design, the AS may store a **hash/HMAC or brute-force-resistant derived identifier** instead of storing plaintext tokens. Do not assume all opaque implementations store data identically: some systems use reference tokens, while others use encrypted formats or proprietary management.

### 7.3. Introspection Creates Additional Attack Surface and Sensitive Data

The introspection endpoint must control **who may query**, **which tokens may be queried**, and **what metadata may be viewed**. If the endpoint is left public or returns excessive fields, attackers can probe tokens in bulk and harvest subjects, clients, or scopes.

Authenticate and authorize the RS when calling introspection using AS-supported mechanisms (e.g., client authentication or mTLS), restrict response data, rate-limit, log endpoint access events, and encrypt transport. Protect RS secrets and have a rotation plan if exposed. Do not write full responses containing user identities into general logs.

## 8. Operating at Large Scale and Across Multiple Regions

Opaque tokens usually require more coordinated components than local JWT verification:

- **AS and state data:** fault-tolerant deployment, load control, replication or sharding if needed, and ensuring consistency suited to revocation requirements.
- **RS and API Gateway:** manage introspection credentials, error status mapping, concurrent connection limits, timeouts, retries, and scope-isolated caches.
- **Monitoring:** track introspection QPS, cache hit/miss, p95/p99, timeouts, 4xx/5xx errors, inactive token counts, cross-context rejection rates, and actual revocation times.
- **Multi-region deployment:** cross-region RS–AS connections can raise latency; replicating data or placing endpoints near RSs lowers latency but introduces cross-region sync and revocation challenges.
- **Troubleshooting capability:** since opaque tokens have no directly readable claims, operations teams need protected lookup tools, trace IDs, issuance/revocation audit events, and verification mechanisms without printing raw tokens.

A 99.9% available AS does not automatically allow dependent APIs to achieve higher availability targets. Measure the failure probability of the entire verification path, accounting for cache, network, secrets, DNS, TLS, and shared cross-region failures.

## 9. Illustrating Verification and Error Handling

Architectural illustration example: the RS receives **GET /orders**, requiring audience **orders-api** and scope **orders:read**. The pseudocode below shows conditions to check; function names are conventions, not an off-the-shelf OAuth library.

~~~python
def authorize_get_orders(bearer_token, now):
    if not bearer_token:
        return deny(401, "missing_token")

    # Cache key phải bao gồm ngữ cảnh; token không được ghi vào log.
    key = cache_key_hmac(
        bearer_token, issuer="trusted-as",
        audience="orders-api", policy_version="v1"
    )
    info = introspection_cache.get_valid(key, now)

    if info is None:
        try:
            info = trusted_as.introspect(
                bearer_token,
                timeout_ms=200,
                authenticate_resource_server=True
            )
        except (Timeout, TransportError, ServerError):
            return deny(503, "token_validation_unavailable")

        if not valid_introspection_response(info):
            return deny(503, "invalid_introspection_response")

        introspection_cache.put(
            key, info,
            ttl_seconds=bounded_ttl(info.get("exp"), now, policy_max=20)
        )

    if info.get("active") is not True:
        return deny(401, "invalid_token")

    # Chính sách này bắt buộc AS phải trả aud và exp.
    if info.get("exp") is None or info["exp"] <= now:
        return deny(401, "expired_or_unverifiable_token")

    if "orders-api" not in normalize_aud(info.get("aud")):
        return deny(401, "invalid_audience")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return deny(403, "insufficient_scope")

    # Quyền đọc từng đơn hàng còn được kiểm tra ở tầng nghiệp vụ.
    return allow(subject=info.get("sub"))
~~~

Note: **200 ms** and **20 seconds** are only examples, and must be set per the system's SLO and revocation requirements. The pseudocode intentionally requires **exp** to illustrate a strict policy; RFC 7662 does not mandate that introspection responses always contain **exp**. If the AS does not emit this field, the design team must define an equivalent verification condition and permitted TTL instead of using the code above verbatim.

Separate verifying **that a token is valid for the RS** from verifying **that a user is permitted to access a specific resource**. For example, **GET /orders/123** must check the owner or tenant of order 123 after token verification steps.

| Situation | Expected behavior |
|---|---|
| Missing token, expired token, **active = false** | **401**, with appropriate **WWW-Authenticate: Bearer** info |
| Active token but wrong audience | Reject using token for this API, usually **401 invalid_token** |
| Active token, right audience, but missing required scope | **403 insufficient_scope** |
| Active token, right scope, but user lacks permission on data | Reject per resource policy, usually **403** or **404** to avoid leaking existence |
| AS timeout/5xx, no valid cache | **503** or equivalent infrastructure error, do not grant access |
| Cache holds unexpired active record while AS already revoked | May still pass until TTL expires; must be factored into revocation targets |

Behaviors for Bearer tokens and error codes can be referenced against [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750). If the API must always return consistent 401/403 codes, test the API Gateway, middleware, and RS together to prevent one layer from altering error semantics.

## 10. Comparing Limitations with JWT Access Tokens

| Criterion | Opaque access token, usually verified by introspection | Signed JWT access token, RS self-verifies |
|---|---|---|
| Validity verification | Needs AS, state store, or trusted cache | Can verify signature/claims locally if keys and metadata suffice |
| Per-request latency | Extra I/O on cache miss | Usually lower if no auxiliary service call is needed |
| Revocation before expiration | AS can change state centrally; caching delays awareness | Self-verified tokens usually stay valid until **exp**, unless blocklists or state checks are added |
| Content exposed in Client/logs | Does not expose claims by default through the opaque string | Signed but unencrypted JWT payloads are readable; avoid embedding secrets |
| Primary complexity | Introspection infrastructure, high availability, caching, RS secrets | Signing key management, issuer/audience/algorithm validation, key lifecycle, token size |
| Suitability for offline verification | Limited without a trusted local state store | More favorable when keys and verification policies exist locally |
| Resistance to bearer token theft | Does not solve by itself | Does not solve by itself |

JWTs can also be combined with state lookups; opaque tokens can also be used with sender-constrained tokens. **Token format does not determine the entire security level.** The real difference lies in the source of truth for token state, how permissions are distributed, and the latency/availability budget the architecture can tolerate.

## 11. When Do Limitations Become Reasons to Change Design?

**Opaque tokens are usually reasonable** when centralized token governance, revocability, hiding claims from Clients in token content, and RS access to trusted verification infrastructure within acceptable latency are needed.

Consider another architecture or adding components if:

1. **The RS must operate offline for extended periods:** synchronous introspection cannot be relied upon every time caches expire.
2. **Extreme load with low token reuse:** caching does not help significantly, and introspection cost can dominate throughput.
3. **Very high availability requirements while the AS cannot match that level:** verification failures will disrupt business operations.
4. **Revocation must take effect near-instantaneously:** state synchronization and appropriate cache eviction must be designed, accompanied by actual blocking-time measurements.
5. **Multiple tenants or RSs have differing trust boundaries:** sufficiently clear audience, issuer, context bindings, and isolation policies must exist; avoid sharing caches or metadata across improper scopes.

In those cases, options include improving introspection/AS, bringing verification gateways closer to the RS, using short-lived signed JWTs for routes needing offline capability, or combining mechanisms per API type. Each option introduces a new trade-off, especially among **revocation capability**, **latency**, and **dependency on central state**.

## 12. Pre-Production Checklist

- [ ] Only trust statically configured ASs/issuers; RS is authenticated and authorized at the introspection endpoint.
- [ ] Verify audience, scope, expiration, and business permissions per request; do not grant access solely based on **active = true**.
- [ ] Design cache keys by token **and context**, never storing/logging bearer token values in readable form.
- [ ] Define maximum TTL based on risk; never cache past **exp**; verify actual revocation lag.
- [ ] Have timeouts, bounded retries, circuit breakers, cache-miss stampede protection, and introspection QPS controls.
- [ ] Have fail-closed rules for verification failures, clear 401/403/503 error mapping, and AS outage runbooks.
- [ ] Protect tokens and endpoints with TLS, secret controls, rate limiting, and response data minimization.
- [ ] Monitor p95/p99 introspection, cache hit/miss, infrastructure errors, and propagation delay on revocation.
- [ ] Test wrong-audience tokens, missing scope, revoked-but-cached, AS timeouts, and cross-tenant access.
- [ ] Assess replay risk; add mTLS/DPoP if binding tokens to Clients is required.

## Combined Scenario

An e-commerce system uses opaque tokens for **orders-api** and **payments-api**. Both verify through the same AS; each API caches introspection for 60 seconds. When an account is locked, the AS sets the token inactive immediately, yet payments-api can still use stale cached results to process several requests.

The design flaw to identify is not “AS does not support revocation” but **a revocation budget mismatched with the RS's TTL**. The design team needs to measure from account lock time to the first blocked request; set different TTLs for order reading versus payments; evaluate guaranteed invalidation; assess introspection load increases; and simultaneously check audience so tokens meant for orders-api cannot be used at payments-api. If payments-api can no longer verify and the cache expires, it must reject per fault-tolerance policy instead of allowing by default.

**Takeaway message:** opaque tokens offer advantages because the RS relies on AS-controlled state. The price is verification infrastructure, latency, availability, and visibility of the latest state. Secure design must treat **introspection, audience/scope, TTL, revocation, and fail-closed** as a unified chain of decisions, rather than merely choosing an access token format.

### Standard Documents for Reference

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, **active** field, metadata, and endpoint access permissions.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token usage and HTTP authentication/authorization errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation mechanism at the AS; does not replace cache state challenges at the RS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): constraining access token usage scope by resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): options for reducing bearer token replay risk.
