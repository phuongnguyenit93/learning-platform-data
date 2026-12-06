# Audience vs. Scope

## Lesson objectives

After completing the **“Audience vs. Scope”** lesson in the **Audience** chapter, you will be able to:

- Distinguish **audience** (which resource/API is allowed to accept the token) from **scope** (which actions the token is permitted to request), without conflating the two constraints.
- Explain why an **opaque access token** can be `active: true` yet still must be rejected by the **Resource Server (RS)** due to wrong audience or missing scope.
- Describe how the **Authorization Server (AS)** selects audience and scopes when issuing tokens; how Clients request resources per **RFC 8707** and how RSs receive metadata via **RFC 7662 Token Introspection**.
- Design an **API → audience → endpoint → scope → business permission** matrix following the principle of least privilege.
- Verify scope-tokens **exactly by name and case-sensitively**; recognize the risk of using API A's token at API B (*cross-resource token substitution*).
- Handle cases where **one token has multiple audiences**, gateway architectures, service-to-service calls, and tenant/object permission requirements.
- Distinguish **401 invalid_token**, **403 insufficient_scope**, and **503 when unverifiable**, while controlling caching, expiration, and permission revocation.

## 1. Both audience and scope are needed to protect APIs

Suppose there is a **shopping-web** application calling three APIs:

| Resource Server | Function | Example scopes |
|---|---|---|
| **orders-api** | Read, create, and cancel orders. | `orders:read`, `orders:create`, `orders:cancel` |
| **payments-api** | View payments and issue refunds. | `payments:read`, `payments:refund` |
| **inventory-api** | Query and adjust inventory stock. | `inventory:read`, `inventory:adjust` |

An application that only needs to view orders should not receive permissions to issue refunds or adjust stock. Likewise, a token issued for **orders-api** should not be accepted at **payments-api**, even if both APIs trust the same AS.

The two fields serve different roles:

- **Audience (intended recipient):** “**Which resource or service is this token intended for?**”
- **Scope (permission range):** “**For a matching resource, which operations may this token request?**”

Illustrative introspection response:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

The token above is considered active by the AS, intended for **orders-api**, with permission to read orders. It is **not permitted** for `POST /payments/refunds`, nor does it carry the `orders:cancel` permission to cancel an order.

**Audience does not replace scope, scope does not replace audience, and neither replaces authorization on individual data objects.**

### Four independent checks

An access decision can be modeled as follows:

~~~text
ALLOW(request) =
    token_is_trusted_and_active
    AND token_time_and_sender_constraints_are_valid
    AND token_audience_matches_receiving_resource_server
    AND token_scopes_satisfy_endpoint_policy
    AND principal_is_allowed_on_requested_resource
~~~

This is an illustrative policy expression, not a fixed algorithm in an RFC. For sensitive APIs, conditions for tenant, transaction, quotas, session, authentication level, or sender-constraint proof may also be needed.

## 2. What is audience?

**Audience** describes the **intended usage target** of an access token: the Resource Servers or resources to which the token is allowed to be presented. It helps the RS avoid accepting a token originally issued for another system.

Several ways to name audience identifiers under a system contract:

~~~text
orders-api
https://api.example.test/orders
https://resource.example.test/catalog
urn:example:resource:payments
~~~

There is no universal rule that audience **must** always be a hostname, an API path, or a logical name. The AS and RS must agree on **stable, unambiguous** identifiers and how to match them.

### 2.1. Audience is not a URL arbitrarily chosen by the Client

The Client may call:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_7Kp8sQ2mN4vX9tA5
~~~

**The request's Host and path do not automatically alter the AS-issued audience.** If this opaque token was issued for **payments-api**, sending it to `/orders/123` does not turn it into a token for orders-api.

The RS needs to match the audience obtained from a **trusted source** against the audience **configured for itself**, rather than trusting `X-Audience`, query parameters, or Client-declared info.

### 2.2. Distinguishing audience, issuer, and client_id

| Attribute | Answers the question | Example | Must not be inferred |
|---|---|---|---|
| **Issuer / AS** | Who issued or manages the token? | `https://auth.example.test` | Every API trusting the same AS may accept the token. |
| **Audience (`aud`)** | Which resource is the token for? | `orders-api` | Token has enough scopes for every endpoint on the API. |
| **Client ID (`client_id`)** | Which application was issued the token? | `shopping-web` | Client is allowed to access all data in the API. |
| **Scope (`scope`)** | Which operation scopes was the token granted? | `orders:read` | Token has the right audience or is still active. |
| **Subject (`sub`)** | Which subject is associated under which grant/profile? | `user-42` | Subject owns all orders. |

In particular, **matching issuer does not mean matching audience**. That is why the RS must defend against *token substitution*: taking a valid token for service A and trying to use it at service B.

## 3. What is scope?

Per [RFC 6749, section 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), scope is a list of space-delimited ASCII **scope-tokens**; **each token is case-sensitive**. The AS defines scope names and their permission meanings for the system.

For example:

~~~text
scope = "orders:read orders:create"
~~~

These are **two** separate scopes:

~~~text
orders:read
orders:create
~~~

