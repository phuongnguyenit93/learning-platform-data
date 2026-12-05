# Granting Access

A **Resource Server** (RS) receives access tokens from clients, yet must never treat "having a token" as sufficient to return data. The RS must determine **whether the token is trustworthy and active**, **whether the token is intended for this API and carries permission for the action**, and **whether the subject is permitted to act on the specific resource**. Only when all required conditions are satisfied does the RS **grant access** (*allow*); otherwise it must deny (*deny*).

With an **opaque access token**, the RS typically needs to call **OAuth 2.0 Token Introspection** to check state managed by the Authorization Server (AS). With a **signed JWT access token**, the RS can verify signature and claims locally. Differences in how tokens are verified do not change the core responsibility: **the final decision for each API request must rest on both token validity and resource access policy**.

This lesson belongs to the **Resource Server** section of the opaque token security module. The focus is on building a **safe allow/deny** pipeline: checking status, issuer, audience, scope, subject, tenant, object permissions, lifetime, revocation, caching, and error handling without inadvertently opening access.

## 1. How Does Granting Access Differ from Token Verification?

Suppose `user-42` uses application `sales-dashboard` to read order `ord-123`:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_X8m2Qj...opaque...
```

There are two separate questions:

1. **Token validation — Can this token be trusted?** Was the token issued by a trusted AS, is it still active, does it have the right audience, sufficient metadata, and satisfy lifetime/security binding conditions?
2. **Request authorization — Is this action permitted?** Does the token have scope `orders.read`, does the subject attached to the token have permission to view `ord-123`, belong to the right tenant, and satisfy data policies?

A token receiving `active: true` from introspection **does not mean** the user can read every order. Conversely, a user who owns an order **cannot use a fake, expired, or wrong-API token** to access it.

### 1.1. Involved Roles

| Component | Responsibility |
| --- | --- |
| **Resource Owner** | Entity authorized to grant access to resources within policy scope |
| **Client** | Application receiving access tokens and sending requests |
| **Authorization Server (AS)** | Issues tokens, decides authorization scope, manages state/revocation, provides introspection if supported |
| **Resource Server (RS)** | Verifies tokens/evaluates trust context, enforces policies on requests, and returns or denies data |
| **API Gateway** (if present) | Entry point that may check tokens and apply route policies; backend still must check resource permissions |

The AS controls **delegated authorization issued**; the RS controls **actual access to APIs and data**. Both responsibilities must align through an explicit contract on audience, scope, subject, tenant, and trusted attributes.

## 2. The Allow/Deny Decision Model

Logically, the RS grants access only when **all** relevant conditions hold:

```text
ALLOW(request) =
    route_is_protected_and_valid
    AND token_is_authentic_and_active
    AND issuer_is_trusted
    AND audience_matches_this_resource_server
    AND token_is_within_time_and_sender_constraints
    AND required_scope_is_granted
    AND principal_and_tenant_are_valid
    AND principal_is_allowed_on_target_resource
    AND business_conditions_allow_operation
```

This is a conceptual expression, not a list of claims every token must carry. For instance, `iss`, `sub`, `aud` may not appear in a particular introspection response; when the RS requires a condition absent from metadata, it must verify via **another trusted source in the designed contract** or **deny**, never guess.

**Deny-by-default principle:** missing policy, missing mandatory metadata, insufficient scope, mismatched audience, invalid token, or undetermined resource permission must all result in **no access granted**.

### 2.1. Three Commonly Used Layers

| Layer | Typical checks | Example |
| --- | --- | --- |
| **Token / trust** | `active`, issuer, audience, expiration, sender binding | Token was issued for Orders API and is still valid |
| **Operation / permission** | Scope, action-type permissions, method/route | `orders.read` for GET, not for DELETE |
| **Object / business policy** | Ownership, tenant, role, sharing, object state | `user-42` sees only their own orders or shared orders |

If the first layer fails, there is no reason to proceed to the remaining layers. If the token is valid yet lacks scope, the RS denies the operation. If scope suffices yet owner or tenant mismatches, the RS still denies the resource.

## 3. Request Path in a System Using Opaque Tokens

An example with an AS and Orders Service:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Orders / Policy Store
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>RS: Đọc route, token và chính sách cơ bản
    RS->>AS: POST /introspect (RS xác thực)
    AS-->>RS: active, aud, scope, sub, client_id, exp...
    alt Token sai hoặc không đủ quyền thao tác
        RS-->>C: 401 hoặc 403
    else Token và scope hợp lệ
        RS->>DB: Tìm đơn hàng trong tenant cho phép
        DB-->>RS: Đối tượng + quyền hiện tại
        RS->>RS: Đánh giá object/business policy
        alt Đủ quyền trên đơn hàng
            RS-->>C: 200 OK + dữ liệu được phép
        else Không đủ quyền
            RS-->>C: 403 hoặc 404 theo chính sách
        end
    end
```

