# Determining Active Token Status

**Chapter:** Resource Server  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, a Resource Server (RS) receives an access token sent by a Client to decide whether to return a protected resource. With an **opaque access token**, the RS cannot decode the token string to tell whom it was issued to, whether it is still valid, or whether it has been revoked. The RS typically verifies via **OAuth 2.0 Token Introspection**: sending the token to a trusted endpoint of the Authorization Server (AS) and checking the `active` field in the response.

**Determining active token status** is the step that answers: *Does the Authorization Server currently recognize this token as active for use by the querying party?* This is a necessary condition, yet **insufficient** for the RS to grant access. The RS must also check **which API the token was issued for (audience)**, **what it is allowed to do (scope)**, **whether it is still within its lifetime**, and **whether the user/client has permission on the specific resource**.

This lesson presents the meaning of `active` under RFC 7662, how to send introspection requests securely, distinguishing inactive tokens from network errors, the impact of caching, and how to design fault tolerance without weakening token verification.

## 1. What Does `active` Mean Under RFC 7662?

RFC 7662 specifies that the introspection response is JSON containing a **Boolean `active` field**. This field indicates whether the token is recognized by the AS as active according to the AS's evaluation. Typically, the AS checks whether the token was **issued by the AS, has not been revoked, has not expired**, and meets other validity conditions.

A token may be considered inactive in situations such as:

1. The AS **cannot find** the token in its state store or does not recognize the token.
2. The token **has expired** or has not yet reached its valid start time if such a constraint exists.
3. The token has **been revoked** (directly or via an associated grant/session per policy).
4. The token was **invalidated by policy** at the AS: for instance, the account was locked and the AS is designed to re-evaluate that state.
5. The AS **does not allow the introspecting party to know or use** information about this token, depending on the endpoint's authorization policy.

Not every system automatically ties account locking or logout to access token revocation; that behavior **depends on policy and how the AS is implemented**. Therefore, do not interpret `active` as a blanket guarantee that the user still retains every current business permission.

### `active` Is a True Boolean

```json
{
  "active": true
}
```

and

```json
{
  "active": false
}
```

are the two meaningful responses. **Do not** treat `"active": "true"` (string), `"active": 1` (number), missing `active`, `null`, or invalid JSON as active. The RS must parse JSON and accept only the **Boolean value `true`** from a trusted introspection response.

For inactive tokens, the AS typically returns only `{"active":false}` to avoid disclosing the token's existence, subject, or revocation details. The RS does not need to know the exact cause to decide to deny.

### Distinguishing Three Easily Confused Conclusions

| Conclusion | Meaning | Is the RS allowed to return data? |
|---|---|---|
| **`active: false`** | The AS confirms the token is inactive or cannot be disclosed as active to the caller. | **No**. |
| **`active: true`** | The AS confirms the token is active under introspection policy. | **Not yet**; must check audience, scope, lifetime, and business permissions. |
| **Introspection failed/timeout/untrusted** | The RS **has not yet verified** token status. | **Do not** guess `active: true`; apply fail closed. |

**An HTTP error from the introspection endpoint is not an `active` value.** For instance, the endpoint returning HTTP 401 because the RS authenticated incorrectly to the AS is an error between the two servers; it does not necessarily mean the Client sent an invalid access token.

## 2. Where Does the Resource Server Get the `active` Status?

An opaque token is a string that does not carry self-verifiable claims like a self-contained JWT. The RS must use an **authoritative source of state**. The common method is sending a **POST** to the AS's introspection endpoint under RFC 7662, over HTTPS and using the agreed RS authentication/authorization mechanism.

Components:

| Component | Responsibility |
|---|---|
| **Client** | Obtains an access token under a valid grant; sends the token to the right RS, usually via `Authorization: Bearer`. |
| **Resource Server** | Protects APIs; verifies tokens via the AS and checks permissions before processing requests. |
| **Authorization Server** | Issues tokens, manages validity, metadata, and introspection policies. |
| **Token Store** | Where the AS stores or retrieves token state; does not have to be a SQL database. |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    participant S as Token Store
    C->>RS: GET /orders + Bearer opaque token
    RS->>RS: Trích xuất token và kiểm tra request
    RS->>AS: POST /introspect (HTTPS, xác thực RS)
    AS->>S: Tra cứu trạng thái/hiệu lực token
    S-->>AS: Metadata, hạn, trạng thái thu hồi
    AS-->>RS: JSON active và metadata được phép
    alt active = true và audience/scope/quyền hợp lệ
        RS-->>C: 200 OK + tài nguyên
    else active = false hoặc không đủ quyền
        RS-->>C: 401 / 403 theo lỗi
    else AS không phản hồi hoặc phản hồi không đáng tin
        RS-->>C: Không cấp quyền; lỗi phụ thuộc (ví dụ 503)
    end
