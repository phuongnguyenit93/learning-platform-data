# What a Scope Is

## 1. What problem does scope solve?

Suppose an order management application needs to call the company's API. The application only needs to **read orders**, but the API also has features for **deleting orders**, **refunds**, and **account administration**. If you only check whether the user is logged in or whether the Client has a valid access token, the application may be granted broader permissions than it actually needs.

In **OAuth 2.0**, **scope** is a way to represent the **access permission range** that a Client requests and an Authorization Server (AS) can grant through an access token. A scope usually has an action-oriented name, for example:

- `orders.read`: requests permission to read orders;
- `orders.write`: requests permission to create or modify orders as defined by the API;
- `invoices.read`: requests permission to read invoices;
- `reports.generate`: requests permission to generate reports.

**Scope is not a guarantee that every operation with the same name is always allowed.** The Resource Server (RS) must still verify the token, audience, lifetime, subject, and **permissions on specific data**. Scope is only **one dimension of the authorization decision**.

For example, a Client holds a token with `scope=orders.read`. When calling `GET /orders/42`, the RS checks that the token has the read scope and whether the subject is allowed to view order number 42. When calling `DELETE /orders/42`, the RS can require a separate scope such as `orders.delete` and then continue checking business policy.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, scope is especially important because an **opaque access token** usually does not let the RS read permissions directly from the token string. The RS asks the AS via **token introspection (RFC 7662)** to receive metadata such as `active`, `scope`, `aud`, and `exp`, and then applies scope checks properly.

> **Easy-to-remember definition:** Scope answers **“Which range of operations is the Client granted for the specified resource?”** rather than **“Who is the user?”** or **“Is the user allowed to view every record?”**.

## 2. Where does scope appear in the OAuth 2.0 model?

OAuth 2.0 has the following logical roles:

| Role | Relation to scope | Example |
| --- | --- | --- |
| **Client** | Proposes the permission scope needed to fulfill the application's needs | Dashboard requests `orders.read` |
| **Authorization Server (AS)** | Evaluates the requested scope based on Client, grant, subject, and policy; grants the final scope | Only allows `orders.read`, not `orders.delete` |
| **Resource Server (RS)** | Verifies the access token and matches the scope against the API operation | Order creation route requires `orders.write` |
| **Resource Owner** (when applicable) | Can grant access to resources through a user-involved flow | User approves the application to read orders |

A Client **does not grant permissions to itself** by writing an arbitrary scope in the request. Sending `scope=admin.full_access` is only a **request**; the AS must verify whether the Client/grant is allowed to request that scope.

The AS can enforce least privilege by granting **a narrower set of scopes than the Client requested** or rejecting invalid requests according to policy. The RS must trust **the scope actually granted by the AS**, not the list of scopes the Client previously asked for.

### Scope is tied to the access token, not automatically to every session

Two access tokens of the same Client or the same user can have:

```text
Token A: scope = "orders.read";   audience = "orders-api"
Token B: scope = "orders.write";  audience = "orders-api"
Token C: scope = "invoices.read"; audience = "billing-api"
```

These are **three different authorization scopes**. The RS does not use the scope from token A to allow a request carrying token B or C. Each token must be verified in the right context.

## 3. `scope` syntax according to OAuth 2.0

RFC 6749, Section 3.3, specifies that the `scope` parameter uses a **space-delimited list of scope tokens**. Scope names are strings whose meanings are defined by the AS and RS, and they are case-sensitive.

```text
scope=orders.read
scope=orders.read orders.write
scope=orders.read invoices.read
```

