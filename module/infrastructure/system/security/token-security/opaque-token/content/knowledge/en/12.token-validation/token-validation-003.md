# Checking Active Status

In a system using OAuth 2.0 **opaque access tokens**, a Resource Server (RS) receives a token string but **cannot verify its status merely by reading that string**. Before processing a request, the RS must have evidence that the token is *active* from the **Authorization Server (AS)** or an equivalently designed authoritative status source. The standard communication method is **OAuth 2.0 Token Introspection (RFC 7662)**.

The **"Checking Active Status"** lesson focuses on the **practical verification workflow**: receiving the token, calling introspection safely, distinguishing active/inactive results from network errors, checking audience, scope, expiration, and object permissions, using bounded caching, handling revocation, and organizing testing. Distinguishing opaque access tokens from JWT access tokens also helps clarify why, although both are "validity checks", the mechanisms can differ.

> **Core principle:** Only `active === true` from a trusted source allows the RS to **continue verification**; never treat `active: true` alone as sufficient to allow access to data.

## 1. Where does the active check sit?

A client sends an access token in a request:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_Kv9z2q...example...
```

To return a safe result, the RS must complete **two groups of checks**:

1. **Token validation**: is the token recognized by the trusted AS as active, is the token intended for the Orders API, is it unexpired, does it satisfy presenter-binding conditions, and does it have the required metadata?
2. **Request authorization**: does the token have the `orders.read` scope, is the subject/client permitted to view **order `ord-123`** in the corresponding tenant, and do current business conditions allow it?

**Active** belongs to the first group. An active opaque token with an audience for the Billing API **is not accepted at the Orders API**. Similarly, a valid token with sufficient `orders.read` can still be rejected because the subject is not allowed to view the specific order.

### 1.1. Distinguishing four operational states

| State seen by the RS | Meaning | Action |
| --- | --- | --- |
| **ACTIVE** | AS confirms `active` is exact boolean `true` via a valid result | Continue checking audience, scope, expiration, data permissions |
| **INACTIVE** | AS returns a successful result with `active: false` | Reject the token |
| **UNAVAILABLE** | AS network error, timeout, 5xx, caller auth failure; no trusted token result yet | Do not authorize; use unexpired cache if policy allows, otherwise return service error |
| **INVALID_RESPONSE** | HTTP/JSON response violates contract, `active` missing or wrong type | Do not authorize; record integration error |

These four states help avoid two dangerous mistakes: **treating timeouts as inactive tokens** (masking system failures), or **treating timeouts as active** (opening access when the AS fails).

## 2. Participating components

| Component | Responsibility in checking active status |
| --- | --- |
| **Client** | Obtains an access token and sends it to the API via a supported method, typically a Bearer header over TLS |
| **Authorization Server** | Issues tokens, manages status, expiration, revocation, grants, and returns introspection results |
| **Resource Server** | Calls a trusted verification source, checks active status and metadata, enforces access policy |
| **API gateway** (architecture-dependent) | May check tokens at the edge on behalf of the RS; must forward verified context to the backend over a trusted channel |
| **Introspection cache** (architecture-dependent) | Reduces AS calls but must have appropriate TTL and verification context |
| **Policy/permission store** | Determines whether the subject actually has permissions on the API object, beyond active status |

With opaque tokens, the **Authorization Server holds or retrieves the authoritative status**. The RS sees only the string `opq_...`; prefixes, length, or characters of the string are not proof that the token is still valid.

### 2.1. How do opaque tokens differ from JWTs?

- **Opaque access token:** typically the RS calls introspection or an authoritative status lookup to know whether the token is active.
- **Signed JWS JWT access token:** the RS can check signature, issuer, audience, `exp`, and claims locally at the API using trusted keys. **Verifying signature and `exp` does not automatically prove the token has not been revoked**, without additional status checks.
- **JWTs can also be introspected**, and opaque tokens can use a trusted internal lookup instead of HTTP. The main difference is the **source of evidence** used by the RS, not that each token type supports only one deployment model.

This lesson focuses on **opaque tokens + introspection**, as this is the typical workflow in this module.

## 3. End-to-end flow for checking active status

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant CACHE as Introspection Cache
    participant AS as Authorization Server
    participant DB as Order/Policy Store
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>RS: Parse một Bearer token, xác định route policy
    RS->>CACHE: Tra cứu theo token và ngữ cảnh RS
    alt Cache hit hợp lệ
        CACHE-->>RS: active + metadata còn hạn
    else Không có cache hợp lệ
        RS->>AS: POST /introspect (RS xác thực với AS)
        AS->>AS: Kiểm tra tồn tại, hạn, revoke và policy
        AS-->>RS: HTTP 200 + active + metadata
        RS->>CACHE: Lưu có TTL giới hạn nếu chính sách cho phép
    end
    alt active không phải boolean true
        RS-->>C: Không cho phép (401)
    else active true
        RS->>RS: Kiểm tra audience, scope, thời hạn, binding
        RS->>DB: Kiểm tra owner, tenant, quan hệ quyền với ord-123
        alt Đủ tất cả điều kiện
            DB-->>RS: ALLOW
            RS-->>C: 200 OK
        else Không đủ điều kiện
            DB-->>RS: DENY
            RS-->>C: 401 / 403 / 404 phù hợp
        end
    end
```