```

The AS may use a token record table, HMAC lookup keys, a distributed store, or another internal state method. **The RS must not infer `active` from the shape or prefix of an opaque token**; a plausible-looking `opa_...` string does not prove it was issued.

## 3. Complete HTTP Introspection Example

Suppose the Client holds a mock opaque token `opa_X7mQ2vR9nL4` and wants to read the list of orders:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_X7mQ2vR9nL4
```

The RS extracts the bearer token from the header, keeps the token secret during processing, and then calls the **preconfigured** AS endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-RS-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_X7mQ2vR9nL4&token_type_hint=access_token
```

Components to understand:

- **`token`** is a mandatory parameter in the introspection request; when constructing a real request, **URL-form-encode** the token value accurately.
- **`token_type_hint`** is an optional hint parameter. The AS may use it to optimize lookup, yet **it must not be treated as proof that the token is valid**.
- **`Authorization: Basic ...`** illustrates one method for RS authentication to the AS; real environments may use mTLS, private-key JWT, or another mechanism per the AS contract.
- The request is sent **directly from the RS to the AS over HTTPS**; never let the Client choose an arbitrary introspection URL.
- Domains and tokens in the example are mock values, not usable credentials.

When the token is active, the AS may respond:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "iat": 1893455400
}
```

Fields **other than `active` are optional or governed by the AS contract**. The RS must not assume all responses include `sub`, `aud`, `iss`, `scope`, or `exp`. Specifically, if API policy requires a claim that the AS does not provide, the RS must **deny or fix the configuration/contract**, rather than filling in a permissive default value.

`exp` and `iat` illustrate Unix epoch timestamps (seconds). These values are examples, not reflective of the current time of a running system. For APIs requiring unexpired tokens, the RS should check `exp` if present and establish a clear agreement with the AS when expiration metadata is absent.

When the token is inactive:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 here only indicates that the AS processed the introspection request successfully**, not that the token is valid. The RS must read the `active` field; when it is `false`, the RS denies the Client access to the resource.

## 4. How Does the Authorization Server Determine `active`?

RFC 7662 defines the protocol and response semantics, without forcing every AS to use the same database tables or internal algorithm. An illustrative evaluation:

```text
function compute_active(token, requesting_resource_server):
    if not authorized_to_introspect(requesting_resource_server):
        return HTTP_ERROR  # Không phải active = true

    record = find_token_by_secure_lookup(token)
    if record is absent:
        return false

    now = trusted_server_clock()
    if record.revoked or record.grant_revoked:
        return false
    if now >= record.expires_at:
        return false
    if record.not_before is set and now < record.not_before:
        return false
    if not policy_allows_active(record, now):
        return false
    if not allowed_to_disclose_token(record, requesting_resource_server):
        return false

    return true
```

This is **policy-descriptive pseudocode**, not an RFC-mandated implementation. In a given AS, `policy_allows_active` might inspect account status, grant status, device bindings, enterprise policies, or other conditions. Some ASs also do not re-evaluate every user permission after issuing a token; if fast reaction to such changes is needed, explicit update/revocation mechanisms must be designed.

### Revocation and State Changes

If the AS marks a token as revoked, subsequent introspection must no longer treat that token as `active`. However, older decisions cached at the RS may remain in effect until the TTL expires or the cache is purged. **State change at the AS and the moment the RS observes it are two distinct points in time.**

One cannot rely on clearing an SSO cookie or logging out of a Client to conclude that all related access tokens have been revoked. Logout, account locking, and token revocation policies must have explicit state linkage.

### Tokens Without a User Subject

With `client_credentials`, a token may represent a Client/service without a user `sub`. The AS can still determine the token is `active` based on client, grant, expiration, and status. The RS must check permissions according to the issued token/subject type rather than imposing user-specific logic on every token.

## 5. What Must the RS Check After `active: true`?

**`active: true` is an input to the decision**, not a complete grant of access. For `orders-api`, typical checks include:

| Condition | Question to answer | When unmet |
|---|---|---|
| **Trusted introspection source** | Did the response come from the configured AS over a protected channel with valid authentication? | Do not grant access; handle configuration/connection error. |
| **Proper Boolean `active`** | Does the `active` field exist and equal Boolean `true`? | Do not grant access. |
| **Audience (`aud`)** | Was the token issued for `orders-api` or an RS-accepted resource? | Reject token meant for wrong API. |
| **Scope (`scope`)** | Does the token have `orders:read` for GET `/orders`? | Reject for insufficient scope. |
| **Lifetime (`exp`, `nbf`)** | Is the token currently valid per time and AS/RS policy? | Reject expired or not-yet-valid tokens. |
| **Issuer/tenant/client** | Does the token belong to an AS, tenant, and client type the API is permitted to trust? | Reject if constraints mismatch. |
| **Sender binding (if any)** | If the token is mTLS/DPoP-bound, does the request prove matching key/sender possession? | Reject when proof is missing or invalid. |
| **Resource permission** | Is the subject allowed to view the *specific order* under current policy? | Deny operation even while token is active. |

Typically, **audience and scope must be checked independently**. Scope states the *type of action* granted; audience states the *intended target of the token*. A token intended for `payments-api` must not be used at `orders-api` just because it shares a similarly named scope.

Claims beyond `active` are not guaranteed by RFC 7662 to always exist. Therefore, agree with the AS on the introspection schema for each API and adopt a **fail-closed policy when mandatory data is missing or wrong-typed**. If the system does not use `aud` in the response, it needs an equivalent resource binding guaranteed by both AS and RS; never skip audience checking by default.

### Resource Server Decision Pseudocode Example

```text
function authorize_read_order(request, order_id):
    token = extract_single_bearer_token(request)
    if token is absent or malformed:
        return 401

    result = get_valid_cached_introspection(token)
    if result is absent:
        response = call_configured_AS_introspection(token)
        if response.network_error or response.http_error:
            return 503              # Không đoán token active
        if not valid_trusted_json_response(response):
            return 503
        result = response.json
        if result.active is neither boolean_true nor boolean_false:
            return 503              # Sai hợp đồng introspection
        if AS_cache_policy_permits(response):
            cache_with_bounded_ttl(token, result)

    if result.active is not boolean_true:
        return 401
    if not required_metadata_valid(result):
        return 401
    if not matches_expected_audience(result.aud, "orders-api"):
        return 401
    if token_is_expired_or_not_yet_valid(result):
        return 401
    if not contains_scope(result.scope, "orders:read"):
        return 403
    if not sender_constraint_valid_if_required(request, result):
        return 401
    if not can_read_order(result.sub, order_id):
        return 403

    return order_data(order_id)
```

Pseudocode only clarifies **control ordering**; real systems must handle mandatory claims, clock skew, APIs with multiple subject types, token parsing errors, concurrency, business permissions, cache keys, and protocol-compliant HTTP error mapping. Do not use defaults such as `sub = anonymous` or `aud = any` to bypass missing-data checks.

### HTTP Status When Rejecting a Request

For Bearer tokens under RFC 6750, common error responses:

- **401 Unauthorized:** Client sent no token, invalid token, expired token, or inactive token; use `WWW-Authenticate: Bearer` when appropriate, optionally with `error="invalid_token"` if a token was sent and rejected.
- **403 Forbidden:** token was authenticated yet lacks required scope/access permission; may use `error="insufficient_scope"` per RFC 6750.
- **503 Service Unavailable:** RS could not check the token because introspection/AS is unavailable; exact code depends on API contract. Do not infer the token is bad when verification infrastructure fails.

Example invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example active token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

Do not disclose details on why a token was revoked internally, which account the identity belongs to, or AS configuration to unauthorized callers.

## 6. Introspection Caching and Freshness of the active Conclusion

If the RS introspects every request, it receives status close to processing time but creates latency and load on the AS. Caching reduces call counts while increasing the risk of a **stale active decision**.

Suppose the RS caches `active: true` for **30 seconds** at 09:00:00. The AS revokes the token at 09:00:01. Without an invalidation mechanism, the RS may keep using the stale cached result until nearly 09:00:30. The system must treat this as an **intentional revocation lag window**, never claiming that a revoked token is immediately rejected by every RS.

### Required Caching Rules

