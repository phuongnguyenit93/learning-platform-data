# The client_id Field

> **Chapter:** Introspection response  
> **Topic:** The `client_id` field  
> **Scope:** OAuth 2.0, opaque access tokens, and introspection responses per RFC 7662.  
> **Goal:** Understand accurately what `client_id` describes, when it may be absent, how a Resource Server uses it to apply policies, and how to avoid confusing a client identifier with user identity or access permissions.

## 1. What question does `client_id` answer?

In OAuth 2.0, the **Authorization Server (AS)** issues an access token to a **client** after processing a valid grant. The **Resource Server (RS)** receives the token to protect an API. With an **opaque access token**, the token string is usually just an opaque handle; the RS needs to ask the AS via **Token Introspection** to learn its status and metadata.

[RFC 7662, section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) defines:

- `client_id` is an **OPTIONAL field**;
- value type is **string**;
- meaning is the **identifier for the OAuth 2.0 client that requested the token being introspected**.

For example, web app `storefront-web` requests an access token to read orders for user `customer-42`. When the Orders API introspects the token, the AS may return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

We can read the response as independent statements:

- `active: true`: the AS determines the token is currently active under its policy.
- `client_id: "storefront-web"`: the OAuth client that **requested this token** is `storefront-web`.
- `sub: "customer-42"`: the subject of the token is represented by the AS with identifier `customer-42`.
- `aud`: the token is intended for the **Orders API**.
- `scope`: the token was granted the `orders:read` permission.
- `exp`: the time when the token expires.

**`client_id` does not mean "user", "Resource Server receiving the token", or "permissions of the token".** It is provenance information about **the client that was issued the token**. The RS can use that information to apply additional policies, but must never let a request pass simply because a `client_id` looks familiar.

## 2. Why is this field important for opaque tokens?

If an access token is a random string, e.g., `r8Np...2Qw`, the characters in the string do not reveal which application requested it. The AS can associate the token with an issuance record:

```text
Token state ở Authorization Server:
  token_lookup    = HMAC-SHA256(raw_token)
  client_id       = storefront-web
  subject_id      = customer-42
  audience        = https://api.example.com/orders
  scope           = orders:read
  expires_at      = 2030-01-01T11:00:00Z
  revoked_at      = null
```

Only when the RS calls introspection does the AS return metadata appropriate to the RS's query permissions. The `client_id` result helps the RS know in which client context the token was issued without having to understand the secret format of the handle.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client: storefront-web
    participant AS as Authorization Server
    participant S as Token State Store
    participant RS as Resource Server: Orders API
    C->>AS: Xin token với grant hợp lệ
    AS->>S: Lưu token + client_id + scope + aud + exp
    AS-->>C: opaque access_token
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>S: Tra cứu trạng thái và metadata
    S-->>AS: Token active, client_id=storefront-web
    AS-->>RS: active=true, client_id, scope, aud, exp
    RS->>RS: Kiểm token và chính sách dành cho client
    RS->>RS: Kiểm quyền trên đơn hàng 123
    RS-->>C: Cho phép hoặc từ chối
