# Protecting Endpoints

In the **Resource Server** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, this lesson explains how to **protect individual API endpoints** using opaque access tokens in OAuth 2.0. The Resource Server (RS) must verify token validity via **introspection** with the Authorization Server (AS), and then decide access rights based on **audience, scope, subject or client identity, action, data object, and tenant**. Protecting endpoints also involves lifetime, token revocation, introspection result caching, and fault tolerance.

**Learning objectives:** after this lesson, you can build a route protection policy table, organize an authentication and authorization middleware pipeline, return context-appropriate HTTP status codes, prevent cross-resource access bugs, and test both AS disconnect scenarios and revoked tokens.

## 1. What Does "Protecting Endpoints" Mean?

An **endpoint** is a specific entry point of an API, usually identified by **HTTP method + path**, for example:

- `GET /v1/orders`: retrieve orders list.
- `GET /v1/orders/{orderId}`: read a single order.
- `POST /v1/orders`: create an order.
- `PATCH /v1/orders/{orderId}`: update an order.
- `DELETE /v1/orders/{orderId}`: delete an order.

Protecting an endpoint means ensuring **only verified and authorized requests** can reach the business logic processing resources. Merely "having a token" is insufficient: the token may not exist, may be expired, revoked, meant for another API, or lack permissions for the specific object.

For example, a token granted scope `orders:read` for Orders API may fit `GET /v1/orders/{id}` yet is **insufficient** to call `DELETE /v1/orders/{id}`. Even when a GET endpoint allows scope `orders:read`, user A still cannot automatically read an order belonging to user B unless policy allows it.

### Four Verification Layers

| Layer | Question | Trustworthy data source |
| --- | --- | --- |
| **Token verification** | Is the opaque access token still active? | AS via introspection or unexpired verified result cache |
| **Token usage boundary** | Is the token intended for Orders API? | AS-confirmed audience and RS configuration |
| **Operation permission** | Which scopes does this endpoint need? | Scope metadata from AS and endpoint policy |
| **Resource permission** | Is the subject/client permitted to act on this record or tenant? | Trusted identity plus server-side policy and business data |

The **Authorization Server** is responsible for confirming token validity and supplying metadata; the **Resource Server** is responsible for applying endpoint and resource policies. An `active: true` result from the AS does not automatically replace the other three verification layers.

## 2. Identifying Which Endpoints Are Public vs. Protected

The first design step is **listing every endpoint** and setting default access permissions.

| Endpoint | Classification | Authentication and authorization requirements |
| --- | --- | --- |
| `GET /health/live` | Internal probe | May not require bearer token; restrict by network path or monitoring plane |
| `GET /v1/products/public` | Public | No bearer token required, yet still needs rate limits and input validation |
| `GET /v1/orders` | Protected | Active opaque access token, `aud=orders-api`, `orders:read`, and filtered by subject |
| `GET /v1/orders/{id}` | Protected | Same as above, plus permission check to read order `id` |
| `POST /v1/orders` | Protected | `orders:write` and order-creation policy |
| `PATCH /v1/orders/{id}` | Protected | `orders:write` and permission to edit that specific order |
| `DELETE /v1/orders/{id}` | Sensitive | `orders:delete`, privileged policy, and possibly fresh check per risk level |
| `GET /v1/admin/audit` | Privileged | Dedicated admin scope/permissions, exact audience, and organization constraints |

This table is an **example policy**, not mandatory OAuth scopes or paths.

### Default Deny Principle

A secure policy:

1. **Default every unclassified endpoint to protected**, disallowing access until explicit authentication and authorization rules exist.
2. Mark as `public` only endpoints genuinely containing no protected data or operations.
3. Apply rules to both **method and route**. A public `GET /orders` does not make `DELETE /orders` public.
4. Never accidentally skip permissions for new endpoints, route aliases, `/v2` versions, or `HEAD`/`OPTIONS` methods.
5. Probe routes for load balancers should be restricted by network/mesh and return minimal info; never expose configuration or sensitive info via health endpoints.

A route can be intentionally public yet still need abuse protection, input validation, and protection of returned data.

## 3. Processing Flow of a Protected Request

