# Role of the Resource Server

**Resource Server (RS)** is the component that owns or provides **protected resources** in OAuth 2.0. When a client calls an API using an access token, the RS is where it is decided whether that request is allowed to proceed to data or business operations. For example, `Orders API` is a Resource Server protecting orders; `Documents API` protects documents; `Payments API` protects payment operations.

In module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, the focus is on **opaque access tokens**: a token from which the RS cannot derive trustworthy metadata simply by reading the token string. The RS typically verifies the token with the **Authorization Server (AS)** using *token introspection*, then independently enforces `scope`, `audience`, lifetime rules, and **per-resource permissions**. RS design must also handle token revocation, verification result caching, and connectivity failures with the AS.

This lesson belongs to the **Resource Server** chapter, with the central question: **At which exact step is the Resource Server responsible, whom does it trust, when does it deny, and how does it protect data?**

## 1. The Resource Server Among the Four OAuth 2.0 Roles

OAuth 2.0 distinguishes the following roles:

| Role | Responsibility | Example in an e-commerce application |
|---|---|---|
| **Resource Owner** | Entity capable of granting access to a resource; typically a user | Owner of the orders |
| **Client** | Application requesting an access token and calling protected resources | Web/mobile shopping application |
| **Authorization Server (AS)** | Executes the appropriate authorization flow, issues tokens, and manages token state | `https://auth.example.com` |
| **Resource Server (RS)** | Exposes APIs/resources and enforces token checks alongside access permissions | `https://api.example.com/orders` |

A system may deploy the AS and RS within the same product or on different servers. **The logical roles remain distinct:** the AS is the party that issues and confirms the status of access tokens; the RS is the party that must protect the resources to which the token is presented.

### Flow from Token Issuance to Resource Access

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server (Orders API)
    U->>C: Yêu cầu xem đơn hàng
    C->>AS: Thực hiện luồng OAuth thích hợp
    AS-->>C: Opaque access token
    C->>RS: GET /orders/ord-42 + Bearer token
    RS->>AS: Introspection nếu chưa có kết quả cache còn hạn
    AS-->>RS: active, scope, aud, sub, exp... theo chính sách
    RS->>RS: Xác minh token và quyền trên ord-42
    RS-->>C: 200, 401, 403 hoặc lỗi thích hợp
```

The diagram illustrates a scenario with an interactive resource owner. With the **client credentials grant**, the client may be a machine-to-machine service without an interactive user; the RS will enforce the appropriate client/principal permissions without assuming there must be a `sub` pointing to an end user.

> **Do not equate authentication with API authorization.** The fact that a client has logged in or received a token from the AS does not prove it is allowed to perform every action on every object at the RS.

## 2. Three Non-Negotiable Responsibilities of the Resource Server

From a security standpoint, the RS is the **Policy Enforcement Point** for its resources. Three verification layers must be separated:

1. **Access token verification:** Is there trustworthy evidence that the token is active, comes from an accepted AS, and meets usage conditions?
2. **Permission scope check:** Is the token intended for this RS (`audience`) and does it carry the `scope` corresponding to the current operation?
3. **Specific-resource authorization:** Is the subject or client allowed to read, modify, or delete the specific record being requested?

A request may pass layer 1 yet be rejected at layer 2 or 3. For example, a token that is still valid and carries `orders:read` still does not allow user A to view user B's private order.

```mermaid
flowchart TD
    A["Client gửi request và access token"] --> B{"Token được xác minh hợp lệ?"}
    B -- Không --> X["Từ chối token / xử lý lỗi xác minh"]
    B -- Có --> C{"Đúng audience, đủ scope?"}
    C -- Không --> Y["Từ chối vì không đủ điều kiện"]
    C -- Có --> D{"Được phép trên tài nguyên cụ thể?"}
    D -- Không --> Z["Từ chối theo chính sách nghiệp vụ"]
    D -- Có --> E["Thực hiện thao tác và trả dữ liệu được phép"]
