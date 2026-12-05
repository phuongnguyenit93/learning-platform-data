# Default Scopes

**Default scope** is the permission range that an **Authorization Server (AS)** may apply when an OAuth client **omits the `scope` parameter in a request where omitting that parameter is allowed**. This is an AS authorization policy decision, **not a fixed list of permissions prescribed by OAuth 2.0** and **not an automatic license to access every API**.

In systems issuing **opaque access tokens**, actually granted scopes usually reside in AS-managed metadata rather than inside a token string readable by the Resource Server (RS). The RS uses **introspection** per RFC 7662 or an equivalent trusted verification source to learn whether the token is active and which scopes the AS discloses, then checks permissions matching the endpoint.

This lesson belongs to the **Scopes** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is on how scopes are determined when a request **does not explicitly request scopes**; distinguishing default, requested, and actually granted; designing least-privilege policies by client, grant, tenant, and resource; and impacts on audience, lifetime, revocation, caching, and fault tolerance.

> **Important rule:** **Omitting `scope` does not mean all scopes are granted.** Under RFC 6749 Section 3.3, when a client omits `scope` in relevant requests, the AS **must apply a predefined default value or reject the request with `invalid_scope`**. Defaulting is a policy that must be clearly defined and published, not arbitrarily inferred at the RS.

## 1. Distinguishing requested scope, default scope, and granted scope

The following terms are easily confused:

| Term | Meaning | Who decides? |
|---|---|---|
| **Requested scopes** | Scope set the client **asks for** in the OAuth request | Client requests, AS checks |
| **Default scopes** | Scope set **selected by the AS per policy** when the request omits scope | AS, based on config/policy |
| **Allowed scopes** | Maximum scope set a client, grant, resource, or tenant **is permitted to request/receive** | AS and policy governance |
| **Granted scopes** | Scope set **actually granted** after evaluating client, resource owner, and policy | AS |
| **Required scopes** | Scope set an **API endpoint requires** to execute an operation | RS |
| **Effective authorization** | Decision to allow a request after verifying token, audience, scope, and business permissions | RS / policy engine |

For example: client `storefront-web` is permitted to request `orders:read` and `orders:write`, but default configuration grants only `orders:read`.

```text
Client được phép yêu cầu:
    orders:read
    orders:write

Scope mặc định của AS cho client + Orders API:
    orders:read

Yêu cầu OAuth:
    không có tham số scope

Token được cấp:
    scope = "orders:read"

Orders API, GET /orders/42:
    yêu cầu orders:read -> có thể tiếp tục kiểm tra ACL

Orders API, PATCH /orders/42:
    yêu cầu orders:write -> từ chối do thiếu scope
```

**Allowed scopes are an upper bound, not the default scope.** If the AS uses all allowed scopes as the default without considering context, a client that only wants to read may receive unnecessary write/delete permissions.

### Scope is not audience

Scope describes the **range of authorized actions**; **audience** (`aud`) describes the **Resource Server the token is intended for**.

For example:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "client_id": "storefront-web",
  "sub": "user-123"
}
```

The token above may be considered at Orders API. However, if presented to Billing API, it must be rejected because it lacks the appropriate audience, **even if Billing API also happens to define a scope named `orders:read`**.

## 2. What does the OAuth 2.0 standard say about default scopes?

**RFC 6749, Section 3.3** specifies:

- `scope` is an optional parameter at points where the protocol allows requesting scopes.
- Scope is a **space-delimited list of strings**; each scope value is defined by the AS per policy.
- The AS may accept, restrict, or reject the permission range requested by the client.
- **If the granted scope differs from the requested scope**, the AS must notify via the `scope` parameter in the token response per OAuth rules.
- **If the client omits the `scope` parameter**, the AS must process the request using a **predefined default value** or **reject with `invalid_scope`**.
- The AS should publish requirements and default values (if any) so clients integrate properly.

These rules **do not** define a global default scope such as `read`, `profile`, or `*`. Scope names and semantics must be managed per system.

### Three scenarios not to conflate

| Request | Meaning | Handling approach |
|---|---|---|
| **No `scope` field** | Client did not specify a range in the request | AS uses defined default or returns `invalid_scope` |
| **Has `scope=orders:read`** | Client explicitly requests a scope | AS checks and decides to grant/limit/reject |
| **Has empty `scope=`** | Client sends the parameter with an empty value | Needs clear parser/policy rule: reject `invalid_scope` or handle per contract; never treat as full permissions |

From a security and operational standpoint, **distinguish “parameter absent” from “parameter present but empty”** right at the request-parsing layer. Do not silently convert an invalid-scope request into broader grants; if the system defines handling empty scope as a default case, publish and test that exact behavior.

**Semantic note:** Omitting `scope` **is not the same as** sending a scope named `default`. `default` is only a real scope string if the AS defined it; normally “default scope” is the policy that chooses scopes when the parameter is omitted.

## 3. At which step of each grant is default scope applied?

Not every OAuth request selects scopes at the same point. Read each grant's contract carefully.

| Flow or request | `scope` parameter in workflow | When permissions are decided |
|---|---|---|
| **Authorization code grant** | `scope` can be requested in the **authorization request** | AS decides scopes during authorization and binds them to the authorization code |
| **Exchanging authorization code for token** | Token request `grant_type=authorization_code` **does not have a `scope` parameter to arbitrarily request extra permissions** in standard structure | AS issues token from the permission context bound to the code |
| **Client credentials grant** | `scope` is an optional parameter of the token request | AS applies default or returns `invalid_scope` if omitted; must still check client/resource policy |
| **Refresh token grant** | `scope` may be sent to request **narrowing** scopes | If omitted, range equals the grant's original scope; does not use a broader default |
| **Other grants/extensions** | Depends on applicable protocol and profile | Per AS contract, never silently expanding unauthorized permissions |

**Easy-to-miss detail:** In the **refresh token grant**, RFC 6749 Section 6 states that if the client omits `scope`, it is treated as equal to **the originally granted scope**, not a new environment default set. If `scope` is sent, that set **must not contain scopes not originally granted** and may be a subset. This is an important special case in implementation.

A practical flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Policy / Token Store
    participant R as Orders API
    C->>A: Authorization request (không có scope)
    A->>S: Xác định default theo client, grant, resource
    S-->>A: orders:read
    A->>A: Xác thực/ủy quyền theo chính sách
    A-->>C: Authorization code qua redirect
    C->>A: Đổi code qua token endpoint + PKCE
    A->>S: Đọc phạm vi được gắn với code
    A-->>C: Opaque access token, scope được cấp
    C->>R: GET /orders/42 + Bearer token
    R->>A: Introspection nếu cần
    A-->>R: active:true, scope:orders:read, aud:Orders API
    R->>R: Kiểm tra scope + quyền trên đơn hàng
    R-->>C: Cho phép hoặc từ chối
```

