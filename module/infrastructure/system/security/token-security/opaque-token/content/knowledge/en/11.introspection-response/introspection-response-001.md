# The active Field

When a **Resource Server (RS)** receives an **opaque access token**, the token string itself does not indicate whether it is still valid or has been revoked. In OAuth 2.0, a common mechanism for the RS to ask the **Authorization Server (AS)** is **Token Introspection**, described in **RFC 7662**. The most important field in the introspection result is **`active`**.

`active` is a **boolean value** indicating whether the Authorization Server evaluates the token as currently active at the time of inspection, according to the AS's policies and context. The two valid values are **`true`** and **`false`**. Even when receiving `active: true`, the RS must still check **audience, scope, expiration, subject, resource permissions**, and other constraints before allowing the request.

This lesson delves into the semantics, usage, and limitations of the **`active` field in the introspection response**. This is an essential part of designing a secure opaque token verification system with proper revocation, caching, and error handling.

## 1. Position of `active` in the OAuth 2.0 Architecture

In a typical flow:

1. The **Authorization Server** issues an access token after evaluating the client, delegated permissions, scope, audience, and policies.
2. The **Client** sends the access token to the **Resource Server** over a protected connection, usually in the `Authorization: Bearer ...` header.
3. The **Resource Server** sends the token to a trusted **introspection** endpoint (or uses an equivalent state lookup mechanism).
4. The **Authorization Server** returns JSON containing **`active`** and, when appropriate, related metadata.
5. The **Resource Server** uses the result to verify the token, then performs request-specific access checks.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/123 + Bearer opaque token
    RS->>AS: POST /introspect (RS được xác thực)
    AS->>AS: Kiểm tra trạng thái token và policy
    AS-->>RS: HTTP 200 + JSON {active, metadata...}
    alt active=false
        RS-->>C: Từ chối token
    else active=true
        RS->>RS: Kiểm tra audience, scope, quyền tài nguyên
        alt Đủ điều kiện
            RS-->>C: 200 OK
        else Không đủ điều kiện
            RS-->>C: 401 / 403 / 404 phù hợp
        end
    end
```

**Key takeaway:** `active` is **the AS's answer about token status**, not the RS's final authorization decision. The place that checks whether a token may be used for order number 123 is still the RS or a policy engine trusted by the RS.

## 2. Standard Definition of the `active` Field

RFC 7662 defines `active` as a boolean indicator of whether the presented token is currently active. **A successful introspection response MUST contain the `active` field**.

Minimal example when the token is inactive:

```json
{
  "active": false
}
```

Example when the token is active:

```json
{
  "active": true
}
```

A response with `active: true` may include other metadata; an example containing only `active` is structurally valid, but **may not provide enough data for the Resource Server to decide to allow an API request**.

### 2.1. What data type is `active`?

In JSON, `active` must be a **true boolean**:

| JSON Value | Valid for `active`? | How the RS handles it |
| --- | --- | --- |
| `true` | Yes | Continue with other required checks |
| `false` | Yes | Do not let the token pass the validation step |
| `"true"` | No: this is a string | Reject, log a contract error |
| `"false"` | No: this is a string | Reject, do not coerce types |
| `1` / `0` | No: this is a number | Reject |
| `null` | No | Reject |
| Missing `active` field | Not a valid successful introspection response | Do not grant access |

A common mistake in languages with flexible type coercion rules is:

```javascript
// Pseudocode: không sử dụng truthiness làm căn cứ cho phép.
if (introspection.active) {
  allowRequest(); // NGUY HIỂM nếu active là chuỗi "false".
}
```

The right approach is to check **both the exact type and exact value**:

```javascript
// Minh họa điều kiện cốt lõi trong JavaScript.
if (introspection.active !== true) {
  denyRequest();
} else {
  continueWithAudienceScopeAndResourceChecks();
}
```

An arbitrary JSON object with an `active` property must not be treated as trusted: the **response itself must come from the configured AS endpoint, protected by TLS, with appropriate authentication and HTTP/JSON validation**.

### 2.2. What does `active: true` assert?

Under typical interpretation, the AS may set `active: true` when it simultaneously determines that:

- The token was actually issued by the AS or belongs to the set of tokens the AS is responsible for verifying.
- The token has not been revoked or disabled under AS policy.
- The token is still within its validity period and has not expired.
- Other conditions that the AS applies to consider the token active are satisfied.
- The introspecting RS has sufficient permission to receive information about the token under AS policy.

**The exact definition of "active" may vary between AS implementations**. For instance, an AS may evaluate the status of an account, session, or grant when responding. One should not assume every AS checks all of these conditions unless documented in the integration contract.

`active: true` does **not** mean:

- The token is allowed to be used at every Resource Server.
- The token has all possible scopes.
- The token has permissions on all data objects of the user.
- Permissions will not change or the token will still be active on the next request.
- The caller has been authenticated as a user under the OpenID Connect protocol.
- The token is a JWT, or claims can be parsed from the opaque string.

### 2.3. `active: false` can reflect multiple cases

The AS may return `active: false` when the token:

- Does not exist in the system or is not recognized.
- Is no longer within its validity period.
- Has been revoked.
- Is disabled due to grant state, session state, or other policies.
- Is invalid or not permitted to be disclosed to the RS calling introspection under AS policy.

**The RS cannot distinguish the exact reason from `active: false` alone**. RFC 7662 recommends not disclosing additional information about inactive tokens, in order to avoid turning introspection into a token-probing tool.

If it is necessary to investigate the reason for revocation or expiration, the system should use **authorized audit and observability at the AS**. Do not add sensitive details to introspection responses for every caller.

## 3. Complete Introspection Request and Response

Suppose the reporting application `reporting-app` is issued an opaque token to read orders from `https://api.orders.example`.