Suppose a user received an opaque access token with scope `orders:read` and audience `orders-api`. They send:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-random-access-token
Accept: application/json
```

The pipeline should route the request through checks before calling the handler:

```mermaid
flowchart TD
    A["HTTP request tới Orders API"] --> B["Khớp method + route và policy"]
    B --> C{"Route có được khai báo public?"}
    C -->|Có| P["Kiểm tra đầu vào và xử lý public handler"]
    C -->|Không| D{"Có một Bearer token đúng cú pháp?"}
    D -->|Không| E["401 + WWW-Authenticate"]
    D -->|Có| F{"Có introspection cache còn hạn?"}
    F -->|Không| G["AS: introspection qua TLS, RS tự xác thực"]
    F -->|Có| H["Metadata token đã xác minh"]
    G --> I{"Response hợp lệ?"}
    I -->|Timeout/5xx/JSON sai| X["Không cấp quyền; lỗi tạm thời"]
    I -->|Hợp lệ| H
    H --> J{"active=true và audience hợp lệ?"}
    J -->|Không| E
    J -->|Có| K{"Scope cho phép method/route?"}
    K -->|Không| L["403 Forbidden"]
    K -->|Có| M{"Policy chủ thể, tenant, đối tượng cho phép?"}
    M -->|Không| L
    M -->|Có| N["Gọi business handler, trả dữ liệu được phép"]
```

This flow illustrates the decision points. Data lookup order, permission matching, and responses concealing resource existence may vary per API policy, yet **no unauthorized side effects may occur before required conditions are verified**.

## 4. Reading Bearer Tokens Properly at the API Entry

Under **RFC 6750**, the standard way to send a bearer access token is the HTTP Authorization header:

```http
Authorization: Bearer <access-token>
```

The RS should strictly control token reading:

- Use **HTTPS** at all required trust boundaries, protecting tokens both on gateway connections and required internal connections.
- Accept exactly **one** method and one token value per endpoint contract. Never pick "the first token" when headers are duplicated, malformedly concatenated, or carry multiple conflicting credentials.
- Set **header/token size limits** to prevent huge requests from exhausting resources, without assuming opaque tokens have a fixed length.
- Never treat arbitrary strings as JWTs; never decode opaque tokens to obtain permissions.
- Never write raw tokens to logs, URLs, traces, crash dumps, metrics, or error messages.
- If the API supports only the Authorization header, reject sending tokens in query parameters. Tokens in URLs easily leak via access logs, history, and observability systems.

A request missing a token must be denied **before** any handler is allowed to read or modify sensitive data.

### Avoiding Confusion Among Cookies, Bearer, and CORS

An API might support session cookies for browsers, bearer access tokens for OAuth clients, or both. When multiple mechanisms exist, define an **explicit authentication policy**: which endpoint accepts which method, how to handle both credentials appearing together, and how to apply CSRF protection for cookies.

**CORS does not prove the caller has OAuth authorization.** CORS only restricts browser response reading in specific scenarios; `curl` or a backend service can still send HTTP requests. Never equate "allowed Origin" with "valid token".

`OPTIONS` requests used in CORS preflight can be handled by a separate policy without requiring a bearer token; that **does not** turn the corresponding business method into a public endpoint.

## 5. How Does the Resource Server Call Introspection?

An opaque access token is a string whose claims the RS is not expected to read on its own. In this lesson's model, the RS calls the AS's **token introspection endpoint** under **RFC 7662**.

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-access-token&token_type_hint=access_token
```

- `token` is the value the RS received from the client; send it only to the **preconfigured trusted AS**.
- `token_type_hint` is an optional hint, not proof of a valid token.
- The Basic header in this request uses the **RS's credential to authenticate to the AS**, different from the access token the client sent to the API. The AS may support other methods such as mTLS per contract.
- The connection must use **TLS**, verify peer identity, and never let the client pick the introspection endpoint via an arbitrary URL. Doing so could cause the RS to send bearer tokens to an attacker's server.