Diagram illustrates the authorization code grant; the client must still use **PKCE**, check `state`/transaction, `redirect_uri`, and appropriate security controls. **Default scope does not replace these checks.**

## 4. Authorization code grant example when client omits scope

Suppose client `orders-web` is registered with the AS:

```yaml
oauth_client:
  client_id: "orders-web"
  allowed_scopes: ["orders:read", "orders:write"]
  default_scopes: ["orders:read"]
  allowed_resources: ["https://api.example.com/orders"]
  redirect_uris:
    - "https://app.example.com/oauth/callback"
```

This is a **hypothetical configuration** illustrating policy; it is not the schema of any specific AS product.

Client sends a request **without `scope`**:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&state=st_h9R7mQ...&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

The AS may pick `orders:read` from default config, then must still perform authentication, verify client and resource owner, and request consent if policy requires it. The AS **must not skip authorization steps just because scopes came from defaults**.

When the client exchanges the authorization code at the token endpoint, the AS issues an opaque access token with the range determined in the grant. Illustrative token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_V9n4aK7rQ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**Protocol note:** Having the AS **always return the `scope` field** makes the contract explicit and helps the client see actual permissions. In OAuth 2.0, the mandatory rule to return `scope` applies when **granted scope differs from requested scope**; additionally, a product contract may choose to always publish scope. Do not assume every AS always includes this field in token responses or introspection responses.

### What must the client do?

- Do not infer write permission just because the client **is registered for** `orders:write`.
- Only enable UI features based on actually granted permissions when trusted metadata and checks exist; however, **UI checks do not replace RS checks**.
- If extra permissions are needed, perform the AS's authorization flow, potentially requesting `scope=orders:read orders:write` and satisfying new consent/policy.
- Never append a scope to a bearer token or alter an opaque handle into a higher-privilege token via string manipulation.

## 5. Client credentials example with default scopes

With the **client credentials grant**, tokens normally represent the **client/service** rather than automatically representing an end user. Illustrative token request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-inventory-worker>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

There is no `scope` in the body. The AS may:

1. Apply a registered default policy, such as `inventory:read`, if the client and resource are permitted.
2. Or reject with `invalid_scope` if no valid default exists in context.

Illustrative success response:

```json
{
  "access_token": "opq_D8m2A9q...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

If the service wants to modify inventory, it can explicitly request `inventory:write`, yet the AS **may grant it only** when policy permits. Never adopt a rule that “empty scope means all permissions of the service account”.

### Why is per-client defaulting not enough?

The same `client_id` may interact with multiple resources:

```text
inventory-worker + Inventory API -> inventory:read
inventory-worker + Billing API   -> không có quyền mặc định
inventory-worker + Admin API     -> không có quyền
```

If the AS sets a shared `default_scopes=["read"]` across all audiences, the name `read` can become **ambiguous or overly broad**. Design scopes with specific semantics and bind them to the **exact audience/resource**.

## 6. Designing default policy on the principle of least privilege

A safe default scope should be derived from the **intersection of permitted permissions** across multiple dimensions, rather than taking the client's full permission list:

- **Client type:** public client, confidential web client, service-to-service.
- **Grant type:** authorization code, client credentials, refresh token with their distinct semantics.
- **Resource/audience:** which API is the target of the token.
- **Registered client permissions:** which scopes the client is permitted to request.
- **Resource owner permissions:** whether the user is allowed to grant or use that scope.
- **Tenant and organization:** does the tenant's data policy restrict scopes?
- **Sensitivity level:** read, write, delete, export, admin, funds transfer.
- **Context and policy version:** are there extra conditions such as device, login method, authentication level, or special approvals?

One way to express policy:

```text
candidate_default_scopes =
    configured_defaults(client, grant_type, target_resource, tenant)