The client calls the API:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_N7d3v8Qr...example...
```

The RS uses an authenticated channel to send the introspection request:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_N7d3v8Qr...example...&token_type_hint=access_token
```

Where:

- `token` is the **required** parameter per RFC 7662.
- `token_type_hint` is an **optional** hint for the AS to optimize lookup. The value `access_token` is not proof of the token's type or validity.
- The body must be encoded according to the `application/x-www-form-urlencoded` standard.
- The Basic header is an **example** for an RS configured as a confidential client; the AS may support other mechanisms such as mTLS or private-key JWT.
- The endpoint must be pre-configured and protected by HTTPS. The RS must not obtain the introspection URL from self-declared client/token data.

The response when the token is active might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "reporting-app",
  "sub": "user-42",
  "token_type": "Bearer",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000,
  "iat": 1893455700
}
```

These are **illustrative** JSON and values, not representing a real token or user. Metadata other than `active` is not required to appear in every introspection response.

### 3.1. Accompanying fields commonly used by the RS

| Field | Meaning | Processing notes |
| --- | --- | --- |
| `active` | Whether the token is active according to the AS | Required; check **boolean** |
| `scope` | Granted scope of permissions | Used for specific operations, match exact scope tokens |
| `client_id` | Application issued the token | Not identical to the user subject |
| `sub` | Subject described by the token | May be a user or client depending on grant/profile |
| `aud` | Intended Resource Server/token audience | RS must check exact target API |
| `iss` | Issuer | Combine trust configuration with metadata per contract |
| `exp` | Expiration time in Unix seconds | Do not cache longer than token expiration |
| `iat` | Time the token was issued | Apply if policy/profile requires |
| `nbf` | Time before which the token is not yet valid | Apply if provided by AS and required by contract |
| `token_type` | Token type such as Bearer | Does not replace sender constraint checks if present |

RFC 7662 also allows extended metadata. If the AS and RS require `tenant_id`, `authorization_details`, or custom attributes, they must **explicitly define names, data types, validation methods, and authorization impact**, rather than inferring them from `active`.

### 3.2. Inactive token: minimal response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

This is a **successfully processed introspection request**, concluding that **the token is inactive**. HTTP 200 must not be interpreted as "allow API".

The AS should restrict returning metadata alongside an inactive token, in order to prevent disclosing existence, subject, scope, or reason for invalidation.

### 3.3. Endpoint errors differ from inactive tokens

Suppose the Resource Server's credentials used for introspection have expired:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "error": "invalid_client"
}
```