If introspection is **unavailable** and there is no unexpired cache accepted by policy, the flow stops **before granting access**, usually returning a dependency error such as 503. That case **must not** fall into the active branch.

## 4. Crafting a compliant introspection request

An example opaque token:

```text
opq_Kv9z2q...opaque-random-value...
```

The RS uses the trusted configured endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Authorization: Basic <base64(resource-server-id:secret)>

token=opq_Kv9z2q...opaque-random-value...&token_type_hint=access_token
```

Points to remember per **RFC 7662**:

- `token` is a **required** parameter; data in the request body must be **properly form-encoded**.
- `token_type_hint` is an **optional** parameter, used as a lookup hint; it **does not validate** that the token is of that type.
- The introspection endpoint must be **protected by TLS**; the AS authenticates/authorizes the RS or appropriate caller before disclosing token status and metadata.
- `Authorization: Basic` is just **one example** of confidential client authentication. An AS may use mTLS, private-key JWT, or another method per contract.
- **Do not take the introspection URL from client input or from the token itself**. This URL must live in trusted configuration.
- Do not write credentials, access tokens, or sensitive introspection bodies into logs, tracing, or query URLs.

If the AS does not permit that RS to introspect a given token or certain metadata, the RS **must not ignore the result** and grant access.

## 5. Reading the response: `active` must be boolean

### 5.1. Active token

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "scope": "orders.read orders.export",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000,
  "iat": 1893455700
}
```

**`active` is the only required field in a successful introspection response per RFC 7662**; the remaining fields are metadata depending on the token, configuration, caller permissions, and AS–RS contract.

Questions the RS must still answer:

- **`aud`**: is the token intended for `https://api.orders.example`?
- **`scope`**: the request requires `orders.read`, does the token have this scope as **an exact standalone element**?
- **`sub` / `client_id`**: do the subject and client match the grant/policy?
- **`exp`** (if present): has the token expired, and does the cache exceed token expiration?
- **Additional attributes**: tenant, session state, sender binding, if required by the contract.

If the RS needs `aud` or `scope` but the response omits it and there is no **other trusted evidence** per contract, the RS **must reject**, not infer "allowed" from `active: true`.

### 5.2. Inactive token

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

This is a **successful introspection request**, yet the token **is not allowed to be used**. The reason may be that the token does not exist, has expired, was revoked, or the AS does not consider the token active in the caller's context. **The exact reason cannot be inferred from `active: false` alone**.

Under RFC 7662, the AS may intentionally **not disclose additional metadata** for inactive tokens to reduce token-probing risks.

