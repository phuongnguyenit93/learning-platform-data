# Read Scopes

In OAuth 2.0, **scope** describes the permission range that an **access token** is granted to use. A very common convention is naming scopes with a **`.read`** suffix, such as `orders.read`, `profile.read`, or `invoices.read`. Read scopes help the Resource Server distinguish **read permissions** from **create, update, delete** permissions and other sensitive tasks.

However, **OAuth 2.0 does not define a universal `read` scope across all APIs**. RFC 6749 specifies the mechanism for passing and handling scope lists, while **the names and meanings of individual scopes are agreed upon by the Authorization Server, Resource Server, and product**. Therefore, `orders.read` may permit viewing orders under Orders API policy, yet **does not automatically allow viewing all orders**, is not equivalent to `billing.read`, and does not by itself prove the token is still valid.

With **opaque access tokens**, the Resource Server usually receives granted scopes via **OAuth 2.0 Token Introspection (RFC 7662)**. This lesson explains how to design, issue, check, and operate **read scopes** safely, including **audience, lifetime, revocation, caching, per-resource limits, and incident handling**.

## 1. What is a read scope?

Suppose a system has an Orders API. Two distinct actions:

- View order details: `GET /orders/{id}`.
- Update order details: `PATCH /orders/{id}`.

A design might define:

| Scope | Meaning published by API | Example operations |
| --- | --- | --- |
| `orders.read` | Permitted to request reading order information within **allowed data boundaries** | `GET /orders/{id}` |
| `orders.write` | Permitted to request creating or updating orders per policy | `POST /orders`, `PATCH /orders/{id}` |
| `orders.delete` | Permitted to request deletion/cancellation per separate policy | `DELETE /orders/{id}` |
| `orders.export` | Permitted to request bulk data export if approved | `POST /orders/export` |
| `orders.attachments.read` | Read attachments the subject is permitted to view | `GET /orders/{id}/attachments/{fileId}` |

This is an **illustrative scope design**, not a standard OAuth list. The API team may name them `read:orders` or `orders:read`; what matters is a **consistent contract, clear semantics, and avoiding unintended permission grants**.

### 1.1. Read is operation permission, not yet object permission

An access token with `orders.read` only proves that a read operation type **is within the authorized scope**; which **specific orders** the subject may read must be checked separately.

For example:

```text
Token:
    active  = true
    aud     = https://api.orders.example
    scope   = orders.read
    sub     = user-42

Request:
    GET /orders/ord-999

Database:
    ord-999.owner = user-99
    ord-999.tenant = tenant-B
```

If `user-42` has not been shared read access to `ord-999` and holds no specially approved role, the Resource Server **must deny access**, even though the token has the right audience and scope.

This is the difference between:

1. **OAuth scope**: the type of operation the token is authorized to request.
2. **Resource authorization**: the subject's permissions on **a specific record, tenant, or dataset**.

### 1.2. There is no “default read permission” in OAuth

Never assume that:

- Every access token has a `read` scope.
- `read` means the same thing at every Resource Server.
- `orders.write` **automatically implies** `orders.read`.
- A `read` scope only allows HTTP GET across every API.
- A token with `read` scope is automatically allowed to view personal data, sensitive data, or data belonging to another tenant.

If a higher permission is intended to imply a lower permission, the system must have **explicitly defined and tested inheritance rules**; avoid inferring from scope names.

## 2. Read scope, audience, and subject are three independent dimensions

In OAuth 2.0, an API authorization decision usually evaluates simultaneously:

| Attribute | Question to answer | Example |
| --- | --- | --- |
| **`scope`** | Which **operations** is the token allowed to request? | `orders.read` |
| **`aud`** | At which **API** is the token intended to be used? | `https://api.orders.example` |
| **`sub` / `client_id`** | **Who or which client** does the token represent? | `user-42`, `reporting-client` |
| **`active`** | Does the AS currently recognize the token as active? | `true` |
| **Resource permissions** | Which **records/tenants** may the subject access? | `ord-123` in `tenant-A` |
| **`exp`** | Is the token still within its usable lifetime? | Unix timestamp |