1. **Respect AS cache directives.** If the response contains `Cache-Control: no-store` or AS policy forbids storage, the RS does not cache the result; never set a TTL that overrides that rule.
2. **Cache by token and trust context.** Use HMAC/digest as the key when appropriate; include AS/tenant identifier, RS, or authorized introspecting-party policy. Never use raw bearer tokens as key names in logs, metrics, or uncontrolled observability systems.
3. **Cap TTL by token lifetime.** With verified `exp`: `effective_TTL = min(policy_TTL, exp - now)`. Do not cache `active: true` beyond token expiration; if `exp` is missing, use a short contract-defined TTL with the AS.
4. **Cache only trustworthy, well-parsed responses.** HTTP 500/timeouts, malformed bodies, or RS authentication errors are **not normal `active: false` results to be cached**.
5. **Consider caching `active: false`.** Short negative caching or no caching depending on the case to curb load without prolonged mismatch on state changes; never turn negative cache into positive cache on errors.
6. **Invalidate cache on revocation events if architecture supports it.** Cache invalidation events must be reliable, delivered to all relevant RSs, and include missed-event handling.
7. **Do not cache business permissions indefinitely.** `active` is only token status; access to an individual order can change between two requests.

```text
if introspection.active == true:
    ttl = min(policy_max_ttl, max(0, exp - now))  # Nếu exp có mặt
    if ttl > 0:
        cache_result(token_key, introspection, ttl)

# Khi không có exp, dùng giới hạn TTL rõ ràng theo hợp đồng AS.
# Không dùng cache đã quá TTL để quyết định active theo mặc định.
```

If cached results are shared across APIs with differing audiences/permissions, the RS still must **re-check audience and scope per request** and ensure the cache does not disclose token metadata to an unauthorized service.

## 7. When Introspection Fails, How Must the RS Handle It?

Even a strongly authenticated system can face network failures, AS overload, unresponsive state stores, or expired TLS certificates. At those times, the RS has no fresh answer regarding `active`.

| Situation | Evidence the RS currently has | Appropriate security behavior |
|---|---|---|
| AS returns HTTP 200, JSON `active: false`. | Token is inactive per AS conclusion. | Reject the token. |
| AS returns HTTP 200, JSON `active: true` and sufficient metadata. | Evidence token is active; permissions still need checking. | Verify audience/scope/lifetime/permissions before returning data. |
| AS returns 401/403 at introspection endpoint. | RS may have wrong authentication or query permissions. | Do not grant access; monitor/fix RS–AS configuration. |
| AS returns 429/5xx or times out. | No trustworthy status yet. | Fail closed; may return 503 and bounded retry per policy. |
| Response is not valid JSON, missing `active`, or wrong type. | No valid introspection result. | Do not grant access; flag protocol/configuration error. |
| RS has `active: true` cache **still within TTL and token lifetime**. | Previous valid result per cache policy. | May use if risk model accepts and permissions are still checked. |
| RS only has `active: true` cache **whose TTL has expired**. | Evidence is stale. | Do not extend validity automatically. |

### Fail Closed and Fault Tolerance

**Fail closed** means *not granting access without valid evidence*; it does not strictly require returning HTTP 401 for every error. When the AS is down, returning 503 may be more accurate since the Client did not necessarily send a bad token. HTTP status selection must remain consistent with the API and Client retry behavior.

Typical operational measures include:

- **Bounded timeouts** when calling introspection to prevent holding requests indefinitely.
- **Bounded retries with backoff and jitter** only for appropriate transient errors, avoiding overwhelming the AS simultaneously.
- **Connection/concurrency limits, circuit breakers, and autoscaling** to stop AS issues from cascading across the whole API.
- **Valid short-TTL caches** if revocation risk permits; never turn timeouts into `active: true` or use expired results indefinitely.
- **Monitoring latency, error rates, cache hits, token denial rates, and revocation lag**, using non-secret identifiers instead of real access tokens.

A mode that "*lets every request pass when the AS fails*" (fail open) is a critical flaw: attackers can exploit AS outages to use invalid tokens or no tokens at all.

## 8. Protecting the active Verification Flow Itself

### Channel and Identity Between RS–AS

The introspection endpoint must use HTTPS, verify certificates, and use configured endpoints; never accept URLs from the Client to avoid misrouting or SSRF. The AS must **authenticate and authorize introspectors**; never expose a public endpoint allowing anyone to check others' token status.