### 5.3. Data type matching: do not coerce arbitrarily

| Response value | Can be treated as active? | Reason |
| --- | --- | --- |
| `{"active": true}` | Yes, subject to remaining checks | JSON boolean `true` |
| `{"active": false}` | No | JSON boolean `false` |
| `{"active": "true"}` | No | String, not boolean |
| `{"active": "false"}` | No | String can be considered truthy in some languages |
| `{"active": 1}` | No | Number, violates contract |
| `{"active": null}` | No | Does not confirm active |
| `{}` | No | Missing required field |
| Malformed JSON | No | No trusted introspection response yet |

Buggy example:

```javascript
// Sai: chuỗi "false" có thể được coi là truthy.
if (response.active) {
  return allow();
}
```

Correct principle:

```javascript
if (response.active !== true) {
  return deny();
}
return continueWithAudienceScopeAndObjectPolicy();
```

Even when `response.active === true`, the RS must confirm that **the response came from a trusted AS and was decoded/checked safely**, not JSON sent by the client.

## 6. Distinguishing inactive tokens from introspection errors

This is a common point of confusion in real implementations. If the AS returns HTTP 200 with `active: false`, the token is rejected based on the validation outcome. If the AS **cannot return a successful result**, the RS should not treat that as a definite inactive token, and must never treat the token as active.

| AS call result | Logical state | Handling |
| --- | --- | --- |
| HTTP 200, valid JSON, `active: true` | ACTIVE | Check audience, scope, expiration, and resource permissions |
| HTTP 200, valid JSON, `active: false` | INACTIVE | Reject token |
| HTTP 200, missing `active` or wrong type | INVALID_RESPONSE | Do not authorize, log contract violation warning |
| HTTP 401/403 from introspection | UNAVAILABLE/CONFIGURATION_ERROR | Do not authorize, check RS authentication/permissions |
| HTTP 5xx, timeout, DNS/TLS error | UNAVAILABLE | Do not authorize unless a permitted unexpired cache exists |
| HTTP 200, body is not valid JSON | INVALID_RESPONSE | Do not authorize |
| Cache expired, AS unreachable | UNAVAILABLE | Do not use stale cache to allow |

**An HTTP 401 response from introspection** usually relates to the **RS's** credentials or permission to call the AS, and does not itself prove the user's token was revoked. Separating dependency failures from `active: false` keeps operations accurate while remaining **fail closed**.

### 6.1. What should the response to the client be?

- **Invalid/inactive token**: typically `401 Unauthorized` with a Bearer challenge per **RFC 6750**.
- **Valid token but missing scope**: typically `403 Forbidden` and `insufficient_scope`.
- **Valid token but missing object permission**: `403` or `404` per policy to avoid leaking resource existence.
- **AS or verification system unavailable**: can return `503 Service Unavailable`; never grant access when evidence is missing.

Example inactive token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Requests without credentials can receive `WWW-Authenticate: Bearer` without stating `invalid_token`. Avoid putting internal reasons or subject data into unnecessary error payloads.

## 7. Subsequent checks after `active: true`

### 7.1. Audience must match the Resource Server

The AS may issue a token for the **Billing API** and the token is still active:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

If that token is sent to the **Orders API**, the RS **must reject** because the audience does not match. Having `orders.read` in scope does not fix a wrong audience. Scope and audience answer **two independent questions**: "do what?" and "where?".

Do not use URI prefix matching:

```text
expected = "https://api.orders.example"
supplied = "https://api.orders.example.attacker.test"

supplied.startsWith(expected) == true  // Sai nếu dùng để allow
supplied == expected                    // So khớp chính xác theo hợp đồng
```

If the contract permits multiple audiences, verify that **a verified audience exactly matches the RS's identifier**. Do not implicitly accept generic or empty audiences.

### 7.2. Scope must be sufficient for the operation

Example configuration:

| Route | Required scope |
| --- | --- |
| `GET /orders/{id}` | `orders.read` |
| `POST /orders/export` | `orders.export` |
| `DELETE /orders/{id}` | `orders.delete` |

A response with `scope: "orders.read orders.export"` **does not** permit DELETE. The RS needs to split the scope string per convention and **match whole elements**; using `includes("read")` could confuse `orders.read.private` with `orders.read`.

If multiple scopes are required, the policy must state clearly whether **all** or **one of** the scopes suffices. Do not apply a generic check with the wrong semantics.

### 7.3. Expiration and clock skew

The RS should respect timing information provided by the AS and the verification contract. The `exp` field per RFC 7662 represents a **Unix timestamp in seconds** when returned. When the RS uses `exp`:

```text
if nowEpochSeconds >= exp:
    deny
```

With opaque tokens, the AS typically has already checked expiration when determining `active`. However, the RS **must not cache `active: true` past `exp`** or ignore agreed additional conditions. System clocks must be synchronized; if clock skew is tolerated, it must have a small, consistent limit per policy.

### 7.4. Principal and resource permissions

Suppose `sub = user-42`, the Orders audience is correct, and `orders.read` is present. When user-42 reads `ord-999` belonging to tenant B where the user has no permission, the RS must deny even though the token is active.

```text
allowReadOrder =
    validTokenForOrders
    AND hasExactScope("orders.read")
    AND requestedTenantIsAuthorized
    AND (
        order.ownerId == verifiedSubject
        OR relationshipPolicy.grantsRead(verifiedSubject, order)
    )
```

**Active does not mean authorized.** Record-level permissions must be enforced at the Resource Server, e.g., via current RBAC, ABAC, ReBAC, or ACLs. Do not trust client-sent `X-User-Id`/`X-Tenant-Id`, and do not let clients swap IDs in the path to view someone else's resources (BOLA).

## 8. Clear per-request decision flow

```mermaid
flowchart TD
    A[Nhận request tới route bảo vệ] --> B{Bearer token hợp lệ về cú pháp?}
    B -->|Không| X[401: Missing / malformed token]
    B -->|Có| C[Cache còn hạn hoặc introspection]
    C --> D{Có kết quả xác minh đáng tin?}
    D -->|Không| Y[Không cấp quyền; lỗi dependency phù hợp]
    D -->|Có| E{active === boolean true?}
    E -->|Không| X
    E -->|Có| F{Audience, thời hạn, binding hợp lệ?}
    F -->|Không| X
    F -->|Có| G{Đủ scope cho thao tác?}
    G -->|Không| Z[403: Insufficient scope]
    G -->|Có| H{Có quyền với tài nguyên cụ thể?}
    H -->|Không| W[403 hoặc 404]
    H -->|Có| I[ALLOW và chỉ trả dữ liệu được phép]
```

An error branch must never fall through into the data-returning section. In particular, **AS non-response** is not an `active: true` value.

### 8.1. Pseudocode with classified outcomes

```text
enum ValidationState:
    ACTIVE
    INACTIVE
    UNAVAILABLE
    INVALID_RESPONSE

function resolveIntrospection(token, callerContext):
    cacheEntry = cache.get(token, callerContext)
    if cacheEntry exists and isUnexpired(cacheEntry):
        return ACTIVE_OR_INACTIVE_FROM_VALID_CACHE(cacheEntry)

    httpResponse = secureCallToConfiguredIntrospectionEndpoint(token)
    if timeout, TLS failure, http 5xx, caller auth failure:
        return UNAVAILABLE

    if httpResponse.status != 200 or body is not valid JSON object:
        return INVALID_RESPONSE

    if body.active is exactly boolean false:
        return INACTIVE
    if body.active is not exactly boolean true:
        return INVALID_RESPONSE

    metadata = validateRequiredMetadataTypesAndConstraints(body)
    if metadata is invalid:
        return INVALID_RESPONSE

    return ACTIVE(metadata)

function handleGetOrder(request):
    token = parseExactlyOneBearerToken(request)
    if token missing or malformed:
        return 401

    validation = resolveIntrospection(token, ORDERS_RS_CONTEXT)

    if validation.state == UNAVAILABLE:
        return 503  // hoặc lỗi dịch vụ theo hợp đồng, không allow
    if validation.state == INVALID_RESPONSE:
        return 503  // lỗi tích hợp AS, không allow
    if validation.state == INACTIVE:
        return 401

    metadata = validation.metadata
    if not audienceConfirmed(metadata, "https://api.orders.example"):
        return 401
    if not tokenTimeAndSenderConstraintSatisfied(metadata, request):
        return 401
    if not scopeContainsExactly(metadata.scope, "orders.read"):
        return 403

    principal = verifiedPrincipal(metadata)
    order = findOrderInAuthorizedTenant(principal, request.orderId)
    if order absent:
        return 404
    if not policy.canReadOrder(principal, order):
        return 403 or 404 based on resource policy

    return 200 with authorized fields
```