**Scope and audience do not substitute for each other.** A token with `orders.read` but audience `https://api.billing.example` **must not be used at Orders API**. A token with the right Orders audience but scope `billing.read` is also **insufficient** to call an endpoint needing `orders.read`.

### 2.1. Reading the same kind of data across multiple APIs

An enterprise may deploy:

- Orders API with audience `https://api.orders.example` and scope `orders.read`.
- Billing API with audience `https://api.billing.example` and scope `billing.read`.
- Reporting API with audience `https://api.reporting.example` and scope `reports.read`.

All may share one Authorization Server, yet **tokens must not be accepted cross-API just because they share an issuer**.

Avoid overly generic scopes like `read` in multi-API systems unless meanings are tightly bounded by audience and every Resource Server verifies audience strictly. The vaguer the scope, the greater the risk of misconfiguration.

## 3. How does the Authorization Server grant read scopes?

The **Authorization Server (AS)** decides the granted permission scope based on the client's request, grant type, user info, governance policy, and target Resource Server.

```mermaid
flowchart TD
    A[Client xin orders.read cho Orders API] --> B[Authorization Server]
    B --> C{Client được phép xin scope này?}
    C -->|Không| X[Từ chối hoặc giới hạn scope]
    C -->|Có| D{Grant và resource owner/policy hợp lệ?}
    D -->|Không| X
    D -->|Có| E[AS chấp thuận scope và audience]
    E --> F[Phát hành opaque access token]
    F --> G[Lưu metadata scope, aud, hạn, trạng thái]
    G --> H[RS tra cứu qua introspection]
```

**A Client requesting a scope does not mean the AS will grant it.** The AS may reject or grant a narrower set of scopes, depending on protocol and policy. The Client must determine what permissions it actually received from the token response and API behavior, rather than inferring from the initial `scope` parameter.

### 3.1. Client credentials request example

Suppose `reporting-worker` is a confidential client permitted to read order reporting data via Orders API under service policy:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

Here:

- `grant_type=client_credentials` requests a token under the client's identity; this is **not** delegation from a specific end user.
- `scope=orders.read` is the **requested** permission set.
- `resource=...` is the **Resource Indicator** under RFC 8707, if supported by the AS, indicating the intended target API.
- The AS must check the registered client, authentication method, scope, and target resource against policy.

Example response:

```json
{
  "access_token": "opq_8Xk3...opaque-value...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
```

`expires_in` is the validity duration reported in **seconds** in the token response. A read scope **does not turn client credentials into an end user's permissions**. When processing a machine-to-machine token, the Resource Server must evaluate permissions of the **client/service principal** itself and restrict data accordingly.

### 3.2. Authorization Code + PKCE and reading on behalf of a user

With user-facing applications, the client can request `orders.read` in the Authorization Code + PKCE flow:

```text
Client yêu cầu:     orders.read
AS kiểm tra:        đăng nhập + consent khi cần + quyền quản trị + client policy
AS chấp thuận:      orders.read hoặc tập nhỏ hơn theo chính sách
Client nhận token:  opaque access token cho Orders API
RS kiểm tra:        token active + aud + scope + user/tenant/order policy
```

**Consent does not replace object permissions.** A user may consent for a client to request `orders.read`, yet that consent does not allow the client to read someone else's order if that resource does not belong to the user's scope.

### 3.3. Requested scope differs from granted scope

In OAuth 2.0, if the AS grants a scope different from what the client requested, the token response must notify the scope value per RFC 6749 rules. When the granted scope matches the request, the `scope` field in the token response may be omitted per protocol.

At the Resource Server, **do not trust scope data resent by the client itself**. Use only scopes from AS-verified token metadata, such as introspection.

## 4. How are read scopes represented in an opaque token?

An opaque access token may look like:

```text
opq_Eq72Wk...unstructured-token-value...
```

The Resource Server **does not read scopes by parsing the token string**. The Authorization Server may store internal metadata:

```text
token_hash   = ...
client_id    = reporting-worker
subject      = client/reporting-worker
audience     = https://api.orders.example
scopes       = [orders.read]
expires_at   = ...
state        = active
```

This is an illustrative data model; OAuth does not prescribe an internal token storage schema.

If using OAuth 2.0 Token Introspection (**RFC 7662**), the RS obtains the result:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_Eq72Wk...unstructured-token-value...&token_type_hint=access_token
```

Illustrative response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-worker",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

Key points to understand:

1. `active` is a **required field** in a successful introspection response.
2. `scope`, `aud`, `exp`, `client_id`, and other metadata are **not mandatory in every response** under RFC 7662.
3. An API requiring `orders.read` must have appropriate `scope` metadata or an equivalent trusted guarantee. If missing, **never assume the token has the read scope**.
4. `active: true` only states that the token is active according to the AS; the RS must still check audience, scope, lifetime, and resource permissions.
5. The RS must **authenticate to the AS** or meet AS-specified conditions for calling introspection; do not use results from an arbitrary endpoint.

### 4.1. `scope` is typically a space-delimited string

A token can contain multiple scopes:

```json
{
  "active": true,
  "scope": "orders.read orders.export profile.read",
  "aud": "https://api.orders.example"
}
```

The `scope` string must be parsed as a **space-separated list of elements** per OAuth convention, not a text string to search for substrings. A token with multiple scopes still needs the right audience and clear policies per operation.

**Do not assume `profile.read` in the example means anything at Orders API.** Token metadata with multiple scopes merely indicates which scope strings the AS granted; the RS must interpret scope under its own contract.

## 5. Checking read scopes at the Resource Server

Suppose Orders API publishes:

| Endpoint | Required scope | Checks beyond scope |
| --- | --- | --- |
| `GET /orders/{id}` | `orders.read` | Right tenant and allowed to read order |
| `GET /orders` | `orders.read` | Filter result set by subject's permissions |
| `GET /orders/{id}/items` | `orders.read` or specialized scope per policy | Permission to view order details |
| `POST /orders/export` | `orders.export` | Export permission, volume limits, audit |
| `PATCH /orders/{id}` | `orders.write` | Edit permission and order status |
| `DELETE /orders/{id}` | `orders.delete` | Separate delete/cancel permission |

The table above is a **policy example**. Another API might require `orders.read` **and** `orders.attachments.read` for sensitive attachments. Do not infer permissions from HTTP methods while ignoring the endpoint contract.

### 5.1. Opaque token processing pipeline with read scope

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DB as Orders Database / Policy
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>AS: POST /introspect (RS xác thực)
    AS-->>RS: active, aud, scope, client_id/sub, exp
    RS->>RS: active === true?
    RS->>RS: audience == Orders API?
    RS->>RS: scope chứa đúng orders.read?
    alt Thiếu token/audience/scope hoặc token inactive
        RS-->>C: 401 / 403 phù hợp
    else Đủ điều kiện token
        RS->>DB: Kiểm tra tenant, owner, chia sẻ, field policy
        alt Có quyền dữ liệu
            DB-->>RS: Dữ liệu được phép
            RS-->>C: 200 OK
        else Không có quyền
            RS-->>C: 403 / 404 theo policy
        end
    end
```

The actual order may be optimized, yet **never skip any required condition** and never return data before object permissions are confirmed.

### 5.2. Exact scope matching: do not use substrings

**Wrong**:

```javascript
// Sai: "orders.read.private" cũng chứa chuỗi "orders.read".
const allowed = metadata.scope.includes("orders.read");
```

**Correct in principle**:

```javascript
// Chỉ minh họa khi metadata.scope đã được xác thực và kiểm tra kiểu.
const scopes = new Set(metadata.scope.split(" ").filter(Boolean));
const allowed = scopes.has("orders.read");
```