```

**The AS does not decide permissions on individual orders on behalf of the RS** if the AS does not hold all of that business data and policy. Conversely, the RS should not infer token status solely from an uninspectable opaque string.

## 3. Specific Tasks of an RS During a Request

An RS is typically organized into responsibility blocks:

| Block | Task | Example |
|---|---|---|
| **HTTP entry point** | Receives the request, identifies protected endpoints, extracts the token via the proper mechanism | `GET /orders/ord-42` with `Authorization: Bearer ...` |
| **Token verifier** | Verifies the opaque token via introspection or an unexpired cached result | Reads `active`, `aud`, `scope`, `exp` from a trusted AS |
| **Principal resolver** | Converts verified metadata into a trusted identity/context | `sub = user-123`, `client_id = storefront` |
| **Authorization policy** | Matches scope, audience, tenant, and business permissions | `orders:read`, `tenant-7`, ownership |
| **Business service/data layer** | Processes only when permissions succeed; prevents data leakage via queries and responses | Queries orders belonging to the allowed tenant |
| **Security observability** | Logs errors, latency, audits, and access events without exposing the token | `request_id`, `policy_result`, `introspection_latency` |

These components may reside within the same application, in middleware, or at a gateway. What matters is that **sufficient checks occur before sensitive data is returned**, and no secondary route bypasses them.

### Receiving Access Tokens Properly

For bearer tokens under RFC 6750, the RS typically reads from the header:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_Q7x92pL5cU...
Accept: application/json
```

The RS must handle cases where the header is missing, malformed, has multiple conflicting token sources, or uses an unsupported scheme. Avoid passing bearer tokens via query string because URLs easily end up in history, logs, analytics, or referrers. **Always use TLS** to protect tokens in transit.

Do not take identity, scope, or roles from client-constructed headers such as `X-User-Id` or `X-Role` to bypass verification. If a gateway has already verified the token and forwards identity downstream to the backend, the RS needs a **trust model between the gateway and backend**: an authenticated transport channel, sanitized incoming headers, no direct client access to the backend, and verifiable authorization policies.

## 4. Why Do Opaque Tokens Make the RS's Verification Role Clearer?

An opaque access token may look like:

```text
opq_Q7x92pL5cU0vR3sM...
```

The RS **cannot trust that this string proves by itself** the subject, expiration, audience, or scope. Metadata is managed or verified by the AS via an authoritative mechanism. A common approach is **RFC 7662 — OAuth 2.0 Token Introspection**.

The RS calls the configured introspection endpoint of the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_Q7x92pL5cU0vR3sM...&token_type_hint=access_token
```

This is an example. Systems may authenticate the RS using HTTP Basic, mTLS, private-key JWT, or another mechanism supported by the AS. **The RS must be authenticated and authorized to introspect**; the endpoint should not allow anyone possessing a token string to look up sensitive metadata. `token_type_hint` is a hint for the token type and does not determine validity.

An illustrative response:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000,
  "token_type": "Bearer"
}
```

Under RFC 7662, **`active` is the core field**; the remaining metadata fields are optional and depend on the AS–RS contract. `exp` in the example is a Unix timestamp in seconds. The RS must know **which fields are required for its policy** and must deny when the corresponding trustworthy evidence is absent.

If the AS determines the token is inactive or cannot be disclosed in the inspection context, the response may be:

```json
{
  "active": false
}
```

The RS does not need to guess the detailed cause (non-existent, expired, revoked, restricted inspection permission) to decide: `active: false` means **that token must not be used to access resources**.

### HTTP 200 Does Not Mean the Token Is Valid

| Introspection result | Interpretation | What must the RS do? |
|---|---|---|
| HTTP 200, `"active": true` | The AS confirms the token is active in context | Further check audience, scope, time, and business permissions |
| HTTP 200, `"active": false` | The AS does not confirm the token is active | Reject the token |
| HTTP 200, missing `active` or `"active": "true"` | Response does not match expected schema | Do not grant access; handle verification error |
| HTTP 401/403 **from AS** | The RS is not authenticated/authorized for introspection | Do not grant access; report dependency/configuration error |
| Timeout, HTTP 5xx, TLS error to AS | Unable to obtain a fresh trustworthy decision | Use unexpired cache if policy allows; otherwise fail closed |

**A verification error is different from an inactive token result.** In particular, do not convert a `timeout` into `active: true` to preserve uptime, and do not cache a 5xx error as a revoked token result.

## 5. Roles of Scope, Audience, and Principal at the RS

The following three concepts answer three different questions:

| Attribute | Question | Consequence at the Resource Server |
|---|---|---|
| **`aud` (audience)** | **Where** was the token issued to be used? | Accept only tokens intended for the protected API/resource |
| **`scope`** | **What scope of operations** was the token granted? | Endpoint requires the appropriate scope |
| **`sub` / `client_id`** | **Which subject or client** do the permissions relate to? | Identifies the principal to apply data policies |