This is only an **illustrative error response** for when the RS fails to authenticate with the AS. It is **not** a successful introspection JSON object and **not** proof that the client's token is inactive.

Distinguish:

| Result from introspection | Meaning | RS Action |
| --- | --- | --- |
| HTTP 200, JSON `{"active": true, ...}` | AS confirms the token is active | Continue checking audience/scope/permissions |
| HTTP 200, JSON `{"active": false}` | AS reports the token is inactive | Reject the token |
| HTTP 200 but `active` is missing or wrong type | Response does not conform to contract | Do not grant access; log integration error |
| HTTP 401/403 from AS | Authentication/authorization error of the introspection caller | Do not grant access; check AS credentials/policy |
| HTTP 5xx from AS | AS is experiencing an outage | Do not self-validate token; handle dependency failure |
| Timeout, TLS error, malformed JSON | Failed to obtain valid verification proof | Use unexpired cache only if policy allows; otherwise fail closed |

An API may return **503 Service Unavailable** to the client when the introspection system encounters a temporary failure. It is not required to map every AS failure to **401 invalid_token**; distinguishing the cause helps operations and proper retry handling.

## 4. From `active` to an Actual ALLOW Decision

A logical expression is:

```text
allowRequest =
    verifiedIntrospectionResponse
    AND active_is_boolean_true
    AND correctAudience
    AND requiredScopesPresent
    AND tokenTimeAndSenderBindingAcceptable
    AND principalMayAccessRequestedResource
    AND currentBusinessPolicyAllowsAction
```

Ordering helps avoid processing data when the token is not permitted.

### 4.1. Audience check

A token has `active: true` but contains:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

When this token is presented to the **Orders API**, the RS must reject it because the audience does not match. A scope named `orders.read` **does not compensate** for the token having been issued for the **Billing API**.

Audience is a logical identifier agreed upon by the AS and RS; do not check using `startsWith`, which is easily bypassed by strings such as `https://api.orders.example.attacker.test`. If the AS supports multiple audiences, exact membership matching against the granted identifier set must be performed.

### 4.2. Scope check

Token has `active: true`, correct Orders audience, but only has scope `orders.read`:

- `GET /orders/{id}` may pass the **scope step** if the API requires `orders.read`.
- `DELETE /orders/{id}` must be rejected if the API requires `orders.delete`.

`scope` typically consists of space-separated strings. **Exact element** matching is required; do not use substring matching:

```text
scopes = parseSpaceDelimitedTokens("orders.read orders.export")
assert "orders.read" in scopes
assert "orders.delete" not in scopes
```

Scope is a limit on delegated authority; it **does not by itself mean the subject can access every order**.

### 4.3. Subject and object-level permission check

Suppose trusted metadata states `sub: user-42` and scope `orders.read`. If the request wants to read order `ord-999` belonging to `user-99`, the RS still needs to reject it unless there is sharing permission, administrative delegation, or an applicable policy.

```text
allowReadOrder =
    tokenValidatedForOrdersAPI
    AND hasExactScope("orders.read")
    AND order.tenantId in verifiedPrincipal.allowedTenants
    AND (
        order.ownerId == verifiedPrincipal.subject
        OR sharingPolicy.grantsRead(verifiedPrincipal, order)
    )
```

Subject, client, and tenant must be determined from trusted sources. Do not use client-declared `X-User-Id` or `X-Tenant-Id` to bypass permission checks.

### 4.4. Cases where the RS lacks required metadata

The AS might return only `{"active": true}`. This response satisfies the minimum requirement of RFC 7662, but if the RS requires checking audience and scope and they are not provided, **the RS lacks sufficient grounds to ALLOW**.

How to handle:

1. Agree on **minimum metadata** in the AS–RS contract for each API.
2. An **equivalent trust binding** mechanism may be applied if clearly designed in the architecture.
3. When evidence of a mandatory condition is missing, **deny or return an integration error**, do not assume the token has all permissions.

This principle does not contradict `active: true`: the AS is confirming token status; the RS still needs to verify **permission to use the token in its own context**.