eligible_scopes =
    candidate_default_scopes
    INTERSECT client_allowed_scopes
    INTERSECT resource_supported_scopes
    INTERSECT authorization_policy_allowed_scopes

# Sau đó áp dụng yêu cầu xác thực, consent và chính sách cụ thể.
# Nếu không có default hợp lệ: từ chối invalid_scope khi phù hợp.
```

This is **policy pseudocode**, not a mandatory OAuth algorithm. An AS may reject if the intersection is empty, or support scope-less tokens under a specialized contract—but must never turn a missing scope into unlimited permissions.

### Design rules to prioritize

| Rule | Why does it matter? |
|---|---|
| **Minimal defaults** | Clients do not accidentally receive write/delete permissions when only needing read |
| **Per-resource defaults** | Prevents one API's scope from being interpreted as permission on another API |
| **Never auto-grant sensitive scopes** | Permissions like `admin:*` and `payments:write` generally need explicit requests/controls |
| **Clear contract when no default exists** | Return `invalid_scope` instead of guessing permissions |
| **Never expand scope via refresh token** | Refreshes must never become privilege escalation |
| **Distinguish consent from default** | Defaulting only selects requested/candidate scopes; it does not replace user authorization |
| **Versioning/change monitoring** | Changing defaults can affect tokens issued to every client omitting `scope` |
| **No wildcards unless clearly defined** | `*` is a system-defined scope name if used at all; it does not inherently denote all OAuth permissions |

### Must default scopes be non-empty?

**There is no universal default scope set required to be non-empty.** If the AS has no usable default, it may reject with `invalid_scope` as RFC 6749 describes. An application may define an empty scope set where tokens have restricted rights under a special contract, yet the RS **must never equate an absent scope with “all permissions”** or allow protected APIs solely because the token is `active:true`.

Especially for endpoints requiring specific scopes, **lacking a verified scope is equivalent to failing that condition**, unless another explicitly defined trusted authorization mechanism exists.

## 7. Requests with explicit, empty, or unsupported scopes

Scenarios requiring distinct handling:

### Case A — Client omits `scope`

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

**Result:** AS applies a predefined default or rejects with `invalid_scope`; never auto-grants all allowed scopes.

### Case B — Client requests explicitly

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

**Result:** AS checks requested scope, client permissions, resource, tenant, and policy. If granted, token metadata reflects actual scopes.

### Case C — Client sends unpermitted scope

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aadmin
```

If the client lacks permission to request this scope, the AS rejects with `invalid_scope` or applies a scope-reduction mechanism permitted by standards and policy, while **announcing actual scopes** per protocol when granted scopes differ from requested. Never silently grant `inventory:admin` because it “looks similar” to `inventory:read`.

Illustrative token endpoint error response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_scope"
}
```

### Case D — Client sends empty `scope=`

This case must be explicitly defined during implementation. A safe, testable policy is to **reject** with `invalid_scope`, or distinguish it explicitly and handle via a published default if the product's protocol/contract allows. Never automatically turn an invalid request into a higher-permission request.

**Technical note:** `scope` in `application/x-www-form-urlencoded` must be parsed properly for delimiters and encoding; avoid unchecked splitting, and never accept strange values and interpret them as wildcards.

## 8. How does the Resource Server know the default scope?

**The Resource Server should not ask “what is this client's default scope?” and treat that as the bearer token's permission.** The RS must verify **the specific token's granted scope**, rather than using current default configuration to retroactively guess past grants.

With opaque tokens, the RS typically introspects the token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-orders-api>
Content-Type: application/x-www-form-urlencoded

token=opq_V9n4aK7rQ...&token_type_hint=access_token
```

Example AS response:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Here `scope` is the **granted range**, not simply today's default value. If the AS's default changes from `orders:read` to `orders:read orders:write` after the token was issued, the old token **does not automatically expand its permissions**.

### Why might introspection metadata omit `scope`?

**RFC 7662** requires the boolean `active` field; other metadata including `scope`, `aud`, `sub`, `exp`, and `iss` are optional per the AS–RS contract. Thus the AS might return:

```json
{"active": true}
```

This response **does not prove the token has `orders:read` permission**. If Orders API requires `orders:read` and lacks `scope` or an equivalent verified permission mechanism, it must **deny access**. The RS must not assign `scope=orders:read` just because that is the client/AS default.

### When `scope` is a string

A typical introspection string:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

The RS splits the string into **disjoint scope elements**, for example:

```text
parse_space_delimited_scopes("orders:read orders:write")
  -> {"orders:read", "orders:write"}

require_scope("orders:read") -> đạt
require_scope("orders:delete") -> không đạt
```

Do not check via **substring search**. `orders:read` is not equivalent to `orders:read-all`. And if the token actually contains `orders:read-all`, that **does not automatically grant `orders:read`** unless the AS/RS has an explicitly defined scope hierarchy policy.

### Where do opaque and JWT formats differ?

- **Opaque access token:** RS usually must query AS/introspection or use unexpired cache to know granted scopes.
- **JWT access token:** RS can read `scope` or equivalent claims after **verifying signature, issuer, audience, lifetime, and profile**. An unverified JWT is not a trusted permission source.