For example, the AS issues a token with:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

For `GET /orders/ord-42`, the RS needs to check:

- `active` is of boolean type `true`;
- audience includes Orders API; a token intended only for Billing API must not be used here;
- the scope list contains **exact** `orders:read`;
- `user-123` is allowed to view `ord-42`, such as belonging to the same tenant and having ownership.

If the user calls `DELETE /orders/ord-42`, the RS may require a separate scope such as `orders:delete`. `orders:read` is insufficient and does not implicitly include delete operations.

**Scope is not permission to access every record.** Scope describes the authorized range of access, whereas per-record policies must be checked within the business context. In a multi-tenant SaaS, having `orders:read` and the same issuing AS still does not permit reading another tenant's orders.

### Missing or Inconsistent Metadata Fields

The AS might not return `aud` or `sub` in some implementations. The RS must not implicitly default them to permissive values. If security policy requires audience binding, the AS–RS contract must provide equivalent and trustworthy evidence; otherwise, **denial** is the safe choice.

With the client credentials grant, a token may represent an application and `client_id`, with no end user. The RS needs to distinguish machine-to-machine permissions from user-based permissions rather than fabricating an ungrounded "user".

## 6. Per-Resource Authorization: The Resource Server's Own Responsibility

Consider an e-commerce system serving multiple stores. An order has data:

```json
{
  "id": "ord-42",
  "tenant_id": "tenant-7",
  "owner_user_id": "user-123",
  "total": 450000
}
```

A request carrying an active token with `orders:read` still needs to match `tenant_id` and `owner_user_id`, or clearly defined administrative permissions. If the RS only checks scope, an attacker can swap `ord-42` for another order's ID and exploit **Broken Object Level Authorization (BOLA/IDOR)**.

One way to apply the policy:

```text
may_read_order(principal, order):
    if principal.tenant_id != order.tenant_id:
        return false

    if principal.user_id == order.owner_user_id:
        return true

    if principal.has_business_role("orders_support") and
       principal.role_allows_reading_this_order(order):
        return true

    return false
```

The values `principal.tenant_id` and roles must only be taken from **trustworthy sources**: verified metadata or the RS's permissions database. Do not take self-asserted tenant or role values from the client in the body/header to make decisions.

At the data access layer, queries should be **scoped by tenant/principal where feasible** and continue with object-level permission checks. This approach reduces the risk of overly broad queries accidentally returning unfiltered results, though it does not replace application policy.

### Permission Decisions Can Change While a Token Remains Active

An employee may transfer departments, lose customer support privileges, or be removed from a tenant before the token expires. The token may remain `active: true` and retain `orders:read`, while permission to read a specific order has changed. Therefore, **caching introspection results** does not equate to **caching business authorization results**; the two cache types have different sources, TTLs, and invalidation processes.

## 7. Sample Processing Pipeline at a Resource Server

The following pseudocode illustrates **deny-by-default** and separation of concerns. This is not a complete implementation for a specific framework.

```text
GET /orders/{order_id}:

    token = parse_authorization_bearer(request)
    if token missing or malformed:
        return 401 with Bearer challenge

    try:
        state = find_valid_introspection_cache(
            token, trusted_issuer, tenant_context, resource_context
        )
        if state missing:
            state = introspect_via_trusted_as(token)
            cache_according_to_policy(state)
    except IntrospectionUnavailable:
        return 503 (service unavailable, no protected data)

    if state.active is not boolean true:
        return 401 (invalid_token)

    if not issuer_and_tenant_are_trusted(state):
        return 401 (invalid_token)

    if not audience_matches_current_api(state.aud):
        return 401 (invalid_token)

    if not required_time_constraints_hold(state):
        return 401 (invalid_token)

    scopes = parse_exact_scope_set(state.scope)
    if "orders:read" not in scopes:
        return 403 (insufficient_scope)

    principal = resolve_principal_from_trusted_metadata(state)
    order = load_order_scoped_to_allowed_tenant(order_id, principal)

    if order missing or not may_read_order(principal, order):
        return 403 or 404 (according to resource disclosure policy)

    return 200 (authorized order representation)
```

In practice, **data read ordering**, error details, and tenant handling must avoid leaking record existence. Some APIs use 404 instead of 403 for out-of-scope resources. Apply this consistently according to product policy.

### Testable Error Mapping

