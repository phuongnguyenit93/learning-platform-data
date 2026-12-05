# Introspection Limits

**Token introspection** is a mechanism allowing a Resource Server (RS) to ask an Authorization Server (AS) about the **current status and certain attributes of a token**, typically via an endpoint per **RFC 7662**. With an **opaque access token** — a value the RS cannot self-interpret into trusted claims — introspection is often the primary link to learn whether the token is active, which client it was issued to, and what scope and audience it carries.

However, **introspection is not a complete solution for API authentication and authorization**. An `{"active": true}` response does not by itself prove the caller is allowed to perform a specific action. A cached response may fail to reflect that the token was just revoked. A failing introspection endpoint can prevent multiple RSs from verifying tokens. Even valid introspection does not automatically prevent replay of a stolen bearer token.

This lesson belongs to the **Token introspection** chapter, with topic **Introspection limits**, in module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The goal is to accurately understand the limits regarding **meaning of `active`, metadata, scope/audience, revocation, caching, latency, availability, security, consistency, and business permissions** to design secure OAuth 2.0 systems.

> **Principle:** Introspection provides **evidence about token status from a trusted source at a specific point in time**. The decision whether to allow the **current request** still belongs to the Resource Server and the system's access policy.

## 1. First limit: introspection returns status, not business decisions

An illustrative introspection answer:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

The core message of `active: true` is that the AS **considers the token active in the context the AS evaluates**. It does **not** mean:

- The token can be used at **every API** of the organization.
- The token can perform **every HTTP method**.
- The user can view **every order** just for having `orders:read`.
- The token is bound to the **exact person sending the request**, if it is a bearer token.
- Business permissions were synchronized instantaneously from the RS's database.
- The token will definitely remain active at every moment after introspection returned its result.

Example: `user-123` has `orders:read` yet tries to access an order belonging to `user-999`. The RS must reject per ownership or ACL, despite `active: true`.

### Three decision layers of the Resource Server

```mermaid
flowchart TD
    A["Client gọi Orders API bằng access token"] --> B{"Token có được xác minh trong ngữ cảnh tin cậy?"}
    B -- "Không" --> X["Không cấp quyền"]
    B -- "Có" --> C{"Audience đúng và đủ scope?"}
    C -- "Không" --> Y["Từ chối sai audience/thiếu scope"]
    C -- "Có" --> D{"Principal được phép trên đơn hàng cụ thể?"}
    D -- "Không" --> Z["Từ chối theo ACL/ownership/tenant"]
    D -- "Có" --> E["Cho phép thao tác"]
```

| Layer | Required evidence | Mechanism |
|---|---|---|
| **Token status** | Token is active per AS | Introspection or equivalent verification |
| **API-level permissions** | Right audience and scope for endpoint | RS checks metadata from AS and API contract |
| **Object-level permissions** | Subject/client allowed on record, tenant, operation | RS or policy service holding business data |

Specifically, introspection **does not automatically replace** BOLA/IDOR checks, tenant policies, order-state checks, transaction-amount limits, or business authorization rules.

## 2. `active: true` does not guarantee sufficient metadata to grant access

Per RFC 7662, a response having boolean **`active`** is the required core field. Other fields such as `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat`, and `nbf` are **optional** metadata, disclosed by the AS according to token type, contract, and caller permissions.

Two ASs can both comply with RFC 7662 yet return different sets of data:

```json
{"active": true}
```

```json
{
  "active": true,
  "client_id": "reports-worker",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"],
  "exp": 1924992000
}
```

Both can be schema-valid introspection responses. Yet for an RS requiring `aud` and `scope` checks, the first response **lacks enough information to allow access** unless another reliably verified guarantee exists.