### Example Active Token Introspection

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
```

Under RFC 7662, `active` is the core field in the response. Fields such as `scope`, `sub`, `client_id`, `aud`, `exp` may be supplied depending on the AS and the RS's metadata-viewing permissions. `iat` and `exp` represent Unix time in seconds. The timestamps above only illustrate formatting and are 900 seconds apart.

**`active: true` only indicates that the AS considers the token active under its verification policy.** The RS must still verify metadata matching the endpoint.

### Inactive Tokens and Introspection Errors Are Two Different Things

If the AS receives a valid introspection request, yet the token is expired, revoked, non-existent, or inactive per policy:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP `200` here means **the introspection endpoint processed the request successfully**, yet the token is not accepted.

If the AS times out, returns `5xx`, malformed JSON, lacks the `active` field, or the RS's credential is rejected, the RS **does not have a valid fresh verification result**. Never turn these cases into `active: true`.

The RS also needs to verify that `active`'s data type is a real boolean. Do not accept the string `"true"` or an arbitrary object as a true boolean value; avoid programming language logic where any non-empty string counts as truthy.

## 6. Audience: Is This Endpoint Allowed to Receive the Token?

Audience (`aud`) specifies which Resource Server or resource the token is intended for. **The same AS** can issue tokens for Orders API and Billing API, yet API A's token is not implicitly valid at API B.

Example:

| API | Accepted audience | Example scopes |
| --- | --- | --- |
| Orders API | `orders-api` | `orders:read`, `orders:write`, `orders:delete` |
| Billing API | `billing-api` | `invoices:read`, `invoices:pay` |
| Reports API | `reports-api` | `reports:read` |

If a token has `active: true`, `scope: "orders:read"`, and `aud: ["billing-api"]`, Orders API must **reject** the token due to mismatched audience.

The RS needs to know its valid audience upfront via configuration/contract with the AS. If returned metadata is insufficient to verify audience per system policy, never infer that `active: true` means the token works for every API.

Under **RFC 8707**, clients can use `resource` when requesting tokens at the AS if supported; the AS can constrain audience to the target resource. Checking at the RS is a vital line of defense, even when the AS already enforced policy at issuance.

### Preventing Token Substitution and Confused Deputy

An attacker could hold a valid access token for a less sensitive API and try sending it to a more sensitive API. If the RS only looks at `active: true`, it could mistakenly accept another resource's token. Audience checks prevent this class of bug.

In microservices architectures, do not arbitrarily forward Orders API's bearer token to call Billing API. Systems must use appropriate service credentials/authorization or supported token exchange/delegation mechanisms when user context must be preserved.

## 7. Scope: Which Operation Permissions Does the Endpoint Need?

Scope describes the range of permissions granted by the AS. The RS's policy maps **HTTP method + route** to required scopes.

Example:

```yaml
# Minh họa policy của ứng dụng, không phải schema chuẩn OAuth.
routes:
  - method: GET
    path: /v1/orders
    required_scopes: [orders:read]
  - method: GET
    path: /v1/orders/{id}
    required_scopes: [orders:read]
  - method: POST
    path: /v1/orders
    required_scopes: [orders:write]
  - method: PATCH
    path: /v1/orders/{id}
    required_scopes: [orders:write]
  - method: DELETE
    path: /v1/orders/{id}
    required_scopes: [orders:delete]
```

Suppose a token has scope `orders:read`. The RS may allow continuing to evaluate `GET /v1/orders/123`, yet must reject `DELETE /v1/orders/123` due to lacking `orders:delete`.

### Comparing Scopes by Distinct Token

RFC 7662 represents `scope` as a string containing space-separated values. The RS must split scopes into a token set and match **exactly**:

```text
granted_scope_string = "orders:readonly reports:read"

granted_scopes = split_by_space(granted_scope_string)

contains(granted_scopes, "orders:read") == false
```

**Never use substring search** such as `scope.includes("orders:read")` because `orders:readonly` could be mistaken for `orders:read`.

For endpoints requiring multiple scopes, policy must explicitly define **AND** (must have all) vs. **OR** (one of the scopes). Never let a library infer an OR condition when the design requires AND.

### Scope Is Insufficient for Record-Level Permissions

Scope `orders:write` may indicate the granted operation type yet does not decide whether the user is permitted to edit **order 123**. That requires checking object-level policy, such as who owns the order, which tenant owns it, and whether the order is locked.

## 8. Protecting Specific Resources and Tenants: Preventing IDOR/BOLA

A common security flaw is an API checking only active token and right scope, then using the client-sent `orderId` to read arbitrary data.

Example of an attacker with a valid token:

```http
GET /v1/orders/456 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <valid-token-for-user-123>
```

If order 456 belongs to `user-456`, the RS must deny even if the token has `orders:read`. This is **Broken Object Level Authorization (BOLA)**, often referred to as IDOR.

### How to Check Properly

The RS needs to rely on **verified identity** and **server-side data**:

```text
principal = {
    subject_id: "user-123",
    client_id: "orders-web",
    tenant_id: "tenant-A"  # do policy/tin cậy xác định, không chỉ đọc header
}

order = DB.findById("456")
if order does not exist:
    deny_or_not_found()

if order.tenant_id != principal.tenant_id:
    deny_or_concealed_not_found()

if order.owner_id != principal.subject_id
   AND not policy.canReadOthersOrders(principal, order):
    deny_or_concealed_not_found()
```

In multi-tenant systems, **tenant and ownership can be placed directly into query predicates** to avoid fetching the wrong data:

```sql
SELECT order_id, owner_id, tenant_id, amount
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_subject_id;
```

The query illustrates only the case where users may read only their own orders. For customer support or administrative permissions, separate rules, trusted role/attribute checks, and auditing are required.

**Never take client-set `X-Tenant-ID` or `X-User-ID` as the sole basis.** Headers or paths may describe the *requested* tenant, while the RS must verify whether the caller is allowed to access that tenant.

### User Permissions vs. Workload Permissions

With the Authorization Code Grant, metadata usually reflects the authorizing user. With the Client Credentials Grant, the token typically represents a **client/service principal**, with no end user logged in directly.

Therefore, an endpoint requiring "only the order owner may edit" must not arbitrarily treat a workload's `client_id` as a user's `sub`. Model principals according to the AS-verified subject type and appropriate business policy.

## 9. Middleware Architecture for Consistent Endpoint Protection

An implementation may separate responsibilities into layers:

```text
Router / Route Policy
    |
    v