Implementation steps:

1. **Identify the endpoint and corresponding policy.** `GET /orders/{id}` may require `orders.read`; `DELETE /orders/{id}` requires stronger scope and permissions.
2. **Receive the token properly.** Use the `Authorization: Bearer ...` header over HTTPS; check for missing, malformed, duplicate headers, or abnormal length.
3. **Verify the token with the AS or a trusted source.** For opaque tokens, introspection or state lookup; cache is used only within valid lifetime and context.
4. **Check audience, scope, timestamps, and required metadata.** A token active at the AS may still not be intended for this API.
5. **Construct the verified subject context.** Never take `userId` or `tenantId` directly from client headers and treat them as truth.
6. **Load the resource within tenant scope and apply object policy.** Consider avoiding leaking existence of resources belonging to other tenants.
7. **Return only data and fields allowed by policy.** For write operations, check constraints at write time.
8. **Record appropriate audits and metrics.** Log decision reasons safely without logging raw Bearer tokens.

## 4. Verifying Opaque Access Tokens Before Granting Access

An opaque token is a string without public claim structure that an RS can rely on:

```text
opq_9wRtU5...random-secret...
```

**Do not parse the token as a JWT, do not guess scopes from prefixes, and do not trust the string merely because it looks AS-issued.** If the AS supports RFC 7662, the RS calls the preconfigured introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_9wRtU5...random-secret...&token_type_hint=access_token
```

This example illustrates a **confidential Resource Server** using client authentication. Depending on the system, mTLS, private-key JWT, or another AS-permitted mechanism may be used. `token_type_hint` is an optional hint; it does not determine whether the token is valid. The channel must use TLS and the introspection endpoint must be protected by the AS to prevent use as a token-probing oracle.

Illustrative response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Under RFC 7662, **`active` is the mandatory field in a successful introspection response**. Remaining fields depend on the AS and integration contract; do not assume they are always returned. `exp`, if present, is a Unix timestamp in **seconds**.

### 4.1. How the RS Handles the Introspection Response

| Field / condition | Rule before allow | Common pitfall |
| --- | --- | --- |
| **`active`** | Must be boolean `true` | HTTP 200 does not mean the token is active |
| **Trusted AS** | Result comes from trusted endpoint over protected channel | Accepting client-injected metadata |
| **`aud`** | Confirm token is intended for the right RS/API | Trusting a token solely because of shared issuer |
| **`scope`** | Has sufficient exact scopes for the operation | Using substring matching |
| **`sub` / `client_id`** | Interpret subject/client properly per grant and policy | Treating every token as representing an end user |
| **`exp`** | Do not use past expiration; enforce cap when caching | Caching active past expiration time |
| **Sender binding** (if any) | Verify proof binding the presenter to the token | Treating key-bound tokens as free Bearer tokens |
| **Resource permissions** | Must be verified separately by the RS | Allowing every record when token is active |

If the AS returns:

```json
{"active": false}
```

The RS must reject. **Do not infer the cause** from `active: false`: the token could be expired, revoked, non-existent, or invalid in the introspecting RS's context.

If the introspection response omits `active` or has the wrong value type, the RS must not grant access. If `active: true` yet metadata **required by API policy** is missing, the RS must have an equivalent trustworthy verification method; otherwise, deny.

### 4.2. Introspection Endpoint Returns Errors or Is Unavailable

When the AS times out, encounters a TLS error, returns HTTP 5xx, or RS authentication fails, the RS **lacks grounds** to confirm token validity in that check. The system may use an unexpired cache when policy permits; otherwise it must **fail closed**. This is a verification service outage, not necessarily synonymous with a bad token. The API may respond `503 Service Unavailable` by design rather than always returning `401`.

## 5. Audience and Scope: Two Independent Checks

Suppose the AS issues a token for:

```text
audience = https://api.orders.example
scope    = orders.read
subject  = user-42
```

This token may satisfy basic conditions for `GET /orders/{id}` at Orders API. It **does not** automatically satisfy other requests:

| Request | Unmet condition | Decision |
| --- | --- | --- |
| `GET /orders/ord-123` for authorized user | If all conditions hold | **Allow** |
| `DELETE /orders/ord-123` | Missing `orders.delete` | **Deny** |
| `GET /billing/invoices/inv-3` | Audience is Orders, not Billing | **Deny** |
| `GET /orders/ord-999` belonging to another tenant | Missing object/tenant permission | **Deny** |
| `GET /orders/ord-123` after token revocation | Token is no longer active per latest state | **Deny** |

### 5.1. Scope Describes Operation Permissions

Scope is usually a space-delimited set of strings, for example:

```text
orders.read orders.export
```

The RS must split elements accurately and check **exact elements**. Do not use:

```text
if scopeString.contains("read"): allow   // SAI
```

Because `orders.read.private` or `billing.read` does not necessarily grant `orders.read`. An endpoint may demand **multiple scopes simultaneously** or **one of several scopes**; express this clearly in policy, avoiding semantically wrong "has any scope" checks.

### 5.2. Audience Describes the Token's Target

A token's audience must match the RS identifier agreed upon by AS and API, e.g., `https://api.orders.example`. Do not match by arbitrary URI prefixes or external hostnames if those are not registered audiences.