| Metadata | If missing or malformed | Safe behavior at RS |
|---|---|---|
| `active` | Missing or not boolean | Treat as protocol/verification error, do not grant access |
| `scope` | API needs scope yet lacks trusted info | Do not assume sufficient scope |
| `aud` | API needs audience binding yet lacks field or equivalent binding | Do not accept token merely because `active: true` |
| `sub` / `client_id` | Cannot construct trusted principal per grant type | Do not arbitrarily assign user/application |
| `iss` | Multi-issuer system has no way to identify issuing source | Do not use a result lacking trust-domain separation |
| `exp` | Cannot tell expiration time from metadata | Apply short cache policy or skip caching, never assume infinite |

**No loose type coercion.** For example `{"active":"true"}` or `{"active":1}` is not equivalent to `{"active":true}`. If the RS contract requires `aud` to be a single value or array of values, the parser must enforce proper types and match exactly against the configured audience set.

### Metadata disclosed according to caller permissions

The AS can restrict what information an RS is allowed to see. An RS serving Orders API might only be allowed to inspect tokens meant for Orders API; the AS can return `active: false` if a token falls outside that RS's introspection permissions, even though the token exists and is active in another system.

This creates an important limit: **`active: false` does not necessarily prove the token was revoked**. It may simply mean the token does not exist, has expired, or the caller is not permitted to know that token's status.

Do not design business logic to display to users a definitive message "token was revoked" based solely on a minimal `active: false` response.

## 3. Time limit: introspection is a status snapshot

An introspection result reflects **a decision at the moment it was checked**, under the conditions and data the AS held then. After that moment:

- The token may expire per `exp`.
- The subject or client may be disabled.
- The AS may receive a command to revoke the access token.
- Related policies or metadata may change.
- AS nodes in other regions may not have synchronized the new state yet.
- The RS may be using an introspection result stored in cache.

Therefore, **there is no guarantee of instant revocation from RFC 7662 alone**. To claim "revocation takes effect at the RS within at most N seconds", the system must account for state writes, replication, and caching.

### Revocation detection lag example

Suppose the RS caches `active: true` responses for **60 seconds**:

```text
10:00:00  RS introspect -> active: true; cache đến 10:01:00
10:00:12  AS đánh dấu token bị thu hồi
10:00:25  RS nhận request -> cache còn hạn -> có thể vẫn chấp nhận token
10:01:00  Cache hết hạn
10:01:01  RS introspect lại -> active: false -> từ chối
```

The window during which the RS can accept the revoked token in the example above is nearly **48 seconds**, assuming the AS updated state and there is no early invalidation. In practice, AS-side replication lag may also apply.

**Do not equate the milestones:**

| Milestone | Meaning | Responsible party |
|---|---|---|
| `t_revoke_requested` | Token revocation is requested | Client/user/admin |
| `t_revoke_committed` | AS writes revoked state to authoritative data source | AS and token store |
| `t_revoke_visible` | Introspection endpoint called by RS sees the new state | AS and sync mechanism |
| `t_rs_rejects` | RS no longer accepts token on subsequent requests | RS, cache/invalidation, and AS |

A qualitative formula to estimate the upper bound without invalidation is:

```text
do_tre_phat_hien_thu_hoi
    ~ do_tre_ghi_va_dong_bo_trang_thai_AS
    + thoi_gian_cache_duong_con_lai_tai_RS
    + do_tre_kiem_tra_lai
```

This is a mental model, not an absolute mathematical guarantee; one must also account for race conditions, lost events, and all RS instances. **A 10-second TTL does not guarantee system-wide revocation in 10 seconds if the AS syncs slowly or the RS uses stale data longer.**

### Difference from `exp`

`exp` is the token expiration deadline, typically returned as a Unix timestamp in seconds. A token can still be `active: true` before `exp` yet be revoked early. Conversely, if a token has expired, the RS must not keep a positive cached response past the known `exp`, even if the nominal cache TTL has not elapsed.

When a system requires very short revocation bounds, consider **more frequent introspection**, low TTLs, reliable invalidation events, or re-checking on sensitive operations. Every choice impacts performance and availability.