In production code, the parser must verify **data type**, size limits, characters/format per contract, and handle malformed data. Never coerce `null` or schema-violating arrays into strings to grant access. Scopes like `orders.read.private`, `billing.read`, and `orders.readonly` **are not implicitly equivalent** to `orders.read`.

### 5.3. AND and OR across multiple scopes

For example, an endpoint reading a consolidated financial report may require **both**:

```text
orders.read
billing.read
```

The policy could be:

```text
requiredScopes = ["orders.read", "billing.read"]
allowOperationScope = requiredScopes.every(scope => grantedScopes.has(scope))
```

Another endpoint may accept **either** scope, such as `orders.read` **or** `orders.admin`, if the organization defines that `orders.admin` can read. The contract must specify:

- **AND**: must have all scopes.
- **OR**: at least one scope in the permitted set.
- **Permission inheritance**: applies only if explicitly defined, never inferred from scope name prefixes.

Never apply OR when policy actually requires AND.

## 6. Read does not mean all HTTP GET operations are safe

HTTP defines GET as a **protocol-safe** method (requesting no user-intended state change), yet in practice some systems implement it wrongly or have side effects.

Bad design example:

```http
GET /orders/ord-123/cancel HTTP/1.1
Host: api.orders.example
```

If this endpoint actually cancels an order, allowing it just because of **HTTP GET + scope `orders.read`** is a severe authorization flaw. Fix the HTTP method design and require the appropriate scope such as `orders.cancel` or `orders.write`.

Conversely, a business-level read-only operation might use **POST** to send complex filters. For example:

```http
POST /orders/search HTTP/1.1
Host: api.orders.example
Content-Type: application/json

{"filters":{"status":"OPEN"},"limit":50}
```

If this request only queries data and causes no business side effects, the API **can** define it as using `orders.read` even though the HTTP method is POST. The decision must come from **the endpoint's actual semantics and policy**, not a rigid rule that GET = read, POST = write.

### 6.1. Do read, list, search, and export need different scopes?

There is no universal answer. Consider **data volume, sensitivity, and exfiltration potential**:

| Task | Can share `orders.read`? | When should it be separated? |
| --- | --- | --- |
| View a single order | Usually appropriate | When particularly sensitive data is present |
| View order list | Possible, if filtered by permissions | If listing widens data exposure beyond individual records |
| Search by filters | Possible | If supporting cross-tenant search or privileged fields |
| Export all orders | Consider a separate scope | Large volume, file generation, easy exfiltration |
| Download attachments | May need an additional scope | Files contain personal data, documents, or secrets |
| View anonymized data | Can design a separate scope | Different data sources and usage policies |
| View audit logs | Usually should be separate | Audits contain sensitive user/system data |

**Read can still cause major damage** via information leaks. Never treat read-only permissions as low-sensitivity to the point of skipping record limits, auditing, or access controls.

## 7. Object permissions, tenant, and field-level authorization

Once the token is active and has `orders.read`, the RS must still evaluate:

- **Who** is requesting? A user, client/service, or delegated subject.
- **Reading which object**? `ord-123`, orders in a tenant, summary reports?
- **In what context**? Current tenant, role, ownership relationship, project, time, purpose?
- **Which data fields may be viewed**? Addresses, phone numbers, cost prices, payment data may need different permissions.

### 7.1. Example permissions per individual order

Token metadata:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Order:

```json
{
  "id": "ord-123",
  "tenantId": "tenant-A",
  "ownerId": "user-42",
  "status": "OPEN",
  "total": 125000
}
```

A reference authorization decision:

```text
canReadOrder(principal, order) =
    tokenIsValidForOrdersAudience(principal)
    AND principal.scopes containsExactly "orders.read"
    AND principal.hasAccessToTenant(order.tenantId)
    AND (
        order.ownerId == principal.subject
        OR sharingPolicy.grantsRead(principal.subject, order.id)
        OR approvedSupportPolicy.grantsRead(principal, order)
    )
```

