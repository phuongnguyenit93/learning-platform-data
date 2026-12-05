# Validating Scopes at the API

In OAuth 2.0, the **Resource Server (RS)** is the API that owns the protected resources. When a client sends an **access token**, the RS must determine whether the token is valid, was issued for this API, and carries the **scope** matching the requested operation. Merely checking that a token exists or returns `active: true` is insufficient to grant access.

With an **opaque access token**, the client sends a non-self-describing bearer token string; the RS typically calls **token introspection** to the Authorization Server (AS) to learn the status and metadata confirmed by the AS. With a **JWT access token**, the RS can verify the signature and claims locally per trusted configuration. Regardless of type, **validating scopes at the API** and checking permissions on specific resources remain the RS's responsibility.

This lesson belongs to the **Resource Server** chapter in module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The focus is on applying scopes properly per endpoint, distinguishing scope from audience and business permissions, handling insufficient permissions, introspection caching, revoked tokens, and AS outages.

## 1. What Is Scope and Why Must the API Check It?

**Scope** is the permission range granted by the AS to an access token, commonly expressed as values like `orders.read`, `orders.write`, `invoices.read`. A client may *request* scopes when obtaining a token, yet only **scopes actually granted by the AS** count when the RS evaluates permissions. A client cannot elevate its own permissions by adding a `scope` parameter in an API call.

Example with an e-commerce application:

| API call | Scope required by API policy | Meaning |
| --- | --- | --- |
| `GET /v1/orders/42` | `orders.read` | Permits attempting to read an order. |
| `POST /v1/orders` | `orders.write` | Permits attempting to create an order. |
| `DELETE /v1/orders/42` | `orders.delete` | Permits attempting to delete an order. |
| `GET /v1/invoices/77` | `invoices.read` | Permits attempting to read an invoice at the billing API. |

The word **"attempting"** is crucial: having `orders.read` **does not automatically grant reading every order**. The RS must still verify that the token's subject has permission on order `42`, the right organization or tenant, account status, and current business rules.

Easily confused concepts:

| Condition | What question does it answer? | Example |
| --- | --- | --- |
| **Token validity** | Is the token active, unexpired, unrevoked, and trustworthy? | `active: true` from authenticated introspection. |
| **Audience** | Is the token intended for use at this specific API? | `aud = orders-api`. |
| **Scope** | Was the token granted permission to perform this *type of action*? | `orders.read`. |
| **Business authorization** | Does the subject have permission on this *specific object*? | `user-123` may view order `42` of tenant `acme`. |

A call succeeds only when **all mandatory conditions** pass. Scope checks do not replace issuer, audience, token status, or data-level permission checks.

## 2. Scope Verification Flow for Opaque Access Tokens

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server: orders-api
    participant AS as Authorization Server
    participant DB as CSDL nghiệp vụ
    C->>RS: GET /v1/orders/42 + Bearer opaque-token
    RS->>RS: Trích token, xác định endpoint/method
    opt Chưa có kết quả xác minh đáng tin cậy còn hạn
        RS->>AS: POST introspection (RS xác thực với AS)
        AS-->>RS: active, aud, scope, sub, exp... (nếu được cấp)
    end
    RS->>RS: Token hợp lệ, đúng audience, có orders.read?
    alt Token không hợp lệ hoặc sai audience
        RS-->>C: 401 Unauthorized
    else Token hợp lệ nhưng thiếu scope
        RS-->>C: 403 insufficient_scope
    else Scope đáp ứng
        RS->>DB: Kiểm tra người dùng/tenant có quyền trên đơn 42
        alt Có quyền
            DB-->>RS: Dữ liệu được phép
            RS-->>C: 200 OK
        else Không có quyền đối tượng
            DB-->>RS: Từ chối
            RS-->>C: 403 hoặc 404 theo chính sách
        end
    end
```

With opaque tokens, **the RS does not decode the token string** to find scopes. Metadata must come from a trusted source, typically the AS's introspection response, or an internal verification mechanism with equivalent guarantees.

### Example Client Call

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_R7xQ9k4n
Accept: application/json
```