In HTTP form-urlencoded or URLs, spaces must be encoded properly:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read%20orders.write
```

In the example above, the AS will **evaluate** the Client's permissions before issuing a token; the request does not guarantee both scopes will be granted.

Important characteristics:

| Characteristic | Design implication |
| --- | --- |
| **Space-delimited scope string** | Do not treat the entire string `"orders.read orders.write"` as a single permission |
| **Case-sensitive scope names** | `orders.read` and `Orders.Read` are not implicitly the same |
| **Meaning agreed by AS/RS** | `orders.read` is not a mandatory scope with a universal meaning across the entire Internet |
| **No universal precedence order** | Do not rely on the position of a scope in the string for authorization |
| **No implicit hierarchy** | `orders.write` does not automatically imply `orders.read` |
| **Scope is an optional request parameter by standard** | If the Client does not request it, the AS must determine how to handle it according to valid policy/defaults |

**Do not match scopes using substring search.** `orders.read` is not `orders.readonly`. **Do not infer wildcards or hierarchy** from dots, colons, or prefixes: `orders.*` only has wildcard meaning if the AS/RS explicitly designed and specified it.

### Scope is not mandatory JSON data everywhere

In an RFC 7662 introspection response, `scope`, if returned, is a **string** listing space-separated scopes, but it is **not a required field in every response**. With other access token profiles, the representation may follow the corresponding contract. The RS needs to validate **the exact schema for the data source in use**, and not coerce unexpected objects/arrays into a permission set.

## 4. From requested scope to granted scope

There are at least three sets of scopes to keep separate:

1. **Requested scopes** — the permissions the Client **proposes**;
2. **Allowed/granted scopes** — the permissions **the AS allows** based on the Client, grant, resource owner, and policy;
3. **Effective scopes of the access token** — the permission range **actually attached to the issued token**, which may be a subset of the requested scopes.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: Yêu cầu scope=orders.read orders.write
    A->>A: Kiểm tra grant, Client, quyền người dùng và policy
    A-->>C: Access token với scope=orders.read
    C->>R: GET /orders + opaque access token
    R->>A: Introspection token
    A-->>R: active true, scope=orders.read, aud=orders-api
    R-->>C: Cho phép đọc sau khi kiểm tra quyền dữ liệu
    C->>R: POST /orders + cùng access token
    R-->>C: 403 nếu cần orders.write
```

In OAuth 2.0, if the actual granted `scope` **differs** from the scope the Client requested, the token response must clearly indicate the granted scope. The Client must not ignore the response and assume it received all the permissions it requested.

Example of a successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_7f31",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`otk_example_7f31` is a placeholder, not a standardized opaque token structure. **Do not inspect a token prefix to guess its scope**; the token should be a hard-to-guess string securely generated by the AS, with scope metadata stored and verified through a trusted mechanism.

## 5. Scope supports the principle of least privilege

**Least privilege** means a Client receives only the permissions needed to complete its task. Scope helps limit how an access token can be used if the Client has a bug or the token is exposed.

Example of an application that only displays order history:

| Scope design | Capability if token is leaked | Remarks |
| --- | --- | --- |
| `orders.read` | Can attempt to access read functionality within the scope, if there is no sender constraint | Fits the need, limits write operations |
| `orders.read orders.write orders.delete` | Attacker can attempt to read, modify, or delete depending on RS policy | Permissions exceed needs, increases incident impact |
| `admin.all` | Risks opening many sensitive operations | Avoid granting overly broad scopes to an application that only needs to view data |

Scope does not prevent someone holding a stolen bearer token from **reading data within the token's scope**. Therefore, it is necessary to combine **TLS**, token protection, reasonably short lifetimes, audience restriction, revocation, and sender-constrained tokens when needed.

### Grant permissions by function, not across the entire system

Instead of a single `all` scope, you can define:

```text
orders.read
orders.create
orders.update
orders.cancel
payments.refund
reports.generate
```

These are naming examples, **not a standard OAuth scope list**. More scopes are not always better: an overly granular catalog can be hard to govern, hard to request permissions for, and prone to policy mistakes. It is necessary to balance **permission expressiveness**, user experience, and consistency between AS and RS.

## 6. How does scope differ from audience, issuer, and subject?

To prevent tokens from being used against the wrong API, the RS needs to distinguish the following attributes:

| Attribute | Question | Example |
| --- | --- | --- |
| **`scope`** | Which group of actions is allowed to be performed? | `orders.read` |
| **`aud` (audience)** | Which API was the token issued for? | `https://orders-api.example.test` |
| **`iss` (issuer)** | Which trusted AS issued the token? | `https://auth.example.test` |
| **`sub` (subject)** | Which subject is the token associated with, if any? | `user-123` |
| **`client_id`** | Which OAuth Client was the token issued to? | `orders-dashboard` |
| **`active`** | Does the AS consider the token active at the time of introspection? | `true` |

**Having the same scope does not make two audiences the same.** A token with `scope=read` intended only for `orders-api` must not be used at `billing-api`, even if billing also has a scope named `read`. The AS–RS contract must specify audience identifiers that are matched exactly.

**Having the same subject does not give a token permission everywhere.** User `user-123` may be granted a token to read orders but not to issue refunds; the RS must still check scope, audience, and business policy.

If the system uses **RFC 8707 Resource Indicators**, the Client can specify `resource` when requesting a token; the AS decides the valid recipient and can represent it via `aud` or an equivalent binding. The `resource` parameter does not automatically grant scopes, and it is not a mandatory introspection parameter in RFC 7662.

## 7. How does scope differ from role, permission, and record-level access?

Related concepts serve different levels:

| Concept | Example | What does it ask? |
| --- | --- | --- |
| **OAuth scope** | `orders.read` | Is the access token granted the order-reading scope for the Client? |
| **Role** | `sales-manager` | Which responsibility group does the subject belong to? |
| **Internal permission** | `can_approve_order` | Which capability does the business policy define? |
| **Attribute/ABAC** | `department=sales`, `region=north` | Which contextual conditions currently hold? |
| **Object-level authorization** | Subject A is a member of the organization owning order 42 | Is acting on **this specific record** allowed? |

The AS can use roles, entitlements, memberships, or policies to **decide which scopes are granted**. The RS can also combine those attributes when authorizing. However, a scope is **not implicitly equivalent** to a role; one cannot infer from `orders.read` that the caller is an administrator, is the data owner, or has passed all business conditions.

For example: a token has `orders.read` and the correct audience. If the `GET /orders/42` request comes from user B, while order 42 belongs to organization A, the RS must still check membership and deny B when B has no permission. If only scope is checked, the system may suffer from **Broken Object Level Authorization (BOLA)**.

### Scope is not user identity authentication

OAuth 2.0 focuses on **delegated authorization to access resources**. The scopes `openid`, `profile`, and `email` in **OpenID Connect (OIDC)** have meaning under the OIDC profile, but one must not infer that every access token containing one of these scopes can replace an **ID token** for login. If user identity authentication is needed, apply OIDC properly rather than treating scope as proof of identity.

## 8. Scope across different OAuth 2.0 grants

Scope can appear in different contexts:

### 8.1. Authorization Code + PKCE

An interactive-user Client proposes one or several scopes at the authorization endpoint. The AS checks the Client, `redirect_uri`, grant, PKCE, and policy, and authenticates/obtains consent when needed; it then issues an access token with the actually approved scopes.

For example, if the Client requests `orders.read` and `orders.write` but the user or policy only allows reading, the AS can reject or grant narrowed permissions according to its implementation and communicate this clearly to the Client.

### 8.2. Client Credentials

A scheduled service requests an access token using `grant_type=client_credentials`. There is no user directly granting permissions in this grant. Scope represents the permissions **of the Client/service** under AS policy:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.generate
```

The RS must not automatically attach a user identity to this token just because it has the `reports.generate` scope. If a route requires a user subject, an appropriate policy/token type is needed instead of falling back to `sub=client_id`.

### 8.3. Refresh Token Grant

A Client with a valid refresh token can request a new access token using `grant_type=refresh_token`. If the request includes `scope`, the re-requested scope **must not exceed the scope originally granted**; the AS must also evaluate current permissions and policies.

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_1&scope=orders.read
```

A successful refresh **is not a way to self-upgrade permissions**. If additional scopes beyond the grant are desired, the Client must perform an appropriate authorization flow. The AS may deny a refresh when the refresh token/grant has expired, has been revoked, or the Client is no longer permitted.