| Scenario | Typically appropriate API response | Reason |
|---|---|---|
| Missing access token on a required endpoint | **401 Unauthorized** | No valid bearer credential present |
| Invalid, expired, or `active: false` token | **401 Unauthorized** | Token cannot be used |
| Valid token but missing scope | **403 Forbidden** | Insufficient operation scope; `insufficient_scope` may be used |
| Valid token but no permission for the order | **403** or **404** per policy | Permission denied or object not disclosed |
| AS error, cache miss/expired | **503 Service Unavailable** or appropriate service error | No fresh verification result; access not granted |

Under RFC 6750, the RS can return the **`WWW-Authenticate: Bearer`** header with appropriate error information. Example for insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

**Avoid exposing raw tokens**, introspection secrets, user data, or token store details in error messages.

## 8. What Does the RS Do When a Token Is Revoked or Expired?

**Expiration** is when a token can no longer be used after a certain point in time. **Revocation** is when the AS ends a token's validity early, for example when a device is lost, a client is disabled, or session privileges must be terminated urgently.

The RS needs to be designed to **observe the new state**. When introspection for a revoked token returns `active: false`, the RS rejects the token. However, if the RS cached `active: true`, it might not know of the change until the cache expires or is actively invalidated.

Suppose:

```text
10:00:00  RS introspect -> active: true; cache 30 giây
10:00:08  AS thu hồi access token
10:00:20  RS có thể dùng kết quả cache còn hạn
10:00:30  Cache hết hạn
10:00:31  RS introspect lại -> active: false -> từ chối
```

In the example, the revocation detection delay can be around **23 seconds** after the action at the AS, not counting state synchronization across AS nodes. The statement "opaque tokens can be revoked immediately" applies only at the **source of truth**; the RS enforces revocation according to the **verification and caching** mechanism as designed.

### Caching Rules for the RS

1. **Short and bounded TTL:** if `exp` is returned by the AS and trustworthy, do not cache `active: true` results past token expiration. An illustrative formula is `TTL = max(0, min(TTL_policy, exp - now))`, with clock skew handled per policy.
2. **Context-keyed cache:** AS/issuer, tenant, RS/audience, and conditions affecting verification results must be distinguished. A token verified at Orders API must not automatically reuse the same result for Billing API.
3. **Do not put tokens in logs:** a protected HMAC/fingerprint may be used as the cache key; also protect metadata inside the cache.
4. **Separate negative responses and errors:** `active: false` may be cached briefly per policy; timeouts, HTTP 5xx, and wrong RS–AS credentials are not negative token results.
5. **Purge cache on revocation if needed:** reliable invalidation events can shorten latency, but lost events, replication, and concurrent request handling must be accounted for.
6. **Do not arbitrarily reuse business decisions:** permission to read an order can change independently of the token.

If the AS returns HTTP cache directives such as `Cache-Control: no-store`, the RS must design caching usage in compliance with the HTTP contract and policy, rather than ignoring it just to boost cache hits.

## 9. Resilience: The Resource Server Must Not Guess That a Token Is Valid

Opaque tokens usually require the RS to query the AS when there is no unexpired introspection result. This is an operational trade-off compared to locally verified JWT access tokens. When the AS loses connectivity, the RS needs to know the approved behavior:

```mermaid
flowchart TD
    A["Request dùng opaque token"] --> B{"Có kết quả introspection cache còn hạn?"}
    B -- Có --> C["Dùng metadata đã xác minh"]
    B -- Không --> D["Gọi AS qua TLS với timeout"]
    D --> E{"Kết quả?"}
    E -- "active: true" --> C
    E -- "active: false" --> F["Từ chối token"]
    E -- "timeout / 5xx / lỗi xác thực" --> G["Không cho phép; trả lỗi dịch vụ"]
    C --> H["Kiểm tra audience, scope, tenant và quyền tài nguyên"]
    H --> I["Cho phép hoặc từ chối theo chính sách"]
```

**Fail closed** means **not granting access when there is no valid verification evidence**. This behavior does not require every AS failure to become HTTP 401: an invalid token and a system currently unable to verify are two different situations.

The RS can improve resilience through:

- **Timeouts** within the request latency budget, bounded retries, and backoff.
- **Circuit breakers**, concurrent introspection request limits, and connection pooling.
- **Rate limiting** requests carrying junk tokens to protect the AS from overload.
- **Multiple AS instances / fallback connection paths** and monitoring across network, DNS, TLS, and credentials.
- **Caches with TTLs aligned to business risk**, with clear awareness of revocation limits.