```

In the diagram, the AS may store data using a relational database, key-value store, or another mechanism. RFC 7662 **does not prescribe a storage schema** or require every opaque token to correspond to a database row.

## 3. Which client does `client_id` belong to in the introspection flow?

There are at least three easily confused identifiers:

| Identifier | Example | Role |
| --- | --- | --- |
| **Client that requested the access token** | `storefront-web` | Reflected in `client_id` of token metadata |
| **Resource Server using the token** | `orders-api` | Party receiving the Bearer token from the client; must check matching audience |
| **Client/service allowed to call introspection** | `orders-api-introspection` | RS's credentials when authenticating to the introspection endpoint |

Example introspection request:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-orders-api>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

The AS authenticates **Orders API** using the RS's credentials, then looks up the token to return `client_id: "storefront-web"`. The two client IDs can be different registrations in the AS, serving separate purposes.

**Do not confuse the token's `client_id` with the identity of the caller invoking introspection.** If the RS sends a token requested by `mobile-app`, the response may carry `client_id: "mobile-app"` even while Orders API still uses credential `orders-api-introspection` to query the AS.

From a security standpoint, the RS needs to verify **the source of the response** using a TLS channel, configured AS address, and appropriate credentials. The `client_id` field can only be used as a trusted fact **after** the introspection response has been verified.

## 4. `client_id` differs from `sub`, `username`, `aud`, `iss`, and `scope`

The fields in the response serve distinct purposes:

| Field | Question it answers | Example | Must not infer |
| --- | --- | --- | --- |
| `client_id` | **Which client requested the token?** | `storefront-web` | Does not mean the user, does not by itself prove permissions |
| `sub` | **Which subject does the token represent?** | `customer-42` | Not always an end user |
| `username` | Human-readable username if provided by AS | `linh.nguyen` | Should not be used as an immutable authorization key |
| `aud` | **Which resource is the token intended for?** | `https://api.example.com/orders` | Not the ID of the client that requested the token |
| `iss` | **Which issuer issued the token?** | `https://auth.example.com` | Not a client identifier |
| `scope` | **What permission scopes does the token have?** | `orders:read` | Does not guarantee permission on every object |
| `exp` | **When does the token expire?** | `1893495600` | Does not indicate early revocation status |
| `active` | **Does the AS consider the token active?** | `true` | Does not default to access across all APIs |

For example, the same user `customer-42` logs into web and mobile:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

and:

```json
{
  "active": true,
  "client_id": "storefront-mobile",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

Two tokens can represent the **same subject**, same scope, and same audience while being issued to **two different OAuth clients**. That is a completely valid situation: `client_id` distinguishes the application receiving the token, not the user.

Conversely, the same `client_id` can request tokens for **many users**, **many scopes**, and **many audiences**. Therefore, one must not hardcode `client_id` to a single account or treat every token from the same client as carrying equal permissions.

## 5. Two Common Grants Clarifying the Meaning of `client_id`

### 5.1. Authorization code: client differs from user

In the authorization code flow, the user interacts with the AS, while the web/mobile app is the **OAuth client** issued the token.

```text
Người dùng:      customer-42
OAuth client:    storefront-web
Resource Server: Orders API

Introspection (minh họa):
  active    = true
  client_id = storefront-web
  sub       = customer-42
  aud       = Orders API
  scope     = orders:read