There is no mandatory “universal OAuth scope set” for every application. Names like `orders:read`, `payments:refund`, and `inventory:adjust` are **illustrative conventions of individual APIs**.

### 3.1. Scope describes actions, not object ownership

For example, user-42 has an `orders:read` token and calls:

~~~text
GET /orders/123
~~~

Even when the token is active and has the right audience, **orders-api must still check whether user-42 has permission to view order 123**. If that order belongs to user-99 and has not been validly shared, the RS must deny.

Therefore:

- API-level scope: **permitted to attempt the read-order operation**.
- Business permission: **which orders**, belonging to which tenant, in which state may be read.
- Scope does not automatically replace ACL, ABAC, RBAC, ownership rules, or object checks.

### 3.2. Scopes have no implicit hierarchy

| Granted scope | Endpoint required scope | Result under exact matching |
|---|---|---|
| `orders:read` | `orders:read` | Passes. |
| `orders:write` | `orders:read` | **Does not pass by default**. |
| `orders:read:any` | `orders:read` | Does not pass without an explicit mapping policy. |
| `Orders:Read` | `orders:read` | Does not pass because case differs. |
| `orders:*` | `orders:cancel` | Does not pass by default: OAuth does not define wildcards. |
| `payments:read` | `orders:read` | Does not pass. |

If an organization wants `orders:admin` to substitute for `orders:read`, configure an **explicit permission relationship**, e.g., `has("orders:read") OR has("orders:admin")`, and govern who receives the admin permission. Do not infer permissions from scope-name prefixes/suffixes.

## 4. Audience × scope matrix: understanding two control dimensions

A token can have the **right audience but wrong scope**, or **right scope by name but wrong audience**. Both cases must be blocked.

Suppose `GET /orders/123` requires audience `orders-api` and scope `orders:read`.

| Token audience | Token scope | Token active? | Conclusion on audience and scope |
|---|---|---|---|
| `orders-api` | `orders:read` | Yes | Passes **both constraints**, proceed to check object permissions. |
| `orders-api` | `orders:cancel` | Yes | **Missing scope `orders:read`**. |
| `payments-api` | `orders:read` | Yes | **Wrong audience**, even though scope name looks right. |
| `payments-api` | `payments:read` | Yes | Both audience and scope are wrong. |
| `orders-api` | `orders:read` | **No** | Token inactive; any scope/audience can no longer help. |
| No trusted audience info | `orders:read` | Yes | Insufficient audience-binding evidence if policy requires it. |
| `orders-api` | No verified scopes | Yes | Insufficient scope evidence for endpoint requiring `orders:read`. |

**Important property:** Audience and scope are two **AND** checks. If either condition fails, the other condition cannot compensate.

~~~mermaid
flowchart TD
    A["RS nhận Bearer access token"] --> B["Introspection hoặc cache còn hạn"]
    B --> C{"Kết quả tin cậy?"}
    C -->|"Không"| X["Không cấp quyền<br/>Lỗi phụ thuộc, ví dụ 503"]
    C -->|"Có"| D{"active === true?"}
    D -->|"Không"| E["401 invalid_token"]
    D -->|"Có"| F{"Token dành cho<br/>RS hiện tại?"}
    F -->|"Không"| E
    F -->|"Có"| G{"Thời hạn và binding hợp lệ?"}
    G -->|"Không"| E
    G -->|"Có"| H{"Scope đáp ứng<br/>policy endpoint?"}
    H -->|"Không"| I["403 insufficient_scope"]
    H -->|"Có"| J{"Chủ thể đủ quyền<br/>trên tài nguyên?"}
    J -->|"Không"| K["403/404 theo policy"]
    J -->|"Có"| L["Xử lý request"]
~~~

## 5. How does the Authorization Server grant audience and scope?

At token request time, the Client can **request** action scopes and target resources; the AS is the party that **decides what to grant** based on grant, Client config, subject, and organizational policy.

### 5.1. Client requests scopes

Example of a confidential client sending a client credentials grant request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread
~~~

Here `scope=orders:read` is only a **proposal**. The AS must check whether the Client is authorized to request this scope.

### 5.2. Client specifies resource per RFC 8707

[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) defines the **`resource`** parameter to request a token for a target resource when supported by the AS.

For example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

Meaning:

- `grant_type`: the authorization flow being used.
- `scope`: the operation permissions the Client **proposes**.
- `resource`: the target resource the Client **proposes**, in this case the orders-api URI.
- AS: authenticates the Client, checks constraints, and issues the token per **approved policy**.

**There is no universal rule that merely sending `resource` makes the AS auto-grant all requested permissions.** Resource Indicators are not a mechanism to bypass Client registration, authorization, consent, or scope policies.

Nor should you assume every AS supports the `resource` parameter. Some products have custom audience mechanisms or parameters. The AS–Client–RS contract must be agreed upon; never silently use a custom parameter and treat it as standard behavior.

### 5.3. Granted scopes can be narrower than requested scopes

Client sends:

~~~text
requestedScopes = "orders:read orders:cancel"
resource = "https://api.example.test/orders"
~~~

