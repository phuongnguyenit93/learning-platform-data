# Validating Scopes

## 1. What does scope validation protect?

A Client sending an access token to call an API does not mean every feature of that API is allowed. For instance, a sales app may need to read orders without being allowed to delete orders or issue refunds. **Scope validation** is the step where the Resource Server (RS) checks whether the access token has actually been granted the required operation range for the current request.

In OAuth 2.0, the **Authorization Server (AS)** decides which scopes are granted based on the Client, authorization grant, subject permissions, and policy; the **Resource Server** enforces scopes at each endpoint. A token with `scope=orders.read` must not be accepted to call `POST /orders` if that route requires `orders.create`.

With **opaque access tokens**, the token is usually just an unpredictable reference string. The RS must not read the string or its prefix to infer permissions. A common approach is for the RS to query the AS via **OAuth 2.0 Token Introspection (RFC 7662)**, receive `active`, `scope`, `aud`, and other metadata the AS permits returning, and then verify against API policy.

This lesson belongs to the **Scopes** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The goal is not merely knowing what a scope is, but **implementing scope validation accurately, testably, and without opening permissions under error conditions**, while coordinating with issuer, audience, lifetime, revocation, caching, and business authorization.

> **Foundational rule:** An API processes a request only when the token is **reliably verified, still valid, intended for the right Resource Server, has sufficient required scopes**, and the subject/Client has **permissions on the specific resource** per policy.

## 2. Placing scope validation in the right place in the token verification chain

Do not validate scope in isolation from the rest of token verification. The same `scope=orders.read` string can appear in metadata of an expired token, a revoked token, or a token intended for a different API.

A sound pipeline:

1. Receive the bearer token from the `Authorization` header over a protected connection.
2. Identify the trusted AS/issuer from **server-side configuration**.
3. Retrieve metadata via introspection or a verified, still-valid cache.
4. Check that `active` is strictly boolean `true`, along with issuer, audience, lifetime, token type, or sender constraints per contract.
5. Map **route + HTTP method + business action** to required scopes.
6. Parse AS-granted scopes into a **set of scope-tokens**, then evaluate defined AND/OR policies.
7. Check permissions by subject, Client, tenant, and data object at the RS.
8. Only when all required conditions pass should business logic execute.

```mermaid
flowchart TD
    A[Request + Bearer opaque token] --> B{Có token hợp lệ về cú pháp?}
    B -- Không --> X[401 - Missing/invalid credential]
    B -- Có --> C[Introspection hoặc cache đã xác minh]
    C --> D{Metadata tin cậy và active true?}
    D -- Không xác minh được --> Y[Không cấp quyền - lỗi hạ tầng phù hợp]
    D -- Token không active --> X
    D -- Có --> E{Issuer, audience, lifetime hợp lệ?}
    E -- Không --> X
    E -- Có --> F[Lấy scope đã cấp từ metadata]
    F --> G{Đủ scope theo policy của route?}
    G -- Không --> H[403 - insufficient_scope]
    G -- Có --> I{Được phép trên tài nguyên cụ thể?}
    I -- Không --> J[403 hoặc 404 theo chính sách]
    I -- Có --> K[Thực thi nghiệp vụ]
```

This path separates **invalid tokens** from **valid tokens lacking permission** and **unable to verify token due to infrastructure failure**. These three situations must be handled differently.

## 3. The RS must validate the *granted* scope, not the *requested* scope

In OAuth 2.0, three concepts must be distinguished:

| Concept | Source | May the RS trust it to authorize? |
| --- | --- | --- |
| **Requested scope** | Sent by Client to authorization/token endpoint | **No**. This is only a proposal |
| **Granted/issued scope** | Confirmed by AS and attached to access token | **Yes**, after verifying metadata and other conditions |
| **Required scope** | API/RS policy defined for route or operation | **Yes**, provided policy config source is protected |

For example, the Client requests:

```text
requested = "orders.read orders.write"
```

The AS grants only:

```json
{
  "access_token": "otk_random_reference_example",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The RS must validate against the `orders.read` actually granted by the AS, **not** `orders.write` from the initial request. Under RFC 6749, when granted scope differs from what the Client requested, the token response must state the granted scope.

**Do not trust self-declared headers like `X-OAuth-Scope: orders.write`, query `?scope=admin`, or JSON body fields sent by the Client.** Those values are not authorization proof. Scope policy must originate from the RS, while permissions carried by the token must come from a trusted AS.

## 4. Obtaining scope from introspection of opaque access tokens

### 4.1. Introspection request

The RS calls the AS's configured introspection endpoint over HTTPS. Example using HTTP Basic for **RS credentials**:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_random_reference_example&token_type_hint=access_token
```