**For both:** the RS still checks granted scopes and business permissions; never infer scopes just because the token-issuance request happened to omit `scope`.

## 9. Default scope does not replace resource-level authorization

Suppose the client receives an opaque token containing:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-123",
  "aud": "https://api.example.com/orders"
}
```

After valid introspection, Orders API handles `GET /orders/42`:

1. Token `active: true` and issuer matches the trusted AS.
2. Audience permits Orders API.
3. Has `orders:read`.
4. **Which user/tenant owns order 42?**
5. Does `user-123` have permission to read that order per ownership/ACL/business policy?

If the order belongs to `user-999` and is not shared with user-123, the API must deny access. **A default `orders:read` scope is not permission to read all orders.**

An authorization diagram:

```mermaid
flowchart TD
    A["Request với opaque access token"] --> B{"Có kết quả xác minh token tin cậy?"}
    B -- Không --> X["Không cấp quyền"]
    B -- Có --> C{"Token active, đúng issuer và audience?"}
    C -- Không --> Y["Từ chối token"]
    C -- Có --> D{"Granted scope thỏa endpoint?"}
    D -- Không --> Z["Từ chối insufficient_scope"]
    D -- Có --> E{"Chủ thể/client được phép trên tài nguyên?"}
    E -- Không --> W["Từ chối ACL/tenant/ownership"]
    E -- Có --> F["Thực hiện thao tác được phép"]
```

**Do not check default scope directly at the RS.** Default-selection policy belongs to the AS; checking **actually granted scopes** and record-level permissions belongs to the RS.

## 10. Changing default scopes after tokens are issued

Suppose at 09:00, the AS has the policy:

```text
default_scopes(orders-web, Orders API) = {"orders:read"}
```

The AS issues token `T1` with `orders:read`. At 10:00, an administrator changes the default:

```text
default_scopes(orders-web, Orders API) = {"orders:read", "orders:write"}
```

At 10:05, the AS issues a new token `T2` for a request omitting `scope`. Under the new policy, the new token **may** be granted both permissions if the client and user are permitted, consent is valid, and controls are applied.

**T1 does not automatically gain scopes** just because the AS default changed. Reference tokens may continue holding the old scope metadata; some systems may dynamically update/revoke state, but that is a **specific policy that must be designed and tested**.

| Token | Issuance time | Illustrative granted scope |
|---|---|---|
| `T1` | Before changing default | `orders:read` |
| `T2` | After changing default, eligible for grant | `orders:read orders:write` |

### Why is changing defaults riskier than it looks?

A small config change can broaden the scope of millions of **subsequently issued** tokens without any client code changes. If the default includes write/delete rights, the system can create silent privilege escalation invisible in the frontend.

Therefore:

- Default changes need review as **security policy changes**.
- Use versioning, canarying, before/after scope testing, and token-issuance monitoring.
- Sensitive scopes should require explicit requests and separate consent/policy mechanisms.
- Evaluate clients **that omit `scope`**: they are the group most strongly impacted.
- If permissions must be narrowed immediately on already-issued tokens, use a **revocation** policy and RS detection mechanism; changing defaults affects only new issuance in common designs.

## 11. Default scope, refresh tokens, and unintended privilege escalation

The refresh token grant has a very important specific rule.

Suppose the user was granted a token with:

```text
original_granted_scopes = {"orders:read"}
```

Later, the AS changes the default to:

```text
new_default_scopes = {"orders:read", "orders:write"}
```

The client uses the refresh token and **omits `scope`**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_X8n2...
```

Under RFC 6749 Section 6, **an omitted scope is treated as equal to the originally granted scope**, not reading the new default to add `orders:write`. If the AS has a policy to narrow permissions or revoke grants, it may deny/reduce the range per applicable rules; what it **must not do** is expand permissions through an old grant's refresh token.

The client can send a smaller scope set if needed:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_X8n2...&scope=orders%3Aread
```

However, if the original refresh token only had `orders:read` and the client tries to request `orders:write`, the AS must reject or refrain from granting scopes beyond the original grant per contract.

### Refresh tokens differ from access tokens

- **Access tokens** are sent to the RS; they have scopes and audiences for APIs.
- **Refresh tokens** are sent by the client to the token endpoint to get new access tokens; the RS does not use refresh tokens in place of access tokens.
- **Default scope** at original grant issuance does not mean subsequent refreshes may widen permissions indefinitely.

If new permissions are added, the client needs a valid authorization flow for those new permissions, rather than “changing defaults” or exploiting refresh tokens to grant more.

## 12. Default scopes in multi-audience and multi-tenant systems

Scope is a string meaningful **within the AS/Resource Server context**. Default scopes should be defined for specific purposes, not relying on overly generic names prone to misinterpretation.

Suppose a platform has:

| API | Audience | Read scope | Write scope |
|---|---|---|---|
| Orders API | `https://api.example.com/orders` | `orders:read` | `orders:write` |
| Billing API | `https://api.example.com/billing` | `invoices:read` | `invoices:write` |
| Admin API | `https://api.example.com/admin` | `admin:read` | `admin:write` |

Client `storefront-web` is permitted to use Orders API and Billing API. A generic default `read` would fail to specify which resource may be read, unless the system has a strictly governed scope contract. A clearer solution:

```yaml
scope_defaults:
  storefront-web:
    authorization_code:
      "https://api.example.com/orders":
        scopes: ["orders:read"]
      "https://api.example.com/billing":
        scopes: ["invoices:read"]
  inventory-worker:
    client_credentials:
      "https://api.example.com/orders":
        scopes: []
```

This is an **illustrative configuration**, where `[]` indicates there is no default scope for that branch. The AS needs clear rules on whether missing defaults **fail with `invalid_scope`** (usually safe and clear) or issue a scope-less token for a specialized resource/flow. Never interpret `[]` as full permissions.

### Resource indicators and audience

**RFC 8707 — Resource Indicators for OAuth 2.0** lets clients specify the target resource via `resource` when supported by the AS. For example, an authorization request may include:

```text
resource=https://api.example.com/orders
```

The AS can use the target resource, client, and policy to pick **appropriate default scopes**. However, `resource` and `scope` are **two different parameters**:

- `resource` indicates the **target resource**.
- `scope` describes the **permissions** requested at that target.

Do not assume audience from scope name or scope from audience unless policy defines it explicitly. When a token is issued for multiple audiences, assess the risk of its broad usage range, and never skip audience checks at each RS.

### Defaults varying by tenant

One client may serve multiple tenants:

```text
tenant-a: default = {"reports:read"}
tenant-b: default = {"reports:read", "reports:export"}  # theo chính sách được phê duyệt
```

The AS must derive the tenant from a **trusted authorization context**, not blindly trust a client-supplied `tenant_id` field. The RS must also verify permissions on records belonging to the right tenant; a default `reports:export` does not prove permission to export another tenant's data.

## 13. Expiration, revocation, and caching when default scopes change

Granted scopes can affect risk severity if a token leaks: a token with `orders:read orders:write` has a larger blast radius than one with only `orders:read`. Yet **default values do not directly determine token lifetime or validity**. The AS must design TTL, revocation, and permission scope independently but consistently.

### Impact of increasing/decreasing defaults

- **Increasing defaults:** mainly changes the scope of **newly issued** tokens; requires review and appropriate consent/policy.
- **Decreasing defaults:** does not guarantee already-issued tokens lose scopes immediately; requires token revocation/updates and appropriate policies.
- **Revoking access tokens:** AS can return `active: false` on fresh introspection.
- **Caching at RS:** if the RS holds `active: true` and old scope metadata, changes/revocations may not be observed by the RS before TTL expires.

### Example timeline

```text
09:00:00  AS phát token T: scope="orders:read orders:write"
09:00:10  RS introspect T, cache metadata 30 giây
09:00:15  Quản trị viên giảm default xuống "orders:read"
09:00:20  RS vẫn có metadata cache scope write của T
09:00:30  AS chủ động thu hồi T (nếu chính sách yêu cầu)
09:00:40  Cache RS hết TTL
09:00:41  RS introspect lại -> active:false
```

In this example, **merely changing the default at 09:00:15** does not revoke `T`'s write permission. Only after the AS actively revokes and the RS observes the new state is the request rejected based on token status. To revoke sensitive business permissions sooner, the RS must enforce corresponding permission policies (e.g., checking current ACLs) or have reliable invalidation.

### Introspection caching rules

| Principle | Why |
|---|---|
| Cache the **specific token's granted scope**, not the current default config | Avoids silently expanding or altering old tokens' permissions |
| Bound TTL and never exceed `exp` when trustworthy | Avoids using expired token states |
| Partition cache by AS/issuer, tenant, RS/caller, audience, and context | Avoids cross-domain metadata leakage |
| Never cache AS errors/timeouts as `active:false` | Distinguishes dependency failures from token status |
| Never use expired cache by default when AS fails | Avoids accepting revoked tokens |
| Cache business permissions independently from introspection cache | Sufficient scope does not guarantee record-level permission |

Systems must measure **actual revocation detection latency**, including AS update time, cross-region replication, and RS cache remaining validity. Small default scopes reduce incident impact but do not by themselves prevent replay of stolen bearer tokens.

## 14. Error codes when requesting invalid scopes or lacking permission

Distinguish **authorization issuance errors from the AS** and **access errors from the RS**:

| Situation | Where? | Response guidance |
|---|---|---|
| Client omits scope, AS has no valid default | Authorization/token endpoint depending on grant | `invalid_scope` per RFC 6749 |
| Client requests a non-existent or unpermitted scope | AS | `invalid_scope` or deny per specific policy |
| Client fails authentication at token endpoint | AS | `invalid_client` or appropriate OAuth error |
| Client sends invalid token to API | RS | `401 Unauthorized` and `invalid_token` when appropriate |
| Token is active yet lacks `orders:write` to edit order | RS | `403 Forbidden` with `insufficient_scope` when appropriate |
| Token has sufficient scope but lacks permission on specific order | RS | `403`/`404` per business policy |
| RS cannot introspect due to AS timeout/5xx | RS | Fail closed; may return `503`, do not mislabel as `invalid_token` |

Example RS insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Type: application/json