The AS may grant only `orders:read` if the Client is not allowed to cancel orders:

~~~json
{
  "access_token": "opq_6Rk2mQ9xT4zN8sP1",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The token response **does not necessarily contain an `aud` field**. The AS can attach audience to token state and only return it in introspection if permitted. Per RFC 6749, if the granted scope differs from the requested scope, the AS must inform the Client of the granted scope in the token response.

**The Client must not rely on requested scopes to assume the token has full permissions.** Likewise, the Resource Server must not trust a `requestedScopes` copy forwarded by the Client in an API request.

### 5.4. Can one token be used at multiple resources?

In some models, the AS allows a token to have **multiple audiences**. RFC 8707 can let a Client specify multiple resources per protocol rules and AS policy. However, this should not be the default choice:

- Expanding audience means **multiple RSs can accept the same Bearer credential**.
- When a token leaks, the replay blast radius can be wider.
- Scopes may **not have the same meaning across all resources**; an explicit contract per RS is needed.
- The AS must verify the Client has permission for **every requested resource**.
- Each RS must still verify audience, scope, lifetime, and business permissions for **that API itself**.

When APIs have different sensitivity levels such as orders-api and payments-api, **per-resource tokens** are usually simpler for achieving least privilege.

## 6. Where does the Resource Server see audience and scope with an opaque token?

An **opaque access token** is a value from whose string form the RS must not infer permissions. It is typically an AS-issued token handle bound to server-side state and metadata.

Client sends:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_6Rk2mQ9xT4zN8sP1
Accept: application/json
~~~

The RS typically uses **RFC 7662 OAuth 2.0 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_6Rk2mQ9xT4zN8sP1&token_type_hint=access_token
~~~

Notes:

- `token` is a required parameter, properly form-encoded in real requests.
- `token_type_hint` is only an optional hint.
- The RS authenticates/authorizes to the AS per configured mechanism; the example uses HTTP Basic, not the sole method.
- The connection must use TLS, the RS verifies the AS server, and the introspection URL comes from **trusted configuration**.
- Never put introspection credentials or Bearer tokens into logs, error messages, or URLs.

### 6.1. Illustrative introspection response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Per RFC 7662:

- **`active`** is a **required** field of **Boolean** type.
- **`scope`** is an **optional** field; when present, represented as a **space-delimited string** of scopes.
- **`aud`** is **optional** metadata identifying the token's intended audiences; format/values must follow the AS/RS contract and RFC semantics.
- **`iss`, `client_id`, `sub`, `exp`** are optional metadata.
- **`active: true`** is only token status, not an `ALLOW` verdict for the API request.

If the token is unrecognized, expired, revoked, or the AS withholds status from the caller, a valid response may be:

~~~json
{"active": false}
~~~

**HTTP 200 from introspection does not mean the token can be used for the API.** The RS must check `active`'s type and continue matching audience/scope.

### 6.2. When introspection does not return audience or scope

RFC 7662 **does not require** the AS to return `aud` or `scope`. An RS needing those constraints has three design options:

1. **Contract mandatory metadata with the AS**: AS returns trusted `aud` and `scope` for appropriate tokens/RSs.
2. **Use another pre-configured trusted binding**: e.g., a resource-dedicated introspection endpoint in a verification architecture with explicit audience proof.
3. **Reject the request** if sufficient required evidence is missing.

**Never assume by default that missing `aud` means every RS may accept, or missing `scope` means every operation is allowed.**

### 6.3. AS may return `active: false` when the RS is not the target recipient

To avoid leaking sensitive information, an AS can return `active: false` for a token that the current RS is not allowed to know about or look up. Hence, a token accepted at orders-api may be reported by the AS as inactive when payments-api asks, depending on configuration.

The RS should not rely on the AS **always returning full `aud` to every caller**. The safe rule is: grant access only with **valid evidence that the token is intended for the current RS**.

## 7. End-to-end verification flow for two APIs

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant O as Resource Server (orders-api)
    participant P as Resource Server (payments-api)

    C->>AS: Xin token cho orders resource + orders:read
    AS->>AS: Kiểm tra quyền, cấp token audience orders-api
    AS-->>C: Opaque Token O
    C->>O: GET /orders/123 + Bearer Token O
    O->>AS: POST /introspect + RS authentication
    AS-->>O: active: true, aud: orders-api, scope: orders:read
    O->>O: Kiểm tra active, aud, scope, quyền đơn 123
    O-->>C: 200 nếu đủ điều kiện
    C->>P: GET /payments/456 + Bearer Token O
    P->>AS: Introspection của Token O
    AS-->>P: Metadata có giới hạn hoặc active: false
    P->>P: Không có audience/ủy quyền hợp lệ cho payments-api
    P-->>C: Từ chối request
~~~

**Token O does not become a payments-api token just because the Client carries it to that API.** Even if the AS still returns `active: true` to payments-api, that RS must check `aud` itself and reject due to wrong audience.

For a valid request, the RS only permits processing after passing all of: **token active → right audience → sufficient scope → right object permissions**.

## 8. Designing an audience → API → endpoint → scope matrix

Good design starts from the **Resource Server owning the data** and **business behavior**, not from a Client wanting one token for every API.

### 8.1. Audience catalog

| Audience in AS–RS contract | Resource Server | Suggested risk level |
|---|---|---|
| `orders-api` | Order processing API. | Medium, some sensitive operations. |
| `payments-api` | Payment processing API. | High for charge/refund. |
| `inventory-api` | Inventory management API. | Medium/high for quantity adjustments. |

This is an **illustrative classification**, not a standard OAuth categorization. Audience identifiers must be agreed upon and matched deterministically, avoiding fuzzy substring matching.

### 8.2. Per-endpoint scope matrix

| Resource Server | Endpoint | Required scope | Business checks after scope |
|---|---|---|---|
| orders-api | `GET /orders/{id}` | `orders:read` | Permitted to view specific order. |
| orders-api | `POST /orders` | `orders:create` | Permitted to place order within tenant and quota. |
| orders-api | `POST /orders/{id}/cancel` | `orders:cancel` | Permitted to cancel and order status allows it. |
| payments-api | `GET /payments/{id}` | `payments:read` | Permitted to view specific payment. |
| payments-api | `POST /payments/{id}/refunds` | `payments:refund` | Has refund permission, limit, and approval. |
| inventory-api | `GET /stocks/{sku}` | `inventory:read` | Permitted to view corresponding warehouse/tenant. |
| inventory-api | `PATCH /stocks/{sku}` | `inventory:adjust` | Permitted to adjust stock and change value is valid. |

This is a hypothetical catalog for the lesson. In a real system, API-owning teams must manage the scope catalog, issuance policies at the AS, gateway and RS enforcement, and permission change processes.

### 8.3. When an endpoint requires multiple scopes

A reporting endpoint might require **both** permissions:

~~~text
GET /orders/export
requiredAll = ["orders:read", "reports:export"]
~~~

While another endpoint permits one of two ways to grant access:

~~~text
GET /orders/{id}
requiredAny = ["orders:read", "orders:read:all"]
~~~

**AND/OR** relationships must be declared explicitly. Do not assume `orders:read:all` includes `orders:read` or `orders:admin` has every permission unless policy defines it.

## 9. Matching audience and scope in code

Common mistakes are calling `includes()` on the entire scope string or matching audience by prefix.

### 9.1. Do not check scope by substring

Dangerous example:

~~~javascript
const scope = "orders:read:any";
if (scope.includes("orders:read")) {
  // SAI: "orders:read" không hề là scope-token được cấp.
}
~~~

Per RFC 6749, scope-tokens are case-sensitive. Parse the scope string into a **set of tokens**, then perform an **exact match**.

### 9.2. Do not check audience by substring

Dangerous example:

~~~text
Expected audience = orders-api
Token audience    = orders-api-test

if tokenAudience startsWith "orders-api":
    allow  // SAI: audience của môi trường test không phải production.
~~~

Use **exact audience identifiers** or a trusted declared mapping between URI and logical name; never accept lookalike names.

### 9.3. Reference TypeScript code

The code below only processes metadata **already received from a trusted AS and passing introspection schema validation**; it does not perform HTTP introspection or handle all production cases:

~~~typescript
type Introspection = {
  active: boolean;
  scope?: string;
  aud?: string | string[];
  exp?: number;
  sub?: string;
  client_id?: string;
};

const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopeSet(raw: unknown): Set<string> {
  if (typeof raw !== "string") {
    throw new Error("scope_missing_or_not_string");
  }
  if (raw === "") return new Set();

  const parts = raw.split(" ");
  if (parts.some((s) => s === "" || !SCOPE_TOKEN.test(s))) {
    throw new Error("malformed_scope");
  }
  return new Set(parts); // Các tên scope phân biệt chữ hoa/thường.
}

function parseAudiences(raw: unknown): Set<string> {
  if (typeof raw === "string" && raw.length > 0) {
    return new Set([raw]);
  }
  if (Array.isArray(raw) &&
      raw.every((v) => typeof v === "string" && v.length > 0)) {
    return new Set(raw);
  }
  throw new Error("audience_missing_or_invalid");
}

function hasRequiredScopes(
  granted: ReadonlySet<string>,
  allOf: readonly string[],
  anyOf: readonly string[] = []
): boolean {
  return allOf.every((s) => granted.has(s)) &&
    (anyOf.length === 0 || anyOf.some((s) => granted.has(s)));
}

function validateForOrdersRead(meta: Introspection, nowSeconds: number) {
  if (meta.active !== true) return { allow: false, reason: "invalid_token" };

  const audiences = parseAudiences(meta.aud);
  if (!audiences.has("orders-api")) {
    return { allow: false, reason: "wrong_audience" };
  }

  if (meta.exp !== undefined && nowSeconds >= meta.exp) {
    return { allow: false, reason: "expired" };
  }

  const granted = parseScopeSet(meta.scope);
  if (!hasRequiredScopes(granted, ["orders:read"])) {
    return { allow: false, reason: "insufficient_scope" };
  }

  return { allow: true, reason: "scope_and_audience_ok" };
}
~~~

**Notes on the code snippet:**

- The functions throw errors when metadata is missing or malformed. **Callers must fail closed**, never catch errors and default to `allow: true`.
- Audience name `orders-api` is an **example system logical identifier**, requiring consistent mapping with the AS.
- The parser does not yet implement checks for **issuer, `nbf`, sender constraints, size limits**, data authorization, and the full protocol; that is the responsibility of the complete verification middleware.
- Even when `validateForOrdersRead()` returns `allow: true` in the example, it only satisfies the **audience/scope/lifetime conditions**. To serve an order, the RS must still check that the subject is authorized to read the specific order.
- Do not trust `meta` data if it comes from a Client-sent JSON header, from a different-context cache, or from an unauthenticated AS endpoint.

## 10. Scope and audience in gateway and microservice architectures

### 10.1. Gateway must not grant permissions bypassing the Resource Server

An API gateway may handle authentication before backends:

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["API Gateway"]
    G -->|"Đường đi orders"| O["orders-api"]
    G -->|"Đường đi payments"| P["payments-api"]
    G -->|"Introspection nếu được giao nhiệm vụ"| AS["Authorization Server"]
    O -->|"Xác minh tin cậy hoặc nhận context bảo vệ"| AS
    P -->|"Xác minh tin cậy hoặc nhận context bảo vệ"| AS
~~~

Two deployable models:

- **RS self-introspects:** gateway protects connections and forwards the token to backends; each RS checks audience, scope, and object permissions.
- **Gateway introspects/verifies:** gateway enforces appropriate policy per route and passes **verified context** to the RS over a trusted channel. The RS only trusts metadata from an authenticated gateway, never `X-Scopes` or `X-User` set by the Client.

Under either model, never check only the **gateway**'s audience and assume every backend behind it is permitted. There must be an audience contract **genuinely binding tokens to protected resources**.

### 10.2. Service A calling Service B: do not forward arbitrarily

Consider the chain:

~~~text
shopping-web -> orders-api -> payments-api
~~~

The Client has a token with audience `orders-api`, scope `orders:read`. **orders-api must not forward this Bearer token as-is to payments-api** expecting payments-api to accept it. That token was issued for orders-api, not payments-api.

Options depending on business needs:

1. **Client credentials:** if orders-api calls payments-api using its own workload permissions, the AS can issue a separate token with audience `payments-api` and appropriate scopes.
2. **OAuth 2.0 Token Exchange (RFC 8693):** when controlled delegation context needs to pass to another API, the AS may support exchanging tokens, evaluating Client, actor, subject, resource, and permissions to issue a new rightly targeted token.
3. **Custom authorization model:** when special business operations are required, use a trusted service/policy verifying identity and actions under a strict contract.

**Token exchange must not automatically escalate scopes**, and not every AS supports it. New tokens must have their scopes and audiences decided by the AS per policy.

### 10.3. Tenant and object remain independent bounds

A token with:

~~~text
active = true
aud    = inventory-api
scope  = inventory:read
client = inventory-sync-A
~~~

does not permit the Client to read all warehouses of tenant B if the workload is only permitted to read **tenant A**. The RS must use **trusted** tenant context and authorization info, rather than taking a Client-placed tenant ID from the URL alone.

Authorization at the data layer must align with scope/audience at the API layer to prevent vulnerabilities like **Broken Object Level Authorization (BOLA)**.

## 11. One token with multiple audiences: benefits and risks

A token may be issued by the AS for multiple RSs, illustrative example:

~~~json
{
  "active": true,
  "aud": ["orders-api", "inventory-api"],
  "scope": "orders:read inventory:read"
}
~~~

This **does not** mean `inventory:read` works at orders-api, or that every RS shares the same meaning for each scope name. Each RS needs **its own policy table**.

| Aspect | Separate-audience tokens | Multi-audience token |
|---|---|---|
| Scope where token is accepted | One specified RS or resource. | Multiple approved RSs. |
| Controlling Bearer token leakage | Replay surface is usually narrower. | Replay surface can be wider. |
| Scope management | Easy to tie scopes to one API. | Must clearly define which scopes apply to each resource. |
| Client management | Multiple tokens, must cache properly per resource. | Fewer tokens, yet needs combined permission controls. |
| Selective revocation | Easy to separate scope per API if AS supports. | Revoking whole token can affect multiple APIs. |
| RS configuration | Simple audience matching. | Each RS must enforce complete resource-specific policies. |

**Design recommendation:** For APIs with different risk/owners, prefer access tokens with narrow audience and minimal scopes. Use multi-audience only when the need is genuinely clear, the AS checks permissions per resource, and RSs apply consistent limits.

### Do not guess scopes by audience

If the AS issues a multi-audience token without saying which scope belongs to which API, do not invent a rule like “any scope starting with the API name is enough” where conflicts may occur. The AS/RS contract must specify:

- Exact meaning of each scope;
- Which resources are allowed to accept that scope;
- How scopes are narrowed, revoked, or adjusted;
- How the RS obtains trusted metadata via introspection;
- Rules for handling missing metadata or ambiguity.

## 12. Active token yet rejected: HTTP errors and Client behavior

Per **RFC 6750 Bearer Token Usage**, distinguish causes rather than returning the same error for every situation.

| Condition at RS | Typically appropriate response | What Client should do |
|---|---|---|
| Missing Bearer credential | **401** with Bearer challenge. | Obtain a token via an appropriate grant. |
| AS returns introspection `active: false` | **401 invalid_token**. | Stop using old token; request another if permitted. |
| Token active yet **wrong audience** | Usually **401 invalid_token** for the current RS. | Request a token intended for the right API; do not send another API's token. |
| Token active, right audience, yet **insufficient scope** | **403 insufficient_scope**. | Needs additional permissions via flow; refreshing with the same scope will not fix it. |
| Token has audience/scope yet lacks data permission | **403/404** per policy. | Do not try changing IDs or guessing permissions. |
| Introspection timeout/HTTP 5xx/malformed schema | Possibly **503**, dependency error. | Bounded/backoff retry; do not assume token was revoked. |
| AS rejects RS's introspection credential | Configuration/dependency error, not token status. | RS/ops team fixes; do not force mass Client re-login. |

Example wrong-audience or unacceptable token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example right audience yet insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Example introspection failure:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"temporarily_unavailable"}
~~~