The client sends the access token only to the **intended target API** over HTTPS. `opq_example_R7xQ9k4n` is a mock string for illustration. The client does not send a self-asserted header `X-Scopes: orders.read` as proof of authorization.

### Example Introspection from RS to AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_example_R7xQ9k4n&token_type_hint=access_token
```

The `Basic` credential above is a placeholder, **not a usable credential**. The RS must authenticate to the introspection endpoint via the mechanism configured by the AS; do not assume every implementation uses Basic. The request must run over TLS with restricted access. `token_type_hint` is only a hint and does not prove the submitted value is actually an access token.

The AS may respond:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read orders.write",
  "aud": "orders-api",
  "exp": 1924992000,
  "token_type": "Bearer"
}
```

`exp` and the identifiers are mock examples. Under **RFC 7662**, the `active` field confirms token status; other fields are **optional per the specification**. Therefore, the RS must have a contract with the AS regarding required fields to make a decision, such as `aud`, `scope`, subject, and resource bindings. If introspection does not supply enough data required by the endpoint, the RS **must not guess scopes or audience**.

If the token is no longer valid, the AS may return:

```json
{
  "active": false
}
```

The RS must reject the token. This outcome differs from the AS failing to reply due to a timeout: **a timeout means verification could not be completed**, proving neither token validity nor invalidity.

## 3. Checking in a Secure Order

On a protected endpoint, the RS should follow a consistent pipeline:

1. **Read the credential** from `Authorization: Bearer <access_token>`; reject missing tokens, unaccepted bearer schemes, or ambiguous headers. Accept tokens only over the transport channel specified by the API, preferring headers over HTTPS.
2. **Verify the token from a trusted source**: opaque tokens via introspection; JWT access tokens via signature and claims per configured issuer/algorithm/keys. Never use claims decoded without signature verification.
3. **Check validity**: confirm `active: true` for opaque tokens, lifetime, and policy-required status/binding constraints; reject revoked or expired tokens.
4. **Check audience/resource**: accept only tokens issued for the current API. A token intended for `billing-api` must not call `orders-api`.
5. **Extract scopes from verified data** and match against the policy of **HTTP method + route**. Never take scopes from query strings, request bodies, custom cookies, or client-asserted headers.
6. **Check subject and business permissions**: take verified subject/client context and check permissions on the order, organization, tenant, resource state, and relevant conditions.
7. **Return the result or deny with the right error type**, avoiding token or sensitive data exposure in logs and responses.

These steps may be implemented across an API gateway, middleware, and business service, yet **must not create gaps between layers**. If the gateway only verifies the token and forwards identity headers to a downstream service, the service must trust those headers **only when** arriving over an authenticated internal channel, client-sent headers are stripped/overwritten, and the trust boundary is protected. If the service can be called directly, it still needs to verify itself or force all requests through the trusted control layer.

## 4. Interpreting the Scope String Properly

Under OAuth 2.0, a scope list is represented as **scope tokens separated by ASCII spaces (SP)**; for example, `orders.read orders.write` contains **two** scopes. Each scope is an atomic identifier, and case sensitivity is significant. Match only exact names defined by the system.

### Incorrect Matching Approaches

- **Substring matching:** checking `"orders.read" in "orders.read_all"` and concluding `orders.read` is present is wrong.
- **Arbitrary case normalization:** `Orders.Read` is not implicitly equivalent to `orders.read`.
- **Self-invented wildcards or prefixes:** `orders.*` is meaningful only when both AS and RS **explicitly define, issue, and enforce** the corresponding wildcard policy; OAuth defines no default permission-granting wildcard.
- **Accepting empty strings/missing metadata** as a "full-access" scope.
- **Confusing one scope with multiple scopes:** an endpoint requiring both `orders.read` and `tenant.member` must not allow a token carrying only one of the two.

### AND and OR Operators Between Scopes

Each endpoint's policy must explicitly state:

| Policy | Check | Example |
| --- | --- | --- |
| **Single required scope** | Token has that exact scope. | `orders.read`. |
| **AND** | Token has **all** required scopes. | `orders.write` **and** `orders.approve`. |
| **OR** | Token has **at least one** scope in the allowed set. | `orders.read` **or** `orders.admin` if the system defines both for reading. |
| **AND combined with OR** | Token has all base scopes and at least one alternative scope. | `tenant.member` **and** (`orders.read` **or** `orders.admin`). |