If `ord-999` belongs to tenant B, `user-42` in tenant A must not view it simply because the token has `orders.read`. This prevents **Broken Object Level Authorization (BOLA)** and cross-tenant access.

### 7.2. List-read permissions must filter to authorized data

Common mistake:

```text
if token.scopes has "orders.read":
    return database.getAllOrders()  // SAI
```

Correct in principle:

```text
if token.scopes lacks "orders.read":
    deny

authorizedTenantIds = policy.allowedTenants(principal)
orders = database.queryOrdersVisibleTo(principal, authorizedTenantIds, filters)
return fieldsAllowedFor(principal, orders)
```

Check pagination, sorting, filtering, and aggregates as well because they can still leak the existence or details of records outside the caller's read permissions.

### 7.3. Read scope may need field-level restrictions

An endpoint returning customer data might permit reading order name and status but forbid reading personal ID numbers or payment details.

Example policy:

| Data field | `orders.read` | Additional permission |
| --- | --- | --- |
| Order ID, status, total amount | Per order permission | Not necessarily |
| Customer phone number | Per data protection policy | May require separate scope/policy |
| Sensitive payment info | Not by default | Dedicated scope and additional controls |
| Employee audit trail | Not by default | Separate audit permissions |

**Read scopes should grant only clearly defined data subsets**, not expose every database column.

## 8. Read scope and the principle of least privilege

**Least privilege** means granting the client token only the needed permissions, for the right duration, and at the right Resource Server.

Suppose a dashboard only needs to show order status. A better design grants:

```text
aud   = https://api.orders.example
scope = orders.read
ttl   = 5 phút  (giá trị ví dụ)
```

Instead of granting:

```text
aud   = mọi API
scope = orders.read orders.write orders.delete billing.read admin
ttl   = rất dài
```

Read scopes can be refined by these criteria:

1. **By resource:** `orders.read`, `invoices.read`, `profile.read`.
2. **By data granularity:** `orders.summary.read` and `orders.details.read` if business needs require it.
3. **By special operation:** `orders.export`, `orders.attachments.read`.
4. **By subject/tenant:** do not rely solely on scope names; typically use policies or grant and Resource Server constraints.
5. **By lifetime and client type:** high-risk tasks should have appropriate TTLs and authorization mechanisms.

There is no need to create thousands of scope names for individual records. Scope usually describes **API-level capability**; per-record permissions fit better in **RBAC/ABAC/ReBAC or ACLs**.

### 8.1. Permission scope in refresh tokens

A client with a refresh token can obtain a new access token. The Authorization Server must not **expand scopes or audiences beyond the granted scope and policy** just because the client changed parameters on refresh.

For example, a token/grant with only `orders.read` cannot elevate itself to `orders.delete`. To add permissions, the client must go through an AS-appropriate authorization/consent flow.

### 8.2. Scope and administrative permissions change after token issuance

Permissions on a resource can be revoked even while the token remains `active: true`. For example, a user was removed from a group permitted to view orders:

- **Scope** may still be `orders.read` because that was the scope granted to the token.
- **RS** must enforce current membership/ACL policy to decide whether the order can be read.
- If the change must invalidate the token across the entire API, the AS can **revoke the token/grant** via a separate process.

Never assume **business permission changes** always cause introspection to return `active: false`.

## 9. Introspection caching for read scopes

With opaque tokens, a gateway/RS can cache introspection metadata to reduce calls to the AS:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

However, caching increases revocation reflection delay and may hold stale metadata when AS policies change.

### 9.1. Do not cache the conclusion “allowed to read all resources”

There are two distinct cache types:

- **Introspection cache:** answers whether the token is still active and which audience/scope was granted per the latest result.
- **Authorization/data cache:** answers **which records or lists** the subject may view, which may depend on sharing/tenant permissions and change continuously.