## 9. Where does an opaque token store scope?

In an **opaque reference access token** design, the AS issues a hard-to-guess random string and stores the corresponding metadata. Example of a **hypothetical internal record**, not a mandatory OAuth schema:

```json
{
  "token_lookup_key": "protected-reference-key",
  "issuer": "https://auth.example.test",
  "client_id": "orders-dashboard",
  "subject_ref": "user-123",
  "scope": ["orders.read"],
  "audience": ["https://orders-api.example.test"],
  "expires_at": "2030-01-01T00:00:00Z",
  "revoked_at": null,
  "grant_ref": "grant-42"
}
```

The Client only sees the **access token** issued by the AS, not this internal record. When the Client calls `orders-api`, the RS queries the AS via introspection or another trusted verification mechanism to learn the scope.

An opaque token should not simply Base64-encode `user_id` + `scope` + `exp` and treat that as a secure reference token. **Base64 is encoding, not security.** Moreover, a bearer token must still be kept confidential even when the string contains no readable user information.

Prefixes such as `otk_orders_read_...` must not be used to infer permissions. Permissions are metadata managed by the AS and verified by the RS; **a token string name is not proof of scope**.

## 10. How does the Resource Server receive scope via introspection?

With **OAuth 2.0 Token Introspection (RFC 7662)**, the RS sends the token to the configured trusted introspection endpoint of the AS. The RS must authenticate and be authorized by the AS to view token status and metadata.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_7f31&token_type_hint=access_token
```

Example response:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`active` is a required field of a successful introspection response under RFC 7662. `scope` is an optional field**, as are many other metadata fields; the meaning of a missing scope must be defined in the RS–AS contract. If a route requires `orders.read` and no trusted source proves the token has that scope, **the RS must deny it**.

When a token is inactive, the AS may return:

```json
{
  "active": false
}
```

**HTTP 200 with `active:false` is not a valid access token.** Conversely, HTTP `5xx` or a timeout means **unverifiable**, and must not be interpreted as `active:true` or substituted with permissions from another token.

The AS may return only the scopes that **the RS is allowed to know**; the introspection endpoint must be protected to avoid leaking authorization information or user data. The RS does not need to see the AS's entire internal policy to decide on a route requiring `orders.read`.

## 11. Scope verification flow at the Resource Server

A safe flow for `GET /orders/42`:

```mermaid
flowchart TD
    A[Nhận request API] --> B{Có Bearer access token?}
    B -- Không --> X[401 - yêu cầu token]
    B -- Có --> C[Tra cache hợp lệ hoặc introspect]
    C --> D{Metadata đến từ nguồn tin cậy?}
    D -- Không --> Y[Không cấp quyền, xử lý lỗi xác minh]
    D -- Có --> E{active là boolean true?}
    E -- Không --> Z[401 - invalid token]
    E -- Có --> F{Issuer, audience, hạn hợp lệ?}
    F -- Không --> Z
    F -- Có --> G{Scope chứa chính xác orders.read?}
    G -- Không --> W[403 - insufficient scope]
    G -- Có --> H{Chủ thể có quyền với đơn hàng 42?}
    H -- Không --> V[403 hoặc 404 theo chính sách]
    H -- Có --> I[Trả dữ liệu được phép]
```

The **JavaScript pseudocode** below illustrates exact scope matching; the communication and policy functions are hypothetical interfaces:

```javascript
function parseScopeSet(rawScope) {
  if (typeof rawScope !== "string") return new Set();

  const normalized = rawScope.trim();
  if (normalized.length === 0) return new Set();

  // Mỗi scope là một token riêng, so khớp chính xác.
  return new Set(normalized.split(/ +/));
}