```text
expectedAudience = "https://api.orders.example"

if tokenAudience == "https://api.orders.example.attacker.test":
    deny    // không được chấp nhận bằng startsWith(expectedAudience)
```

With JWTs, `aud` may be a string or array; with introspection, actual metadata format must be defined in the contract. If a token has multiple audiences, the RS may accept it only when the verified list **contains the RS's exact audience** and policy permits multi-audience tokens.

### 5.3. So Who Is Allowed to Read Data?

Holding scope `orders.read` is only **delegated permission for an operation type**. Permission to read a specific order depends on the Resource Owner, subject/client, tenant, sharing relationships, workgroups, or business rules.

The RS should not try to turn scope names into object ownership. For instance, scope `orders.read` does not imply `read_all_orders`. If administrative permission to view all orders is needed, define a separate policy with proper verification conditions and audits.

## 6. Resource Authorization: RBAC, ABAC, and ReBAC

After a token is valid, the RS still must determine **permissions for a specific record, document, or operation**. Three common modeling approaches, often combined, are:

| Model | Based on | Example |
| --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Roles assigned to the subject | `support-agent` may view orders belonging to the support department per policy |
| **ABAC** (Attribute-Based Access Control) | Attributes of subject, resource, action, environment | Allow editing only unlocked orders, within a valid tenant and permitted business hours |
| **ReBAC** (Relationship-Based Access Control) | Relationships between subject and object | User is owner, shared recipient, or member of a group with document access |

A product might use scopes as the **coarse authorization gate**, RBAC to classify roles, and ReBAC/ABAC to decide specific resources.

### 6.1. Example Checking an Order by Tenant

Suppose:

```json
{
  "orderId": "ord-123",
  "tenantId": "tenant-A",
  "ownerId": "user-42",
  "status": "OPEN"
}
```

Trusted context after checking the token:

```json
{
  "subject": "user-42",
  "clientId": "sales-dashboard",
  "allowedTenantIds": ["tenant-A"],
  "scopes": ["orders.read"],
  "audience": "https://api.orders.example"
}
```