**`token`** in the body is the access token to verify; **Basic credentials** let the AS authenticate/authorize the introspecting caller. `token_type_hint` is only an optional hint; it does not confirm token type. Never place tokens in URLs or logs. Never take the introspection address from Client input or the opaque token string.

### 4.2. Response when the token is active

```json
{
  "active": true,
  "scope": "orders.read orders.list",
  "client_id": "sales-dashboard",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

`exp` here is an **illustrative Unix timestamp**, not current time or configuration to copy.

Under **RFC 7662**, `active` is a required field in a successful introspection response; `scope`, `aud`, `iss`, `sub`, `client_id`, and `exp` are conditional fields and **not mandatory in every response**. If a route requires `orders.read` and the response omits `scope`, the RS **must not default to granting that scope**. For contracts requiring audience, issuer, or expiry, missing fields must likewise be handled by denying access when proof is absent.

### 4.3. Inactive token response

```json
{
  "active": false
}
```

If `active: false`, the RS denies **before** inspecting scope. Never reuse scope metadata of a revoked or expired token. An HTTP `200` response with `active: false` only means **the introspection request was processed**, not that the token is accepted.

If the AS times out, returns `5xx`, or rejects the RS's introspection credentials, the issue is **no current verification proof** or an integration error. The RS must not infer `active: true` from that error.

## 5. How are scopes represented and matched exactly?

Under **RFC 6749 Section 3.3**, `scope` is a list of *scope-tokens* separated by spaces (`SP`). Scope names carry meanings defined by the AS/RS and are case-sensitive. The RFC does not define automatic hierarchies when names contain dots or colons.

```text
"orders.read orders.list" -> {"orders.read", "orders.list"}
"orders.readonly"         -> {"orders.readonly"}
"Orders.Read"             -> {"Orders.Read"}
```

Conclusions to verify:

- `orders.read` **does not equal** `orders.readonly`.
- `orders.read` **does not equal** `Orders.Read`.
- `orders.read` **is not automatically implied** by `orders.write`.
- `orders.*` **is not a wildcard by default**; it only has special meaning if AS/RS policy explicitly specifies it.
- Token A's scopes **must not be merged** with token B's scopes just because they share the same Client or `sub`.

Classic mistake:

```javascript
// SAI: chuỗi con không phải quyền độc lập.
if (metadata.scope.includes("orders.read")) {
  allow();
}
// "orders.readonly" cũng chứa "orders.read".
```

Always **parse the verified list** into a set and match exact elements.

### 5.1. Handling malformed data

| `scope` metadata | Evaluation for route needing `orders.read` |
| --- | --- |
| `"orders.read orders.list"` | Has `orders.read` |
| `"orders.readonly"` | **Does not have** `orders.read` |
| `"Orders.Read"` | **Does not have** `orders.read` |
| `""` | No proven scopes |
| Missing `scope` field | No proof of required scope |
| JSON array/object/number | Wrong string type per RFC 7662; do not coerce types |
| `"orders.read orders.read"` | Logical permissions do not increase; may log format/contract anomaly |
| `"orders.read,orders.write"` | **Not** two space-separated scopes; may be one token with another name |

For systems requiring strict RFC 6749 compliance, you can **reject responses with malformed `scope` syntax** (extra spaces, invalid characters) instead of trying to fix them. If the AS implements a documented variant, write the parser per **that specific contract and test security**, never altering parsers arbitrarily per API.

## 6. Mapping route → required scope

Scope validation is accurate only when **the RS knows what permission each operation requires**. Maintain a policy table managed like tested configuration/code, rather than letting developers guess from HTTP methods and miss sensitive routes.

| Endpoint | Method | Example required scope | Additional business checks |
| --- | --- | --- | --- |
| `/orders` | GET | `orders.read` | Only list orders within permitted range |
| `/orders/{id}` | GET | `orders.read` | Subject is allowed to read this order |
| `/orders` | POST | `orders.create` | Permitted to create in current tenant |
| `/orders/{id}` | PATCH | `orders.update` | Permitted to edit order and allowed status |
| `/orders/{id}/cancel` | POST | `orders.cancel` | Permitted to cancel, order not locked |
| `/invoices/{id}` | GET | `invoices.read` | Permitted to view invoice in tenant |
| `/invoices/{id}/export` | POST | `invoices.export` | Allowed to export data, check download limits |
| `/payments/{id}/refund` | POST | `payments.refund` | Quotas, separation of duties, approval |

Scope names are **application examples**, not standard OAuth 2.0 scopes.

Control rules:

1. **Default deny:** protected routes without an explicit policy must never become public or accept every token with `active:true`.
2. **Separate method and action:** `GET` and `POST` on the same path can require different scopes.
3. **Do not merge overly broad scopes for convenience:** view permission and bulk export permission may carry different risks.
4. **Enforce the same policy across all RS instances:** avoid one node requiring `orders.update` while another requires only `orders.read`.
5. **Declare exceptions explicitly:** public health checks and public resources must be declared separately, never accidentally bypassing middleware.

## 7. Validating one scope, multiple AND scopes, and multiple OR scopes

A route may require **one** scope, **all** scopes, or **at least one** of the accepted scopes. This is an **RS policy choice**; RFC 6749 does not define AND/OR semantics between scopes.

### 7.1. Requiring one specific scope

```text
Policy: required = orders.read
Token scopes: {orders.read, orders.list}
Kết quả: đạt điều kiện scope
```

### 7.2. Requiring all scopes (AND)

For example, an operation that both reads personal data and exports data:

```text
Policy: allOf = [customers.read, customers.export]
Token:  {customers.read, customers.export}
=> Đủ scope