## 4. Caching reduces latency but weakens "real-time" freshness

Without caching, every request at the RS can trigger a call to the AS. At high traffic, this is a significant cost. With caching, the RS contacts the AS less often yet relies on older state.

| Policy | Benefit | Limit |
|---|---|---|
| Introspect every request | Sees new state frequently | Depends on AS and network, increases cost/latency |
| Cache `active: true` 5–15 seconds | Greatly cuts repeated lookups for hot tokens | May accept revoked tokens during remaining TTL |
| Cache `active: true` several minutes | High cache hit rate | Hard to meet fast revocation targets |
| Event invalidation + cache TTL | Reduces stale-state window if events are reliable | Must handle lost events, lag, races, and multiple regions |
| Serve stale past TTL when AS fails | Improves serving availability for some requests | Increases risk of accepting invalid tokens; needs special policy |

A rule when a trusted `exp` is known:

```text
remaining_lifetime = exp - current_unix_time
positive_cache_ttl =
    max(0, min(policy_max_ttl, remaining_lifetime - allowed_time_margin))
```

`allowed_time_margin` illustrates a design time buffer, not a standard value. If `exp` is not returned, the RS must rely on the validity-limit contract or set a conservative TTL. **Never cache positively forever** just because a token does not publish an expiration time.

### Two types of cache that must not be merged

- **Introspection cache** stores token status and AS-provided metadata.
- **Authorization/ACL cache** stores permissions on business records, e.g., permission to view `order-42`.

A user can be removed from a staff group while the token remains `active: true` and `scope` is unchanged. Business permission changes must be reflected per the data system's policy, independent of token status caching.

### Cache keys and trust context

If the cache key is merely the bearer token string and is shared across multiple ASs/tenants/RSs, the system risks **accepting metadata from the wrong trust domain**. Consider keying by a secure fingerprint of the token **plus AS/issuer, tenant, RS caller, and any context affecting outcomes**. An AS may return differently depending on who introspects.

Do not put raw tokens into metric labels or logs to "track cache hits"; use a fingerprint/HMAC with proper access control when correlation is truly needed.

**Respect the AS's caching policy.** If the response carries HTTP cache directives, the RS must handle them per rules and agreed contracts; never ignore `Cache-Control: no-store` just to prolong response reuse.

## 5. Limits of latency, throughput, and operational cost

Introspection is typically a **remote procedure call** requiring TLS, RS authentication, and AS-side processing, which can include querying a token store or state service. Even if a token is only a few dozen characters, checking it can cost more than parsing a JWT access token at the RS.

Latency components:

```text
T_token_verification
  = T_cache_lookup
  + (cache_miss ? (T_network + T_AS_auth + T_token_store + T_AS_response) : 0)
```

This is an approximate model; in practice there are also contention, queueing, connection setup, DNS, TLS handshakes, circuit breakers, retries, cache stampedes, and potential multi-dependency calls.

### Sizing example

Suppose a system handles **20,000 requests/second** requiring access tokens:

| RS cache hit | Cache miss | Introspections/second (simple estimate) |
|---:|---:|---:|
| 0% | 100% | 20,000 |
| 80% | 20% | 4,000 |
| 95% | 5% | 1,000 |
| 99% | 1% | 200 |

Formula:

```text
introspection_rps
  ≈ protected_api_rps × (1 - introspection_cache_hit_ratio)
```

Numbers are **illustrative assumptions**, excluding retries, special inspection flows, or multi-RS effects. Very high cache hit rates reduce load, yet **revoked tokens are harder to detect early if TTL is long**. Systems must measure p95/p99 latency, RPS, error rates, and revocation detection windows together.

### Cache miss burst scenario

When a hot token's TTL expires, hundreds of concurrent requests can miss simultaneously, creating a **cache stampede** to introspection. Coalescing concurrent requests per token and context (single-flight), limiting concurrent introspections, timeouts, bounded retries, and connection pooling can be used.