This pseudocode only illustrates **sequence and decision boundaries**. In production, use safe HTTP/JSON libraries; include timeouts, response size limits, TLS and credential checks; do not roll your own crypto, and do not turn exceptions into ALLOW. If policy allows using unexpired cache during AS failure, cache logic must be applied explicitly **before returning UNAVAILABLE**, without using entries past TTL.

### 8.2. Active is a point-in-time result, not a promise for the future

A token can be revoked immediately after introspection reports active. Therefore each request needs **unexpired evidence** and a policy with appropriate freshness, rather than storing `active: true` permanently in the application session.

## 9. Caching `active: true`: bounding TTL to support revocation

Token issuance and revocation are usually decided by the AS. The RS can cache introspection results to reduce latency, yet this creates an **acceptance window for revoked tokens** if a token is revoked while the cache is still valid.

### 9.1. Timing example

| Time | Event | Possible behavior |
| --- | --- | --- |
| 10:00:00 | RS introspects, receives `active: true` and caches up to 30 seconds | Token passes active check |
| 10:00:01 | AS revokes token | From this moment AS can return inactive |
| 10:00:15 | New request uses same token | RS may use active cache and continue permission checks |
| 10:00:30 | Cache TTL expires; RS re-introspects | AS returns `active: false`, RS rejects |

**30 seconds** is an example, not a standard TTL. For an API needing to reflect revocation within **5 seconds**, a 30-second TTL without proactive invalidation **does not meet the target**.

### 9.2. Formula for bounding positive cache

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxPositiveTtl, remaining)
```

- `exp` is the token expiration timestamp (Unix seconds) if provided by the AS.
- `now` uses the same time unit and a trusted clock.
- `clockSkewMargin` is a safety buffer if clock drift exists.
- `configuredMaxPositiveTtl` must align with revocation requirements, API sensitivity, and AS load.

If the AS **does not return `exp`**, the RS must enforce a finite TTL per contract, or avoid positive caching for operations requiring very fresh status. **Do not cache a token past its known expiration time.**

### 9.3. Caching by trusted context

The cache key can be an identifier derived from the token such as an **HMAC of the token string** together with the issuer/AS namespace and caller/Resource Server context if metadata depends on context:

```text
cacheKey = HMAC(cacheSecret, rawToken)
         + configuredIssuerId
         + introspectionCallerOrAudienceContext