BearerTokenExtractor
    |
    v
IntrospectionClient + SafeCache
    |
    v
TokenValidation (active, audience, expiry, trusted issuer context)
    |
    v
ScopePolicy (method + route)
    |
    v
ResourcePolicy (owner, tenant, attributes, business rules)
    |
    v
Business Handler
```

Most bugs stem from a new route bypassing one of the layers above. Thus, middleware should be attached **centrally and deny by default**; handlers implement only the resource checks that generic middleware cannot know.

### Pseudocode for Handling Endpoint GET /orders/{id}

```text
function getOrder(request):
    policy = routePolicies.lookup(request.method, request.route)
    if policy is missing:
        return 403   # Hoặc chặn từ router; không mặc định public

    if policy.isPublic:
        return publicHandler(request)

    bearer = extractExactlyOneBearerToken(request)
    if bearer is missing_or_invalid:
        return 401 with WWW_Authenticate_Bearer

    verification = introspectOrUseFreshCache(bearer, thisResourceServer)

    if verification is NetworkError or verification is ProtocolError:
        return 503  # Không thể xác minh, không cho qua

    if verification.active is not true:
        return 401 with invalid_token

    if not matchesTrustedAudience(verification.aud, "orders-api"):
        return 401 with invalid_token

    if verification.exp is provided and trustedNow() >= verification.exp:
        return 401 with invalid_token

    if not hasAllScopes(verification.scope, policy.requiredScopes):
        return 403 with insufficient_scope

    principal = buildPrincipalFromTrustedMetadata(verification)
    # Không suy rằng client_id là user_id.

    # Phải ràng buộc quyền trên tài nguyên bằng dữ liệu phía server.
    order = database.findOrder(request.path.orderId)
    if order is None:
        return 404

    if not canReadOrder(principal, order):
        return 403  # Hoặc 404 để che sự tồn tại, theo policy

    return 200 with serializeAuthorizedFields(order, principal)
```

This is **pseudocode**, not a specific OAuth/Express/Spring library. In production, fetching the order can incorporate permission predicates directly into the query to avoid misreading tenants. Do not forget **field-level authorization**: someone permitted to read an order is not necessarily allowed to see every field such as internal notes, payment account numbers, or others' personal info.

### TypeScript Example: Standalone Permission Decision Function

To avoid framework coupling, a pure function can evaluate metadata **already verified by introspection**:

```typescript
type TokenEvidence = {
  active: boolean;
  aud?: string | string[];
  scope?: string;
  exp?: number;
  sub?: string;
  client_id?: string;
};

type RouteRule = {
  audience: string;
  requiredScopes: string[];
};

type Decision = "allow" | "invalid_token" | "insufficient_scope";

function decideTokenAccess(
  evidence: TokenEvidence,
  rule: RouteRule,
  nowSeconds: number
): Decision {
  if (evidence.active !== true) return "invalid_token";

  const audiences =
    typeof evidence.aud === "string"
      ? [evidence.aud]
      : Array.isArray(evidence.aud) ? evidence.aud : [];

  if (!audiences.includes(rule.audience)) return "invalid_token";

  // Nếu hợp đồng AS đòi exp, hãy từ chối khi exp bị thiếu.
  if (evidence.exp !== undefined) {
    if (!Number.isFinite(evidence.exp) || nowSeconds >= evidence.exp) {
      return "invalid_token";
    }
  }

  const grantedScopes = new Set(
    (evidence.scope ?? "").trim().split(/\s+/).filter(Boolean)
  );

  if (!rule.requiredScopes.every(s => grantedScopes.has(s))) {
    return "insufficient_scope";
  }

  return "allow";
}
```

**Limitations of the example:** the function above checks only a subset of metadata; **it does not perform introspection, does not authenticate the AS, does not check object-level policy**, and is insufficient to protect a production application on its own. Callers must safely parse introspection responses, enforce `exp` policy when absent, verify issuer/AS, and handle network errors separately; invoke the handler only after the resource decision passes.

### Checking Permissions for Every State-Changing Operation

For `POST`, `PATCH`, `PUT`, and `DELETE`, the RS must place checks **before side effects** and usually inside a transaction or alongside update predicates to prevent race bugs:

```sql
UPDATE orders
SET status = 'cancelled'
WHERE order_id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_subject_id
  AND status = 'pending';