**Never solve overload by automatically accepting unverified tokens.** If the AS cannot handle the load, tune infrastructure and SLA/TTL policies, or evaluate another verification model.

## 6. Availability limit: RS depends on AS

Opaque access tokens typically make the Resource Server **dependent on the introspection endpoint** upon cache misses. If the AS fails, the network partitions, or the RS cannot authenticate to the AS, the RS **has no fresh result** to verify tokens.

This directly affects requirements like "the API must work even while the Authorization Server is down".

```mermaid
flowchart TD
    A["RS nhận bearer token"] --> B{"Có cache introspection còn hạn?"}
    B -- Có --> C["Sử dụng metadata đã xác minh"]
    B -- Không --> D["Gọi AS introspection có timeout"]
    D --> E{"Kết quả?"}
    E -- "active: true" --> C
    E -- "active: false" --> F["Từ chối token"]
    E -- "Lỗi mạng/5xx/credential/schema" --> G["Không có bằng chứng hợp lệ mới"]
    G --> H["Fail closed; trả lỗi dịch vụ phù hợp"]
    C --> I["Kiểm tra audience, scope, thời gian và quyền nghiệp vụ"]
    I --> J["Cho phép hoặc từ chối"]
```

### Distinguishing verification errors from inactive tokens

| Introspection result | Meaning | What should the RS do? |
|---|---|---|
| HTTP 200 + `{"active": true}` | Token active in AS-evaluated context | Continue authorization checks |
| HTTP 200 + `{"active": false}` | Token not confirmed as active | Reject token |
| HTTP 401 **from AS** | RS's credential to AS is invalid/unaccepted | Do not grant access; fix auth/config |
| HTTP 403 from AS | RS lacks introspection permission per policy | Do not grant access; fix permissions |
| HTTP 429 from AS, if used | Query rate limit exceeded | Backoff/shed load; do not allow by default |
| HTTP 5xx / timeout / TLS error | Unable to receive reliable fresh decision | Fail closed if cache expired or absent |
| HTTP 200 yet malformed body schema | No valid verification data | Do not grant access; report protocol error |

**HTTP 200 is not "valid token".** Conversely, **timeout is not "invalid token".** The two cases must be separated in metrics, logs, and error codes to avoid turning an AS outage into a flood of false login errors.

When no permitted cache exists, the RS can return **503 Service Unavailable** because the verification dependency is unavailable. Missing/expired tokens typically lead to **401 Unauthorized**, whereas valid tokens lacking scope typically lead to **403 Forbidden** and `insufficient_scope` per RFC 6750. Exact codes must stay consistent with API policy.

### Is using cache past TTL safe?

**It cannot be treated as safe by default.** An expired `active: true` result may belong to a token that was just revoked, had permissions changed, or expired. If the business intentionally accepts stale data, it must specify: allowed endpoint types, max stale cap, exclusion criteria, monitoring, and a risk sign-off process. Sensitive operations should prefer failing closed when unable to verify.

Safe operational measures include reasonable timeouts, bounded retries with backoff, circuit breakers, concurrency limits, junk-token rate limiting, multiple AS instances, connection pooling, endpoint monitoring, and failure drills.

## 7. Introspection does not verify who holds the bearer token

With **Bearer Tokens** (RFC 6750), whoever possesses the token value can **attempt sending the token to the RS**. Introspection returning `active: true` only verifies **token status**; it does not prove the request sender is the originally issued client or device.

Suppose token `opq_abc...` is stolen from logs:

1. Attacker sends `Authorization: Bearer opq_abc...`.
2. RS calls introspection; AS returns `active: true` because the token has not expired or been revoked.
3. If the RS only checks `active`, `aud`, and `scope` without a mechanism binding the token to the sender, the attacker may be permitted within the token's scope.