Values in the context above are internal examples only. They must be **verified from the AS or a trusted policy source**, not client-sent information trusted blindly by the RS.

Rule:

```text
canReadOrder(context, order) =
    context.scopes containsExactly "orders.read"
    AND order.tenantId in context.allowedTenantIds
    AND (
        order.ownerId == context.subject
        OR policy.isOrderSharedWith(context.subject, order.id)
        OR policy.hasApprovedSupportAccess(context.subject, order)
    )
```

If the token is active yet `order.tenantId` is `tenant-B`, the RS must deny. Even if `orderId` in tenant A and tenant B happens to collide, one cannot look up and allow based solely on ID while ignoring tenant.

### 6.2. Preventing Broken Object Level Authorization (BOLA)

A critical bug: API `GET /orders/{orderId}` fetches the record by `orderId` and returns it **without checking object permissions**. An attacker merely changes the ID in the URL to read someone else's order.

Prevention measures:

- Check object policy at **every endpoint** taking a resource ID, including GET, PATCH, DELETE, export, attachment, and batch APIs.
- Where possible, **include tenant/owner filters in data queries** to lower the risk of fetching out-of-scope records.
- Enforce permissions on loaded data, especially with sharing rights or complex roles.
- For batch APIs, check **each individual item**, never allowing the entire list just because the token is valid.
- For returned content, consider **field-level authorization**: permission to view an order does not necessarily permit viewing payment tokens, personal ID numbers, or other sensitive fields.
- Test with subject A accessing IDs belonging to subject B, another tenant, or objects whose permissions were revoked.

Do not merely hide buttons or URLs in the frontend: clients can call the API directly.

## 7. How Does a Resource Server Trust an API Gateway?

Some systems place a gateway in front of Orders Service. The gateway introspects the token and forwards the verified result to the backend, avoiding repetitive introspection per service. However, this introduces **a new trust boundary**.

### 7.1. Two Deployment Models

**Model A — RS checks the token itself:** the gateway forwards the access token to the backend and the backend introspects/verifies it. The backend verifies independently, yet the Bearer token crosses multiple hops; TLS, logs, and service permissions must be protected.

**Model B — Gateway checks the token, RS uses trusted context:** the gateway emits or forwards subject/client/scopes/audience metadata to the backend. The backend may trust this metadata only if it **authenticates the gateway source** and knows the metadata is bound to the current request.

Example internal headers (illustrative only):

```http
GET /internal/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-Subject: user-42
X-Verified-Client: sales-dashboard
X-Verified-Scopes: orders.read
X-Verified-Audience: https://api.orders.example
```

`X-Verified-*` headers **do not carry inherent signatures or authenticity**. A client could send headers with the exact same names. To use this model:

1. The gateway **strips/overwrites any client-sent identity headers** before inserting fresh metadata.
2. The backend accepts requests only from an **authenticated gateway** via mTLS/service identity and network controls or valid signed evidence.
3. Block public backend access paths that could bypass the gateway.
4. The backend checks audience, scope, and resource permissions per the trust contract; do not abandon authorization completely just because it trusts the gateway.
5. If signed internal tokens are used, verify issuer, audience, TTL, context binding, and anti-replay protections.

Never let the backend arbitrarily trust `X-User-Id: admin` or `X-Tenant-Id: tenant-A` just because it arrived over an internal HTTP connection.

### 7.2. Centralized Authorization or Per-Service Authorization?

The gateway is well suited to enforcing general policies: active token, audience, route scopes, rate limiting. However, policies concerning **whether an order can be canceled, shared subjects, or resource state** usually live in the backend. A shared **Policy Decision Point (PDP)** may evaluate policies while the RS acts as **Policy Enforcement Point (PEP)**, yet the RS must trust PDP results over a secure channel and handle PDP failures without opening access.

Do not assume only the gateway is a PEP or that the RS is merely a data-query layer. The final enforcement point must protect every call path to data.

## 8. Example Per-Endpoint Policy

A policy table helps reduce mistakes across endpoints:

| Endpoint | Method | Minimum scope | Business conditions |
| --- | --- | --- | --- |
| `/orders/{id}` | GET | `orders.read` | Owner, shared recipient, or approved support |
| `/orders/{id}` | PATCH | `orders.write` | Same tenant, edit permission, unlocked state |
| `/orders/{id}` | DELETE | `orders.delete` | Appropriate admin role and deletion conditions met |
| `/orders/{id}/attachments` | GET | `orders.attachments.read` | Permission to read order **and** permission on attachment |
| `/orders/export` | POST | `orders.export` | Record set limits, export purpose, quota, and audit |
| `/orders/search` | GET | `orders.read` | Results filtered to permitted objects and tenant |

Especially for **list/search/export**, checking once at the route is insufficient. If a query can return multiple records, results must be restricted by the subject's permissions before returning. If data caching is used, the cache must preserve tenant/subject/scope boundaries and relevant permission changes.

### 8.1. Resource State Can Change

Having `orders.write` and being owner is not enough to edit a closed/locked order. Policy must inspect `order.status` at decision time. For write operations, permission checks and data changes must maintain proper consistency.

Example:

```text
UPDATE orders
SET note = :newNote
WHERE id = :orderId
  AND tenant_id = :authorizedTenant
  AND status = 'OPEN'
  AND owner_id = :verifiedSubject
```

This is a **query-condition enforcement pattern**, not complete SQL for every system. Check the updated row count, distinguish non-existent/insufficient-permission/changed-state outcomes, and apply additional policy if shared users or admin roles exist.

## 9. Pseudocode: Auditable Allow/Deny Pipeline

Example pseudocode for Orders API receiving opaque tokens:

```text
function handleGetOrder(request):
    policy = resolveStrictRoutePolicy("GET", "/orders/{id}")
    if policy missing:
        return denyByDefault()

    token = parseSingleBearerAuthorizationHeader(request)
    if token missing or malformed:
        return unauthorized()

    introspection = introspectWithTrustedASOrValidCache(
        token,
        context = { issuer: POLICY_ISSUER, resource: ORDERS_AUDIENCE }
    )

    if introspection is temporarily unavailable:
        return serviceUnavailableWithoutAccess()

    if introspection.active is not exactly true:
        return unauthorizedInvalidToken()

    if !confirmIssuerAndAudience(introspection, POLICY_ISSUER, ORDERS_AUDIENCE):
        return unauthorizedInvalidToken()

    if !confirmTokenTimeAndSenderConstraints(introspection, request):
        return unauthorizedInvalidToken()

    if subjectOrClientMetadataRequiredButAbsent(introspection):
        return unauthorizedInvalidToken()

    scopes = parseExactScopes(introspection.scope)
    if "orders.read" not in scopes:
        return forbiddenInsufficientScope()

    principal = buildVerifiedPrincipal(introspection)
    tenant = resolveAuthorizedTenant(request, principal)
    if tenant not authorized:
        return forbiddenOrConceal()

    order = ordersRepository.findScoped(tenant, request.orderId)
    if order absent:
        return notFound()

    decision = policyEngine.canReadOrder(principal, order)
    if decision != ALLOW:
        return forbiddenOrConceal()

    return 200 with fieldsAuthorizedFor(principal, order)
```

**Points to note:**

- `introspectWithTrustedASOrValidCache` returns data only from a trusted AS or a cache that is **unexpired and context-appropriate**.
- `confirmIssuerAndAudience` verifies issuer via connection config and metadata per contract; if `iss` is absent from introspection yet the endpoint authenticated the exact trusted AS, an equivalent designed guarantee may be used. Audience must likewise be verified via metadata or an equivalent trustworthy mechanism.
- `confirmTokenTimeAndSenderConstraints` enforces time bounds and mTLS/DPoP constraints if the token is of that type; never apply free Bearer logic to sender-constrained tokens.
- Every `return` branch terminates execution without passing the request to any data-returning path.
- **Never write custom cryptographic verification or unauthenticated introspection** based solely on this pseudocode.

## 10. Returning 401, 403, 404, or 503?