{"error": "insufficient_scope"}
```

**Do not arbitrarily substitute the token endpoint's `invalid_scope` for the Resource Server's `insufficient_scope`.** The two errors arise at two different stages and explain two different situations.

### Can an invalid scope be narrowed instead of rejected?

OAuth allows the AS to grant a narrower set of permissions than requested per policy and notify the actual range; however, when the requested range cannot be validly processed, the AS returns `invalid_scope`. An implementation must publish its **exact** behavior rather than silently granting broader permissions or ones wholly unrelated to the client's intent.

In particular, the AS **must never use a `scope` error as an excuse to inject sensitive scopes**.

## 15. Policy structure and pseudocode for selecting default scopes

Below is a reference model. It assumes the AS **requires a valid default when the request omits scope**, rather than issuing no-scope tokens in this branch.

```text
resolve_requested_scopes(request, client, grant_type, resource, tenant):
    if request.scope_parameter_is_present:
        if request.scope_is_empty_or_malformed:
            reject(invalid_scope)
        candidate = parse_exact_scope_set(request.scope)
    else:
        default_entry = policy.lookup_default(
            client_id=client.id,
            grant_type=grant_type,
            trusted_resource=resource,
            trusted_tenant=tenant
        )

        if default_entry is missing or default_entry has no scopes:
            reject(invalid_scope)

        candidate = default_entry.scopes

    if candidate is not subset_of client.allowed_scopes:
        reject(invalid_scope)

    if candidate is not subset_of resource.supported_scopes:
        reject(invalid_scope)

    granted = evaluate_authorization_policy(
        client, resource_owner_or_service_principal,
        tenant, resource, candidate
    )

    if authorization_required_and_not_granted(granted):
        reject(authorization_denied_or_invalid_scope_as_applicable)

    if granted is empty and policy_disallows_empty_scope:
        reject(invalid_scope)

    return granted
```

**This is not a mandatory RFC algorithm**, only an illustrative safe design option. Real contracts must specify scope reduction, client permissions, consent, tenant, and APIs accepting no-scope tokens.

**Specifically for the refresh token grant:** do not use the default-resolution function above to escalate permissions. Use the **original grant's granted scopes** as the ceiling, allowing only an equal or narrower set.

### RS pseudocode when verifying opaque tokens

```text
authorize_order_update(request, order_id):
    token = require_valid_bearer_header(request)

    info = get_valid_cached_introspection(token, trusted_context)
    if info missing:
        info = call_trusted_introspection_endpoint(token)

    if info is unavailable or protocol_invalid:
        return SERVICE_DEPENDENCY_ERROR_WITHOUT_PROTECTED_DATA

    if info.active is not boolean true:
        return DENY_INVALID_TOKEN

    require_trusted_issuer_and_tenant(info)
    require_expected_audience(info, "https://api.example.com/orders")
    require_valid_time_constraints(info)

    scopes = parse_exact_scope_set(info.scope)
    if "orders:write" not in scopes:
        return DENY_INSUFFICIENT_SCOPE

    principal = resolve_trusted_principal(info)
    if not principal_can_update_order(principal, order_id):
        return DENY_RESOURCE_POLICY

    return PERFORM_AUTHORIZED_UPDATE