```

The updated row count must be checked. Permissions can change while a request is in flight; design transactions/policies aligned with the operation's risk level.

## 10. HTTP 401, 403, 404, and AS Errors: Using the Right Semantics

An RS typically uses these codes for protected endpoints:

| Scenario | Typical API response | Notes |
| --- | --- | --- |
| Missing bearer token | `401 Unauthorized` | With `WWW-Authenticate: Bearer` |
| Non-existent, expired, or revoked token | `401 Unauthorized` | May add `error="invalid_token"` |
| Active token yet not meant for this API | Reject, typically `401`/`invalid_token` per policy | Do not accept wrong-audience tokens |
| Valid token yet missing scope | `403 Forbidden` | `error="insufficient_scope"` per RFC 6750 |
| Token has scope yet not allowed to view this order | `403` or `404 Not Found` | `404` is useful when concealing resource existence |
| Non-existent URL | `404 Not Found` | Do not let fallback routes bypass policies |
| AS timeout or `5xx` error, no unexpired cache | Usually `503 Service Unavailable` | Operational outage, not active/invalid token |
| Malformed introspection metadata | Temporary reject or system error report | Do not interpret invalid JSON as active |

Example missing token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Example invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

`400` may be used for requests with invalid bearer submission syntax per RFC 6750. The API contract must remain consistent, avoiding responses containing secrets or sensitive info about other tokens. Distinguish **HTTP 200 from AS with `active:false`** from **HTTP 401 returned by RS to API client**.

Do not return `401 invalid_token` when the RS merely encounters **introspection disconnection**: this conflates "unable to check" with "checked and token is bad", which can cause clients to race requesting new tokens and worsen an outage.

## 11. Caching Introspection Results: Performance vs. Revocation Risk

RSs often cache introspection to avoid calling the AS on every API request. Caching must be treated as **part of security policy** because token validity can change after storage.

### 11.1. Cache Keys Must Include Context

Example internal cache key:

```text
cache_key =
  introspection_issuer_id
  + ":" + resource_server_id
  + ":" + policy_version
  + ":" + HMAC_SHA256(cache_secret, raw_access_token)