**Opaque tokens do not prevent replay merely because claims cannot be read.**

### Sender-constrained tokens: addressing a separate problem

Some systems use **mTLS-bound access tokens** or **DPoP** to bind token usage rights to the sender's key/certificate. The RS then needs to **verify proof of key possession** per protocol, not just introspect token status.

For instance with DPoP, the RS may have to verify proof signature, public key binding, `htm`/`htu`, timestamps, `jti`, and anti-replay/nonce rules by design. If introspection supplies binding confirmation info (e.g., `cnf` when supported by the contract), the RS still must enforce the corresponding proof verification.

| What needs to be proven | Is introspection enough? |
|---|---|
| Token is active per AS | **Possibly**, per context and response time |
| Token has scope/audience metadata | **Possibly**, if AS provides and RS verifies |
| Request was made by holder of registered key | **No**, requires mTLS/DPoP or equivalent checks |
| Request was not replayed | **No**, requires token/proof anti-replay and policy |
| Subject may view specific business record | **No**, requires RS authorization |

Introspection is one **layer** of secure access design; it does not replace client-side token protection, TLS, anti-replay, or authorization policies.

## 8. Security and privacy limits of the introspection endpoint

This endpoint can disclose sensitive information: `sub`, `username`, `client_id`, `scope`, `aud`, tenant info, lifetime, and token status. Actors who know or can guess tokens may try to use the endpoint to **probe tokens** or **enumerate subjects** if the AS does not protect it.

### Key risks

| Risk | Consequence | Mitigation |
|---|---|---|
| Endpoint open for anyone to query | Token enumeration, status/metadata exposure | Authenticate and **authorize** RS/caller, restrict visibility |
| Broad shared introspection secret | One compromised RS can view another system's tokens | Separate credential per RS, least privilege, rotation |
| Returning excessive metadata | Personal data or authorization structure exposure | Return only fields needed by caller |
| Logging request bodies or headers | Raw tokens/credentials can be extracted and replayed | Redaction, log minimization, trace protection |
| Client-controlled introspection URL | Sending tokens to attacker endpoints, SSRF | Pin endpoints to trusted ASs, allowlist, and TLS |
| No rate limiting | Fake token queries overload AS | Rate limiting, monitoring, quotas, and circuit breakers |
| Overly detailed `active: false` reasons | Reveals token existence, related user/tenant | Minimal response per RFC and policy |
| Cross-context metadata caching | Another RS retrieves info it isn't allowed to see | Partition cache by issuer/tenant/RS and policy |
| Unencrypted HTTP | Token and authentication credential exposure in transit | Mandate HTTPS/TLS, verify certificates |

### Do not disclose detailed status to unauthorized callers

For non-existent tokens, inactive tokens, or callers not permitted to inspect that token, the AS can return a minimal response such as:

```json
{"active": false}
```

Do not add `sub`, email, or detailed revocation info in this case. An AS may grant different metadata to different RSs based on permissions; this is why introspection caches need to identify **caller and context**.

**Privacy goal:** opaque tokens reduce metadata directly readable from the access token string, yet metadata still exists at the AS and can traverse introspection. Both endpoint and response must still be protected as sensitive data.

## 9. Introspection does not automatically solve issuer, audience, and multi-tenancy

In a system with multiple Authorization Servers or multiple tenants, the RS needs to know **which AS it trusts and in which context**. A common mistake is accepting any opaque token and sending it to a client-specified endpoint, or accepting `active: true` from an AS that is not an authoritative issuer for the API.

Example with two APIs:

| API | Trusted issuer | Required audience | Read scope |
|---|---|---|---|
| Orders API | `https://auth.example.com` | `https://api.example.com/orders` | `orders:read` |
| Billing API | `https://auth.example.com` | `https://api.example.com/billing` | `invoices:read` |

The AS returns a token meant for Orders API:

```json
{
  "active": true,
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com"
}
```