This is **application-designed policy logic**; there is no OAuth rule automatically inferring that `orders.write` implies `orders.read`, or that `orders.admin` implies every scope. If implication is desired, explicitly encode the rule at the RS or issue all actually required scopes.

## 5. Building an Endpoint Policy Table

Instead of scattering string-checking `if` statements across controllers, an API should maintain an **auditable policy table** applied by method, route, and business operation.

| Method + route | Minimum scope | Permission conditions after scope check |
| --- | --- | --- |
| `GET /v1/orders/{id}` | `orders.read` | Subject may view order `id` in the corresponding tenant. |
| `POST /v1/orders` | `orders.write` | Subject may create orders for the target tenant. |
| `PATCH /v1/orders/{id}` | `orders.write` | Subject may edit that order in an editable state. |
| `POST /v1/orders/{id}/approve` | `orders.approve` | Subject holds approver role without violating separation of duties. |
| `DELETE /v1/orders/{id}` | `orders.delete` | Subject has delete permission and order is not in a deletion-forbidden state. |
| `GET /v1/orders` | `orders.read` | Query results must be **filtered by permissions and tenant**, never returning all records. |

Requests `GET /v1/orders/42` and `DELETE /v1/orders/42` share the same path yet have different permissions. Middleware must bind **HTTP method** to the exact route rather than checking by URL alone. For endpoints with resource parameters, an `id` from the route is not proof of ownership; the business service must look up permissions using the verified identity.

If the API has multiple versions, batch endpoints, GraphQL, or RPC, policy design must also apply to the **actual operation executed**, even when all requests pass through a single `/graphql` or `/rpc` URL.

## 6. Safe Scope-Checking Pseudocode in a Resource Server

The following Python example describes **evaluating already-verified metadata**, after the RS has extracted the token over HTTPS and received a trusted introspection result. This is illustrative policy-checking code; it does not include networking, introspection endpoint authentication, logging, or a complete HTTP framework.

```python
def has_required_scopes(scope_value, required_all, required_any=frozenset()):
    if not isinstance(scope_value, str):
        return False

    # OAuth scope list dùng dấu cách ASCII, và so khớp nguyên token.
    granted = set(scope_value.split(" ")) - {""}
    if not required_all.issubset(granted):
        return False
    if required_any and not granted.intersection(required_any):
        return False
    return True


def evaluate_token_metadata(meta, *, expected_audience, required_all,
                            required_any=frozenset(), now_epoch):
    # meta đến từ adapter introspection đã được tin cậy.
    if not isinstance(meta, dict) or meta.get("active") is not True:
        return "invalid_token"

    aud = meta.get("aud")
    if isinstance(aud, str):
        audiences = [aud]
    elif isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        audiences = aud
    else:
        return "invalid_token"  # contract yêu cầu có audience

    if expected_audience not in audiences:
        return "invalid_token"

    exp = meta.get("exp")
    if exp is not None:
        if isinstance(exp, bool) or not isinstance(exp, (int, float)):
            return "invalid_token"
        if now_epoch >= exp:
            return "invalid_token"

    if not has_required_scopes(meta.get("scope"), required_all, required_any):
        return "insufficient_scope"

    # Chỉ trả kết quả đã vượt các kiểm tra token/scope.
    # Handler còn phải kiểm tra quyền trên tài nguyên thật.
    return "scope_ok"


policy = {
    "expected_audience": "orders-api",
    "required_all": frozenset({"orders.read"}),
}

# Ví dụ: evaluate_token_metadata(introspection, **policy, now_epoch=clock())
```

**Notes when turning this into production code:**