## 5. How does `active` relate to expiration and revocation?

An access token can change state as time or policies change. For many AS implementations, active status is evaluated from server data sources.

```mermaid
stateDiagram-v2
    [*] --> ChuaPhatHanh: Chưa tồn tại / chưa được cấp
    ChuaPhatHanh --> DangHoatDong: AS cấp token hợp lệ
    DangHoatDong --> HetHan: Đến thời hạn
    DangHoatDong --> BiThuHoi: Revoke token / grant
    DangHoatDong --> KhongHopLeTheoChinhSach: Policy / session không còn cho phép
    HetHan --> [*]
    BiThuHoi --> [*]
    KhongHopLeTheoChinhSach --> [*]
    note right of DangHoatDong: Thường active = true theo ngữ cảnh AS
    note right of BiThuHoi: active = false nếu AS đánh giá token đã thu hồi
```

This diagram is a **mental model**, not a state machine that RFC 7662 mandates every AS to implement. A token may also **not yet be within its validity time** or not be disclosed to the caller, and the AS may return `active: false` depending on policy. Do not infer the ability to "reactivate" a revoked token from the state example.

### 5.1. Expired token

If the AS determines the token has expired, introspection usually reports `active: false`. If the response includes `exp`, this value is a **Unix seconds timestamp**, for example:

```json
{
  "active": true,
  "exp": 1893456000
}
```

Even when the AS returns active status, the RS can use `exp` to cap caching and enforce time conditions required by the RS contract.

**Do not confuse `exp` with `expires_in`**: `exp` is an absolute timestamp; `expires_in` in the token endpoint response indicates the number of valid seconds from a time related to token issuance.

### 5.2. Revoked token

Under RFC 7009 or AS administrative mechanisms, a token can be invalidated before `exp`. A fresh introspection call will be able to see this state and return `active: false`.

Example: a client receives a token valid for 10 minutes. After 2 minutes, the user revokes permission. If the RS **introspects directly**, the next request can be rejected according to the new state. If the RS **caches the active result**, the token may still be accepted until the cache expires or is invalidated.

Therefore, **`active: true` is only a snapshot of state at the time of introspection or when the cache entry was written**, not an immutable guarantee for the lifetime of the token.

### 5.3. Distinguishing revoke, logout, and permission changes

- **Token revocation**: causes the token or related grant to no longer be accepted by the AS under policy.
- **Client logout**: may only delete the local token or end the session; does not automatically guarantee all tokens are revoked.
- **Resource permission changes**: the RS may deny a record even though the token is still `active: true`, because permissions on the record have changed.

The design must specify which events cause `active` to turn false at the AS and which events are evaluated directly by the RS at the business authorization layer.

## 6. Caching `active: true` and Revocation Latency

Calling introspection for every API request increases round trips and dependency on the AS. The RS/gateway can cache responses, but **cache is point-in-time state data**, so expiration must be set carefully.

### 6.1. 30-second example

| Time | Event | Possible behavior |
| --- | --- | --- |
| 10:00:00 | RS queries AS; receives `active: true`; caches 30 seconds | Token is considered active |
| 10:00:01 | User revokes token at AS | AS considers token inactive |
| 10:00:10 | RS receives old token again | May still use cached `active: true` |
| 10:00:30 | Cache expires, RS introspects again | AS returns `active: false`, RS rejects |

If the system requires revocation to take effect in under **5 seconds**, merely using a **30-second** cache without active invalidation will not meet the requirement. TTL must derive from security goals, data sensitivity, and AS operational capacity.

### 6.2. TTL rules

When `exp` is present, a simple bounding formula:

```text
timeRemaining = max(0, exp - now - allowedClockSkewMargin)
cacheTtl = min(configuredPositiveCacheTtl, timeRemaining)
```

Where:

- `exp` and `now` are both in Unix seconds.
- `configuredPositiveCacheTtl` is the limit set by internal policy.
- `allowedClockSkewMargin` is a safety margin to avoid caching past expiration due to clock skew.
- When `exp` is absent, a **finite maximum TTL** per contract must be used, or caching omitted for sensitive APIs.