Billing API **must not accept that token** despite `active: true`: wrong audience, insufficient scope. If the token belongs to another tenant, the RS must also enforce tenant constraints and data permissions.

### Must agree on how to choose the AS

With opaque tokens, the RS should not guess the issuer by decoding the token like a JWT. Fixed per-API/tenant AS configuration, trusted request-context routing, or a platform-defined secure identification mechanism can be used. A token with a prefix looking like "tenant-A" does not prove it was issued by tenant A's AS.

**Do not treat `client_id` as `audience`.** `client_id` is the application issued the token; `aud` is the resource permitted to use the token. The same client can request tokens for different resources.

## 10. Introspection does not guarantee real-time permission updates

One way to manage permissions is for the AS to **record scopes in the token record at issuance**. When a user's permissions change, that record may still contain old scopes until the token is revoked or expires. Introspection then only returns **the token's existing metadata**, without necessarily recomputing all business policies in real time.

Example:

- 09:00: AS issues a token with `reports:read`.
- 09:05: administrator revokes the user's access to a specific report.
- 09:06: AS still returns `active: true` and `reports:read` because the token was not revoked and scopes didn't change.
- 09:06: Reports API must check permission on the **specific report** against current authorization data, and deny if the user lost access.

An AS can be designed to proactively invalidate tokens when permissions change, or update token status/metadata per contract. Yet that behavior is an **implementation policy**, not a universal guarantee of RFC 7662.

The same applies to the **client credentials grant**: the RS can verify `client_id` and scope of the calling service, yet still must check whether the service principal has permission for the current business operation.

## 11. Limits compared to locally verified JWT access tokens

In OAuth 2.0, **opaque** and **JWT** are choices regarding token representation and verification. Introspection is a state protocol; it is not restricted to opaque tokens. JWT access tokens **can also be introspected** if supported by the system.

| Criterion | Opaque + introspection | Locally verified JWT access token |
|---|---|---|
| Evidence RS uses | AS-returned result and permitted cache | Signature, trusted keys, claims, and policy at RS |
| AS dependency per cache miss | **Yes** | **Not necessarily**, if keys and policies are available |
| Early revocation | AS can reflect `active: false` on RS re-check; cache lag applies | Valid signature does not reflect revocation automatically; another state channel is needed |
| Check latency | May involve network/state-store round trips | Usually mainly local checks |
| Metadata in token | Not self-describing for RS | Signed JWT usually has readable payload, not encrypted by default |
| Risk of leaked bearer token | Still exists | Still exists |
| Scope/audience/ACL checks | Still RS's responsibility | Still RS's responsibility |
| When AS is unreachable | Cache misses may be unverifiable | RS can keep checking if keys, token, and policy qualify |

**Choosing JWT does not automatically solve early revocation.** If JWTs are forced to call a state service on every request, the system can incur dependencies similar to introspection. Conversely, choosing opaque with very long positive caches can fail "fast revocation" requirements.

The sensible choice depends on revocation SLOs, offline operation duration, API load, metadata exposure, AS operability, and acceptable risk levels.

## 12. Example of handling limits properly

Suppose a document-management SaaS API uses opaque tokens. The access path requires:

- Trusted AS `https://auth.example.com`.
- Audience `https://api.example.com/documents`.
- Scope `documents:read`.
- Principal permitted to view documents within their tenant.
- Positive introspection cache max **15 seconds**, never exceeding `exp`.
- Disallow using expired cache when AS fails.

Pseudocode:

```text
authorize_document_read(request, document_id):
    token = parse_bearer_token(request)
    if token missing or malformed:
        return HTTP_401

    context = trusted_as_and_tenant_context(request)

    try:
        info = introspection_cache.get_valid(token, context)
        if info is missing:
            info = introspect_with_authenticated_as(token, context)
            introspection_cache.put_if_allowed(
                token, context, info, ttl_not_beyond_exp=true
            )
    except ASUnavailableOrProtocolError:
        return HTTP_503_WITHOUT_PROTECTED_DATA

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    if not issuer_or_tenant_matches(info, context):
        return HTTP_401_INVALID_TOKEN

    if not audience_allows(info, "https://api.example.com/documents"):
        return HTTP_401_INVALID_TOKEN

    if not token_time_constraints_hold(info):
        return HTTP_401_INVALID_TOKEN

    if "documents:read" not in parse_exact_scope_set(info.scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = derive_principal_from_trusted_metadata(info)
    document = load_document(document_id)

    if not may_read_document(principal, document):
        return HTTP_403_OR_404_BY_POLICY

    return HTTP_200_WITH_DOCUMENT
```

**Note:** This is learning pseudocode, not complete code. In real implementations, the parser must validate metadata schemas, properly handle aud as string/array, avoid cache races, enforce time checks, and block document leaks when the user lacks permissions.

### Problematic scenario: API passes requests when AS fails

Suppose `POST /documents/export` is a sensitive operation. The AS loses connectivity, and the RS has no unexpired cache. If the RS "prioritizes uptime" by treating the token as valid, a revoked bearer token could continue being used. The safe default is **do not execute the export**, return an appropriate dependency error, and emit monitoring metrics.

### Problematic scenario: shared cache between two tenants

An RS A introspects token `T` for tenant X and caches `active: true`. RS B in tenant Y reuses the cache solely because the key is `T`. If token visibility or metadata depends on caller/tenant, RS B can mistakenly trust the status. The cache key must include **AS/tenant/RS context** or have measures guaranteeing cache sharing complies with policy.

## 13. Mitigations for each limit

| Limit | Appropriate mitigation | Trade-off |
|---|---|---|
| `active` does not replace business decisions | RS checks audience, scope, ownership/ACL | Authorization logic must be tested and kept updated |
| Optional metadata | AS–RS contract defines required fields, schema validation | Version/schema compatibility during upgrades |
| Non-instantaneous revocation | Short TTLs, reliable invalidation, re-check sensitive ops | Higher AS load or distributed complexity |
| Network latency | Caching, connection pooling, co-locate AS near RS, single-flight | Stale-state window and added infrastructure |
| AS unavailability | HA, bounded retries, breakers, fail closed and right errors | Availability impact on cache misses |
| Token enumeration/metadata exposure | Caller authentication/authorization, metadata limits, rate limits | Credential and RS permission management |
| Stolen bearer token replay | TLS, storage protection, reasonable lifetimes, mTLS/DPoP when supported | Complexity of proof/binding verification |
| Wrong issuer/tenant/audience | Pin trusted AS, verify audience and cache context | Requires clear config for multi-tenant/multi-RS |
| Business permissions change independently | ACL/ABAC/RBAC at RS with appropriately fresh data | Dependence on permission data sources and separate caching |
| Heavy introspection load | Capacity planning, cache-miss control, AS autoscaling | Operational cost and revocation-freshness tradeoff |

## 14. Testing introspection limits before production

Tests should measure **end-to-end** behavior from client to RS, through AS, caches, and business policies. Unit-testing a single `active: true` response is insufficient.

| Test case | Required outcome |
|---|---|
| Active token, right aud/scope/ACL | RS allows |
| Active token, wrong audience | RS rejects |
| Active token, missing scope | RS rejects |
| Active token, different tenant or not data owner | RS rejects |
| `active: false` | RS rejects token, does not disclose internal reason |
| Response missing `active` | RS does not grant access |
| `active` is string `"true"` or number `1` | RS does not coerce to accept |
| Response missing required metadata | RS does not guess permissions |
| AS returns HTTP 401 due to wrong RS secret | Does not turn into valid token; logs dependency auth error |
| AS timeout, cache miss | Fail closed and return appropriate service error |
| AS timeout, unexpired positive cache | Per cache policy, still verifies all permission layers |
| AS timeout, expired positive cache | Does not use stale automatically unless policy permits |
| Revoked while positive cache still has TTL | Accurately measure time until RS stops accepting |
| Token past `exp` while cache TTL remains | RS does not accept token |
| Multi-region AS, lagging replication | Also measure AS revocation lag, not just RS TTL |
| Same token used at Orders and Billing API | Each RS verifies its own audience/scope |
| Unauthorized introspection caller | Does not disclose unauthorized token metadata |
| Flood of random tokens sent | Rate-limit, protect AS and RS from overload |
| Copied bearer token | Confirm bearer limit; if using sender constraint, must verify proof |
| Record permission changed while token remains active | RS updates business decision from trusted source |