The 503 JSON is an **illustrative API convention**, not a mandatory RFC 7662 body. Never include tokens, Client secrets, introspection credentials, or sensitive internal issuer details in `error_description`, logs, or responses.

**Important distinction:** HTTP 401 **from RS to Client** when a token is rejected differs from HTTP 401 **from AS to RS** because the RS failed authentication at the introspection endpoint.

## 13. How do audience/scope change over the token lifecycle?

A token may initially be issued with the right audience/scope yet later lose validity due to expiration, revocation, or permission policy changes.

### 13.1. Are scopes fixed or recomputed?

Two common AS models:

| Model | What AS may return when permissions change | Implication for RS |
|---|---|---|
| **Issuance-time scope snapshot** | Initially granted scopes remain bound until expiry/revocation. | If permission is removed, needs revocation or current permission check at RS. |
| **Re-evaluated scopes on introspection** | AS may return narrower scopes or `active: false`. | RS learns after a fresh check, subject to caching and AS sync. |

RFC 7662 **does not require every AS to recompute business permissions on every introspection**. Therefore, one cannot simply say “using opaque tokens means removing a scope takes effect immediately”. Contracts must be defined and latency measured.

### 13.2. Audience is typically an issuance-time constraint

A token originally having `aud=["orders-api"]` **cannot be modified by the Client** to add `payments-api`. To call a new API, the Client generally must request a different token for the right resource; the AS can enforce Client/subject permissions and reject if unauthorized.