Token:  {customers.read}
=> Thiếu customers.export
```

### 7.3. Accepting one of several scopes (OR)

For example, a report-reading route has two permission groups defined by the AS as equivalent for **that specific feature**:

```text
Policy: anyOf = [reports.read, reports.audit]
Token:  {reports.audit}
=> Đủ điều kiện scope
```

**OR does not mean “just any scope”.** The alternative list must be specified by the API owner, reviewed for permission equivalence, and tested. Multiple condition groups can be combined: `allOf=[orders.read]` together with `anyOf=[orders.own, orders.team]`, if the AS/RS explicitly specifies the semantics.

### Do not infer hierarchical relationships

`orders.admin` does not implicitly include `orders.read`. If a system has “higher-level scopes”, maintain an **approved implication table** or issue tokens with normalized effective scope sets; never use prefix matching like `orders.*` without design. When changing implication policies, assess the impact on old tokens, RS caches, and already-granted permissions.

## 8. Audience and issuer must be checked before trusting scope

Sometimes multiple APIs use identical scope names like `read` or `write`. A token with `scope=read` whose **audience is billing-api** is not proof of granted permission for orders-api.

```text
Token X:
  iss   = https://auth.example.test
  aud   = https://billing-api.example.test
  scope = "read"
  active = true

Request:
  GET https://orders-api.example.test/orders/42

Kết quả:
  TỪ CHỐI - audience không thuộc orders-api.
```

**Issuer** identifies the allowed issuing source; **audience** identifies which Resource Server may use the token; **scope** identifies the operation group. All three are independent conditions.

With opaque tokens, the RS usually **cannot infer issuer from token contents**. The introspection endpoint must be chosen from trusted configuration. If the system accepts multiple issuers, resolve trust domains reliably by route/tenant or contract, never attempting to send tokens to arbitrary Client-supplied URLs.

`iss` and `aud` are optional fields in RFC 7662, yet **the RS can require them mandatorily by contract**. If resolving issuer/resource binding via the introspection endpoint and RS credentials instead of direct claims, that approach must also be documented and tested beforehand—**never skip checks when fields are missing**.

RFC 8707 describes the `resource` parameter in certain authorization/token requests to identify the target resource. **`resource` is not a mandatory introspection parameter under RFC 7662**; never equate the Client asking for a resource with the token actually having been granted for that resource.

## 9. Object-level authorization: a valid scope can still be denied

An access token with `active:true`, `scope=orders.read`, valid issuer and audience may be used by user A. If A calls `GET /orders/42` and order 42 belongs to user B or another organization, the RS must **deny**.

This is the distinction between:

| Step | Question |
| --- | --- |
| Token validation | Is the token valid, from the right AS, and for the right API? |
| Scope validation | Does the token have the `orders.read` operation scope? |
| Principal validation | Is the subject or Client identified and still permitted? |
| Object-level authorization | Is the subject allowed to read **order 42**? |
| Business constraints | Is the order in a state/region permitting the operation? |

**Scope does not replace ownership, tenant isolation, RBAC, ABAC, or record-level policies.** Checking only scope and skipping object permissions is a common cause of **Broken Object Level Authorization (BOLA)**.

For `client_credentials`, tokens typically represent **an application or service**, not a user by default. The RS must have route policies for service principals where appropriate; never substitute a missing `sub` with `client_id` and allow access to “user data”.

### Can scopes vary by resource?

An API may use the policy:

```text
GET /orders/{id}:
  requiredScope = orders.read
  resourcePermission = canReadOrder(principal, id)