Error responses must convey the right meaning and **not leak unnecessary information**.

| Scenario | Typically appropriate response | Meaning |
| --- | --- | --- |
| Protected endpoint missing Bearer token | `401 Unauthorized`, Bearer challenge | Valid token needed |
| Invalid/expired/revoked token | `401` with `invalid_token` when appropriate | Token authentication failed |
| Valid token yet missing scope | `403 Forbidden` with `insufficient_scope` when appropriate | Delegated scope insufficient |
| Valid token, sufficient scope, yet no permission on object | `403` or `404` per policy | Resource permission insufficient |
| Object genuinely does not exist | `404 Not Found` | No matching resource |
| AS introspection times out and no valid cache | `503 Service Unavailable` or appropriate incident code | No evidence to allow |
| Malformed request unrelated to token errors | `400 Bad Request` when appropriate | Invalid request data |

Under OAuth 2.0 Bearer Token Usage (RFC 6750), `WWW-Authenticate` expresses how the client should authenticate and certain token errors. Example for an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

For a valid token lacking scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Error details may be minimized to avoid disclosing account status, resources, or internal policies. For requests completely lacking credentials, `error="invalid_token"` does not have to be attached; a Bearer challenge may still be sent.

**HTTP 404 to conceal resources** is an option for policy-driven object access control, avoiding confirming that someone else's resource exists. Never use 404 to hide all token verification failures and blind operational signals.

## 11. How Token Revocation, Lifetime, and Caching Affect Allow/Deny

In the opaque token model, the AS can revoke a token before exp. A fresh introspection receiving `active: false` causes the RS to deny. However, if the RS cached the old result, an **acceptance window for revoked tokens** may appear.

### 11.1. Example of Caching Creating Revocation Lag

| Time | State | Possible outcome |
| --- | --- | --- |
| 10:00:00 | RS introspects: `active: true`, caches 30 seconds | Token passes validation step |
| 10:00:01 | AS revokes token | AS state flips to inactive |
| 10:00:10 | RS receives new request | RS may still see cached active |
| 10:00:30 | Cache expires | RS re-introspects and receives `active: false` |

A 30-second TTL is an example. If the system must stop granting access within 5 seconds of revocation, **shorter TTLs, proactive invalidation, or fresh introspection** are required as needed. One cannot simultaneously cache active status for a long time and claim revocation takes effect instantly.

### 11.2. Safe Caching Principles

- Cache only responses from a trusted AS; namespace caches by **issuer, RS/caller context** when introspection info depends on the caller.
- Cache keys can use an **appropriate HMAC/hash of the token** to avoid raw Bearer tokens appearing in keys/logs; protect the cache system and associated metadata.
- With `exp`, positive cache TTL must never exceed the **remaining token lifetime**, accounting for clock skew:
  
  `TTL = max(0, min(maxCacheTTL, exp - now - clockSkewMargin))`.
- If `exp` is not provided by the AS, cap TTL by a finite policy, or disable caching active results on sensitive endpoints.
- **Caching token metadata** does not automatically justify **caching per-record permissions**. Tenant, owner, and object state can change faster than introspection TTLs.
- When the AS supports revocation events, consider invalidation across all replicas and resynchronization procedures when events are lost.
- Never use an expired cache as evidence when the AS fails; never assign `active: true` to an unverified token.

### 11.3. Where Do JWT Access Tokens Differ?

With **JWS** JWT access tokens, the RS can verify signature and claims such as `iss`, `aud`, `exp`, `nbf`, `typ` per profile using trusted keys/JWKS. This reduces AS calls, yet **a valid signature and unexpired `exp` do not tell the RS whether the token was revoked at the AS**.

If early revocation is required, mechanisms such as denylists, revocation events, JWT introspection, or short token lifetimes are needed. After a JWT passes token validation, **scope, tenant, and resource permission** steps remain the same as with opaque tokens.

## 12. When the RS Depends on Other Policy Services

Many systems check permissions at a **policy engine**, **database**, **authorization microservice**, or permission store. Define clear behavior when a required source is unavailable:

| Failing component | Risk if check is skipped | Recommended behavior |
| --- | --- | --- |
| AS introspection | Accepting fake or revoked tokens | Fail closed; valid cache only if policy allows |
| Gateway identity verification | Spoofed headers reaching backend directly | Require service identity/verified metadata, disallow bypass |
| Policy Decision Point | Skipping tenant/ACL | Do not grant access without a trusted decision |
| Shared permissions database | Returning objects without knowing who is authorized | Deny or report outage, never "allow all" |
| Resource permission cache | Stale permissions may persist after changes | TTL/invalidation and fresh checks as required |
| Time synchronization | Accepting tokens outside validity window | Monitor skew and keep allowed margin small |

**Fail closed** means granting no access when mandatory conditions cannot be proven. Returning 503 for a dependency failure may make more sense than returning 401, yet in both cases **the request must never reach the data-returning path**.

### 12.1. Avoiding TOCTOU Errors When Updating Data

*Time-of-check to time-of-use* (TOCTOU) is when permissions are checked at one instant, yet data/permissions change before the operation executes. For example, a user is permitted to edit an order at 10:00:00, an admin locks the order at 10:00:01, and the PATCH request hits the database at 10:00:02.

For sensitive operations, you must:

1. Check permissions inside the transaction or perform a **conditional update** containing tenant, status, version, and permission predicates.
2. Use version/optimistic locking or appropriate locking mechanisms to prevent state changes right after checks.
3. Define clear transaction boundaries and which data may change asynchronously.
4. If permissions are revoked mid-flight, apply a consistent policy on decision timing; critical actions may require re-checking.
5. Audit decisions and execution outcomes, including actor, action, resource ID, tenant, timestamp, and policy, avoiding raw credentials.

Checking a valid token at the start of a request **does not guarantee** all business conditions still hold when writing data.

## 13. Mistakes Causing the RS to Over-Grant Access

### 13.1. Checking Only That a Token Exists

```text
if Authorization header not empty:
    allow  // SAI
```

A random string is not a valid token. Opaque tokens must be checked with a trusted source; JWTs must verify signature/claims per proper config.

### 13.2. Equating `active: true` with Allow

```text
if introspection.active == true:
    return order  // SAI: thiếu aud, scope, owner và tenant
```

`active` is only part of token validation. Always check audience, scope, and object permissions.

### 13.3. Skipping Audience Checks Because of Shared Issuer

A token intended for Billing API can still be issued by Orders API's AS. If Orders API trusts only the issuer and skips audience checks, it creates a **cross-resource token replay** risk.

### 13.4. Using Scope Instead of Data Permissions

Scope `orders.read` **is not** `orders.read.all`. Users must not read others' orders just because the token has a general scope.

### 13.5. Trusting Client-Supplied Identity Headers

`X-Verified-Subject: admin` is just text without gateway protection or a verified metadata source. The backend must authenticate the caller before trusting.

### 13.6. Checking Only on GET, Skipping PATCH/DELETE/export/batch

Some APIs check permissions on reads yet skip checks on edits, deletes, or exports. Policies are needed for **every action and every resource**.

### 13.7. Temporarily Allowing When the AS Fails

Allowing requests when introspection times out turns an AS outage into an authorization bypass. Use policy-compliant unexpired caches or fail closed.

### 13.8. Caching Allow Decisions Too Long

User permissions, tenants, or order states can change after a token is issued. Token validation caching and object authorization caching are **two different things**; both need separate refresh rules.

## 14. Allow/Deny Decision Test Suite