Using a cache **past its TTL** when the AS loses connectivity is a decision that accepts stale state with risk, which must be explicitly specified and constrained; do not enable it silently on sensitive APIs. If the system requires completely offline token verification, evaluate local JWTs and separately accept or solve the early-revocation problem.

## 10. Responsibility Boundaries with Gateways, AS, and Microservices

An RS rarely operates alone. In a distributed system:

```mermaid
flowchart LR
    C["OAuth Client"] --> G["API Gateway"]
    G --> O["Orders API (RS)"]
    G --> B["Billing API (RS)"]
    O --> A["Authorization Server"]
    B --> A
    O --> DB[("Orders data")]
    B --> BD[("Billing data")]
```

**The Gateway** can check bearer tokens and block requests early. However, the RS or policy service **still needs sufficient trustworthy information** to check tenants, per-record permissions, and business conditions. If the backend relies on gateway-attached identity headers, it must prevent client header spoofing, ensure only the gateway can call the backend over an authenticated channel, and clearly define who is responsible for re-verification.

**The Authorization Server** issues tokens, provides introspection, and manages token state. The RS should not place token issuance logic, passwords, or refresh tokens in business endpoints unless the architecture requires it. Refresh tokens are typically used between the client and AS to obtain new access tokens; the RS typically handles access tokens.

**Downstream services:** if Orders API calls Billing API, do not forward the client's token to Billing API by default. The token may only carry the Orders API audience. An appropriate authorization mechanism is needed, such as an access token specifically for Billing API or **OAuth 2.0 Token Exchange** when supported and properly designed by the system.

### Differences from JWT Access Tokens

| Question | Opaque token + introspection | JWT access token + local verification |
|---|---|---|
| How does the RS know token validity? | Queries trusted AS/verification service or uses unexpired cache | Verifies signature and claims using trusted keys/policy; may supplement with status checks |
| Does the RS depend on the AS while processing a request? | Usually yes on cache miss | May not need a round trip if keys/policy are ready |
| Early revocation? | The AS can return `active: false` when the RS re-checks | Valid signature does not reflect revocation; additional mechanisms needed |
| Must the RS check audience, scope, ACL? | **Yes** | **Yes** |
| Risk when bearer token is exposed? | Still present while token remains active | Still present while token remains active |

A readable JWT payload **does not mean verified**: the RS must verify signature, algorithm, issuer, audience, timestamps, appropriate keys, and applicable profile before trusting claims. Conversely, an unreadable opaque token **does not inherently prevent theft or replay**. Sender-constrained access tokens (mTLS-bound/DPoP) can be considered if reducing the usability of stolen tokens is required and all components support them.

## 11. Complete Scenario: Multi-Tenant Documents API

A SaaS system stores documents for organizations. The AS issues an opaque access token for `Documents API`:

```json
{
  "active": true,
  "client_id": "workspace-web",
  "sub": "user-789",
  "scope": "documents:read",
  "aud": "https://api.example.com/documents",
  "exp": 1924992000
}
```

The RS receives a request:

```http
GET /documents/doc-155 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_jP7w3Lz0c...
```

From business data, `doc-155` belongs to `tenant-9`. The RS looks up `user-789`'s permissions within the tenant and on the document:

| Condition | Example | Decision |
|---|---|---|
| `active` | `true` | Continue checking |
| Audience | `https://api.example.com/documents` | Correct RS |
| Scope | `documents:read` | Sufficient to attempt read |
| Tenant | Does principal belong to `tenant-9`? | If not, deny |
| Permission on `doc-155` | Is owner, shared member, or permitted role? | If not, deny |
| Lifetime/cache | Is token unexpired, introspection result valid? | If not, re-verify or deny |

For `GET /documents/doc-155`, if all conditions are met, the RS returns the document. If the principal belongs to another tenant, the RS denies despite `active: true` and `documents:read`.

Some time later, an administrator revokes the token. From the RS's perspective, **the next request after cache expiration or invalidation** must receive `active: false` and must not be granted access. If the AS fails when the RS has no valid cache, the RS does not serve the document merely because an earlier request succeeded.

### What Information Should the RS Log?

For incident investigation and auditing, the RS may log: `request_id`, endpoint, policy outcome, error type, RS/tenant (if safe), introspection latency, and cache hit. **Do not store raw bearer tokens, RS–AS credentials, sensitive contents of introspection responses, or document data in security logs.** If token correlation across systems is needed, use a securely generated fingerprint with controlled access.