```

If permission to read a specific order is withdrawn, the change may happen in the **business policy store** rather than in the granted scope list. Therefore, the two cache layers (introspection and business authorization) must be managed separately, with corresponding TTLs and invalidation rules.

## 10. Implementing a safe scope parser and evaluator

The example below is **illustrative JavaScript**. It follows RFC 6749 scope-token syntax and **rejects malformed data** rather than silently fixing it to grant access. Other introspection and policy execution functions are described in the next section.

```javascript
// RFC 6749 scope-token:
// %x21 / %x23-5B / %x5D-7E ; các token ngăn cách bởi một SP.
const SCOPE_LIST_RE =
  /^[\x21\x23-\x5B\x5D-\x7E]+(?: [\x21\x23-\x5B\x5D-\x7E]+)*$/;

function parseGrantedScopes(scopeValue) {
  // Trường scope tùy chọn theo RFC 7662. Khi route cần quyền,
  // thiếu scope không phải bằng chứng có quyền đó.
  if (scopeValue === undefined) return new Set();
  if (typeof scopeValue !== "string") {
    throw new Error("invalid_introspection_scope_type");
  }
  if (scopeValue.length === 0) return new Set();
  if (!SCOPE_LIST_RE.test(scopeValue)) {
    throw new Error("invalid_introspection_scope_syntax");
  }
  return new Set(scopeValue.split(" "));
}

function checkScopePolicy(grantedScopes, policy) {
  if (!policy || !Array.isArray(policy.allOf) ||
      !Array.isArray(policy.anyOf)) {
    // Route chưa được cấu hình policy: không mở quyền mặc định.
    throw new Error("missing_or_invalid_route_policy");
  }
  const hasAll = policy.allOf.every(s => grantedScopes.has(s));
  const hasAny =
    policy.anyOf.length === 0 ||
    policy.anyOf.some(s => grantedScopes.has(s));
  return hasAll && hasAny;
}

const readPolicy = {
  allOf: ["orders.read"],
  anyOf: []
};

const exportPolicy = {
  allOf: ["invoices.read", "invoices.export"],
  anyOf: []
};