```

HMAC is **one implementation option** to keep raw tokens out of keys/logs; secret keys and rotation policies must be managed. If the AS authorizes introspection metadata per caller, do not reuse one RS's result for another RS without an allowing contract.

Caches should store only required metadata fields, with TTL, capacity limits, access controls, and proper eviction mechanisms. Never place bearer tokens into metric labels or traces.

### 11.2. TTL Must Not Exceed Remaining Token Lifetime

An illustrative policy when `exp` is provided:

```text
remaining_seconds = exp - trusted_now_seconds - clock_margin_seconds
effective_ttl = max(0, min(configured_cache_ttl, remaining_seconds))
```

If configured TTL is 30 seconds yet the access token has only 8 seconds left, the RS must not hold `active:true` for 30 seconds.

If introspection **lacks `exp`**, the RS needs a strict TTL policy based on the AS contract and endpoint risk; never infer "missing `exp` means never expires".

### 11.3. Why Can Revocation Be Delayed?

Example:

1. 10:00:00: RS introspects token and caches `active:true` for 15 seconds.
2. 10:00:02: AS revokes token.
3. 10:00:04: New request arrives with same token. RS may still accept based on unexpired cache.
4. After 10:00:15 or upon cache invalidation: RS re-introspects and receives `active:false`.

This is the **stale validation window**. For sensitive tokens, use shorter TTLs, event-driven revocation invalidation, or fresh introspection at decision time. Measure both replication lag across AS replicas and event delivery time to RSs.

**Never cache timeouts, `5xx` errors, or unauthenticated results as `active:true`.** Short caching of `active:false` can be considered to cut load when flooded with bad tokens, accounting for the chance a newly issued token hasn't synced to lookup replicas.

### 11.4. Optimizing Speed Without Blind Acceptance

For an API handling 3,000 requests/second with a 95% cache hit rate, average expected introspection calls are around **150 requests/second** instead of 3,000. This is a simplified estimate excluding retries, concurrent misses for the same token, cache evictions, and synchronized TTL expirations.

Use **single-flight/request coalescing** to collapse concurrent requests for the same token while awaiting introspection; cap concurrency and timeouts to avoid turning the AS into a bottleneck for the whole API.

## 12. What Must the Resource Server Do When the Authorization Server Fails?

Opaque tokens depend on the AS or trusted verification data. On cache misses, verification may require a network call. The RS must explicitly handle three states:

- **Verified active:** valid trustworthy evidence exists → proceed to check audience/scope/object policy.
- **Verified inactive:** AS returns valid `active:false` → deny.
- **Unable to verify:** timeout, `5xx`, wrong introspection credential, invalid response → do not grant access automatically; may use cache **within policy-valid lifetime** or return temporary error.

This is **fail-closed** behavior. Never try to boost availability by turning timeouts into `active:true`.

Common operational measures:

| Measure | Goal | What to watch for |
| --- | --- | --- |
| Connect and response timeouts | Cap wait time on AS | Fit API SLA, avoid overly short timeouts causing false failures |
| Retry with backoff + jitter | Recover transient failures | Cap attempts, never retry infinitely |
| Circuit breaker | Relieve pressure when AS is failing | Maintain default deny without valid verification |
| Connection pooling | Reduce connection overhead | Never skip TLS or RS authentication |
| TTL-bounded metadata cache | Reduce introspection calls | Bounded by `exp`, policy, and revocation |
| HA for AS and token store | Increase introspection availability | Needs consistency model for new tokens and revocations |
| RS rate limiting | Curb request floods | Especially on public endpoints and invalid tokens |

An intentional exception using **expired-TTL cache** to keep services running during an outage should exist only when the organization explicitly approves scope, duration, and risk. This is **not default behavior** for opaque token verification.

## 13. Token Revocation, Client Locking, and Permission Changes

When a user logs out, an admin removes permissions, or a leaked access token is detected, the AS may invalidate the token or corresponding grant depending on policy and supported mechanisms.

The RS must understand these situations:

| Event | What can the AS do? | What must the RS watch for? |
| --- | --- | --- |
| Access token expires | `active:false` on inspection | Never use cache past token expiration |
| Access token revoked | Mark inactive or delete state per policy | Cache invalidation / tight TTL |
| Refresh token revoked | Block obtaining new access tokens under that grant | Already-issued tokens may stay valid unless AS revokes separately |
| Client locked | Block client from obtaining new tokens | Determine whether existing tokens are also invalidated |
| User loses permission on object | Update grant/policy or business data | RS must check current resource permissions |
| Scope/audience policy changes | AS adjusts new token issuance or old token status | RS must apply new policy and avoid stale policy caches |

**Do not assume revoking a refresh token or deleting a client secret automatically revokes all issued access tokens.** Revocation scope depends on AS design and must be integration-verified.

Upon receiving `active:false`, the RS does not need to know exactly whether the token does not exist, was revoked, or expired in order to deny the API request. Restricting detailed disclosure prevents becoming a token-information oracle.

## 14. Protecting Endpoints Across Gateways and Microservices

A system may verify tokens at an **API Gateway** before forwarding requests to Orders API, Billing API, and other services:

```mermaid
flowchart LR
    Client["OAuth Client"] --> Gateway["API Gateway: bearer validation"]
    Gateway --> Orders["Orders API: scope + quyền từng đơn hàng"]
    Gateway --> Billing["Billing API: scope + quyền hóa đơn"]
    Gateway --> Reports["Reports API: tenant policy"]
    Gateway --> AS["Authorization Server: introspection"]