```

This illustrates the concept, not a mandatory schema. Avoid using raw Bearer tokens as easily logged cache keys, and protect cached values as well since metadata can be sensitive.

Do not take an introspection result for the **Orders API** and assume the token can be used at the **Billing API**. Audience and route conditions must be checked **on every request**, even when metadata comes from cache.

### 9.4. When is proactive cache invalidation needed?

If revocation must take effect faster than TTL allows, the AS can publish revocation events so the RS/gateway deletes related cache entries. Lost events, replication lag, multiple instances, and cross-region setups must be handled so old tokens are not honored indefinitely.

`active: false` results can be **negative cached** for a short TTL to avoid repeated lookups; however, capacity must be bounded, random tokens must not trigger cache-write floods, and **HTTP 5xx/timeout errors must never be negative-cached as if the AS confirmed the token is inactive**.

## 10. Fault tolerance and fail-closed design

Introspection failures reduce API availability; however, error handling must never turn operational risk into unintended access grants.

| Incident | Behavior |
| --- | --- |
| AS returns `active: false` | Reject token |
| AS times out, no valid cache | Do not authorize; report service error |
| AS times out, unexpired cache with matching context | May use cache per defined policy; accept revocation window |
| AS HTTP 401 due to incorrect RS credentials | Do not authorize; alert integration error |
| AS HTTP 5xx, TLS or DNS error | Do not authorize when verification is impossible |
| AS returns malformed JSON or missing `active` | Do not authorize; log contract error |
| Cache server fails | Introspect directly if still available or fail closed |
| Gateway passes untrusted metadata | RS must authenticate the gateway or re-verify the token |
| Policy engine/permission store fails | Do not grant default access to the resource |

**Fail closed** means **do not authorize when required evidence is missing or untrusted**. Not every error case must return 401: 503 can be returned for dependency failures so clients and operations know it is not an inactive token.

### 10.1. Preventing introspection storms

Attackers may send many random Bearer strings to force the RS to call the AS continuously. Required safeguards:

1. Limit header size and count; apply rate limits before calling introspection.
2. Use controlled short timeouts, connection pools, and concurrency limits for AS calls.
3. Limit retries and use backoff/jitter for transient errors; do not retry infinitely in the request path.
4. Use request coalescing when multiple requests carry the **same token/cache context** on a cache miss.
5. Monitor p95/p99 latency, 5xx errors, caller authentication failures, cache hit/miss rates, and `active: false` rates.
6. Do not store raw tokens, client secrets, or full sensitive introspection responses in logs/tracing.

## 11. Sender-constrained tokens and active checking

**Bearer tokens** have the property that anyone holding the token string can present it within its validity scope, unless additionally bound. For **sender-constrained** tokens, such as mTLS-bound access tokens or DPoP, `active: true` **is not enough**.

The Resource Server must also verify proof that **the presenter actually possesses the key/certificate to which the token is bound**:

- **mTLS-bound access token:** verify the client certificate and token binding per profile/contract.
- **DPoP-bound token:** verify the signed proof, HTTP method/URI, timestamp/nonce when required, key binding to the token, and replay protection per RFC 9449.
- If a gateway terminates TLS or verifies DPoP at the edge, the backend needs trusted context/evidence; do not silently treat key-bound tokens as unbound Bearer tokens when forwarding.

If a system supports only Bearer, **it must not claim to enforce sender-constrained token checks** when the corresponding proof verification is absent.

## 12. An end-to-end scenario

Suppose the Orders API requires `orders.read` and audience `https://api.orders.example`.

The AS returns the introspection result:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Client calls `GET /orders/ord-123`. The RS can pass the token validation step if:

- The `active: true` response came from a verified AS origin.
- The audience is the Orders API.
- The scope includes `orders.read`.
- The token is unexpired and meets binding conditions if any.
- Required subject metadata is valid.

**However**, returning the order is allowed only if `user-42` has read permission for `ord-123` per current data. If `ord-123` belongs to someone else and is not shared, the result is **deny**.

Now suppose the user revokes the token. The AS updates state and a new introspection returns:

```json
{"active": false}
```

If the RS is using a 30-second active cache, the API may still accept requests within that window if no invalidation exists. Once the cache expires, it must deny. This scenario shows that **active checking is a time-dependent process**, not a one-time check when the client logs in.

## 13. Test suite for "Checking Active Status"