```

The RS **does not need to know whether the client omitted `scope`** in the original OAuth request. Decisions at the RS are based on **scopes actually granted to the current token** alongside other security conditions.

## 16. Fault tolerance and monitoring of default policies

A default scope policy can introduce an **operational dependency**: if the policy store or permission system fails, the AS may be unable to determine a valid default. The safe approach is **never selecting a broader default just to keep token issuance rates up**.

### When default policy cannot be read

| Situation | Safe action |
|---|---|
| AS has no default defined for client/grant/resource | Return `invalid_scope` if client omits scope |
| Policy service times out, current default unknown | Do not auto-grant broad scope; handle service/config error appropriately |
| Default includes scope not in client's allowed scopes | Block issuance, alert on configuration |
| Default points to another audience/resource | Block or require exact resource; never merge permissions automatically |
| A tenant's default exceeds tenant permissions | Do not issue with over-privileged scopes; fix policy |
| Client tries sending `scope=*` when `*` is not AS-defined/allowed | Reject with `invalid_scope` |
| RS receives active token whose metadata lacks required scope | Deny endpoint requiring scope; check introspection contract |

**Distinguish configuration errors from ungranted-scope results.** For example, a policy database timeout is a dependency failure; it does not prove the client has only empty scope or defaults to `admin:write`.

### Useful metrics

- **`oauth_scope_omitted_total`**: number of OAuth requests omitting `scope`.
- **`oauth_default_scope_applied_total`**: number of times the AS applied configured defaults.
- **`oauth_invalid_scope_total`**: number of requests rejected with `invalid_scope`.
- **`oauth_granted_scopes_distribution`**: distribution of granted scope groups, avoiding high-cardinality labels.
- **`oauth_sensitive_scope_granted_total`**: alert on unexpected grants of sensitive scopes.
- **`oauth_scope_policy_version`**: active configuration version at issuance.
- **`resource_server_insufficient_scope_total`**: number of API requests rejected for insufficient scope.
- **`introspection_scope_missing_total`**: active responses missing scope metadata required by the RS.
- **`introspection_cache_hit_ratio`**, **`revocation_detection_delay`**: track cache effectiveness and impact.

Logs should contain **request ID, client ID if allowed, resource, policy version, and issuance outcome**, while never logging raw access tokens, refresh tokens, client secrets, or unnecessary personal info.

## 17. End-to-end testing for default scopes

Tests checking only that the token endpoint returns HTTP 200 are **insufficient**. Verify actual scopes in tokens/introspection and how the RS handles them.

| # | Scenario | Expected outcome |
|---:|---|---|
| 1 | Client omits `scope`, valid default `orders:read` exists | AS can issue token with granted scope `orders:read` after permission checks |
| 2 | Client omits `scope`, AS has no default | Reject `invalid_scope` per policy |
| 3 | Client sends empty `scope=`, policy rejects empty | Reject `invalid_scope`; never grant all permissions |
| 4 | Client requests `orders:read` explicitly, permitted | AS evaluates and grants corresponding permission |
| 5 | Client requests `orders:write` while only `orders:read` is allowed | AS does not grant beyond policy; returns standard error or narrowed scope |
| 6 | Default includes scope outside allowed_scopes | AS does not issue token with that scope |
| 7 | Orders API default used at Billing API | Does not grant/accept for wrong resource/audience |
| 8 | Client credentials omits scope and has service default | AS applies exact client/service principal permissions, does not assign a user |
| 9 | Client credentials omits scope with no default | Reject `invalid_scope` |
| 10 | Authorization code flow omits scope | Default is bound to grant/code; no scopes added during code exchange |
| 11 | Authorization code grant has PKCE and default scope | Still verifies PKCE, redirect URI, client, state/transaction |
| 12 | Refresh token omits `scope` after default increases | Does not increase scope beyond original grant |
| 13 | Refresh token requests subset of original scope | Grants only permissions within originally granted set |
| 14 | Refresh token requests scope never granted | Does not grant extra permission |
| 15 | Default decreases from read+write to read | Old token does not auto-lose permission without revocation/update mechanism |
| 16 | Token active, scope `orders:read` used for GET orders | RS proceeds to check order permissions |
| 17 | Token active, scope `orders:read` used for PATCH orders | RS denies for missing `orders:write` |
| 18 | Introspection active but missing required `scope` | RS does not fill in default to allow access |
| 19 | Token has `orders:read-all`, endpoint requires `orders:read` | No substring matching unless hierarchy is explicitly defined |
| 20 | Token active, valid scope, wrong audience | RS denies |
| 21 | Token active, valid aud/scope, resource belongs to another tenant | RS denies per ACL/tenant |
| 22 | AS revokes token, RS has positive cache | Measure detection delay; do not assume instant revocation |
| 23 | RS cache TTL expired and AS times out | Fail closed, do not use expired metadata |
| 24 | AS policy store times out when default is needed | Do not issue token with broad permissions; handle dependency error |
| 25 | Two tenants have different default configs | Do not mix default scopes across tenants |
| 26 | One client has multiple resources/audiences | Default does not grant permissions for the wrong API |
| 27 | Client sends `scope=*` when wildcard is undefined | Do not treat `*` as global permission |
| 28 | AS grants scope differing from requested, client receives response | Token response reports actual scope per RFC 6749 rules |
| 29 | RS introspection cache shared across two issuers/client callers | Do not reuse metadata in the wrong context |
| 30 | Leaked token has small read default scope | RS still verifies token and protects bearer; small default only bounds blast radius |

### An illustrative integration test

```text
Given:
  AS default for orders-web + Orders API is {"orders:read"}
  client allowed scopes are {"orders:read", "orders:write"}
  PATCH /orders/{id} requires "orders:write"

When:
  orders-web performs authorization code grant without scope
  and receives an opaque access token
  and calls PATCH /orders/42 with that token

Then:
  token metadata reflects granted scope "orders:read"
  resource server rejects PATCH for insufficient scope
  resource server does not modify order 42
  no raw bearer token appears in logs