```

The Gateway centralizes token checking, yet **does not automatically replace service-level authorization**.

Two common deployment approaches:

1. **Each RS introspects independently:** each API calls the AS and caches separately. Advantage: policies stay close to endpoints with less reliance on a single gateway. Drawback: multiple components must manage credentials, TTLs, and load.
2. **Gateway introspects and passes verified context:** services trust authentication data sent by a trusted gateway only over a protected channel (mTLS/service mesh, client-overridable headers stripped, signed internal assertions if appropriate). Services still must check scopes and data permissions.

**Never trust `X-User-ID` or `X-Scopes` sent directly by a client**, even if those headers share gateway metadata names. If a service can be called bypassing the gateway, block that access path or re-verify fully. Scope, audience, and metadata validity must align with the service context being processed.

### Endpoints Using JWTs Instead of Opaque Tokens

If an API is configured to accept JWT access tokens under a trusted profile, it must verify signature, allowed algorithms, issuer, audience, `exp`, `nbf`, and other mandatory claims. JWTs do not automatically replace object-level policy checks.

An RS supporting opaque tokens **should not try parsing every token as a JWT and trusting claims**. Token format, issuer, and verification method must be explicitly configured and constrained to prevent **token confusion** across credential types.

## 15. Endpoints Not Strictly Following REST

The rules above still apply when resources are exposed through other forms:

- **GraphQL:** a single `POST /graphql` endpoint may contain many fields/mutations. You cannot attach only one general scope to the entire GraphQL endpoint; authorize per resolver, field, object, and tenant.
- **gRPC:** policies should map by service/method, not just HTTP path. Interceptors verify tokens before handlers run; streaming must define when permissions are re-checked.
- **WebSocket:** authenticating the handshake does not guarantee every subsequent message is permitted. Policies are needed per message/action, tenant permissions, and handling token expiration or revocation mid-session.
- **Batch APIs:** a single request may reference many objects. Check permissions per object or filter result sets safely; never check only the first record.
- **File download / presigned URL:** access tokens can be used at the URL-generating endpoint, yet the signed URL itself has an independent lifecycle and constraints. Do not issue overly broad URLs merely because a bearer token is active.
- **Async jobs:** check permissions at job creation time and define clearly whether re-checking is needed when the worker later executes; prevent revoked permissions from running long-lived tasks.

If an endpoint streams data for multiple tenants, every subquery and stream must maintain permission constraints throughout the entire processing lifecycle.

## 16. Endpoint Security Testing

Key tests should cover **token validation**, **route authorization**, and **object-level policy**. Example matrix:

| Case | Expectation |
| --- | --- |
| No access token sent to `GET /v1/orders/123` | `401` |
| Random non-existent opaque token sent | AS `active:false`; RS `401` |
| Expired or revoked token sent | RS rejects |
| AS returns `active:true` yet lacks `aud` per mandatory contract | RS rejects |
| Token `aud=billing-api` calling Orders API | RS rejects |
| Token with only `orders:read` calling `PATCH` | `403` |
| Token has `orders:readonly` yet lacks `orders:read` | Must not confuse with read permission |
| Valid `orders:read` token, user A requests user B's order | `403` or `404` per policy |
| Right scope token, user A requests tenant B | Reject |
| Active token, sufficient scope and object permission | API returns authorized data |
| Request with two conflicting bearer token headers | Reject |
| Introspection returns HTTP `200` + `active:false` | Reject, do not treat 200 as active |
| Introspection returns `active:"true"` as a string | Treat response as invalid, do not pass |
| Introspection times out and no unexpired cache | Do not grant access; return temporary error |
| Introspection times out and policy-valid unexpired cache exists | Use cache only within allowed TTL |
| AS revokes token right after active cache | Behavior must stay within designed revocation lag limit |
| New `DELETE` endpoint without policy attached | Default deny, never default public |
| Client sends `X-User-ID: admin` | Must not elevate privileges |
| Bypass Gateway by calling service directly | Service still protects resource or infra blocks access |

Tests must cover unusual HTTP methods, route aliases, trailing slashes, new API versions, header parse errors, and concurrent requests with the same token. For endpoints with side effects, verify that **no data modification occurs when denied**.

### Testing via Given–When–Then Examples

```gherkin
Feature: Bảo vệ Orders API bằng opaque access token

  Scenario: Token hợp lệ nhưng không sở hữu đơn hàng
    Given introspection trả active=true, aud=orders-api, scope=orders:read
    And chủ thể đã xác minh là user-123
    And đơn hàng 456 thuộc về user-456
    When GET /v1/orders/456 được gọi
    Then API từ chối theo chính sách object-level
    And API không trả dữ liệu riêng tư của đơn hàng 456

  Scenario: Không thể liên hệ Authorization Server
    Given cache introspection không có bản ghi còn hạn
    And introspection endpoint bị timeout
    When GET /v1/orders/123 được gọi với bearer token
    Then API không cấp quyền truy cập
    And API trả lỗi tạm thời theo contract