async function authorizeOrderRead(request, orderId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorized();

  let metadata;
  try {
    metadata = await trustedIntrospectionOrValidCache(token);
  } catch (error) {
    reportOperationalErrorWithoutToken(error);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (!trustedIssuerAudienceAndLifetime(metadata)) return invalidToken();

  const scopes = parseScopeSet(metadata.scope);
  if (!scopes.has("orders.read")) {
    return insufficientScope("orders.read");
  }

  if (!(await canPrincipalReadOrder(metadata, orderId))) {
    return forbiddenByBusinessPolicy();
  }

  return loadAuthorizedOrder(orderId);
}
```

**Do not use `rawScope.includes("orders.read")`**: `orders.readonly` contains the same substring but is a different scope. Do not infer that `orders.write` always includes `orders.read`, or that `admin` implicitly has every permission, unless **the policy has been explicitly designed and verified**.

In a production environment, the parser must strictly follow the scope syntax of the trusted source, limit response size, avoid unexpected data type errors, and ensure required contract fields are present. The code above does not replace object-level, tenant-level, or sender-constraint checks (mTLS/DPoP if applicable).

## 12. Distinguishing token errors, insufficient scope, and infrastructure errors

For the Client and operations systems to handle errors properly, the RS must not treat every case as “expired token”.

| Situation | Interpretation | Usually appropriate HTTP response |
| --- | --- | --- |
| No access token sent | Missing credential | **401** + `WWW-Authenticate: Bearer` |
| Introspection returns `active:false` | Token is not accepted | **401**, possibly `invalid_token` |
| Token has wrong issuer or audience | Token is invalid for the current RS | **401**, do not process API |
| Token active, valid audience, but missing scope | Token verified, but lacks operation permission | **403**, possibly `insufficient_scope` |
| Token has sufficient scope, but cannot access record | Business permission denied | **403** or **404** per policy |
| AS timeout/`5xx`, no valid cache | RS cannot verify token | **503** or appropriate infrastructure error, **do not allow through** |
| RS's introspection credential rejected by AS | Error between RS and AS, not proof Client is wrong | Report operational error, do not return `invalid_token` |

Under RFC 6750, when a token lacks scope, the RS can respond with:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

`scope` in `WWW-Authenticate` describes the scope needed to access the resource under the Bearer mechanism. The RS should not disclose permission details or resource existence beyond what security policy permits.

For some sensitive APIs, the RS may return **404** instead of **403** so as not to confirm that a record exists. However, **the choice of HTTP code does not replace the actual authorization decision**.

## 13. Scope, introspection cache, and permission changes

If every API request calls introspection, performance may suffer. The RS often caches valid token metadata for a short TTL. However, **scope in cache is a point-in-time snapshot**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache RS
    participant A as Authorization Server
    C->>R: GET /orders với opaque token
    R->>A: Introspect
    A-->>R: active true, scope=orders.read
    R->>K: Lưu metadata trong TTL
    Note over A: AS thu hồi grant hoặc token
    C->>R: Gọi API lần nữa
    R->>K: Cache hit còn hạn
    K-->>R: Snapshot active true, scope=orders.read
    R-->>C: Có thể chấp nhận nếu chính sách cache cho phép
    Note over K: Hết TTL hoặc nhận invalidation
    R->>A: Introspect lại
    A-->>R: active false hoặc metadata theo chính sách mới
    R-->>C: Từ chối khi không còn đủ quyền
```

If the AS revokes a token at 10:00:05 but the RS just cached `active:true` until 10:00:30, the RS may still accept the old token during that window. It is necessary to define a **revocation staleness budget** and limit TTL appropriately; do not assume revocations at the AS are immediately seen by all RSs.

An illustrative positive caching policy:

```text
if introspection.active is exactly boolean true:
    remaining_lifetime = introspection.exp - now
    ttl = min(
        configured_positive_ttl,
        remaining_lifetime,
        revocation_staleness_budget,
        other_security_limits
    )
    cache_only_if_ttl_positive_and_context_valid(ttl)
else:
    do_not_authorize()
```

`exp` may not be returned in every introspection response; in that case, the RS must rely on the AS–RS contract to decide on conservative caching or no caching. If `exp` is required by contract, a missing `exp` means **insufficient evidence to accept**.

The cache key must distinguish **token, issuer, RS/audience, tenant, and policy context when they affect the outcome**. Do not use token A's metadata to authorize token B just because they share `sub` or `client_id`. Do not extend cache beyond TTL when the AS fails, and do not turn timeouts into `active:true`.

### Do permission changes affect already-issued tokens?

If a user's `orders.write` permission is revoked, the system needs a clear policy for previously issued access tokens:

- **Revoke the token/grant** so new introspection returns inactive;
- Or **re-evaluate permissions and return updated scope metadata** if the opaque/stateful architecture supports it and the contract defines it;
- Or limit impact with short token TTLs and current business permission checks at the RS, trading off detection time.

No single mechanism applies automatically to every AS. **A new token after refresh** must also not expand scopes beyond the original grant or current permissions. If the RS also caches data permissions, that cache must be synchronized separately.

## 14. Scope and OAuth consent

In user-facing flows, the AS may display a consent screen so the Resource Owner understands what permissions the application is requesting. Scope is data that helps the AS present the authorization request, but **obscure technical strings should not be shown directly** and treated as sufficient information for the user.

For example:

| Technical scope | User-friendly description |
| --- | --- |
| `orders.read` | View orders you are permitted to access |
| `orders.write` | Create and edit orders within granted scope |
| `invoices.read` | View invoices belonging to accounts you have access to |
| `reports.generate` | Generate reports you are allowed to access |

**Consent does not replace AS policy**: users cannot grant a Client a permission they themselves do not possess, unless a specially designed delegation model allows it. Some grants, such as `client_credentials`, have no user consent step; the AS applies Client/service policy.

A good consent screen avoids vague descriptions like “full access to your data” when an application only needs a single API or small set of operations. However, **an access token's scope should not be treated as the complete legal record of consent**; the system may need to store grant/consent state and audit logs separately.

## 15. Designing a practical scope catalog

When designing scopes for a multi-API platform, avoid both extremes: a single overly broad `all` scope and thousands of scopes tied to individual small records.

### 15.1. Naming conventions

You can use `resource.action` for readability:

```text
orders.read
orders.create
orders.update
orders.cancel
invoices.read
invoices.export
payments.refund
```

No OAuth standard requires dots in scope names. The convention must be stable and documented so the AS, Client, and RS share the exact same meaning. If there are API versions, decide whether scopes change with versions or maintain independent semantics.

### 15.2. Scopes should not be too broad or contain constantly changing data

**Do not** define `order-42.read` for each individual order if the list of records changes heavily and the RS already has object-level authorization. An access token carrying thousands of order IDs is hard to manage, risks leaking data lists, and makes permission updates difficult.

Instead, the `orders.read` scope controls the type of operation; the RS uses the subject/Client along with business policy to determine **which orders** may be read. Only use object- or resource-specific scopes when there is a clear architectural requirement, bounded cardinality, and proper governance.

### 15.3. Overlapping or dependent scopes

If an organization wants `orders.manage` to imply `orders.read` and `orders.write`, the AS–RS must **explicitly declare and test that relationship**. Do not rely on naming or dots to infer permissions. A very common mistake is implementing `orders.manage` differently across each RS.

### 15.4. Changing the scope catalog

When renaming `orders.view` to `orders.read`, you must determine the transition period, which Clients still request the old name, whether already-issued tokens remain valid, caching policies, and how the RS detects them. Do not assume scopes can be changed without affecting existing tokens.

## 16. Security pitfalls related to scope

| Pitfall | Example | How to avoid |
| --- | --- | --- |
| **Granting more permissions than needed** | Order-reading dashboard receives `orders.delete` | AS enforces least privilege and checks Client registration |
| **Trusting Client-requested scope** | Client sends `scope=admin.all` and RS treats it as granted | RS only trusts token metadata from AS |
| **Substring matching** | `orders.readonly` is treated as `orders.read` | Exact element matching |
| **Trusting `active:true` and skipping scope** | Read token used to create orders | Routes have explicit required scopes |
| **Ignoring audience** | Token with `billing.read` sent to orders-api | Check exact resource/audience |
| **Treating scope as a role** | `orders.read` automatically turns into administrator | Separate API scopes, roles, and business policies |
| **Skipping record-level permissions** | User A views user B's order | Object-level authorization |
| **Caching scope across wrong token/RS** | Cache shared across issuers or tenants | Cache key bound to trust context and TTL |
| **Using stale scope after revoke** | RS still trusts old `orders.write` | Limit cache and synchronize revocation |
| **Ignoring AS errors** | Introspection timeout → allow through | Fail closed, classify infrastructure errors |
| **Logging full token/metadata** | Bearer header and introspection body appear in tracing | Redact tokens, limit sensitive data |

### Special risk: “right-named” scope in the wrong context

Suppose two APIs both use the `read` scope. A token from a trusted AS has `scope=read`, but its audience is `billing-api`. If `orders-api` only checks for the `read` scope, it may allow access to the wrong resource. **Scope must accompany issuer and audience** in the validation decision and must not be checked in isolation.

## 17. Scope testing checklist for opaque access tokens

| Scenario | Input/state | Expected outcome |
| --- | --- | --- |
| Valid scope | `active:true`, `orders.read`, valid issuer/audience | RS proceeds to check data permissions |
| Missing scope | Only `orders.write` present, route requires `orders.read` | Do not infer permissions; deny |
| Prefix match | Has `orders.readonly` but not `orders.read` | Must not be treated as the same scope |
| Wrong letter case | `Orders.Read` instead of `orders.read` | Does not match if contract is case-sensitive |
| Empty scope returned | `scope=""` | Route requiring scope must deny |
| Missing `scope` | Introspection does not provide required permission | Do not default to granting permission |
| Wrong scope type | `scope` is JSON array/object outside schema | Do not coerce type arbitrarily; handle contract error |
| Requesting excessive scope | Client asks for unpermitted `orders.delete` | AS does not issue permissions beyond policy |
| Narrower scope granted than requested | Requested `orders.read orders.write`, only `orders.read` granted | Client recognizes actual scope; RS denies write operations |
| Refresh requesting scope expansion | Original grant only has `orders.read` | AS does not elevate permissions via refresh |
| Right scope, wrong audience | Token intended for `billing-api` | RS denies |
| Right scope, wrong owner | User A requests B's order | RS denies per object policy |
| Revoked token | Introspection returns `active:false` | RS denies even if old metadata had sufficient scope |
| AS error and no valid cache | Timeout/`5xx` | RS does not grant access |
| Stale cached scope | Permission revoked while cache is valid | Measure time until RS stops accepting, within budget |
| Multiple issuers/tenants | Identical token/scope names across different trust domains | Do not cross-use metadata |
| Token after refresh | New access token has different scope set from old token | RS verifies independently, does not reuse old scope |

Testing should use **mock introspection** to generate variants of `active`, `scope`, `aud`, schema, and network errors; at the same time, **integration tests** against a real AS are needed to verify scope issuance policies, responses, and revocation. Do not test only a single successful read endpoint and assume the entire API's permissions are protected.

## 18. Design exercise: an application viewing orders and exporting invoices

An application needs to perform two business functions:

1. Display user orders via `orders-api`;
2. Allow exporting invoices via `billing-api` when the user has export permissions.

A possible scope design is:

```text
orders-api:
    GET /orders       -> orders.read
    GET /orders/{id}  -> orders.read
    POST /orders      -> orders.create

billing-api:
    GET /invoices/{id}       -> invoices.read
    POST /invoices/{id}/export -> invoices.export
```

The AS can issue token O for `orders-api` with `orders.read` and token B for `billing-api` with `invoices.read invoices.export` if the grant/policy allows. If the Client is only permitted to view orders, the AS must not also grant `invoices.export` just because that feature exists in the application UI.

At `GET /orders/42`, the RS must check that token O has **valid issuer, audience, active status, lifetime, and scope**, and then check that the user is allowed to view order 42. At `POST /invoices/7/export`, the billing RS checks token B along with the same conditions and permission to export invoice 7.

**If token O is stolen**, an attacker cannot use it at billing-api, and cannot use it to call `POST /orders` without `orders.create`. That is the benefit of **narrow scope plus proper audience**. However, an attacker can still attempt to use token O to read data within the granted scope if theft-prevention or additional sender-constraining measures are not in place.

Questions to answer during implementation:

- Should a scope allowing “viewing data” be synonymous with “exporting all data”? Why or why not?
- If token B only has `invoices.read`, how must `POST /invoices/7/export` handle it?
- If the subject has the `invoices.export` scope but lacks permission on invoice 7, who is responsible for denying it?
- When the AS revokes `invoices.export`, how should the introspection cache and business permission cache change?
- If the RS does not receive scope metadata because the AS is timing out, can a default scope be used?

## 19. Common misconceptions

1. **“Scope is the user's role.”** No. Scope represents the token's permission range; role is a separate policy concept.
2. **“Whatever scope a Client asks for, it gets.”** No. The AS evaluates the request based on the grant, Client, and policy.
3. **“`orders.write` automatically includes `orders.read`.”** Not unless the contract defines this relationship.
4. **“Scopes are ordered, so the first permission is stronger.”** No. A scope list has no implicit hierarchy.
5. **“`active:true` is enough.”** No. The RS still checks scope, audience, lifetime, and data permissions.
6. **“A token carrying `orders.read` can read everyone's orders.”** No. Per-object permissions are required.
7. **“Opaque tokens don't need scopes because they don't contain claims.”** False. Permission metadata can be managed by the AS and returned via introspection.
8. **“The RS may trust scopes sent by the Client in an extra header.”** No. Only trust metadata from an appropriate verification source.
9. **“The refresh token grant can elevate scopes arbitrarily.”** No. Refreshing does not exceed the originally granted permissions.
10. **“Once the AS revokes a permission, every RS sees it immediately.”** Not if there is caching or synchronization delay.
11. **“Scope is always present in introspection.”** Not under RFC 7662; the RS must have a contract and deny when required permissions are missing.
12. **“Just add an admin.all scope to keep things simple.”** Overly broad permissions increase impact when tokens leak and complicate auditing.

## 20. Self-check questions

1. What problem does scope solve in OAuth 2.0? Does it replace record-level permission checks?
2. Distinguish **requested**, **granted**, and **effective scope** of an access token.
3. Why does `scope=orders.readonly` not satisfy an `orders.read` requirement?
4. Do scopes have automatic hierarchical relationships? Who is responsible for defining them if needed?
5. How do the AS's and RS's responsibilities differ regarding scope?
6. Why must audience be checked together with scope in a multi-API system?
7. With an opaque access token, where does the RS obtain the granted permission scopes?
8. Under RFC 7662, if introspection has no `scope`, how should the RS handle a route requiring `orders.write`?
9. Why does the Client Credentials Flow not necessarily represent a user even though it has scopes?
10. Can a refresh token grant request additional scopes that were never granted?
11. If the AS revokes a token while the RS retains a cached `active:true`, what risk can scope checking face?
12. Distinguish `401 invalid_token` and `403 insufficient_scope` when the RS returns an error to the Client.
13. When designing scopes for invoice exporting, why might `invoices.read` and `invoices.export` need to be separated?
14. What tests prove the RS does not accept scopes with the wrong type, wrong letter case, or wrong audience?

**Key takeaway:** In OAuth 2.0, **scope is the range of operations granted by the AS to an access token**, not user identity, not audience, and not an automatic replacement for data-level authorization. With **opaque access tokens**, the Resource Server typically verifies scope via **trusted introspection**, while also checking **`active`, issuer, audience, lifetime, revocation, and object-specific permissions**. Good design must apply **least privilege**, match scopes exactly, never trust Client-asserted permissions, and bound caching so expired or revoked metadata is not reused.