## 12. Resource Server Protection Checklist

When designing, reviewing, or operating an RS that receives opaque access tokens, verify:

- [ ] Every protected resource endpoint enforces access token requirement and verification; do not substitute **ID tokens** or **refresh tokens**.
- [ ] Tokens travel over TLS, are extracted properly, and do not end up in URLs or logs.
- [ ] Introspection uses a trusted AS endpoint, with RS authentication/authorization and protected secrets.
- [ ] `active` is checked as the proper boolean type; `active: false`, protocol errors, and infrastructure errors are not turned into access grants.
- [ ] The RS verifies issuer/tenant and exact API audience; tokens issued for other RSs are rejected.
- [ ] Endpoints require specific scopes matched exactly; self-asserted scopes, roles, or subjects from the client are not trusted.
- [ ] **BOLA/IDOR** policies are handled: check per-record permissions, tenant, ownership, and business operations.
- [ ] Introspection cache has bounded TTL and context-aware keys not exceeding token lifetime; revocation detection limits are clearly measured.
- [ ] Fail-closed policy exists on cache miss when AS errors occur; reasonable timeouts, retries, circuit breakers, and rate limits are in place.
- [ ] Gateway, backend, and downstream services have clear trust boundaries; tokens are not forwarded to the wrong audience.
- [ ] Audits/metrics capture sufficient operational events without exposing tokens or private data.

## 13. Tests Confirming the RS's Role

| Test case | Expected result |
|---|---|
| Missing token on required endpoint | 401, no data returned |
| `active: false` | 401, business logic not executed |
| `active: true` but audience belongs to another API | Deny |
| `active: true` but missing endpoint scope | 403 with appropriate `insufficient_scope` behavior |
| Sufficient scope but resource belongs to another tenant | Deny per business policy |
| Only changing document ID to another user's object | No BOLA/IDOR data leak |
| AS returns missing `active` or string `"true"` | Do not grant access; handle malformed schema response |
| AS timeout and cache miss/expired | Fail closed, appropriate service error |
| Positive cache unexpired while token is revoked at AS | Verify cache acceptance window matches actual TTL |
| Cache miss after revocation | Deny when AS returns `active: false` |
| Token issued for another tenant or issuer | Deny and do not reuse cross-context cache |
| Gateway forwards client-populated identity headers | Spoofed headers are neither trusted nor forwarded |
| Machine-to-machine principal with no user `sub` | Apply appropriate client policy, do not infer user identity |

Revocation testing must consider **update time at the AS**, multi-region synchronization, and TTL expiration at the RS. Testing the introspection API in isolation does not prove system-wide revocation timing.

## 14. Self-Check Questions

**1. The AS returns `active: true` but `aud` is only for Billing API; may Orders API accept the token?**

No. An active token is not enough; the RS must confirm the token was issued for its own audience.

**2. A user has `documents:read` but is accessing another tenant's document. How does the RS handle it?**

Deny according to resource policy. Scope does not prove permission to read all documents; tenant and ownership/ACL must be checked.

**3. Introspection times out. Can the RS return data because the token was `active: true` 2 minutes ago?**

Only if there is a **cache entry permitted by TTL and context** along with other permission checks. If the cache is expired or absent, fail closed by default and return an appropriate service error; stale state is not automatically extended.

**4. The gateway has already verified the access token. Can the Orders API backend skip all permission checks?**

No. The gateway may enforce common checks, but there must be a trustworthy mechanism transferring context to the backend. Per-order access permissions must still be enforced where sufficient business data resides, or by an equivalent policy service.

**5. How does a validly signed JWT differ from an opaque token regarding the RS's authorization responsibilities?**

They differ primarily in the **token verification mechanism**. Whether JWT or opaque, the RS still must check issuer, audience, scope, lifetime, and permissions on specific resources. A JWT signature does not replace business authorization.

## Key Takeaways

**The Resource Server is the resource protection point in OAuth 2.0.** With opaque access tokens, the RS typically verifies the token via Authorization Server introspection, then enforces audience boundaries, scopes, and business permissions on individual resources. `active: true` is the starting point for evaluation, **not an all-access pass**. How caching, expiration, revocation, and AS failures are handled determines whether the RS maintains proper security boundaries when the system changes or experiences outages.

**Foundational documents:** [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