```

If the RS must verify who owns an order, it uses the **principal confirmed by the AS** and appropriate business data, such as `sub` and tenant. Only use `client_id` to identify **the application** that requested the token, do not use `storefront-web` in place of the order owner.

### 5.2. Client credentials: token represents a workload

In the client credentials flow, the application or service itself receives access, usually with no end user interacting:

```json
{
  "active": true,
  "client_id": "inventory-sync-worker",
  "scope": "inventory:update",
  "aud": ["https://api.example.com/inventory"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

In this example, `client_id` can be an important piece of information to identify the **workload**. Do not synthesize `sub = client_id` if the AS does not define or return `sub`; RS policy must have a way to determine the service principal based on trusted metadata and deployment contract.

A service token with `client_id: "inventory-sync-worker"` **has no default permission** on every inventory endpoint. It must still have the right audience, scope `inventory:update`, not be expired, and pass additional policies such as tenant or access source limits.

### 5.3. Token exchange and delegation chains

In systems using token exchange (e.g., [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)), an intermediate API may request another token to call a downstream service. One should not deduce from a single `client_id` the entire **act-on-behalf-of chain** for the user.

The AS must clearly specify which client is recorded in the metadata **of the new token**, who the subject is, and what actor/delegation data is provided if needed. If a system needs to distinguish "current calling client", "original user", and "service acting on behalf", use an explicit token exchange/actor contract rather than overloading concepts onto `client_id` implicitly.

## 6. `client_id` Is a Public Identifier, Not a Password

Per [RFC 6749, section 2.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.2), `client_id` **is not a secret**. Knowing `client_id` does not by itself prove who the client is or that it authenticated successfully.

Distinguish the concepts:

- **`client_id`:** identifier of a client registered with the AS. Can appear in configuration or OAuth flows.
- **Client authentication:** the process by which the AS verifies the client when needed, e.g., using client secret, mTLS, or private-key JWT per policy; public clients typically cannot keep a secret securely like confidential clients.
- **Access token:** credential issued to the client and verified by the RS before use.
- **`client_id` in introspection:** metadata provided by the AS about the token under inspection, **not proof that the client is directly sending this request**.

For example, if an attacker steals `storefront-web`'s bearer token, the AS may still return `client_id: "storefront-web"` when the token is used illegitimately. This field describes the issuance source of the token, **not proof that the presenter of the bearer token is the original application**.

To restrict the use of stolen tokens, systems can use sender-constrained tokens such as **mTLS certificate-bound access tokens** or **DPoP**. In those cases, the RS must verify the certificate/proof per specification; `client_id` alone does not replace proof of key possession.

## 7. Is `client_id` a Required Field in RFC 7662?

**No.** RFC 7662 specifies that `active` is **required**, while `client_id` is **optional**. Therefore, the following response is still valid with respect to required fields:

```json
{
  "active": true
}
```

That does not mean the RS always has enough facts to grant access. If an API requires checking audience, scope, expiry, or only allows a specific set of clients, the system needs a **stricter introspection contract** than the RFC minimum.

Three situations to distinguish:

| Situation | Status per RFC 7662 | How RS should handle |
| --- | --- | --- |
| `active: true` and `client_id` is a valid string | Metadata provided | Can use `client_id` in policy after other verification steps |
| `active: true` but no `client_id` | Not automatically an RFC violation | If RS policy **requires** `client_id`, fail closed and report missing contract field; if not needed, do not force dependency |
| `active: true`, `client_id: 123` or `client_id: null` | Invalid string type for the field when present | Do not coerce types or guess client; reject per contract and log integration error |

A system can proactively require the AS to always return `client_id` for access tokens it issues. However, that is an **implementation agreement between AS and RS**, not a general obligation of RFC 7662.

### Token `active: false`

Per RFC 7662, the response for an inactive token is:

```json
{"active": false}
```

The AS should not return extra information about inactive tokens. Therefore, **do not expect `client_id` when `active: false`**; do not re-query to guess which client the token belonged to. The RS typically returns `401 invalid_token` to the API caller once the inactive state is verified.

If the introspection endpoint returns HTTP `401` because the **RS's credentials** are wrong, that is an authentication error of the introspecting party, distinct from `active: false` of the client token. Do not parse an upstream error body as valid token metadata.

## 8. When Should a Resource Server Check `client_id`?

A Resource Server typically needs `active`, `aud`, `scope`, `exp` to validate a token. Checking `client_id` is **an additional condition** when there is a client-specific policy.

For example, the Orders API specifies:

- Tokens for reading orders are only accepted if the OAuth client is on the approved list.
- The allowed client set comprises `storefront-web` and `storefront-mobile`.
- A client `third-party-reporting` may only call reporting APIs, not order management endpoints.

After verifying the introspection result from the AS, the RS can apply:

```text
allowed =
  active == true
  AND issuer == trusted_issuer
  AND expected_audience IN audiences
  AND token_not_expired
  AND required_scope IN scopes
  AND client_id IN allowed_clients_for_this_endpoint
  AND principal_can_access_requested_resource
```

The `client_id` condition here only restricts **which clients are allowed to use the endpoint**. It does not allow skipping scope, audience, revocation state, or permissions on individual orders.

### Policy examples

| Request | `client_id` from introspection | Other conditions | Decision |
| --- | --- | --- | --- |
| `GET /orders/123` | `storefront-web` | Active, right `aud`, has `orders:read`, right owner | May allow |
| `GET /orders/123` | `unknown-partner` | Token active and right scope, but endpoint only accepts approved clients | Deny per client policy |
| `GET /orders/123` | `storefront-web` | Token intended for Payments API | Deny due to wrong audience, regardless of client being on allowlist |
| `POST /orders` | `storefront-mobile` | Token only has `orders:read` | Deny due to missing `orders:write` |
| `GET /orders/999` | `storefront-web` | Order belongs to another user/tenant | Deny per business authorization |

**Warning on client policies:** if the AS can issue tokens to weakly authenticated clients (public clients), a `client_id` identifies **the client registration**, not proof that every request comes from an unmodified official application binary. Sensitive APIs should consider requiring appropriate grants, scopes, sender constraints, or other security signals beyond a `client_id` allowlist.

## 9. Algorithm for Checking `client_id` in a Resource Server

A safe implementation **checks token status and required metadata first**, and only then evaluates client-specific policy. The example below illustrates a pure function for the Orders API; `introspection` is assumed to be retrieved over HTTPS from a trusted AS, with RS authentication and schema validation.

```javascript
const TRUSTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";
const ALLOWED_CLIENTS = new Set(["storefront-web", "storefront-mobile"]);

function assessOrdersReadToken(introspection, nowUnixSeconds) {
  // Phản hồi đã được adapter introspection xác minh nguồn và parse JSON.
  if (introspection?.active !== true) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  const audiences = Array.isArray(introspection.aud)
    ? introspection.aud
    : [introspection.aud];

  // Đây là hợp đồng cụ thể của Orders API; các claim này là
  // OPTIONAL theo RFC 7662 nhưng bắt buộc trong triển khai này.
  if (
    introspection.iss !== TRUSTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isSafeInteger(introspection.exp) ||
    introspection.exp <= nowUnixSeconds
  ) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  if (typeof introspection.scope !== "string") {
    // AS không cung cấp trường đã được yêu cầu trong hợp đồng.
    return { allow: false, status: 503, code: "introspection_contract_error" };
  }
  const scopes = new Set(introspection.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allow: false, status: 403, code: "insufficient_scope" };
  }

  if (
    typeof introspection.client_id !== "string" ||
    introspection.client_id.length === 0
  ) {
    // Không gán mặc định hoặc suy client_id từ header do client gửi.
    return { allow: false, status: 503, code: "introspection_contract_error" };
  }

  if (!ALLOWED_CLIENTS.has(introspection.client_id)) {
    return { allow: false, status: 403, code: "client_not_authorized" };
  }

  // Mới xác nhận token và chính sách client.
  // Handler vẫn phải kiểm principal, tenant, owner và quyền đối tượng.
  return {
    allow: true,
    clientId: introspection.client_id,
    subject: introspection.sub ?? null
  };
}
```

**Limitations of the example:**

1. `active: false` is a verified result that the token is inactive. Network errors, HTTP `5xx`, introspection endpoint `401`, or invalid JSON must be caught **in the adapter**, not passed in as `active: false`.
2. If the token is bound with DPoP/mTLS, the proof or certificate must be verified on the current request; the example does not show that step.
3. `scope`, `aud`, `iss`, `exp`, and `client_id` are treated as **required by the Orders API's own contract**. Do not project this requirement onto every RFC 7662 response.
4. The `sub` field may be missing or describe a workload, especially in grants without an end user. The handler must know the appropriate principal type for the business logic.
5. Code `403 client_not_authorized` is just an illustrative internal API choice for **client disallowed by policy**. Depending on security policy, a less detailed public message may be needed to avoid disclosing the allowlist.

### Do not take `client_id` from client headers

Wrong example:

```javascript
// SAI: ai gọi API cũng có thể tự gửi header này.
const clientId = req.headers["x-oauth-client-id"];
if (clientId === "storefront-web") allowRequest();
```

Right-direction example:

```javascript
// ĐÚNG HƯỚNG: clientId được rút từ phản hồi introspection
// đã xác thực nguồn, sau đó vẫn kiểm đủ điều kiện khác.
const clientId = verifiedIntrospection.client_id;
```

The gateway must also strip identity headers sent externally by the client before attaching trusted metadata for the backend. The gateway–backend path must be protected and the backend must know the exact allowed header source.

## 10. If `client_id` Is Missing or Does Not Match Policy

Do not lump every situation into "invalid token" merely because `client_id` is missing. The cause and appropriate outcome depend on the AS–RS contract:

| Situation | Nature | Handling |
| --- | --- | --- |
| `active: false` | Token inactive per AS | RS denies, typically `401 invalid_token` |
| `active: true`, missing `client_id`, but RS **does not need** this field | Response valid per RFC 7662 in this respect | Can proceed to other verification steps |
| `active: true`, missing `client_id`, RS **strictly requires** it | Missing fact per deployment contract | Fail closed; log AS–RS contract error, typically return `503` or appropriate integration error |
| `active: true`, `client_id` wrong type | Invalid schema for optional field when provided | Do not coerce; reject and report integration error |
| `active: true`, `client_id` is a valid string but not in endpoint allowlist | Token sourced from a client **not accepted by this policy** | Deny authorization, typically `403` with minimal public detail |
| Introspection returns HTTP `401` due to wrong RS credentials | Authentication error of **introspection caller** | Fail closed, handle operational error; do not infer client token is invalid |
| AS timeout or expired cache | RS lacks sufficient verification proof | Fail closed, only use still-valid cache if policy permits |

A `client_id` that is valid in **data type** does not guarantee it was granted the proper scope or API access permission. Conversely, a client ID absent from an allowlist does not mean the token was forged: it can be a valid token **restricted by the RS's own policy**.

### Why not "fallback" to `sub`?

If `client_id` is missing and code automatically uses `sub` as `client_id`, the system could accidentally confuse a user with a client. That creates an authorization flaw: a user sharing the same identifier string as a privileged client could be assigned wrong permissions. When the contract requires `client_id`, **missing this field must be treated as missing required data**, not guessed from another claim.

## 11. Matching Client ID Properly

`client_id` is an **opaque string defined by the AS**. Speculative matching rules should not be applied without a corresponding contract.

- Match the **entire value**, do not use `startsWith("trusted-")` or overly broad regexes to grant access.
- Do not arbitrarily lowercase, trim characters, split on hyphens, or normalize. `storefront-web` and `StoreFront-Web` may be two different IDs according to the AS.
- Do not infer issuer from client ID: multiple AS instances may register clients with the same `client_id` string.
- When integrating multiple issuers, the client identifier used for policy usually needs to be bound to the **issuer**: the pair `(iss, client_id)`, where `iss` is verified against trust configuration.
- In multi-tenant systems, the fact that one client serves multiple tenants does not mean `client_id` identifies the tenant. Separate tenant metadata and policy are needed.
- If the AS uses dynamic client ID issuance or registration rotation, manage allowlists and configuration changes in a controlled manner.

Example with two AS instances:

```text
Issuer A: https://auth-eu.example.com
client_id: storefront-web

Issuer B: https://auth-ap.example.com
client_id: storefront-web
```

Two identical `client_id` strings **do not mean the same registration or the same permission level**. The RS must verify the AS source and apply the appropriate policy **per issuer**.

### Avoid inferring permissions from the name

`client_id: "admin-dashboard"` can be an arbitrary name chosen or assigned during client registration. It does not grant `admin` privileges. Permissions must be based on the grant approved by the AS, scope/audience, and RS policy, not on whether the string contains `admin` or `internal`.

## 12. `client_id` in Caching and Token Revocation

If the RS caches introspection results, `client_id` can be stored alongside other metadata to reduce round trips to the AS. However, distinguish:

- **The `client_id` value of an issued token** is usually unchanging provenance information.
- **Whether the token is still active** can change when the AS revokes the token, invalidates the grant, or enforces client policy.
- **Whether the client is still permitted at this endpoint** can also change per RS allowlist or policy.

Example:

```text
10:00:00  RS introspect token -> active=true, client_id=storefront-web.
          Cache kết quả trong 30 giây.
10:00:05  AS thu hồi token hoặc khóa client theo chính sách.
10:00:10  RS vẫn có thể dùng bản cache active=true.
10:00:30  Cache hết hạn, RS introspect lại -> active=false (nếu AS đã áp dụng).
```

Do not assume "disabling a client at the AS immediately causes all of its tokens to be rejected". This depends on the AS's revocation policy and propagation time to the RS. If the RS maintains its own allowlist and just removed a client from it, the RS must ensure **current policy is checked** rather than blindly trusting a cached allowlist decision.

When calculating introspection cache TTL with `exp`, the RS can use the cap:

```text
ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Do not cache `active: true` status beyond token expiration; check `exp` on every request. Cache keys should protect the raw token (e.g., HMAC of the token), distinguish issuer and RS context if different callers receive different metadata. Never store access tokens or introspection credentials in logs or metrics.

### Instantaneous client policies

Some systems require immediately blocking a disabled client. In that case, relying solely on cached `client_id` is insufficient. One of these mechanisms must be designed:

1. Fresh introspection or reliable invalidation when a client is disabled.
2. Checking client status in an independent policy layer at the RS with sufficient freshness as required.
3. Reducing cache TTL and accepting a measured delay window, if risk appetite permits.

Any solution must also handle when the AS or client state store is unavailable: **do not infer an "allowed" state when lacking required evidence**.

## 13. Authorization, Data Security, and Privacy

Even though `client_id` is usually a public identifier in OAuth, metadata from introspection can still provide information about applications, users, and access patterns. The introspection endpoint needs protection:

- Authenticate and authorize RS instances permitted to introspect.
- Only share `client_id` and other metadata when the caller genuinely needs and is authorized to know it.
- For inactive tokens or callers not permitted to know token status, return `active: false` per RFC 7662 without revealing token metadata.
- Do not write raw bearer tokens, client secrets, introspection bodies, or session cookies to logs.
- Rate-limit and monitor for token/metadata scanning behavior.
- Configure the introspection URL from a trusted source, use HTTPS and verify certificates; do not take the endpoint from the token or client input.

**`client_id` is not an authentication secret**, yet it can still be sensitive operational data in some contexts (internal system names, tenants, or integration structure). Public APIs should not return the entire introspection response to the client just to report `403`.

Example of a data-minimized denial log:

```json
{
  "event": "access_denied",
  "request_id": "req-3f21",
  "resource_server": "orders-api",
  "reason": "client_policy_denied",
  "trusted_issuer": "auth-primary",
  "client_reference": "internal-client-reference",
  "status": 403
}
```

Use a safely normalized `client_reference` or internal identifier per logging policy; avoid printing the full token or introspection response content. For `active: false` events, the RS should not infer the token's `client_id` from the string or stale expired state.

## 14. The `client_id` Field and Common Design Mistakes

| Misconception / mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| "`client_id` is the user ID." | One client can represent many users | Use `sub` and appropriate principal/tenant policy |
| "`client_id` is the audience." | Audience identifies target RS, client ID identifies token requester | Check `aud` separately, do not compare `client_id` with API URL |
| "Client ID is a password." | OAuth specifies client ID is not a secret | Authenticate client via dedicated mechanism; do not trust caller-supplied headers |
| "Having a trusted `client_id` is enough to allow the request." | Token may be revoked, wrong scope/audience, expired | Check `active`, `iss`, `aud`, `exp`, scope, and business permissions |
| "Every introspection response must have `client_id`." | RFC 7662 specifies this field as OPTIONAL | Document AS–RS contract; fail closed if required facts are missing |
| "Public client `client_id` proves the genuine app is sending the request." | Bearer tokens can be stolen and replayed | Use sender binding when needed, verify proof/certificate |
| "Same Client ID at two ASs means the same client." | Client ID is scoped to an issuer/registration | Bind policy to trusted issuer |
| "If client ID is missing, use `sub` instead." | Mixes client and subject identifiers | Reject per contract; do not auto-assign values |
| "Disabling a client at AS auto-updates RS cache." | Cache may hold stale state | TTL, invalidation, and measure revocation latency |

## 15. Complete Design Example: Three Client Types Using Orders API

Suppose an enterprise has:

```text
Authorization Server:
  https://auth.example.com

Resource Server:
  https://api.example.com/orders

Clients:
  storefront-web
  storefront-mobile
  partner-reporting-service
```

The AS issues tokens to each client under different grants and permission scopes:

| Client | Common grant | Sample scope | Orders API policy |
| --- | --- | --- | --- |
| `storefront-web` | Authorization code + PKCE | `orders:read`, `orders:write` per grant | Read/write per scope and order owner permission |
| `storefront-mobile` | Authorization code + PKCE | `orders:read` | Read-only per scope and order owner permission |
| `partner-reporting-service` | Client credentials or other valid grant | `orders:report` | Only allowed to call partner statistics endpoints |

Scenarios:

**Scenario A — Web reading its own order**

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

The RS validates the token and then checks ownership of `/orders/123`. If the order belongs to `customer-42`, the request may be allowed.

**Scenario B — Partner trying to call individual order read endpoint**

```json
{
  "active": true,
  "client_id": "partner-reporting-service",
  "scope": "orders:report",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Even though the token is active, the RS rejects `GET /orders/123` due to missing `orders:read` and failing the endpoint's client policy. The system must not translate `orders:report` into `orders:read` just because the client's name relates to reporting.

**Scenario C — Mobile has right scope but is blocked by client policy**

The AS returns `client_id: "storefront-mobile"`, `scope: "orders:read"`, right `aud`. If a sensitive endpoint only permits `storefront-web`, the RS can still deny mobile according to the endpoint's allowlist. However, this rule must be **explicitly written in policy**, not inferred from the name `mobile`.

**Scenario D — No `client_id`**

If the Orders API requires `client_id` to enforce an allowlist, a response `{"active": true, "scope": "orders:read", ...}` missing that field must be rejected per the integration contract. If an endpoint has no policy depending on client ID, the RS may not require this field while still verifying all other conditions.

**Scenario E — Stolen web token**

An attacker presents a token issued to `storefront-web`. Introspection may still return the exact `client_id: "storefront-web"`, because this field describes **the client that was issued the token**, not proof of who holds the bearer token. Token protections, proper TTLs, revocation, and sender constraints are needed if the threat model requires them.

## 16. Integration Testing and Checklist

### Meaningful tests

| Test case | Expected result |
| --- | --- |
| `active: true`, `client_id` matches allowed client, all other conditions valid | Reaches business authorization check |
| `active: false` | RS rejects; does not read or guess `client_id` |
| `active: true`, missing `client_id`, endpoint strictly requires it | RS fails closed and logs contract error |
| `active: true`, `client_id: 123` or `null` | RS rejects per contract; does not coerce type |
| `client_id` in allowlist but wrong `aud` | RS rejects wrong-audience token |
| `client_id` in allowlist but missing scope | RS rejects with `insufficient_scope` if applicable |
| Valid `client_id` but resource belongs to another tenant | RS denies object-level permission |
| Two issuers both have `client_id: storefront-web` | RS applies policy per verified issuer |
| RS's introspection credentials wrong | Do not equate upstream HTTP `401` with client token invalid |
| AS timeout and cache expired | Fail closed; do not take `client_id` from client header |
| Token revoked while metadata still cached | Measure revocation latency, TTL, and invalidation |
| Client sends fake `X-OAuth-Client-Id: storefront-web` | Header ignored or stripped/overwritten by gateway |

### Implementation checklist

- [ ] Document which AS manages the `client_id` namespace and which issuers the RS trusts.
- [ ] Remember `client_id` is **OPTIONAL** in RFC 7662; specify clearly when an endpoint requires this field.
- [ ] When `client_id` is present, verify string type and use full-value matching, without prefix inference.
- [ ] Check `active`, audience, issuer, expiry, scope, and business permissions before granting access.
- [ ] Do not use `client_id` as proof that the bearer token presenter is the original application.
- [ ] Distinguish the identity of the client requesting the token from the credentials of the RS calling introspection.
- [ ] With multiple issuers, consider keying policy by `(iss, client_id)`.
- [ ] Never fallback `client_id` to `sub`, `username`, or client-supplied headers.
- [ ] Protect the introspection endpoint, cache, secrets, metadata, and logs under least privilege.
- [ ] Set cache TTL based on `exp` and revocation targets; fail closed when valid proof is no longer available.

## 17. Self-Check Questions

**1.** In an introspection response, which client does `client_id` describe?

**Answer:** The OAuth 2.0 client **that requested the token being inspected**, per RFC 7662. It is not necessarily the RS calling introspection or the `sub` subject.

**2.** Is `client_id` a required field in RFC 7662?

**Answer:** No, this field is OPTIONAL; `active` is the required field. The RS can require `client_id` by private contract if policy needs it.

**3.** If user `customer-42` logs into both web and mobile, does the same `sub` force `client_id` to be the same?

**Answer:** No. Two applications can have different client IDs while both being issued tokens on behalf of one subject.

**4.** Does a token with `client_id: "admin-dashboard"` already have admin privileges?

**Answer:** Not yet. Client name does not determine permissions. The RS must still verify validity, audience, scope, and operation policy.

**5.** An attacker possesses a stolen bearer token. Introspection returns the original app's `client_id`. Does that prove who is sending the request?

**Answer:** No. `client_id` states which client was issued the token, not proof of who is presenting it. Sender-constraining mechanisms are needed if replay protection is required.

**6.** The AS returns `client_id: 456` as a number. Can the RS convert it to the string `"456"` and continue?

**Answer:** It should not. When the field is returned per RFC 7662, it has type string. Type mismatches should be handled as schema/contract violations.

**7.** Orders API requires a client ID allowlist. AS returns `active: true` without `client_id`. What should be done?

**Answer:** Fail closed and log an AS–RS contract error; do not use `sub` or external headers as a replacement.

**8.** Two AS instances both return `client_id: "storefront-web"`. Is it the same client?

**Answer:** Cannot be inferred. Must verify the issuer and apply the namespace/policy belonging to that issuer.

**9.** A token is active and has an accepted `client_id`, but the audience is for another API. Can the request be allowed?

**Answer:** No. Audience must match the current Resource Server; `client_id` does not replace audience checking.

**10.** The AS revokes a token while the RS still caches a result with `client_id` and `active: true`. What affects when the RS rejects it?

**Answer:** TTL, expiry, invalidation, and state sync latency. `client_id` does not itself indicate whether revocation has been applied.

## 18. References

- [RFC 7662 — OAuth 2.0 Token Introspection, section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): definitions of `active`, `client_id`, `sub`, `aud`, `scope`, and metadata fields.
- [RFC 6749 — OAuth 2.0 Authorization Framework, section 2.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.2): meaning of client identifier and note that client ID is not a secret.
- [RFC 6749 — OAuth 2.0 Authorization Framework, sections 4.1 and 4.4](https://www.rfc-editor.org/rfc/rfc6749.html): examples of user-involved grants and client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): how tokens are presented and semantics of `invalid_token`, `insufficient_scope` errors.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): specifying target audience/resource independently of client ID.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): scenarios where tokens are exchanged/delegated across multiple actors.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): reference when access tokens are JWTs and claims are embedded in the token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): mechanisms for binding access tokens to the presenter.

> **Takeaway:** `client_id` in an introspection response is the **identifier of the OAuth client that requested the token**, and is an **optional** field in RFC 7662. It is useful for enforcing per-application policies, recording provenance, and distinguishing clients across OAuth flows. However, `client_id` **is not a user identity, not an audience, not an authentication credential, and does not prove access permission**. A Resource Server uses it only after verifying the response from the AS, while also checking `active`, scope, audience, expiration, and resource permissions.