| Scenario | Expected result |
| --- | --- |
| No token on protected route | Deny 401 |
| Random opaque token never issued by AS | Deny |
| Introspection returns HTTP 200 and `active: false` | Deny |
| Introspection omits `active` or wrong type | Deny |
| Introspection `active: true` yet lacks required audience | Deny unless equivalent trusted evidence exists |
| Active token yet `aud` is Billing instead of Orders | Deny |
| Active token, right aud yet lacks `orders.read` | Deny 403 when appropriate |
| Right aud/scope yet `sub` lacks permission for order | Deny 403/404 per policy |
| Object ID belongs to another tenant yet matches valid ID format | Deny, no cross-tenant access |
| Valid token, user shared on order | Allow if sharing policy is still active and other conditions pass |
| User has `orders.write` yet order is locked | Deny write operation |
| User reads orders list | Return only orders the user/tenant has permission for |
| User batch deletes multiple IDs, one without permission | Do not unauthorizedly delete that ID; batch behavior clearly defined |
| AS timeout, no valid cache | Do not grant access, return appropriate dependency error |
| AS timeout, token cache unexpired and context-matched | Handle per TTL policy and revocation goals |
| Token revoked while active cache unexpired | Measure revocation lag and confirm within commitment |
| Request spoofing gateway identity headers | Backend rejects or ignores spoofed headers |
| Client calls backend directly bypassing gateway | Blocked by network/service identity or backend validation |
| JWT with valid signature yet past `exp` or wrong `aud` | Deny |
| Two requests concurrently updating order as permission/status changes | No policy-violating writes due to race/TOCTOU |

Tests should cover paths **via gateway, via internal services, via batch/export**, and cases where policies change mid-request.

### 14.1. Observing Access-Grant Decisions

Collect metrics/tracing to answer:

- **Allow/deny** rates by endpoint, reason category, and tenant at aggregate levels.
- Counts of tokens rejected for inactive, audience mismatch, missing scope, or expiration.
- Introspection latency, cache hits/misses, and AS connectivity failures.
- Counts of missing required metadata, policy engine errors, or permission sync errors.
- Actual time from token revocation until all RSs reject.
- Object authorization error rates and cross-tenant access attempts.

**Never log raw access tokens, refresh tokens, Authorization headers, or secret-bearing introspection responses into logs/tracing.** Audits should contain sufficient info like request ID, controlled actor ID, action, resource ID, and decision outcome; minimize sensitive data.

## 15. Checklist for Resource Server Builders

1. **Define the contract with the AS**: trusted issuer, exact audience, scopes, required metadata, and token status.
2. **Define validation mechanism**: introspection/lookup for opaque; signature and claim verification for JWT; accepted token types.
3. **Protect transport**: HTTPS, authenticate introspection callers, keep tokens out of URLs/logs; consider sender-constrained tokens if needed.
4. **Define route policies**: method, audience, scope, public/private endpoints; deny undefined routes by default.
5. **Build verified principal**: subject/client/tenant must come from a trusted source, never directly from self-asserted headers.
6. **Enforce resource permissions**: owner, tenant, role, relation, state, and field-level policies, covering list/search/export/batch.
7. **Design standard errors**: distinguish 401 invalid_token, 403 insufficient scope/permission, 404 object concealment, and 503 verification service outage.
8. **Lock down TTL and revocation**: introspection cache must be bounded, follow `exp`, invalidate/refresh as needed, and measure revocation effectiveness targets.
9. **Design fail closed**: AS, policy engine, database, or gateway failures must not turn into blanket allows.
10. **Control concurrency**: transactions/conditional writes for sensitive operations; avoid TOCTOU.
11. **Test across contexts**: wrong issuer/audience/scope tokens, different users/tenants, permission changes, revocations, AS timeouts, and backend bypasses.
12. **Safe monitoring and auditing**: log sufficient operational reasons without leaking Bearer credentials.

**Closing principle:** A Resource Server **grants access** only after having trustworthy and active token evidence, matching audience and sufficient scope, alongside the subject/client being permitted to execute the **specific action on the specific resource**. With opaque access tokens, introspection provides the information needed to start the decision; **the RS's policies decide what the request is permitted to do with the data**.

### Standards References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth 2.0 roles, scope, access token, and Resource Server.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer header, `invalid_token`, `insufficient_scope`, and `WWW-Authenticate`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, token metadata, and protecting the introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation requests and impact on status.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `sub`, and `exp` claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT validation, algorithms, trust, and preventing token type confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and Resource Server verification requirements.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** constraining tokens by target Resource Server.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens and proving token presenter.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security recommendations.