RS credentials used to call the AS are also secrets that must be managed, rotated, and least-privileged. Leaking introspection credentials can expose token metadata; the RS should not propagate introspection responses to Clients.

### Protecting Bearer Tokens

Opaque does not mean end-to-end encrypted. Any holder of an **active bearer token** can try to use it. Therefore:

- Use HTTPS on Client → RS and RS → AS paths.
- Never place tokens in URLs, cookies, or logs in ways that expose them; bearer tokens are normally sent via the `Authorization` header.
- Avoid echoing tokens in exceptions, traces, metrics, analytics, error messages, and public audit logs.
- Define least-privilege scope/audience and lifetimes aligned with risk.
- For stronger anti-replay requirements, consider **mTLS/DPoP sender-constrained tokens** and perform the full sender-proof check; `active: true` from introspection alone does not verify the caller owns the key.

### Avoiding Token and Authorization Server Confusion

In multi-AS or multi-tenant systems, the same token string must not be looked up at an arbitrary AS by default or accepted from an unknown source. The RS must know trusted issuers, corresponding introspection configurations, allowed tenants/audiences, and field contracts.

Do not confuse **access tokens** with **refresh tokens** or **ID tokens**: the RS accepts only the token type intended for its API. `token_type_hint=access_token` is a hint to the AS, **not a replacement** for checking token type and token permissions at the AS/RS.

## 9. Scenario-Based Testing

Assume `orders-api` requires an active token, audience `orders-api`, and scope `orders:read` to allow GET `/orders/42`. Typical test list:

| Scenario | Introspection result | Expected behavior from RS |
|---|---|---|
| Issued token, unexpired, matching scope/audience. | `active: true`, complete metadata. | Proceed to check permissions on order 42; return data if allowed. |
| Non-existent or revoked token. | `active: false`. | Deny, typically 401. |
| Expired token. | Usually `active: false`. | Deny; do not use stale active cache. |
| Active token but intended only for `payments-api`. | `active: true`, `aud=["payments-api"]`. | Reject token for wrong audience. |
| Active token, right audience, but only `orders:write`. | `active: true`, `scope="orders:write"`. | Disallow operation requiring `orders:read`, typically 403. |
| Active token and sufficient scope, but user not in order's owning unit. | `active: true`. | Deny per business permissions, typically 403. |
| AS returns HTTP 200 with `"active": "true"`. | Wrong Boolean type in JSON. | Reject; log data contract error. |
| AS timeout, no valid cache. | No status evidence. | Do not grant access; handle dependency error. |
| AS just revoked token, active cache still has 15s left. | Stale cache still valid per designed TTL. | May continue accepting within this window; test revocation SLA. |

### Self-Check Questions

**1. If introspection returns HTTP 200, can the RS immediately treat the token as valid?**  
No. It must parse JSON, verify `active` is Boolean `true`, and perform the remaining permission checks.

**2. Why can `active: true` still result in HTTP 403?**  
Because the token may lack scope or the subject may lack permission on the specific resource.

**3. Does the AS returning 401 when the RS calls introspection mean the user's access token is wrong?**  
Not necessarily. A 401 from the AS can be an RS authentication failure against the introspection endpoint.

**4. Does caching active for 60 seconds guarantee instant revocation?**  
No. The RS may keep relying on the cached result during the TTL window unless a reliable invalidation mechanism exists.

**5. If the introspection result omits `aud`, can the RS assume the token is intended for itself?**  
No. If the contract requires audience, the RS must reject and fix the contract or implement an equivalent verifiable constraint.

## 10. Key Takeaways

- **`active` is a Boolean from the Authorization Server** under RFC 7662, indicating whether the AS recognizes the token as active for the introspecting party.
- With opaque access tokens, **the RS does not infer active from the token string**; instead it verifies via introspection or a protected authoritative state source.
- **`active: true` is a necessary condition**; the RS still checks audience, scope, token lifetime, token type, sender binding, and business permissions as required.
- **`active: false` differs from timeouts, HTTP errors, or schema-invalid JSON**. Never turn a verification failure into an allow decision.
- **Caching is a trade-off between performance and state freshness**. Cache TTL must be bounded by policy and token expiration; fast revocation requires fresh checks or proper invalidation.
- **Fail closed, protecting tokens and the introspection endpoint, plus operational monitoring** form the foundation for securely verifying opaque tokens in distributed systems.

### Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