// Chỉ dùng grantedScopes được parse từ metadata tin cậy.
```

Because the strict parser requires a single space between scope-tokens, responses containing extra whitespace are treated as malformed syntax. If your system's AS has a different documented convention, write the parser per **that specific contract and test security**, never changing parsers arbitrarily per API.

`checkScopePolicy` uses `allOf=[]` and `anyOf=[]` for empty conditions; for real routes, **configure meaningful policies** to avoid accidentally leaving both sets empty on a protected endpoint. A startup validation step should detect forbidden empty policies, duplicate routes, or undeclared routes.

## 11. Complete example: scope-validating middleware via introspection

The following code only illustrates the **security control sequence**, not a complete OAuth library.

```javascript
async function authorizeRoute(request, route, resourceId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorizedBearer();

  // Route và policy phải đến từ cấu hình server-side.
  const policy = protectedRoutePolicy(route);
  if (!policy) return denyDueToMissingRoutePolicy();

  let metadata;
  try {
    metadata = await trustedIntrospectionOrUnexpiredCache({
      token,
      issuer: TRUSTED_ISSUER,
      resourceServer: ORDERS_RS_ID
    });
  } catch (error) {
    // Timeout, HTTP 5xx, lỗi credential RS hoặc schema lỗi
    // không được xem là token hợp lệ.
    reportVerificationFailureWithoutToken(error);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (!issuerAudienceAndLifetimeValid(metadata, {
    issuer: TRUSTED_ISSUER,
    audience: ORDERS_RS_AUDIENCE
  })) return invalidToken();

  let grantedScopes;
  try {
    grantedScopes = parseGrantedScopes(metadata.scope);
  } catch (error) {
    // Lỗi contract của introspection, không cho qua.
    reportMalformedMetadataWithoutToken(error);
    return serviceUnavailable();
  }

  if (!checkScopePolicy(grantedScopes, policy.scope)) {
    return insufficientScope(policy.displayRequiredScopes);
  }

  // Quyền trên bản ghi được kiểm tra riêng cho mỗi request.
  const principal = await resolveTrustedPrincipal(metadata);
  if (!(await canPerformBusinessOperation(
    principal, route, resourceId
  ))) {
    return forbiddenOrNotFoundAccordingToPolicy();
  }

  return executeProtectedOperation(request, route, resourceId);
}
```

Key control points:

- `TRUSTED_ISSUER`, `ORDERS_RS_ID`, and `ORDERS_RS_AUDIENCE` are **RS-managed configuration**, never read from arbitrary Client-sent headers.
- `trustedIntrospectionOrUnexpiredCache` must authenticate the AS, use TLS, control timeouts, schemas, cache TTL, and token context.
- `metadata.active` must strictly be boolean `true`, not string `"true"` or a truthy field.
- `checkScopePolicy` evaluates **the scope set of the current token itself**, not merging tokens by `sub`.
- Business permissions may still deny even after scope passes.

In production code, add token and response size limits, sender-constrained tokens if applicable, auditing, controlled retries, tenant checks, cache error handling, and concurrency testing.

## 12. Returning 401, 403, or an infrastructure error?

Proper error encoding helps Clients know whether to fetch another token, request new permissions, or report a service issue.

| Situation | Usually appropriate RS response | Explanation |
| --- | --- | --- |
| No access token sent | **401 Unauthorized** | Missing bearer credential |
| Token expired or introspection `active:false` | **401**, possibly `invalid_token` | Token is not accepted |
| Wrong issuer/audience or critical token binding | **401**, when contract applies | Token is invalid for the RS |
| Token valid but missing route's required scope | **403 Forbidden**, `insufficient_scope` | Token verified, yet operation permission insufficient |
| Token has sufficient scope, yet lacks record access | **403** or **404** | Business permission denied or hiding resource existence |
| AS timeout/`5xx`, no valid cache | **503** or appropriate service error | Insufficient verification evidence |
| RS introspection credential rejected by AS | Integration/operational error at RS | Not proof that the Client's access token is bad |

Under **RFC 6750**, an insufficient-scope error may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.create"
Cache-Control: no-store
```

For an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The `scope` field in `WWW-Authenticate` can tell the Client the needed scope; **do not disclose sensitive policy or resource details** beyond the API contract. When policy requires hiding record existence, the RS may return `404` without altering the actual denial decision.

**Do not automatically treat every 403 as a signal to refresh the token.** A refresh token grant must not increase scopes beyond the original grant. If the Client needs new permissions, it must go through an appropriate authorization flow and be approved by the AS.

## 13. Validating scope after refreshing an access token

A Client can obtain a new access token using `grant_type=refresh_token`. However, **a new access token's scopes must be evaluated independently**, never copying metadata from the previous access token.

```text
Token A: scope = "orders.read orders.write"
Token B: scope = "orders.read"

Client gửi Token B đến POST /orders
=> Không đủ orders.create/orders.write theo policy của route
=> Không được lấy scope từ Token A để cho qua.
```

Under RFC 6749, when a refresh token request includes `scope`, the requested scope **must not exceed the originally granted range**. The AS can also apply current policy changes and grant narrower permissions or reject per contract.

**Do not assume a successful refresh means the old access token was revoked.** That is an AS decision. If permissions are revoked, you need a strategy to revoke issued access tokens or check business permissions per policy, rather than relying only on the next refresh.

## 14. Caching introspection without prolonging stale permissions

The RS can cache introspection metadata to reduce latency. Yet a cache holding `scope` is a **snapshot at the time the AS verified it**, not a guarantee that permissions last forever.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    C->>R: GET /orders + opaque token
    R->>A: Introspection
    A-->>R: active=true, scope=orders.read, exp=...
    R->>K: Cache metadata 15 giây
    Note over A: AS thu hồi token hoặc grant
    C->>R: GET /orders lần tiếp
    R->>K: Cache hit còn thời hạn
    K-->>R: Metadata từ trước thu hồi
    R-->>C: Có thể được xử lý nếu policy cho phép stale
    Note over R: TTL hết hoặc cache bị invalidation
    R->>A: Introspection lại
    A-->>R: active=false
    R-->>C: 401 invalid_token
```

**15-second TTL is only an example.** If revocation must take effect across all RSs within 10 seconds, a 15-second positive cache **fails to meet it** without properly designed invalidation or additional checks.

An illustrative positive caching policy:

```text
if introspection.active is exactly boolean true:
    remaining = introspection.exp - now       # nếu exp có
    ttl = min(
        configured_max_ttl,
        remaining,
        revocation_staleness_budget,
        other_policy_limits
    )
    cache_verified_metadata_only_while_ttl_positive(ttl)
```

When `exp` is missing, the RS needs a sufficiently trusted contract to choose a conservative TTL or no caching; if `exp` is mandatory per policy, it must deny. Never let caches outlive token expiration and **never extend TTL during an outage**. Negative caching of `active:false`, if used, must also have a suitable TTL and never be mixed with timeout/`5xx` errors.

### Cache keys cannot rely solely on subject

Introspection results may vary by token, issuer, RS/caller, tenant, and policy. If caching by `sub=user-123`, **a new token with narrower scopes could still receive old scopes**. Cache keys must bind to the **specific token** and trust context affecting outcomes, potentially using an internal fingerprint/HMAC to avoid storing raw bearer tokens in logs or public cache keys.

AS revocation synchronization and RS caching must be evaluated end-to-end; deleting permissions at the AS does not guarantee all RSs see it immediately when caches and replication lag exist.

## 15. Scope validation in multi-Resource Server systems

Suppose there are `orders-api`, `billing-api`, and `profile-api`. All three have tokens issued by the same AS, yet each API has its own scope set:

| RS | Audience | Typical scopes |
| --- | --- | --- |
| Orders API | `https://orders-api.example.test` | `orders.read`, `orders.create` |
| Billing API | `https://billing-api.example.test` | `invoices.read`, `payments.refund` |
| Profile API | `https://profile-api.example.test` | `profile.read`, `profile.update` |

If a Client has token O with `scope=orders.read` issued solely for orders-api:

- **Orders API** may process read routes after checking remaining conditions.
- **Billing API** must reject token O for wrong audience, even if a scope shares the same name.
- **Profile API** must not accept token O just because of matching issuer or `sub`.

**A single token per RS is not mandatory in every design.** The AS may issue multi-audience tokens when policy permits, though doing so increases blast radius if the token leaks. Each RS must still verify the exact audience and required scopes.

For multi-audience tokens or shared scope names, the contract must clarify **which scope applies to which resource**. If the AS provides caller/resource-scoped metadata, the RS must use the right introspection channel and never share inappropriate responses via caches across RSs.

## 16. Preventing misconfiguration and scope policy drift

Setting up an accurate route → scope table initially is not enough. As a system evolves, a new route may be forgotten, or the AS and RS may understand scopes differently.

### Common sources of drift

| Change | Potential failure | Mitigation |
| --- | --- | --- |
| Adding a new route | Missing scope middleware | Tests detecting protected routes lacking policies |
| Renaming `orders.write` to `orders.update` | AS grants new name, RS requires old name | Versioned contract and phased rollout |
| Adding export functionality | Accidentally reusing read scope to export bulk data | Assess risk and define dedicated scope if needed |
| Changing audience/issuer | Old cache or tokens trusted at wrong API | Consistent trust policy and invalidation |
| Splitting one API into two RSs | Overly broad token reused across services | Redefine resource indicators and audiences |
| Adding an “admin” permission | RS assumes `admin` implies all scopes | Apply only specified/tested implication rules |
| Removing user permissions | Old tokens still carry scope | Revocation or current permission checks at RS |

### Validating policies at deployment time

Have CI tests/validations to:

- Enumerate every protected route and verify it has an explicit scope policy.
- Ensure scope names exist in the AS–RS registry/contract.
- Detect routes using permissive wildcard/fallback settings.
- Test insufficient scope, wrong audience, and revoked token cases.
- Flag policy changes introducing new permissions without approval.

This operational discipline makes scope validation a **system-wide rule**, rather than relying on developers remembering to add an `if` check in every controller.

## 17. Performance, outages, and the fail-closed principle

With opaque tokens, an RS may call introspection on **cache misses**. Without optimization, scope-checking requests can trigger a network round trip to the AS.

```text
introspection_RPS ≈ API_RPS × (1 − cache_hit_ratio)
```

For example, if an RS handles 8,000 API requests/second at a 95% cache hit rate, introspection demand is roughly **400 requests/second**, excluding retries and traffic from other RSs. This is an illustrative estimate; single-use tokens and traffic spikes can make actual cache hit rates vary widely.

Practical measures:

1. Use connection pooling, proper TLS, and finite timeouts.
2. Bound concurrent introspection calls so the AS is not overwhelmed.
3. Use single-flight coalescing per token/context to reduce concurrent cache misses.
4. Bound retries with backoff/jitter and clear request budgets.
5. Positively cache within allowed TTLs without extending revocation windows.
6. Measure p95/p99 introspection latency, cache hits, and error rates.

**Never turn timeouts or HTTP `5xx` into “scope = all” or `active:true`.** When the AS is unavailable and no valid cache remains, the RS **must not authorize access**. An infrastructure error like `503` is usually easier to diagnose than a fake `401 invalid_token`, avoiding logging Clients out en masse over an AS outage.

If the AS returns `401` for the RS's own introspection credentials, the RS must alert on RS–AS config/permissions rather than treating it as proof that the Client's access token scopes expired.

## 18. Observing scope errors without leaking tokens

A system needs to know how many requests are denied for insufficient scope, yet **bearer tokens and introspection metadata can contain sensitive data**.

| Log/metric | Appropriate data | Data to avoid |
| --- | --- | --- |
| `authz_denials_total` | Route, error code `insufficient_scope`, RS | Raw bearer token, email |
| `introspection_latency_ms` | p50/p95/p99 latency, controlled issuer ID | Token in labels |
| `introspection_cache_hit_ratio` | Hit/miss by RS and environment | `sub` as metric label |
| `scope_policy_misconfig_total` | Count of routes missing policy, config error type | Dumping full sensitive policies |
| `token_revocation_propagation_ms` | From AS commit of revoke until RS stops allowing | Measuring only DB update time and calling it end-to-end |
| Request audit | Request ID, decision, route, protected internal actor | `Authorization` header, client secret, full introspection response |

When investigating a token, use a correlation ID or protected internal fingerprint/HMAC with restricted access and retention. Never put access token values in URLs, traces, support tickets, or debug logs.

A notable alert is a **sharp spike in `insufficient_scope` rates after a policy change**. It may show that Clients are not requesting the right scopes or the AS is not issuing expected permissions; never “quick-fix” it by disabling scope middleware.

## 19. Functional and security test matrix for scope validation

| Scenario | Metadata or condition | Expected outcome |
| --- | --- | --- |
| Valid scope | `active:true`, scope `orders.read`, valid issuer/audience | Passes scope step, proceeds to data permission checks |
| Missing scope | `scope=orders.list`, route requires `orders.read` | `403 insufficient_scope` |
| Similar-prefix scope | `orders.readonly`, route requires `orders.read` | Reject, no substring match |
| Wrong-case scope | `Orders.Read`, route requires `orders.read` | Reject if contract is case-sensitive |
| No scope | Missing `scope` field | Do not grant access for routes with required scope |
| Wrong scope type | JSON array/object/number | Schema error; do not coerce types or grant access |
| Invalid scope syntax | Malformed spaces/token names per contract | Reject safely; never “fix” silently |
| AND scope | Has only one of two required scopes | Insufficient permission |
| OR scope | Has one scope in configured alternative set | Passes scope check when other conditions pass |
| Route missing policy | Forgotten new endpoint | Default deny, test/CI fails |
| Active token, wrong audience | Token for billing, calling orders | Reject token before scope |
| Active token, untrusted issuer | Metadata from unpermitted AS | Reject |
| Expired token | `exp` elapsed, even if cached active earlier | Reject |
| Revoked token | `active:false` | `401 invalid_token` |
| Sufficient scope, no record permission | User B requests user A's order | Reject per policy |
| Client credentials | Token represents service, no user subject | Only appropriate service routes/policies handled |
| Refresh returns narrower scope | Token B lacks Token A's `orders.create` | Do not reuse Token A's metadata |
| Two issuers/tenants share cache | Colliding tokens/different contexts | Do not mix scope metadata and permissions |
| Unexpired positive cache after revoke | Old `active:true` from cache | Rejection delay stays within security budget |
| Cache TTL expired, AS times out | No current evidence | Fail closed, do not authorize |
| AS returns `200` with `active:false` | HTTP request succeeded yet token inactive | Do not inspect scope to allow access |
| AS rejects RS credentials | Introspection `401` | Alert RS–AS error; do not treat as bad Client scope |
| Response JSON violates schema | `active="true"` or scope is object | Do not coerce types; reject |

Testing should combine a **mock AS** (to produce varied metadata, errors, and timings) with **real AS integration tests** (to verify grant/scope policies, introspection credentials, response formats, caching, and revocation). What matters is measuring **final access outcomes at the RS**, not just asserting that `hasScope()` was called.

## 20. Applied scenario: invoice export permissions in a B2B platform

A platform has Client `finance-dashboard` and RS `billing-api`. Users can view invoices, but only the finance group may export summary files.

**Proposed API policy:**

```text
GET  /invoices/{id}
  audience: https://billing-api.example.test
  allOfScopes: [invoices.read]
  objectPolicy: canViewInvoice(principal, id)

POST /invoices/{id}/export
  audience: https://billing-api.example.test
  allOfScopes: [invoices.read, invoices.export]
  objectPolicy: canExportInvoice(principal, id)
```

The AS issues a token per the granted grant:

```json
{
  "active": true,
  "scope": "invoices.read",
  "client_id": "finance-dashboard",
  "sub": "user-456",
  "aud": ["https://billing-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**Request 1:** `GET /invoices/7`. The `invoices.read` scope passes, yet the RS still checks whether `user-456` has permission to view invoice 7 in the matching tenant.

**Request 2:** `POST /invoices/7/export`. The token **lacks `invoices.export`**, so the RS denies even though the user is logged in and the token is active. The Client must run an appropriate authorization flow if policy permits, rather than merely setting `X-Scope: invoices.export`.

**Request 3:** The AS revokes `invoices.export` on a token that once had that scope. An RS caching old metadata may block with a delay; measure the time from revocation until every RS stops allowing export. For sensitive operations, consider dynamic business permission checks and tighter TTLs/invalidation.

### Design exercises

1. If a data export route needs **both** `invoices.read` and `invoices.export`, why is an OR check dangerous?
2. If a user has sufficient scope yet does not belong to invoice 7's tenant, which layer must block it?
3. A Client gets a new access token after refresh that now only has `invoices.read`; may the RS reuse the old token's introspection result?
4. When the AS experiences an outage, what helps reduce load without self-granting unverified permissions?
5. If an administrator changes a route policy while the RS holds an introspection cache, what data must be re-evaluated?

## 21. Misconceptions to avoid

1. **“Just having `active:true` grants permission.”** False: must verify scope, issuer, audience, and data permissions.
2. **“The RS can trust scopes added to the request by the Client.”** False: only AS-granted permissions have value.
3. **“`orders.read` is a substring of `orders.readonly`, so it is valid.”** False: must exact-match tokens.
4. **“`orders.admin` automatically implies every scope.”** Not without a defined implication policy.
5. **“Every route always needs only one scope.”** No: AND/OR may be needed per specified policy.
6. **“If the `scope` field is missing, grant all permissions.”** False: lacking proof of required permission must result in denial.
7. **“Having `scope=read` works at every API.”** False: audience/resource bindings still apply.
8. **“Scope is a role, so record-level checks aren't needed.”** False: object-level authorization is independent.
9. **“An AS timeout error means the token is invalid.”** Not necessarily; it means unverifiable and must fail closed.
10. **“The refresh token grant is how you increase scopes.”** False: never expand beyond the granted scope.
11. **“A newly revoked token is rejected immediately by every RS.”** Not while caches and synchronization are stale.
12. **“A JWT has scope so audience doesn't need checking.”** False: both JWT and opaque require proper trust/resource binding.
13. **“If scope is sufficient, the user has access to every tenant.”** False: must also check tenant and specific resource permissions.

## 22. Self-check questions

1. Why must `active`, issuer, and audience be verified before making decisions based on scope?
2. How do the scopes **requested** by a Client differ from the scopes **actually granted** by the AS?
3. Under RFC 7662, is `scope` a mandatory field in an introspection response?
4. Why is `scope.includes("orders.read")` a dangerous check?
5. When does a route require all scopes (AND)? When does it accept one of several scopes (OR)?
6. If a protected route has no scope policy attached, how should it behave by default?
7. Can a token with `orders.read` and `aud=billing-api` be used at orders-api?
8. If the AS returns `active:false`, may the RS use scope metadata from an old cache to grant access?
9. If a token is valid and has the scope, yet the principal is not allowed to read order 42, which layer makes that decision?
10. Why must `401 invalid_token`, `403 insufficient_scope`, and `503` for AS outage be distinguished?
11. When the AS withdraws a permission while the RS still caches `active:true`, what determines how long it takes the RS to detect it?
12. Can a new token after refresh have narrower scopes than the old token? How must the RS handle it?
13. Which cases should be tested to ensure the scope parser rejects wrong types or similar-looking names?
14. For an invoice export API, what risks might require a separate scope distinct from read scope?

**Key takeaway:** **Validating scopes** is the step where the Resource Server compares **the permission range actually granted by the AS to an access token** against **the policy of the API operation being called**. With **opaque access tokens**, scope metadata typically comes from **authenticated RFC 7662 introspection**, not from the token string or Client assertions. The RS must match scopes **exactly**, enforce AND/OR clearly, check **`active`, issuer, audience, lifetime, and resource permissions**, while bounding caches and **never granting access when valid verification proof is missing**.