If the token will expire in 12 seconds but the cache is configured for 60 seconds, **the active conclusion cannot be kept for 60 more seconds**.

### 6.3. Cache key and usage scope

A reference cache key:

```text
cacheKey = HMAC(cacheSecret, rawToken)
           + issuerNamespace
           + resourceServerOrCallerContext
```

This helps prevent leaking raw tokens through logs/cache keys and avoids using an introspection result for the wrong Resource Server. Cached metadata must also be protected, not just the key. **Every request must still check audience, scope, and resource permissions**, even when the `active` result comes from cache.

An RS must not take an `active: true` result from API A to automatically grant permission at API B. With an AS that scopes information by caller/audience, cache context is even more critical.

### 6.4. Should `active: false` be cached?

Short-lived **negative caching** can be used to reduce load on the AS when the same invalid token is sent repeatedly. However, caution is required:

- An AS may evaluate a token **not yet within its validity period** as inactive; caching false for too long could cause the token to be rejected after it becomes valid.
- Random fake tokens can fill the cache with countless different keys.
- Do not use negative cache for **timeouts, TLS errors, HTTP 5xx, or RS authentication errors**: those are not valid `active: false` responses.
- If implemented, cap TTL, capacity, and scope per contract; do not treat a false result as an exact explanation of the cause.

### 6.5. Active invalidation

The AS can emit revocation events for the RS/gateway to clear token or related grant caches. When there are multiple replicas/regions, handle:

1. Duplicate or out-of-order events without "reviving" a revoked token.
2. Disconnected replicas or missed events; caches still need a finite TTL and resynchronization mechanism.
3. Appropriate cache keys/hashes, without broadcasting raw Bearer tokens on buses/logs.
4. Monitoring the time from when the AS records revocation state to when RS instances actually reject the token.

**Successful revocation at the AS does not automatically prove all RS instances see `active: false`.** Latency must be measured and end-to-end behavior tested at the API.

## 7. Handling Introspection Errors with Fail-Closed Principle

A Resource Server receiving `active` from the AS over the network must prepare for DNS errors, TLS errors, timeouts, wrong credentials, AS overload, malformed JSON, or missing metadata.

**Fail closed** means **do not grant access when required verification evidence is missing**. It does not require every system error to return HTTP 401: dependency errors can return 503 so clients and operations can distinguish them.

| Situation | Can access be allowed? | Appropriate behavior |
| --- | --- | --- |
| `active: true` from trusted AS, sufficient metadata | Possibly, after checking full policy | Continue authorization |
| `active: false` | No | Reject token |
| HTTP 200 but missing `active` | No | Report contract/invalid response error |
| `active: "false"` or `active: 1` | No | Reject due to wrong type |
| HTTP 401 from introspection endpoint | No | Check RS credentials with AS |
| AS timeout, no valid cache | No | Return service error and alert |
| AS timeout, unexpired cache in right context | Per policy | May use cache, accepting revocation delay |
| AS timeout, only expired cache | No | Do not reuse stale state |
| Gateway provides metadata without origin guarantee | No | Authenticate gateway or re-verify token |
| `active: true` but wrong audience | No | Reject at current API |

Do not use the approach "**when AS fails, default active=true**". That is a security incident, not an availability mechanism.

### 7.1. Reducing cost and protecting AS from overload

For high-traffic APIs, combine:

- **Clear timeouts** and bounded retries; do not retry infinitely on the request path.
- **Connection pooling**, concurrency limits on introspection, and conditional circuit breakers.
- **Rate limiting** before introspection so random tokens do not cause a request storm to the AS.
- **Request coalescing** when multiple concurrent requests arrive for the same token/cache key.
- **Short cache TTL** aligned with revocation targets and token expiration.
- **Metrics and alerts** for timeout rate, 5xx rate, RS authentication failures, cache hit/miss, p95/p99 latency.
- **Do not log raw tokens**, introspection credentials, or full responses containing sensitive data.

Performance optimizations must not drop the `active` condition or independent authorization checks.

## 8. Pseudocode for Handling `active` Properly