If an AS permits mutating audience metadata of an active token, that special policy must be carefully designed, cache/consistency-controlled, and ensure no unintended privilege expansion. The safer, more auditable approach is **issuing a new token** for the new audience under a valid grant.

### 13.3. Token revocation and effective observation at the RS

The AS can revoke tokens via its own mechanisms, e.g., supporting **RFC 7009 Token Revocation**. Yet an RS may be caching introspection `active:true` with stale scopes/audience.

For example:

| Time | AS | RS |
|---|---|---|
| 10:00:00 | Token active, `orders:read`, right audience. | Introspects and caches metadata for 30 seconds. |
| 10:00:05 | AS revokes token. | Does not see change yet because cache is unexpired. |
| 10:00:10 | AS returns inactive if queried again. | May still accept per approved cache. |
| 10:00:30 | Token inactive. | Cache expires; re-queries and rejects. |

In this model, **revocation observation lag** at an RS can be nearly 25 seconds after AS revocation, plus any AS replication lag. Right audience and right scope **do not make a revoked token valid again**.

## 14. Introspection caching must protect both audience and scope

Introspection caching trades off **AS latency/load** against **time to enforce new status/permissions**. If a cache stores only `active=true` without storing or contextually checking audience/scope, an RS may wrongly grant access.

### 14.1. Cache data and keys