| Scenario | Expected outcome |
| --- | --- |
| Protected route without Bearer token | 401 and Bearer challenge |
| Malformed, oversized token, or duplicate headers | Reject early; do not call AS endlessly |
| Random opaque token, AS returns `active: false` | Reject |
| HTTP 200 with `active: false` | Reject, do not mistake HTTP 200 for a valid token |
| HTTP 200 with `active: true`, valid audience/scope, sufficient resource permissions | ALLOW |
| `active: "false"` (string) | Reject due to wrong type |
| `active: 1` or missing `active` field | Reject |
| HTTP 200 but malformed JSON body | Do not authorize; report integration error |
| AS introspection returns HTTP 401 due to wrong RS credentials | Do not authorize; alert configuration error |
| AS timeout, no valid cache | Do not authorize, return dependency error response |
| Valid unexpired active cache with matching context during AS timeout | Handle per cache policy; still check aud/scope/permissions |
| Expired cache, AS timeout | Do not authorize |
| Active token, Billing `aud` on Orders request | Reject |
| Active token, right audience but missing `orders.read` | Reject 403 when appropriate |
| Active token, right aud/scope but wrong tenant or owner | Reject 403/404 per policy |
| Expired token while old `active` cache still within configured TTL | Cache must not exceed `exp`; reject |
| Token revoked right after active cache | Measure revocation delay, invalidation per SLO |
| Token revoked, cache invalidated | RS re-introspects, gets inactive, and rejects |
| DPoP/mTLS token missing valid proof/binding | Reject despite `active: true` |
| Many fake tokens sent concurrently | Rate limit/bulkhead protects AS |
| Resource Server B uses Resource Server A's cache | Do not authorize if audience/caller context mismatches |
| Client-sent `X-User-Id: admin` header | Must not be trusted as subject after introspection |

Beyond assertions, measure **introspection completion latency**, AS calls per request, cache hit ratio, missing-metadata response rate, **revocation delay from AS to RS**, and anomalies by issuer/audience. Do not log raw Bearer tokens when building metrics.

## 14. Implementation checklist

1. **Configure trusted AS:** fixed introspection endpoint, HTTPS, caller authentication method, timeouts, and response size limits.
2. **Read Bearer tokens safely:** size limits, reject malformed/duplicate headers, do not accept tokens in URLs by default.
3. **Separate active/inactive from dependency errors:** do not treat HTTP 200 as active; do not treat timeouts as `active: false`; never fail open.
4. **Boolean check:** only `active === true` passes the active step.
5. **Scope & audience checks:** audience matches API, scope suffices for operation, required metadata comes from a trusted source.
6. **Expiration and binding checks:** `exp`, time policy, sender constraints when applicable.
7. **Object authorization:** check subject/client, tenant, permission relationships, business state; do not treat scope as permission to view all data.
8. **Bounded caching:** TTL never exceeds `exp`, keyed by context, cache invalidation, and measured revocation delay.
9. **AS failure handling:** unexpired cache only if permitted; otherwise deny, return appropriate service error, and alert.
10. **Overload protection:** rate limits, connection pools, bounded retries, circuit breakers, no token logging.
11. **Clear HTTP responses:** 401 missing/invalid token, 403 insufficient scope, 403/404 missing object permission, 503 dependency unavailable.
12. **Test both results and system states:** false/true/wrong type, audience mismatch, revoke, timeout, stale cache, multi-replica sync, and permission changes.

**Conclusion:** "Checking token active status" is not merely reading a JSON field and returning a boolean. It is a **trust pipeline** among Client, Resource Server, and Authorization Server, where `active: true` confirms token status at a point in time yet **does not replace** audience, scope, expiration, presenter binding, and resource permission checks. When the AS cannot verify, the RS must **fail closed**; when caching, the revocation window must be explicitly accepted and measured.

### Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, access tokens, scopes, and authorization grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request/response and `active` field rules.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation and impact on active status.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** constraining access tokens to target Resource Servers.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure, `exp`, `aud`, `iss`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and verification checks.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proving key binding of the token presenter.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth 2.0 security guidance.