1. `meta` must come from an adapter whose AS source has been verified, never built from client-sent request JSON. `active` is a true Boolean, not the string `"true"`.
2. RFC 7662 does not require the AS to always return `aud`, `scope`, or `exp`; this example **explicitly requires audience and scope** per the API's contract, while lifetime validity must be checked by the AS when returning `active`. In systems with other mandatory fields (issuer, token type, `cnf`, tenant), check them accordingly.
3. Returning `scope_ok` **is not yet an access grant decision**. Controllers/services must still evaluate `sub`, `client_id`, and specific resource permissions.
4. Bind route/method to the right policy and handle introspection errors **before** calling this function. Never convert timeouts into `{"active": true}` metadata.
5. `required_all` and `required_any` are policy sets **configured server-side**, never provided by the client.

If the AS's scope structure is not a space-delimited string, both sides must have an explicit contract; never arbitrarily coerce types and treat granted permissions as trustworthy.

## 7. Distinguishing Missing Scope from Missing Resource Permission

Suppose the AS confirms a token has:

```json
{
  "active": true,
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read"
}
```

When `user-123` calls `GET /v1/orders/42`, the RS determines the token has the right audience and required scope, yet **cannot return data yet** until it knows whether order `42` belongs to a tenant `user-123` is permitted to access.

| Scenario | Scope valid? | Data permission? | Illustrative result |
| --- | --- | --- | --- |
| `GET /orders/42`, order belongs to allowed tenant | Yes | Yes | `200 OK`. |
| `GET /orders/99`, order of another tenant | Yes | No | `403` or `404` per existence-concealment policy. |
| `POST /orders` when token only has `orders.read` | No | No need to evaluate further | `403 insufficient_scope`. |
| `GET /orders/42` when `aud=billing-api` | Not evaluated, wrong audience | Not evaluated | Reject token, usually `401`. |

In multi-tenant systems, a **client-sent tenant ID cannot be the sole source of truth**. The RS needs to bind tenant/subject from the verified token with internal data and current membership policies. Similarly, a service calling a service via Client Credentials cannot implicitly act on behalf of a user if the token only represents the client's own permissions.

Scope should be viewed as an **action-level permission gate**, while RBAC/ABAC and ownership/tenant checks form the subsequent decision layer. Checks must run even if the same client already read another resource earlier.

## 8. HTTP Response When Scope Is Insufficient

OAuth 2.0 Bearer Token Usage (RFC 6750) specifies how a Resource Server reports bearer token issues via the `WWW-Authenticate` header.

**Missing credentials:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

**Invalid, expired, or revoked token:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

**Valid token but missing scope for the operation:**

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

`scope` in the challenge indicates the required permission scope that the RS **may** disclose per policy. For complex AND/OR policies or stricter security needs, the API should avoid revealing unnecessary sensitive permission details. A `403` due to lacking business-object permissions does not need to include `insufficient_scope`: the token may already carry the right scope while the subject is unauthorized for that resource.

| Signal | Appropriate client handling |
| --- | --- |
| `401` missing token | Run a flow to obtain a valid access token. |
| `401 invalid_token` | May try a valid refresh mechanism and resend **with limits**; if unsuccessful, re-authenticate. |
| `403 insufficient_scope` | Do not repeat the old access token hoping it succeeds; if policy allows, request additional scopes via the proper authorization flow. |
| `403` due to no permission on order | Display insufficient permissions; refreshing the token will not alter resource policy. |
| `503` due to inability to introspect | Handle as temporary infra outage, retry with backoff if safe; do not clear user session by default. |

HTTP codes must reflect the actual cause. Do not equate AS timeouts with `active: false`, and do not turn insufficient scope into an unhandled `500` error.

## 9. Scope, Audience, and Lifetime in the Introspection Cache

Calling introspection on every request can increase latency and load on the AS. RSs often consider **caching opaque token verification results**, including AS-confirmed scopes/audiences, yet caching prevents revocations or permission changes from being noticed immediately.

For example, a token is issued at 09:00, and the RS introspects and caches `active: true` for 20 seconds at 09:02:00. The AS revokes the token at 09:02:05. While the cache remains valid, the RS **may** continue accepting the token if the design lacks an invalidation mechanism. This is **revocation lag due to cache policy**, not proof the AS failed to record the revocation.

Protection principles:

1. **Cache only verified metadata** from the right AS, with cache keys distinguishing token, issuer, and resource/audience context per contract; avoid mixing metadata across APIs.
2. **Bound TTL**: maximum TTL must be small and aligned with risk; never exceed the token's remaining lifetime when `exp` is present. Synchronize clocks and apply a reasonable skew margin.
3. **Guard against unintended policy changes**: if scopes or permissions are withdrawn, caches must be short, actively invalidated, or the API must continue checking dynamic permissions.
4. **Never use raw tokens as easily logged cache keys**; use fingerprints/HMAC or another protected lookup key with controlled cache access.
5. **Caching is not permanent access**: when TTL expires, re-verify; never extend the cache because the AS is failing unless policy explicitly permits it.

A conceptual TTL bound:

```text
ttl = min(configured_max_ttl, exp - current_time - clock_skew)
if ttl <= 0:
    không cache kết quả active
```

If the AS omits `exp`, the RS must rely on a maximum TTL policy and explicit validity contract; never infer an infinitely lived token. Any caching of `active: false` results also needs its own policy to avoid unintended side effects if token status or identifiers change.

## 10. When the Authorization Server Errors or Is Unreachable

Opaque tokens normally require the RS to contact the AS when there is no unexpired trusted cache. Network outages, timeouts, `429`, or `5xx` from introspection **are neither `active: true` nor `active: false` responses**. The RS must treat this as an **unverified state**.

| What the RS observes | Meaning | Recommended behavior |
| --- | --- | --- |
| Introspection `active: false` | Token is inactive per AS. | Reject token; usually `401 invalid_token`. |
| Introspection `active: true`, wrong audience | Token was not issued for this API. | Reject; usually `401 invalid_token`. |
| Valid metadata yet missing required scope | Token lacks permission for the operation. | `403 insufficient_scope`. |
| AS unresponsive, no valid cache | RS cannot verify the token yet. | **Do not grant access**; return a service error like `503` per policy. |
| AS unresponsive, cache still within approved TTL | Unexpired prior verification result exists. | May use cache per policy; still check resource permissions. |
| AS unresponsive, only expired cache remains | No trustworthy verification data left. | Deny processing as dependency error; do not silently renew cache. |

To minimize disruption, the RS can set introspection timeouts, bounded retries with jitter, circuit breakers, connection pooling, appropriate cache TTLs, and monitoring of AS error rates/latency. Retries must avoid amplifying load and overloading the AS further.

For highly sensitive APIs, **immediate revocation** requirements may mandate no caching or actively invalidated caches. This creates an availability trade-off when the AS is unavailable; define clear **revocation lag SLOs** and **API availability SLOs**.

## 11. If the Access Token Is a JWT, How Is Scope Verified?

With JWT access tokens, the RS typically verifies signature and claims locally instead of introspecting on every request. However:

- Must verify the JWT with **trusted keys and allowed algorithms**, never just Base64url-decode and trust `scope`.
- Must check `iss`, `aud`, `exp`, token type/profile such as **RFC 9068** when applicable, along with other system constraints.
- Only after those steps read `scope` per the JWT access token contract and match against route/method policy.
- A signed JWT does not indicate on its own that the token was revoked after issuance. If immediate revocation is needed, supplementary mechanisms like status checks or properly synced denylists are required.
- Bearer JWTs can still be **replayed** if stolen; signatures do not bind the token holder to the HTTP sender. DPoP or mTLS are separate sender-constrained token measures when deployed.

The main difference lies in the **source and verification method of metadata**; business logic for `requiredScopes`, audience, tenant, and per-resource permissions remains similar. Do not write two conflicting authorization rule sets just because one API receives opaque tokens and another receives JWTs.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Letting through on `active: true` alone | Valid tokens with wrong scope/audience still gain access. | Always check audience, scope, and data permissions. |
| Using `includes("orders.read")` on scope string | `orders.read_all` may be mistaken for `orders.read`. | Parse into a set and match **whole tokens**. |
| Trusting scopes sent by client in headers/body | Client escalates its own privileges. | Trust scopes only from the AS via token verification. |
| Having scope lets you read every record | Cross-user/tenant data leak (IDOR/BOLA). | Check subject, tenant, and per-object permissions. |
| Not matching audience | Tokens intended for another API can be reused. | Check `aud` matches the RS. |
| Allowing a "fallback scope" when introspection lacks metadata | Fail-open vulnerability. | Define mandatory field contract; deny when evidence is insufficient. |
| Skipping verification on AS timeout | Access granted without proof token is still valid. | Return dependency error; cache only within policy TTL. |
| Caching `active: true` for too long | Revocation and privilege withdrawal take effect slowly. | Risk-based TTL, invalidation, and dynamic permission checks. |
| Checking once at gateway then trusting client-sent headers | Spoofed identity/scope via direct path. | Protect trust boundary and strip/overwrite untrusted headers. |
| Checking scope on route while ignoring method/operation | Read permission used to perform writes or other operations. | Policy per method + route + actual operation. |