A safe cache must bind to:

- The token or a token-derived identifier used inside a protected environment;
- The **authoritative AS/issuer**;
- The **RS/audience context**, since the AS may disclose different metadata per RS;
- **Tenant and introspection authentication scope** if it can affect outcomes;
- Check timestamp, TTL, and decision metadata.

Never let raw tokens appear in cache keys that are logged, traced, or used as metric labels.

### 14.2. TTL must not exceed token lifetime

If introspection returns a trusted `exp`:

~~~text
remainingLifetime = max(0, exp - nowSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

If `exp` is absent, there must be a finite TTL agreed upon under the AS–RS contract. **Do not cache `active:true` indefinitely** merely because scope/audience do not change.

When an RS policy changes from requiring `orders:read` to `orders:cancel`, **do not reuse a cached `ALLOW` decision from the old policy**. Reuse only unexpired metadata and evaluate against the new policy, or invalidate the decision cache.

### 14.3. When the AS cannot introspect

If the AS times out, returns 5xx, or returns schema-invalid JSON:

- Do not automatically turn it into `active:false` or `active:true`.
- If an unexpired, context-matching cache entry allowed by policy exists, the RS may continue evaluating audience, scope, and object permissions.
- If no unexpired/trusted result exists, **fail closed**, possibly returning **503**.
- **Expired cache** is an exception requiring separate risk approval; it may keep allowing revoked tokens or removed permissions.
- Use finite timeouts, bounded/backoff retries, circuit breakers, and AS monitoring to reduce infrastructure impact.

### 14.4. Both AS and RS can have replication lag

In multi-region systems, the AS has multiple replicas and the RS has multiple instances. A token revoked in region A may still be confirmed active in region B during the replication window. Cache TTL is not the only source of lag.

When committing to “revoke permissions within at most N seconds”, account for **AS state propagation, gateway caches, individual RS caches, and in-flight permitted requests**. Use real measurements rather than assuming RFC introspection guarantees zero lag.

## 15. Security checklist when designing audience and scope

| Threat | Design mistake | Mitigation |
|---|---|---|
| **Token substitution** | RS checks only `active`, skips audience. | Mandate matching audience against trusted RS identifier. |
| **Excessive privilege** | Token has generic `admin` scope or all permissions. | Least privilege; split scopes by API and action. |
| **Scope confusion** | Using `string.includes()`, prefix matching, or ignoring case. | Parse scope-tokens, exact match, and explicit policy. |
| **Audience confusion** | Using `startsWith()` or allowing missing audience. | Exact identifier match / approved mapping; reject missing metadata if required. |
| **Cross-tenant access** | Having read scope allows reading every record. | Check tenant/object and trusted identity source. |
| **Token relay downstream** | Service A forwards token with audience A to service B. | Request separate token or authorized token exchange. |
| **Gateway spoofing** | Backend trusts Client-supplied `X-Scopes`. | Gateway–RS authentication, block spoofed headers, check backend policy. |
| **Bearer token leakage** | Token in URLs, logs, tracing, analytics. | TLS, Authorization header, redaction, and access restriction. |
| **Revocation lag** | Caching `active:true` for too long. | Bounded TTL, event-driven invalidation, measure slowest node lag. |
| **AS outage bypass** | Letting requests pass when introspection fails. | Fail closed without unexpired evidence. |
| **Overbroad multi-audience** | One token can call a different sensitive API. | Prefer separate tokens per resource; enforce AS and RS checks per audience. |
| **Metadata inconsistency** | AS returns scopes/audiences violating contract. | Validate schema, version policies, alert, and reject safely. |

## 16. Case study: shopping-web using two opaque tokens

### Context

The application has two features:

1. View order history at **orders-api**.
2. View payment status at **payments-api**.

The AS issues two separate opaque access tokens:

| Token | Audience | Scope | Expected outcome |
|---|---|---|---|
| **Token O** | `orders-api` | `orders:read` | Calling the order-reading API is permitted. |
| **Token P** | `payments-api` | `payments:read` | Calling the payment-reading API is permitted. |

The Client caches tokens by **AS, Client, resource/audience, scope, and relevant context**, never taking Token O to use at payments-api because both share an issuer.

### Request A: right audience, right scope, right object permission

~~~text
GET /orders/123
Bearer Token O

Introspection:
active = true
aud    = ["orders-api"]
scope  = "orders:read"
sub    = "user-42"

Đơn hàng 123 thuộc user-42
=> RS có thể trả 200 sau mọi kiểm tra.
~~~

### Request B: right audience yet missing scope

~~~text
POST /orders/123/cancel
Bearer Token O

Introspection:
active = true
aud    = ["orders-api"]
scope  = "orders:read"

Endpoint cần orders:cancel
=> 403 insufficient_scope.
~~~

### Request C: wrong audience even though scope looks similar

~~~text
GET /payments/456
Bearer Token O

Token O chỉ dành cho orders-api.
=> payments-api từ chối (thường 401 invalid_token).
~~~

### Request D: right audience and scope yet wrong object

~~~text
GET /payments/456
Bearer Token P

Introspection:
active = true
aud    = ["payments-api"]
scope  = "payments:read"
sub    = "user-42"

Thanh toán 456 thuộc user-99, không được chia sẻ.
=> 403/404 theo policy nghiệp vụ.
~~~

### Request E: unable to verify because AS fails

~~~text
GET /orders/123
Bearer Token O

Introspection: timeout
Cache: không có kết quả còn hạn
=> Không cấp quyền, có thể trả 503.
~~~

This is a **verification outage**, not proof that Token O was revoked. The Client should perform bounded safe retries, avoiding mass simultaneous token refreshes while the AS is failing.

## 17. Essential test matrix

| Scenario | Expected verdict |
|---|---|
| Active token, right audience, sufficient scope, right object | Allow request. |
| Active token, wrong audience yet scope matches endpoint requirement name | Reject due to audience. |
| Active token, right audience, missing scope | 403 insufficient_scope. |
| Active token, `scope="orders:read:any"`, needs `orders:read` | Not exact match; reject without substitution policy. |
| Active token, `scope="Orders:Read"`, needs `orders:read` | Mismatch due to case sensitivity. |
| Active token, audience `orders-api-test`, RS is `orders-api` | Mismatch, reject. |
| Active token, missing `aud` while RS requires audience | Do not allow by default; lacks trusted binding. |
| Active token, missing `scope` while endpoint requires scope | Do not allow by default. |
| Introspection returns `active:false` | Reject token, typically 401. |
| Introspection HTTP 200 with string `active:"true"` | Schema-invalid response; deny access. |
| Right audience/scope token yet subject lacks object access | Reject per ACL/tenant. |
| Multi-audience token lacking scope for current RS | Reject due to scope. |
| Gateway verifies yet backend receives spoofed `X-Scopes` header | Do not trust Client input; protect trust boundary. |
| Service A uses audience A token to call service B | B must reject, unless token genuinely has valid audience B. |
| AS changes scope yet RS still holds stale cached metadata | Lag in recognizing removed permission stays within SLA. |
| AS revokes token, RS active cache has expired | Re-introspect and reject; stop accepting token. |
| AS timeout, cache missing/expired past TTL | Fail closed, appropriate dependency error. |
| AS timeout, unexpired context-matched cache | Process only with approved cached data and fresh checks. |
| Audience mapped from URI to logical name | Mapping must be statically/reliably configured, not Client-controlled. |
| Client requests scopes exceeding registered permissions | AS rejects or narrows per policy, never auto-grants all scopes. |

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “Having scope `orders:read` means the token is definitely for orders-api.” | You must still **check audience** from trusted metadata. |
| “A token active at API A is definitely active and valid at API B.” | AS may restrict introspection per RS; B needs its own audience binding. |
| “Audience is a list of operation permissions.” | Audience specifies **target resource**; scope specifies **granted actions**. |
| “Scope is a list of URLs the token can access.” | Scope is a system-defined **permission identifier**, not necessarily a URL. |
| “Same issuer means same audience.” | One AS can issue tokens for multiple independent RSs. |
| “Sending `resource` grants the Client access to that resource.” | AS must still authenticate and approve resources/scopes. |
| “`aud` and `scope` always appear in introspection.” | Per RFC 7662, these are **optional fields**. |
| “`orders:write` always implies `orders:read`.” | There is no default permission hierarchy; requires explicit policy. |
| “`scope.includes('read')` is enough to check permissions.” | Easily grants wrong access via substring matching. |
| “An orders-api audience token can be forwarded to payments-api.” | Requires a token for B or an authorized token exchange mechanism. |
| “Right scope means allowed to read every object.” | Subject/tenant/object authorization is required. |
| “Revocation at AS is instantly known to every RS.” | Caches, replicas, and sync windows can cause lag. |
| “AS timeout means the token is invalid.” | That is an inability to verify; fail closed with an appropriate dependency response. |
| “Switching to JWT removes the audience requirement.” | JWTs must still check issuer, audience, scope, lifetime, and business permissions. |

## 19. Self-check questions

1. Explain the difference between **audience** and **scope** in two short sentences.
2. Why doesn't `scope=orders:read` guarantee the token is usable at `orders-api`?
3. `aud=["payments-api"]`, `scope="orders:read"`, `active:true`. How must `orders-api` decide?
4. `aud=["orders-api"]`, `scope="orders:read"`, `active:true`; endpoint requires `orders:cancel`. What error does the RS return?
5. Token has the right audience/scope yet user-42 requests user-99's order. Which authorization layer remains to check?
6. What does `resource` in RFC 8707 express, and how does it differ from `scope`?
7. Why should you request **two separate-audience tokens** for orders-api and payments-api when their risk levels differ?
8. A token has `aud=["orders-api","inventory-api"]`. Why must inventory-api still check its own scopes?
9. How do you avoid falsely matching `orders:read` against `orders:read:any`?
10. Why can `aud` and `scope` be absent in a valid introspection response? What must the RS do when policy-required data is missing?
11. In the flow `shopping-web → orders-api → payments-api`, why shouldn't the Bearer token for orders-api be forwarded?
12. Distinguish **401 wrong-audience token** from **403 insufficient scope** and **503 introspection unavailable**.
13. If the AS removes `payments:refund` while the RS caches introspection for 60 seconds, what is the risk regarding “effective scopes”?
14. Besides scope/audience, what checks are essential to protect a refund API?
15. Propose an audience and scope catalog for a ticketing system with ticket-api, booking-api, and payment-api; specify policies for ticket cancellation and refund endpoints.
16. To revoke permissions across all RSs within at most 10 seconds, which lag sources must be measured and bounded?
17. When a Resource Server receives an opaque token and the AS returns metadata with `active:true` and no audience, why is “trusting the same issuer” insufficient?

**Remember:** **Audience binds a token to the Resource Servers allowed to accept it; scope binds the actions the token is authorized to request.** In the **opaque access token** model, the Resource Server needs a trusted verification source such as **RFC 7662 introspection** to obtain status and metadata, then checks **active, audience, scope, expiration, and business permissions**. Isolating tokens per resource, granting minimal scopes, protecting caches, and handling AS failures by denying access when evidence is lacking are the foundation for avoiding token substitution and overbroad authorization.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, section 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