```

Tests should assert **no side effects** when permissions are missing, not just check the final HTTP code.

## 18. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “No `scope` means full permissions.” | AS applies a defined default or returns `invalid_scope`; never grants all |
| “Default scope is the same as allowed scopes.” | Allowed scopes are what can be requested; default is usually a smaller contextual set |
| “One fixed default fits every client and API.” | Defaults should be tied to client, grant, resource, tenant, and policy |
| “Default scope is a standard mandatory field inside tokens.” | Defaulting is an issuance policy; tokens carry **granted scopes** per contract |
| “A request with empty `scope=` is definitely identical to omitting `scope`.” | Distinguish absent/empty and handle per contract/parser |
| “Default scope replaces user consent.” | Defaulting only chooses candidate/granted scopes; authorization must still occur properly |
| “The current scope in AS config is every old token's permission.” | Old tokens hold metadata/permissions from issuance time, absent separate update/revocation policies |
| “Refresh token omitting scope uses the new default.” | Under RFC 6749 Section 6, omitting scope on refresh means the original grant's range |
| “`active:true` proves the API has sufficient scope.” | RFC 7662 responses may omit `scope`; the RS must have actual evidence |
| “Having `orders:read` means viewing all orders.” | Must still verify tenant, ownership, ACLs, and business rules |
| “Scope and audience are the same thing.” | Scope is permission; audience is the token's recipient resource |
| “Opaque tokens can't be read so scopes can't be verified.” | RS can obtain granted scopes via trusted introspection |
| “Lowering default to read immediately revokes old write tokens.” | Token revocation/updates and cache handling are needed separately |
| “JWT has scope in payload so verification isn't needed.” | JWT claims are trustworthy only after signature and policy verification |
| “If AS fails, RS just uses defaults to authorize.” | Defaults are issuance rules, not evidence about the current token |

## 19. Implementation checklist

- [ ] Defined and published **default scope** policies per client/grant/resource, or explicitly return `invalid_scope` when omitted.
- [ ] Requests with omitted `scope` are distinguished from empty `scope=` and syntactically invalid `scope`.
- [ ] Defaults exclude sensitive write/delete/admin permissions unless explicitly authorized by policy.
- [ ] Defaults are always bounded by client allowed scopes, resource owner/service principal permissions, and resource supported scopes.
- [ ] Allowed scopes are never copied wholesale as default purely for convenience.
- [ ] Authorization code grant determines scopes during authorization; token exchange never adds scopes to the code.
- [ ] Client credentials applies defaults matching the service principal and audience.
- [ ] Refresh token grant never auto-adds scopes when AS defaults change; equal to or narrower than original range per RFC.
- [ ] Issued tokens store/publish granted scopes per contract, never confused with current defaults.
- [ ] Resource Server verifies verified scopes, audience, issuer/tenant, lifetime, and business permissions.
- [ ] RS never uses AS defaults to backfill missing scopes in introspection responses.
- [ ] Substring search is never used to match scopes; any scope hierarchy must be explicitly specified.
- [ ] Introspection cache has bounded TTL, never exceeding `exp` or crossing issuer/audience boundaries.
- [ ] Default changes are reviewed/rolled out like security policy changes, with versioning, auditing, and regression tests.
- [ ] Old token revocation is handled separately when permissions must terminate immediately; measure RS detection delay.
- [ ] AS/policy store failures never result in issuing broader tokens or authorizing RS requests without verification.
- [ ] End-to-end tests cover absent/empty/invalid/changed/refresh/multi-resource scopes and denied side effects.

## 20. Self-check questions

**Question 1.** A client omits `scope`. Does OAuth 2.0 require the system to grant `read` as the default scope?

**Answer:** No. RFC 6749 does not define global default scope names. The AS must use a predefined default or reject the request with `invalid_scope`.

**Question 2.** A client has `allowed_scopes = [orders:read, orders:write]` while its default is only `orders:read`. If the client omits `scope`, does it get `orders:write`?

**Answer:** Not automatically. Allowed scopes are what may be requested; the AS can grant the default `orders:read` after checking policy and authorization.

**Question 3.** The AS returns introspection `{"active":true}` with no `scope`. The RS requires `orders:read`. Can the client's default be substituted to allow access?

**Answer:** No. The RS must rely on verified granted scopes for the specific token or equivalent trusted-contract proof; current default configuration does not prove the token's permissions.

**Question 4.** Default scope increases after the AS already issued a token to a user. Do the old token's permissions increase automatically?

**Answer:** Not in common token-issuance models. Permissions rely on actual metadata/grants and token-update policies; changing defaults primarily affects subsequent token issuances.

**Question 5.** A refresh token was issued for a grant with only `orders:read`. The AS later changes default to `orders:read orders:write`. The client refreshes without sending scope. Does the new token get `orders:write`?

**Answer:** It must not expand from the new default. RFC 6749 Section 6 treats omitted scope on refresh as the originally granted scope; permissions must not exceed that grant.

**Question 6.** A token has `orders:read`, Orders API audience, `active:true`. A user tries to read another tenant's order. Outcome?

**Answer:** The RS must deny due to lacking permissions on the resource/tenant. Valid scope is only one authorization condition.

**Question 7.** The AS has no default for client credentials grant and the client omits `scope`. What should the AS do?

**Answer:** Under RFC 6749, if no valid default exists, the AS rejects with `invalid_scope`; never issue a token with all allowed scopes.

**Question 8.** To lower latency, an RS wants to share the same introspection cache result across Orders and Billing APIs. Is this safe?

**Answer:** Not by default. Caching must account for issuer, RS/caller, audience, and metadata-disclosure permissions; each API checks its own scope and audience.

**Question 9.** The AS encounters a policy store failure and does not know the current default. Should `*` be used temporarily so token issuance does not halt?

**Answer:** No. Missing policy evidence must never turn into broader permission grants. Handle the dependency error appropriately or refuse issuance.

## Key takeaway

**Default scope is a policy defined by the Authorization Server when a client omits scope in requests where omitting this parameter is permitted.** RFC 6749 requires the AS to **use a predefined default or return `invalid_scope`**. Defaults must be restricted by client, grant, resource, tenant, and least privilege; **they are never synonymous with allowed scopes, wildcards, or system-wide privileges**.

In **opaque access token** architectures, the RS does not infer scopes from the token string or current default configuration; it verifies the **specific token's granted scope** via trusted introspection, then checks audience, issuer, lifetime, and business permissions. Changing defaults does not automatically revoke or elevate already-issued tokens; refresh tokens must not expand old grants. Caching, revocation, and AS/policy-store outages must be designed to **never grant permissions when verification evidence is missing**.

**References:** [RFC 6749 Section 3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3); [RFC 6749 Section 6 — Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