Suppose the Orders API requires audience `https://api.orders.example` and scope `orders.read`. Processing flow description:

```text
function authorizeGetOrder(request):
    route = strictRoutePolicy("GET", "/orders/{id}")
    if route missing:
        return denyByDefault()

    token = parseExactlyOneBearerToken(request.headers)
    if token missing or malformed or tooLarge:
        return 401 with Bearer challenge

    introspection = trustedIntrospectionOrUnexpiredCache(
        token,
        configuredAs,
        ordersResourceContext
    )

    if introspection unavailable:
        return 503              # không cấp quyền
    if introspection.active is not boolean true:
        return 401              # inactive hoặc phản hồi không hợp lệ

    if !confirmedAudience(introspection, "https://api.orders.example"):
        return 401
    if !requiredMetadataAndTimeConstraintsValid(introspection):
        return 401
    if !senderConstraintSatisfiedIfRequired(introspection, request):
        return 401

    grantedScopes = parseSpaceDelimitedScopes(introspection.scope)
    if "orders.read" not in grantedScopes:
        return 403 with insufficient_scope

    principal = trustedPrincipal(introspection)
    order = ordersRepository.findForAuthorizedTenant(
        principal, request.path.orderId
    )

    if order missing:
        return 404
    if !businessPolicy.canRead(principal, order):
        return 403 or 404 according to API resource policy

    return 200 with permitted order fields
```

This is **pseudocode** illustrating responsibilities, not complete implementation code. In a real program, clearly specify:

- **Trust source**: fixed AS URL, HTTPS, client authentication/mTLS, and response contract.
- **JSON validation**: successful response must be a valid object with `active` of exact boolean type; other required fields must be valid per policy.
- **Cache**: do not use expired entries; bind issuer and context; do not extend past `exp`.
- **Audience**: exact match on API identifier, do not use URL prefix.
- **Scope**: exact match on each scope, do not use substring.
- **Subject and tenant**: determine properly per OAuth flow and trusted metadata.
- **Record permissions**: query/check at the data layer or policy engine, with measures to prevent cross-tenant access.

### 8.1. Returning meaningful HTTP statuses

On the **Resource Server receiving a Bearer token** (RFC 6750):

- **401 Unauthorized** is typically used when a valid token is missing, rejected, expired, or revoked.
- **403 Forbidden** is typically used when the token is valid but lacks sufficient scope; may include `insufficient_scope`.
- **403 or 404** depending on policy when the principal lacks permission on a specific resource.
- **503 Service Unavailable** can be used when the AS is temporarily unable to provide verification results, while **not granting access**.

Example invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example valid token lacking operation permission:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Do not confuse a 401 from AS introspection with a 401 from the RS to the client**: one can be an authentication error of the RS itself when calling the AS, while the other informs the client that its API request was not successfully authenticated.

## 9. Common Mistakes with the `active` Field

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Looking only at HTTP 200 from introspection | Inactive tokens may still be accepted | Read and check boolean `active` |
| Using truthiness of `active` | String `"false"` can be treated as true | Match **`=== true`** or equivalent |
| Allowing when `active` is missing | Bypasses RFC 7662 contract | Reject invalid responses |
| Treating `active: true` as sufficient to ALLOW | Skips audience, scope, resource permissions | Check all conditions independently |
| Guessing reason from `active: false` | Leaks or misreports token state | Treat false as invalid result, use separate audit |
| Using expired active cache | Continues accepting revoked/expired tokens | Short TTL, bound by `exp`, invalidation |
| Treating timeout as `active: false` | Loses distinction between AS error and token status | Return separate dependency error, fail closed |
| Treating timeout as `active: true` | Opens access when AS fails | Block requests if lacking valid cache |
| Trusting `active` from self-declared client headers | Metadata easily spoofed | Trust AS endpoint and authenticated channel |
| Caching API A introspection for API B | Token used for wrong audience | Context-scoped cache, check aud every request |
| Parsing opaque token like JWT | Trusts untrusted claims | Query state at AS or equivalent mechanism |
| Not checking record-level permissions | Cross-user/cross-tenant access vulnerability | Object-level authorization at RS |