Caching introspection `orders.read` **does not replace** per-record permission checks. If an authorization cache is used, it must be namespaced by subject/tenant/resource with corresponding invalidation when permissions change.

### 9.2. Bounding TTL by expiration and revocation

If the AS returns `exp` (Unix seconds), caching can be bounded:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxPositiveTtl, remaining)
```

Positive TTL must not exceed the token's remaining lifetime; if the AS does not return `exp`, use a policy-bounded finite TTL or do not cache on sensitive endpoints.

For example:

| Timestamp | Event | Effect |
| --- | --- | --- |
| 10:00:00 | RS introspects, token active with `orders.read`; cached 30 seconds | Valid metadata present |
| 10:00:01 | AS revokes token | Authoritative state changes |
| 10:00:15 | Order read request arrives again | RS may use old active cache |
| 10:00:30 | Cache expires | RS re-introspects, receives inactive and denies |

A requirement that revocation take effect within **5 seconds** cannot rely solely on a **30-second** TTL without invalidation. Choose TTL based on security goals, AS capacity, and multi-replica update mechanisms.

### 9.3. Cache key and audience context

A reference design:

```text
cacheKey = HMAC(cacheSecret, rawAccessToken)
         + trustedIssuerId
         + introspectionCallerOrAudienceContext
```

Cache keys should not contain raw Bearer tokens that could accidentally be logged. If the AS scopes introspection info by caller or Resource Server, include the appropriate context in the cache, and **check audience/scope per request** even when reusing metadata.

### 9.4. Do not open permissions when AS fails

If introspection times out, the RS may use **unexpired, context-matched, policy-permitted** cache entries. If no unexpired evidence exists, it must **fail closed**. A revoked token might still hold a read scope in stale cache; this must be factored into revocation latency goals and invalidation used when needed.

## 10. Returning proper errors when read scope is missing

The Resource Server must distinguish token errors from missing-permission errors:

| Situation | Typical appropriate response |
| --- | --- |
| Protected route with no access token | `401 Unauthorized`, Bearer challenge |
| Opaque token non-existent/revoked/expired | `401` with `invalid_token` when appropriate |
| Token active but wrong audience | `401` when token is invalid for current RS |
| Token active, valid audience, but missing `orders.read` | `403 Forbidden`, `insufficient_scope` when appropriate |
| Token has sufficient scope, but subject lacks order permission | `403` or `404` per resource-hiding policy |
| AS introspection unavailable, no valid cache | Do not grant access; may return `503 Service Unavailable` |

Example under **RFC 6750** when scope is missing:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

When token is invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Do not disclose** details about unauthorized records through errors. An `insufficient_scope` notice can tell the client which permission needs to be requested, though the API must still weigh how much policy it exposes.

## 11. Pseudocode for checking `orders.read` with opaque tokens

This is a processing model, not a complete OAuth library:

```text
function handleReadOrder(request):
    route = trustedRoutePolicy("GET", "/orders/{id}")
    if route missing:
        return DENY

    token = parseOneBearerToken(request.Authorization)
    if token missing or malformed:
        return 401 with Bearer challenge

    introspection = introspectOrUseUnexpiredTrustedCache(
        token,
        expectedIssuer = CONFIGURED_AUTHORIZATION_SERVER,
        resourceContext = ORDERS_API
    )

    if introspection unavailable:
        return 503  // Không cho request đi tiếp khi không xác minh được

    if introspection.active is not exactly boolean true:
        return 401

    if !audienceConfirmedExactly(
        introspection.aud,
        "https://api.orders.example"
    ):
        return 401

    if !tokenTimeAndSenderConstraintsValid(introspection, request):
        return 401

    granted = parseSpaceDelimitedScopesStrictly(introspection.scope)
    if granted missing or "orders.read" not in granted:
        return 403 with Bearer insufficient_scope

    principal = buildVerifiedPrincipalFromTrustedMetadata(introspection)
    tenant = resolveAuthorizedTenant(principal, request)
    if tenant not authorized:
        return 403 or 404 under policy

    order = ordersRepository.findByIdAndTenant(request.orderId, tenant)
    if order absent:
        return 404

    if !policy.canReadOrder(principal, order):
        return 403 or 404 under policy

    return 200 with only allowed fields