```

The `gherkin` above illustrates test ideas. How mock AS/RS are built depends on the project's framework.

## 17. Monitoring Endpoints Without Token Leakage

Metrics the RS should track:

- Distribution of HTTP `401`, `403`, `404`, `503` codes by endpoint/method.
- Rates of introspection returning `active:true`, `active:false`, timeouts, `5xx`, and protocol errors.
- Cache hit/miss ratio and effective TTL; count of cache entries invalidated on revocation.
- `p50/p95/p99` latency of introspection, policy evaluation, and overall API requests.
- Denial rates by audience, missing scope, wrong tenant, and lack of resource ownership.
- Retry rate, circuit breaker state, concurrent introspections, and rate-limited requests.
- Time from AS revocation event until RS stops accepting the token across different environments/instances.

Never record raw tokens or client secrets in logs, spans, metric labels, or error responses to callers. Use request IDs, policy identifiers, and secure one-way fingerprints/HMACs if incident correlation is truly required. Bound metric cardinality to avoid memory explosions.

Audits may need to log **allow/deny decisions, subjects, and actions** per data protection policies; never automatically log all token fields or sensitive resource contents.

## 18. Practical Scenario: Protecting a Multi-Tenant Orders API

Suppose:

- Orders API accepts audience `orders-api`.
- Endpoint `GET /v1/orders/{id}` requires `orders:read`.
- `PATCH /v1/orders/{id}` requires `orders:write`.
- User `alice` belongs to `tenant-A` and owns `order-123`.
- User `bob` belongs to `tenant-B` and owns `order-456`.

The AS issued an opaque token to Alice with trusted metadata:

```json
{
  "active": true,
  "sub": "alice",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

**Sequence of events:**

1. Alice sends `GET /v1/orders/order-123`. RS introspects token, verifies `active:true`, right audience, scope `orders:read`. Policy confirms Alice belongs to tenant A and owns this order; RS returns authorized data.
2. Alice sends `PATCH /v1/orders/order-123`. The token **lacks `orders:write`**, so RS returns `403` before updating.
3. Alice changes the URL to `GET /v1/orders/order-456`. The token is still active yet order 456 belongs to tenant B; RS must deny per tenant/owner policy.
4. Alice uses the same token to call Billing API. Billing API rejects because audience `orders-api` does not match.
5. AS revokes the token after detecting it was leaked. If the RS is caching `active:true` with a 10-second TTL, revocation enforcement may lag until the cache expires or is invalidated.
6. Once the cache expires and introspection returns `active:false`, RS returns `401`. If AS times out with no valid cache, RS returns a temporary error without executing the operation.
7. A developer adds endpoint `POST /v1/orders/bulk-delete` and forgets to declare policy. **Default deny** must block the new endpoint until explicit scopes and object-level rules exist.

This scenario shows that **valid token, right scope, and permission on an object are independent conditions**. Only when all required conditions are satisfied is the endpoint allowed to process data.

## 19. Secure Endpoint Deployment Checklist

| Check question | Expected result |
| --- | --- |
| Is there an inventory of all routes + methods with public/protected status? | Unclassified routes do not default to public |
| Are Bearer tokens received from a secure channel and parsed properly? | Reject duplicate/conflicting tokens; never write tokens to URLs/logs |
| Is the introspection endpoint fixed and trusted? | RS authenticates to AS over TLS; never use client-sent URLs |
| Are `active` as boolean and protocol errors checked? | `active:false` differs from timeouts, 5xx, and invalid JSON |
| Does audience match the current RS exactly? | Tokens from other APIs are rejected |
| Are scopes matched per distinct token? | Never confuse `orders:read` with `orders:readonly` |
| Are user/client/tenant and per-record permissions checked? | No IDOR/BOLA, no cross-tenant data leaks |
| Are policies enforced before side effects? | Every unauthorized data modification is prevented |
| Is cache TTL bounded by `exp` and policy? | Revocation has a defined maximum lag |
| When AS is unavailable, does the RS fail closed? | No access granted without unexpired evidence |
| Do gateway/services have clear trust boundaries? | Internal headers cannot be spoofed by clients |
| Are missing/bad tokens, audience, scope, objects, and outages tested? | All denial cases have been verified |
| Are audits and metrics tracked without leaking credentials? | Incidents can be investigated without exposing bearer tokens |

### Self-Check Questions

1. Why is `active: true` insufficient to allow `DELETE /v1/orders/123`?
2. What must the RS do when an access token has the right scope yet audience meant for another API?
3. Can scope `orders:read` replace checking which user/tenant an order belongs to?
4. Why should policies be bound to both HTTP method and route?
5. When introspection returns HTTP `200` with `active:false`, what should the RS return to the client?
6. When AS times out and the introspection cache has expired, why must the RS not allow by default?
7. How does a 15-second introspection cache affect when a token revocation is observed by the RS?
8. Why can't a backend service directly trust a client-sent `X-User-ID` header?
9. In GraphQL or batch APIs, why is checking once at the general endpoint insufficient?
10. How do you test that a denied endpoint **performs no side effects**?

## 20. Key Takeaways

**Protecting endpoints with opaque tokens** is a process combining **token verification via the AS**, **audience and scope checks at the Resource Server**, and **permission checks by subject, action, record, tenant, and business policy**. APIs must classify routes clearly, deny unpolicied routes by default, return proper HTTP errors, and never leak credentials.

In an architecture with introspection, **caching and fault tolerance are part of security design**: caches must have bounded TTLs, revocation has measurable lag, and failing to verify a token must never automatically open access. These principles help the RS protect the right resources, even when the AS is temporarily unavailable.

### Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Resource Server role and authorization in OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): receiving bearer tokens, `WWW-Authenticate`, and API errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking `active` and retrieving trusted metadata from the AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens and relationship to status.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding access tokens to target resources/audiences.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): distinguishing JWT access token verification from opaque tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security recommendations and token limits.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens with DPoP.