## 10. Test Matrix for `active` and Processing Branches

| Test case | Expected result |
| --- | --- |
| Token exists, unexpired, and AS returns `active: true` | Continue checking audience/scope/authorization |
| AS returns `active: false` | Reject token |
| AS returns HTTP 200 but JSON has no `active` | Reject, report response error |
| AS returns `"active": "false"` | Reject because string differs from boolean |
| AS returns `"active": 1` | Reject due to wrong type |
| AS returns `"active": null` | Reject |
| AS returns broken JSON or inappropriate Content-Type | Do not grant access; handle contract error |
| AS returns HTTP 401 due to wrong RS credentials | Do not grant access; alert integration error |
| AS timeout, RS has no valid cache | Do not grant access, dependency error |
| AS timeout, RS has unexpired active cache | Handle per cache policy; still check all other conditions |
| Token revoked, RS cleared cache | AS returns inactive; RS rejects |
| Token revoked immediately after active cache hit | Measure actual revocation latency per TTL/invalidation |
| Token `active: true`, `aud` belongs to Billing, Orders request | Reject due to audience mismatch |
| Token `active: true`, right aud, missing scope | Reject due to insufficient operation permission |
| Token `active: true`, right aud and scope but wrong tenant | Reject due to resource permission |
| Token `active: true` and all policies satisfied | Allow request within granted data limits |
| Client sends `X-Token-Active: true` | Ignore spoofed metadata; still introspect |
| RS uses introspection result from untrusted issuer | Reject |
| Two APIs share AS but have different audiences | Do not cross-use results to skip aud checks |
| Token near `exp`, configured cache TTL is long | Cache must not exceed token expiration |
| AS attacked with many random tokens | Rate limit, concurrency limit, do not fail open |

Tests should run across multiple replicas and under conditions of high AS latency, partial failures, cache disconnection, and delayed revocation sync. Besides pass/fail, measure **introspection p95/p99 latency, cache hit/miss, count of false/invalid responses, count of dependency errors**, and **actual time until revocation takes effect at the RS**.

## 11. AS–RS Integration Checklist for the `active` Field

1. **Agree on introspection source**: trusted AS URL, HTTPS, client authentication, and RS authorization.
2. **Standard boolean check**: only `active === true` allows proceeding to subsequent steps.
3. **Separate protocol errors from inactive tokens**: HTTP 401/5xx/timeout is not `{"active": false}`.
4. **Define required metadata**: audience, scope, subject/client, expiration, and sender binding depending on API/token type.
5. **Check request-level permissions**: do not allow everything just because the token is active.
6. **Design TTL and invalidation**: positive cache must not exceed `exp` or revocation SLA; never use expired cache.
7. **Establish policy when AS fails**: properly conditioned cache fallback, bounded timeout/retry, fail closed.
8. **Protect sensitive state**: do not log tokens, introspection credentials, full metadata responses, or put tokens in URLs.
9. **Monitor security and operations**: measure revocation latency, safe deny reasons, and endpoint health.
10. **Test false, true, and infrastructure failures**: including malformed responses, wrong audience, missing scope, and resource permissions.

**Conclusion:** `active` is the first milestone in an **introspection response**: it tells whether **the AS currently recognizes the token as active**. Only when `active` is **boolean `true` from a trusted source** should the RS proceed to check **audience, scope, expiration, sender constraints, and resource permissions**. When `active: false`, valid proof is missing, or the AS fails, the system must **deny access under a fail-closed policy**, while designing caching so as not to prolong the use of revoked tokens.

### Related Standards Documents

- **[RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662):** defines `active`, introspection request/response, and endpoint protection.
- **[RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749):** roles, access tokens, scopes, and authorization grants.
- **[RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750):** Bearer token, `invalid_token`, `insufficient_scope`, and `WWW-Authenticate`.
- **[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009):** token revocation mechanism and validity lifecycle.
- **[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707):** scoping tokens to target Resource Servers.
- **[RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519):** JWT format/claims for comparison with opaque tokens.
- **[RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700):** security guidance and token lifecycle.