```

Mandatory points when implementing:

- **Do not parse the opaque token** to synthesize scopes or subject.
- **Introspection must be protected** with TLS and RS authentication per contract; check `active` is strictly boolean.
- **`scope` metadata is optional under RFC 7662**, yet an API requiring scopes must have corresponding verification proof.
- **Audience must match** the Resource Server; do not infer from URL prefix or trust issuer alone.
- **Scopes must be matched exactly**, without substrings.
- **Must perform record-level authorization** after verifying the token; list/search/export also need checks.
- **Do not take subject/tenant from self-asserted headers**, and do not allow through on AS failures.
- If a gateway verifies tokens on behalf of the backend, the backend may trust metadata only from an authenticated gateway and must have policies preventing direct gateway bypass.

## 12. Common pitfalls when using read scopes

### 12.1. Seeing the word `read` in scope and allowing access

Wrong:

```text
if "read" in introspection.scope:
    allow
```

Scopes `billing.read` or `orders.read.private` do not necessarily grant `orders.read`. Parse each scope into a distinct element and check the exact name.

### 12.2. Assuming `orders.write` automatically implies `orders.read`

Scope names do not create hierarchical relationships. If a system wants administrators to have both read and write permissions, the AS can grant **both scopes**, or the Resource Server has an inheritance policy **explicitly defined and tested**. Do not guess from names.

### 12.3. Looking only at the HTTP method

Not every GET is genuinely read-only; not every POST modifies data. An endpoint `POST /orders/search` might only perform queries. Policies must be based on **the actual semantics of the endpoint**.

### 12.4. Allowing reading every record because the token has a read scope

This is a BOLA/IDOR vulnerability. Token scope does not replace owner, tenant, ACLs, and sharing policies.

### 12.5. Using the same read scope across all APIs

If multiple Resource Servers all accept `read` without checking audience, tokens can be **replayed cross-API**. Namespace scopes or enforce strict audience contracts.

### 12.6. Treating `active: true` as sufficient

A token can have the wrong audience or lack the required scope. In introspection, `active` only indicates token status per the AS; the RS must still evaluate operation and data permissions.

### 12.7. Caching read scope results for too long

Revoked tokens may continue to be accepted. TTLs must be finite, not exceed `exp`, and meet designed revocation SLAs.

### 12.8. Granting read scope for unrestricted sensitive exports

An endpoint exporting millions of records may technically be a **read permission**, yet carries very high leakage risk. Consider a dedicated export scope, volume limits, and auditing.

### 12.9. Mixing OAuth scopes with business roles

Scope `orders.read` is not automatically synonymous with role `admin`. If role-based access is needed, the backend must verify role/relationship/attribute from a trusted policy source.

### 12.10. Trusting `scope` from client headers

`X-Scopes: orders.read` or a request parameter `scope=orders.read` does not prove the access token has that permission. Trust only scopes granted via the AS or trusted verification results.

## 13. Test suite for read scopes

| Test case | Expected outcome |
| --- | --- |
| Active token, Orders audience, has `orders.read`, subject has order access | Allows exact permitted fields |
| Active token, valid audience, **missing `orders.read`** | 403 insufficient scope |
| Active token has `orders.read.private` but not `orders.read` | Not treated as sufficient scope |
| Active token has `billing.read`, calls Orders API | Deny |
| Active token has `orders.write` but not `orders.read` | Do not assume write implies read |
| Active token has `orders.read` but Billing audience | Deny for wrong audience |
| Token `active: false` even with `orders.read` | Deny |
| Introspection HTTP 200 but missing `active` | Do not grant access |
| Introspection active but missing `scope`, API requires `orders.read` | Do not grant access without equivalent proof |
| `scope` has wrong JSON type or malformed data | Deny safely |
| GET viewing another user's/tenant's order | Deny on object permission |
| GET list where some orders are unauthorized | Return only permitted orders |
| Bulk export with only `orders.read`, endpoint requires `orders.export` | 403 |
| POST search is a read operation defined by API with `orders.read` | Allowed after passing policy |
| GET route that actually mutates state | Must not be allowed just for being GET |
| Token granted narrower scope than initial request | Client/RS uses actually granted scope |
| Client refresh attempts to elevate `orders.read` to `orders.delete` outside grant | AS rejects scope expansion |
| Token revoked; RS holds stale cache | Measure revocation delay and verify against TTL/invalidation |
| AS timeout, no unexpired cache | Do not grant access |
| AS timeout, unexpired context-matched cache exists | Use only if policy permits, still check data permissions |
| Token has valid read scope but sharing permission was removed | Backend denies data |
| Gateway injects internal scopes while client spoofs header | Spoofed header stripped/blocked; backend authenticates gateway |
| Token with `orders.read` sent directly to Billing API | Billing checks audience and rejects if not for it |
| Multi-tenant query with colliding resource IDs | Must not leak other tenant's data |
| Sender-constrained token missing valid mTLS/DPoP proof | Reject despite having read scope |

Tests should run **against actual endpoints**, covering list/search/export, sensitive records, multiple tenants, revoked tokens, and AS failure scenarios. Monitor `insufficient_scope` rates, audience mismatches, introspection latency, cache hit/miss, resource access errors, and revocation delay.

## 14. Checklist for designing safe read scopes

1. **Define scope meaning clearly:** Which endpoints, data types, and limits does `orders.read` cover? Does it allow search/list/export?
2. **Separate read from write/delete/export:** Do not infer inherited permissions from scope names.
3. **Grant least privilege at the AS:** Only valid clients/grants/resource owners may request the corresponding read scope.
4. **Bind audience:** Tokens with read scope must target the exact Resource Server; prefer resource indicators and trusted registries where supported.
5. **Verify opaque tokens via trusted sources:** Introspection/lookup, strict boolean `active`, contract-compliant scope/audience.
6. **Parse scopes strictly:** Split per OAuth list format, exact-match, and reject unexpected data types.
7. **Check data permissions:** Owner, tenant, ACL/RBAC/ABAC/ReBAC, list filtering, and field-level authorization.
8. **Protect read-only data:** Prevent bulk exfiltration, cap volumes, rate limit, and audit sensitive data.
9. **Configure lifetime and revocation:** Bounded introspection TTL, never exceeding `exp`, invalidation mechanisms when needed.
10. **Fail closed:** AS/permission store errors must not grant access; expired cache must not authorize requests.
11. **Block gateway bypasses:** Internal metadata must come from authenticated origins, never trusting Client-asserted headers.
12. **Test true endpoint semantics:** Do not assume GET = read and POST = write; verify business behavior.
13. **Monitor without leaking tokens:** Safe metrics and audits; never log Bearer secrets, refresh tokens, or introspection credentials.

**Conclusion:** Read scopes express **permission to request read operations within a defined API range**. They are **not permission to read all data** and **not a global permission standardized by OAuth 2.0**. In opaque access token systems, the Resource Server must obtain granted scopes from the **Authorization Server via introspection or an equivalent trusted source**, verify **`active`, audience, lifetime, exact read scope, and resource-level permissions**, while bounding caches and handling incidents on the principle of **never granting access without proof**.

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** defines scopes, requests, and token issuance responses.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** carrying Bearer tokens, `invalid_token`, and `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` status and `scope`, `aud` metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens and token lifecycle.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** bounding tokens to intended Resource Servers.
- **RFC 7519 — JSON Web Token (JWT):** format and claims for comparing opaque vs. JWT.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT token profile and carrying scopes in claims.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding token presenters with cryptographic keys.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security recommendations.