## 13. Test Scenario: One Token, Multiple Operations

Suppose the AS issues an opaque token with trusted metadata:

```json
{
  "active": true,
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api"
}
```

And the RS has policies `GET /v1/orders/{id} -> orders.read`, `POST /v1/orders -> orders.write`.

| Test case | Expectation | What is being tested |
| --- | --- | --- |
| GET order `42` belonging to `user-123`'s tenant | `200` | Token, audience, scope, and resource permissions are all valid. |
| GET order `99` belonging to another tenant | `403` or `404` | Blocks horizontal object access despite right scope. |
| POST new order when holding only `orders.read` | `403 insufficient_scope` | Policy per HTTP method. |
| GET with token holding only `orders.read_all` | `403 insufficient_scope` | No substring matching. |
| GET with `aud=billing-api` | Usually `401` | Rejects wrong-audience token. |
| GET with token for which AS returns `active: false` | `401 invalid_token` | Revocation/expiration must block. |
| GET missing bearer token | `401` + Bearer challenge | Requires token authentication. |
| GET on introspection timeout with no valid cache | `503` or corresponding dependency error, **no data returned** | Does not fail open when AS loses connectivity. |
| GET with missing or wrong-typed scope metadata | Deny access | Does not guess permission ranges. |
| GET after tenant permission withdrawn even if scope unexpired | Deny access | Checks current business authorization. |

In automated testing, run the scenario table above across **all paths to handlers** (gateway, service, API versions, equivalent endpoints) to avoid any route bypassing middleware.

## 14. Implementation Checklist and Self-Check Questions

Checklist before taking the API live:

- Every protected endpoint has a clear, audited **method/operation + scope** policy with negative tests.
- The RS trusts metadata only from AS/introspection or JWTs verified for the right issuer, signature, audience, and lifetime.
- Scopes are parsed into SP-delimited values and matched exactly; AND/OR rules are explicitly stated.
- The RS checks audience and required token type/bindings before evaluating scopes.
- After passing scope checks, the API still checks **subject, tenant, object permissions, and business policies**.
- Missing tokens, invalid tokens, insufficient scopes, and introspection outages are categorized properly; no secrets leaked in errors.
- Introspection cache has appropriate TTL and revocation policies; on AS errors, the API does not fall back to unverified allow.
- Access tokens, authorization headers, and sensitive metadata do not leak via logs, traces, metrics, observable cache keys, or URLs.

Self-check questions:

1. Why is `active: true` from introspection not enough to allow `POST /orders`?
2. Does a token with `orders.read_all` automatically carry `orders.read`? Why?
3. When introspection omits `scope`, what should the RS do if the endpoint requires `orders.read`?
4. May a token with `orders.read` but audience for `billing-api` be used at `orders-api`?
5. Why can a user with `orders.read` still be blocked from reading order `99`?
6. How should the API differentiate responses for insufficient scope, expired token, and unreachable AS?
7. How does introspection caching affect detection time for revoked tokens or withdrawn permissions?

**Key Takeaways:** scope validation at the Resource Server is **one mandatory step in the authorization decision chain**, not the entire chain. With opaque access tokens, the RS obtains scopes from authenticated introspection, checks the right audience and token status, matches scopes against endpoint policy, and then checks permissions on the specific resource. Lifetime, revocation, caching, and fault tolerance must be designed so that without sufficient trustworthy evidence, the API grants no access.

**Standards References:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8707 (OAuth 2.0 Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