### Needed metrics

Track **introspection RPS**, p50/p95/p99 latency, timeout/5xx rate, caller auth errors, `active: false` rate, cache hit/miss, stale-usage rate, replication lag, revocation detection time, rate-limits, insufficient-scope/wrong-audience rejections, and business failure rates.

Do not record **raw bearer tokens**, introspection credentials, or full sensitive responses into logs/metric labels. If events must be correlated between AS and RS, use securely generated correlation IDs or fingerprints accessible only to authorized personnel.

## 15. Self-check questions

**Question 1.** RS introspects a token, receives HTTP 200 and `{"active": true}`, yet the API mandates `orders:read` and audience binding. Can the RS allow access?

**Answer:** Do not allow automatically. RFC 7662 can return `active` without optional metadata. Without trusted scope/audience evidence per contract, the RS lacks a basis to grant access.

**Question 2.** A token is revoked at 10:00:05; the RS cached `active: true` from 10:00:00 for 60 seconds. Can the system claim "revocation within at most 5 seconds"?

**Answer:** No, unless an invalidation or re-check mechanism is proven to operate within that limit. Cache TTL can allow the RS to accept the revoked token until nearly 10:01:00.

**Question 3.** AS returns error 503, and the token has never been introspected by the RS. May the RS accept the token to preserve uptime?

**Answer:** There is no trustworthy status evidence. Default to **fail closed** and return an appropriate service error; HTTP 503 proves neither that the token is valid nor that it is invalid.

**Question 4.** An active token has `orders:read`, yet the user tries to view someone else's order. Is this a flaw in introspection?

**Answer:** Introspection is not tasked with replacing per-record permission checks. The RS must enforce ownership/tenant/ACL and reject.

**Question 5.** A bearer token is stolen, and an attacker calls the API before the token is revoked. Does introspection automatically know the request came from the thief?

**Answer:** No. Introspection checks token status. Binding to the sender requires mechanisms such as sender-constrained tokens and verifying appropriate proofs.

**Question 6.** Two RSs share an AS, and a token is meant for Orders API. Billing API receives `active: true` via introspection. May Billing API read invoices?

**Answer:** No. Billing API must check that the audience is for itself, scope fits, and data permission policies pass.

**Question 7.** The AS writes a revocation command to the database, yet a read replica returns old status for 20 more seconds. The RS does not cache introspection. Can the token still be accepted?

**Answer:** Possibly, if introspection reads from the lagging replica and returns `active: true`. Not caching at the RS does not eliminate **AS source-freshness limits**.

## Takeaways

**Introspection is a very useful token status verification tool, yet has clear limits**: `active: true` is not an authorization decision; metadata is not guaranteed complete; results reflect status only at check time; caching and replication create revocation lag; AS errors can prevent the RS from verifying; stolen bearer tokens can still be replayed.

A secure design must combine **clear AS–RS contracts, endpoint authentication/authorization, issuer/tenant/audience/scope checks, business permissions, cache TTLs, revocation detection measurement, and failing closed when lacking valid evidence**. Locally verified JWTs carry different trade-offs, yet likewise do not replace resource-level permission checks or solve early revocation automatically.

**Foundational reading:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
