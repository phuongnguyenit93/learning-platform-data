# Resource Identifier

In the **Audience** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains **resource identifier**: the identifier of the target resource that an OAuth client wants to access using an access token. The focus is on the `resource` parameter under **RFC 8707 — Resource Indicators for OAuth 2.0**, the relationship between resource identifier and token **audience**, as well as how a **Resource Server (RS)** checks opaque tokens via **introspection** with the **Authorization Server (AS)**.

A token can be completely valid according to the AS yet **not intended for the API receiving the request**. The resource identifier lets the AS know where the client is requesting to use the token, thereby reducing the risk of a token being stolen or misused across different Resource Servers.

After this lesson, you will be able to:

1. Distinguish resource identifier, audience, scope, issuer, client, and data objects.
2. Understand the syntax, purpose, and places where the `resource` parameter can be sent per RFC 8707.
3. Design an AS flow that issues an **opaque access token** restricted to one API, and an RS that checks `aud` on introspection.
4. Explain security issues when a client interacts with multiple APIs, tenants, or gateways.
5. Handle mismatches, tokens missing audience, caching, revocation, and introspection failures safely.
6. Write AS–RS contracts and test cases to prevent **cross-resource token replay**.

## 1. What is a resource identifier?

A **resource identifier** is an identifier used to indicate the **protected resource** that the client intends to access. In OAuth 2.0, a protected resource is usually an API, a group of APIs, or a service sitting behind a Resource Server.

For example, a sales system has three APIs:

| Service | Illustrative resource identifier | Function |
| --- | --- | --- |
| Orders API | `https://orders.example.test/` | Read and manage orders |
| Billing API | `https://billing.example.test/` | Read and pay invoices |
| Reports API | `https://reports.example.test/` | View reports |

When a client wants to request an access token to read orders, it can send `resource=https://orders.example.test/` to the AS **if the AS supports RFC 8707**.

Key point: the client is **requesting a target of use**, not unilaterally deciding it has permission. The AS must still verify the client, grant, scope, and policy for that resource before issuing a token.

### A resource identifier is not necessarily the direct call URL

A resource identifier takes URI form but **does not have to match the full URL of every API endpoint**. For example:

- Resource identifier: `https://orders.example.test/`.
- Actual request: `GET https://orders.example.test/v1/orders/123`.
- Audience in introspection: may be `["https://orders.example.test/"]` or an agreed equivalent identifier, such as `["orders-api"]`.

Systems may place Resource Servers behind a gateway, change physical hostnames, or have multiple deployments. Therefore, a resource identifier should be a **stable logical identity by contract**, not a way for a client to arbitrarily point the AS at a machine on the network.

## 2. How does a resource identifier differ from audience?

The two concepts are closely linked but not completely identical:

- **`resource`** in an authorization/token request: information the **client sends to the AS** to state which target resource it wants the token for.
- **Audience (`aud`)** in token/introspection metadata: information the **AS confirms** about the recipient/API permitted to accept the token.
- **Audience validation at the RS**: the RS comparing trusted metadata against the identity of the resource it protects.

An illustration:

```text
Client yêu cầu:
    resource = https://orders.example.test/
    scope    = orders:read

AS kiểm tra và cấp:
    opaque access token = <giá trị ngẫu nhiên>
    audience            = orders-api
    scope               = orders:read

Orders API introspect:
    active = true
    aud    = [orders-api]
    scope  = orders:read
```

In the example, the AS maps the resource URI to the internal audience `orders-api`. This mapping **must be agreed upon and controlled**, not a default conversion mandated by RFC 8707.

| Attribute | Question | Trusted source |
| --- | --- | --- |
| `resource` | At which resource does the client intend to use the token? | Request from client, must be verified by AS |
| `aud` | For which API/resource was the token actually issued? | Metadata verified by AS |
| `scope` | What kinds of operations can the token perform? | Scopes granted by AS |
| `iss` / issuer context | Who is the token-issuing domain? | Trusted AS and contracted metadata |
| `sub` or `client_id` | Which subject or workload is authorized? | AS metadata per grant |
| Object/tenant policy | Does the caller have permission on the specific record? | RS policies and data |

**Common mistake:** seeing `scope=orders:read` and concluding the token must be for the Orders API. Scope and audience may be related by policy, but **scope alone does not replace audience evidence**.

## 3. Resource identifier in RFC 8707

**RFC 8707** adds the `resource` parameter so a client can specify the target resource when requesting OAuth authorization or an access token. This parameter is called a **Resource Indicator**.

According to the specification, a `resource` value:

- **Must be an absolute URI** per RFC 3986.
- **Must not contain a fragment** (the part after `#`).
- Can be used in AS-supported flows at the **authorization endpoint** and/or **token endpoint**.
- Can appear **multiple times**, when the client wants to specify multiple target resources per AS policy.

Reasonable examples:

```text
https://orders.example.test/
https://api.example.test/orders
https://services.example.test/reports
```

Examples that fail the rules or should not be used:

| Value | Note |
| --- | --- |
| `/orders` | Relative URI, **does not** meet the absolute URI requirement |
| `https://orders.example.test/#history` | Contains a fragment, **invalid** as a resource indicator |
| `https://orders.example.test/` | Absolute URI, suitable for AS consideration per policy |
| `http://127.0.0.1:8080/admin` | Syntactically may be an absolute URI, but **should not be arbitrarily accepted by AS** due to policy and internal network risk |
| `https://random-attacker.example/` | Syntactically an absolute URI, **does not mean AS must allow it** |

**URI syntactic validity differs from permission to request a token for that resource.** The AS must enforce a resource registry/allowlist and authorization policy; never treat any syntactically valid URL as a trusted Resource Server.

### 3.1. Choose stable identifiers

In a production system, prefer:

1. An absolute URI tied to the Resource Server's logical identity.
2. Values that rarely change when routes, nodes, deployment regions, or API versions change.
3. Not putting user IDs, access tokens, secrets, sensitive queries, or arbitrary tenant codes into the URI unless truly necessary.
4. A registered resource list, service owners, and corresponding audiences.
5. Clear separation of production, staging, or other security domains if policy prohibits sharing tokens.

A resource identifier can include a path; not every API has to pick the root origin. What matters is that the **AS and RS agree on the exact identifier**, its security boundary, and its mapping.

### 3.2. Do not treat `resource` as an arbitrary discovery mechanism

The `resource` parameter **does not authorize the AS to fetch the URL, make network connections, or retrieve metadata at that address** without controls. If the AS takes a client-supplied URL and uses it as an internal HTTP target, it can open up **SSRF**.

The AS should map `resource` against a **governed registry**; validate the URI and client permissions before issuing a token. If discovery exists, it must follow its own trust model rather than relying on unverified request strings.

## 4. Resource Indicator flow via Authorization Code Flow

Suppose the **Expense Reporter** application wants to read a user's orders. It starts an **Authorization Code Grant with PKCE** and requests the Orders API resource.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Expense Reporter (OAuth Client)
    participant AS as Authorization Server
    participant TS as Token / Grant Store
    participant RS as Orders API

    U->>C: Chọn kết nối dữ liệu đơn hàng
    C->>AS: Authorization request + resource=Orders + scope + PKCE
    AS->>AS: Kiểm tra client, resource, scope và quyền
    AS-->>U: Xác thực/consent nếu cần
    U-->>AS: Đồng ý theo chính sách
    AS-->>C: Authorization code + state
    C->>AS: Đổi code + PKCE verifier + resource hợp lệ
    AS->>AS: Đối chiếu resource với grant và chính sách
    AS->>TS: Lưu opaque token với scope, audience, expiry
    TS-->>AS: Commit
    AS-->>C: access_token + token_type + expires_in
    C->>RS: GET /v1/orders/123 + Bearer token
    RS->>AS: Introspect token qua TLS, RS tự xác thực
    AS-->>RS: active, aud, scope, sub, exp...
    RS->>RS: Kiểm tra audience/scope/quyền trên order
    RS-->>C: Trả dữ liệu hoặc từ chối
```

**Consent** is an authorization decision in appropriate flows, not a mandatory requirement in every grant. Requesting a resource does not allow a client or user to expand permissions beyond AS policy.

### 4.1. Example authorization request

```http
GET /authorize?response_type=code&client_id=expense-reporter&redirect_uri=https%3A%2F%2Fexpense.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test%2F&state=opaque-csrf-state&code_challenge=pkce-challenge-value&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

This is a syntax example; `state` and `code_challenge` must be validly generated by the client with appropriate entropy/function. The AS must also check `redirect_uri` against client registration, as well as scope and resource against policy. `resource` in the URL needs to be **URL-encoded exactly once**.

### 4.2. Exchanging the authorization code for a token

Per RFC 8707, in the Authorization Code Flow, if the client includes `resource` in the token request, the specified resources must be the **same set or a subset of the resources included in the authorization request** per the specification. An authorization code granted for Orders cannot be exchanged for a token targeting Billing.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <credential-cua-confidential-client>

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fexpense.example.test%2Fcallback&code_verifier=<pkce-code-verifier>&resource=https%3A%2F%2Forders.example.test%2F
```

Angle brackets are illustrative placeholders; public clients must apply an appropriate client authentication model rather than having a client secret by default. The token endpoint must check the grant, redirect URI, PKCE, resource, and token issuance rules.

### 4.3. Token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-random-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Per RFC 6749, `token_type` is required information in a successful token response. **`resource` and `aud` do not necessarily appear in a standard token response**; the AS can store the audience in metadata used during introspection.

The client must not assume the token works at the Billing API simply because the response does not list the audience. It must respect the **resource requested and granted under the contract**.

## 5. Resource identifier in Client Credentials Flow

Machine-to-machine is a straightforward example showing the independence of `scope` and `resource`.

**Inventory Worker** needs to read the Reports API, so it requests a token:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-worker>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

The AS can:

1. Authenticate Inventory Worker.
2. Check whether the worker is allowed to use `client_credentials` and access the Reports resource.
3. Check whether scope `reports:read` is allowed for the client **within that resource**.
4. Issue an opaque token bound to the Reports API audience and TTL per policy.

When calling `GET /v1/reports/inventory`, the Reports API introspects the token and checks the audience. With Client Credentials, there is typically **no end user clicking consent**; the token represents the permissions of the client/workload under the contract.

If the worker also needs to call the Orders API, it should request a **separate token for the Orders resource** with corresponding permissions, unless there is a clear reason and policy to use a multi-audience token.

## 6. Single vs. multiple resources: security trade-offs

RFC 8707 allows the client to specify `resource` multiple times when the AS supports it:

```text
resource=https://orders.example.test/
resource=https://reports.example.test/
```

In an HTTP form request, that is represented as **two parameters with the same name**, not a custom CSV string or JSON array:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%20reports%3Aread&resource=https%3A%2F%2Forders.example.test%2F&resource=https%3A%2F%2Freports.example.test%2F
```

**The AS is not required to accept every set of resources or issue a token with multiple audiences.** The AS may reject the request, restrict resources by policy, or apply a token issuance profile agreed upon by both sides.

### 6.1. Why can a multi-audience token be risky?

Suppose a token has:

```json
{
  "active": true,
  "scope": "orders:read reports:read",
  "aud": [
    "orders-api",
    "reports-api"
  ]
}
```

That token can be used at both APIs if other conditions are satisfied. If leaked at one processing point, **the blast radius can be wider** than a token dedicated solely to the Orders API.

The preferred principle is **minimum audience**: only issue a token for the API actually needed at that time, limiting scope/TTL according to risk level.

### 6.2. When should separate tokens be used?

Typically appropriate when:

- The two APIs are managed by two different administrative teams.
- Data or sensitivity levels differ between Orders and Billing.
- One service needs to rotate/revoke independently.
- You want to measure and limit credential exposure per API.
- Worker tokens run across different environments or trust boundaries.

Using separate tokens does not by itself eliminate other authorization issues; it reduces the **misuse scope when a credential is compromised**.

## 7. How is a resource identifier mapped to `aud`?

This is a common integration pitfall between AS and RS: **the resource URI in the request and the audience in the token may have different representations**.

Example AS-managed registry:

| Resource requested by client | Audience issued by AS | Accepting RS |
| --- | --- | --- |
| `https://orders.example.test/` | `orders-api` | Orders API |
| `https://billing.example.test/` | `billing-api` | Billing API |
| `https://reports.example.test/` | `reports-api` | Reports API |

Another AS may use **the resource URI itself as the audience**:

```json
{
  "aud": ["https://orders.example.test/"]
}
```

Both approaches can be used in an architecture if **audience identifiers and verification policies are clearly documented**. RFC 8707 provides the resource signal at issuance; it does not require every AS to use a specific internal name such as `orders-api`.

### 7.1. The mapping contract must be exact

A contract should specify:

- Canonical resource identifier values.
- Audience stored and returned in introspection.
- Which RSs are permitted to accept that audience.
- Which clients are permitted to request access for the resource.
- Which scopes are valid for the resource.
- How new resources/aliases/versions are added.
- Policy for unknown resources and multiple resources.

**Do not let the Resource Server guess the audience by reading the hostname from the HTTP request.** The Host header may pass through reverse proxies, CDNs, or gateways and can be influenced by clients if infrastructure is not controlled.

### 7.2. Exact matching, avoid uncontrolled normalization

For example:

```text
https://orders.example.test/
https://orders.example.test
https://orders.example.test/v1
http://orders.example.test/
https://orders.example.test.evil.example/
```

These values look similar but should not automatically be treated as the same audience unless the contract defines aliases or normalization. In many standards, URI identities are matched under specific rules; at the token validation boundary, **prefer exact audience matching against a configured set of values**.

Do not accept an audience merely with `startsWith("https://orders.example.test")`: `https://orders.example.test.evil.example/` could slip past a sloppy prefix check.

If the product changes domains or adds an alias, update the registry and roll out under control rather than adding a network-wide wildcard rule.

## 8. Resource Server verifies audience via introspection

With opaque access tokens, the RS does not need to—and should not—decode the token itself to find `aud`. It calls **token introspection** per **RFC 7662**.

### 8.1. Introspection request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-token-value&token_type_hint=access_token
```

The RS must:

- Call the **trusted configured** AS endpoint over TLS.
- Authenticate to the AS using the RS's own credentials; these differ from the token the client sent to the API.
- Never obtain an introspection URL from an opaque token, header, or query supplied by the client.
- Never write raw tokens into logs/traces/metrics.
- Distinguish token verification results from connection/protocol errors.

### 8.2. Response with audience

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "expense-reporter",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Per RFC 7662, `active` is a required field; **`aud` is an optional field** in an introspection response. However, if the security contract requires the RS to check audience, the RS **needs sufficient evidence** from metadata or from an equivalent AS guarantee. Never infer `aud=orders-api` merely because `active=true`.

### 8.3. Inactive response

```json
{"active": false}
```

An introspection HTTP 200 can come with `active:false`. In that case, the AS processed the request successfully, but the token is inactive; the RS rejects the API request.

If the AS times out or returns HTTP 5xx, the RS **does not know the current state**. Use only cache results that remain valid under policy; otherwise, **fail closed**, typically returning a temporary error.

### 8.4. When the RS has a mapped audience

The RS should obtain its audience from the configured contract:

```yaml
# Cấu hình ứng dụng minh họa, không phải schema OAuth chuẩn.
resource_server:
  id: orders-api
  accepted_audiences:
    - orders-api
  trusted_introspection:
    issuer: https://auth.example.test
    endpoint: https://auth.example.test/oauth2/introspect
  route_policy:
    GET /v1/orders/{id}:
      required_scope: orders:read
```

If metadata returns `aud=["billing-api"]`, the Orders API must reject even when scopes look identical or `active=true`.

## 9. Layered Resource Server verification pseudocode

A processing model:

```mermaid
flowchart TD
    A["Client gửi Bearer opaque token"] --> B["RS nhận và parse token"]
    B --> C{"Có cache introspection còn hợp lệ?"}
    C -->|Không| D["Gọi AS introspection đã cấu hình"]
    C -->|Có| E["Metadata đã xác minh"]
    D --> F{"Introspection trả kết quả hợp lệ?"}
    F -->|Không| X["Không cấp quyền; lỗi tạm thời"]
    F -->|Có| E
    E --> G{"active=true?"}
    G -->|Không| U["401 Unauthorized"]
    G -->|Có| H{"Audience thuộc tập API chấp nhận?"}
    H -->|Không| U
    H -->|Có| I{"Scope đủ cho route?"}
    I -->|Không| V["403 Forbidden"]
    I -->|Có| J{"Principal có quyền trên object/tenant?"}
    J -->|Không| V
    J -->|Có| K["Business handler trả dữ liệu được phép"]
```

### Pseudocode

```text
function readOrder(request):
    rawToken = parseOneBearerToken(request)
    if rawToken absent or malformed:
        return 401

    evidence = introspectOrFreshCache(rawToken, trustedAS, currentRS)
    if evidence unavailable_or_invalid_protocol:
        return 503

    if evidence.active is not true:
        return 401

    if not audienceMatches(evidence.aud, "orders-api"):
        return 401

    if not scopeSet(evidence.scope).contains("orders:read"):
        return 403

    principal = trustedSubjectOrServicePrincipal(evidence)
    order = database.loadOrderWithinAuthorizedTenant(request.orderId, principal)

    if order not found_or_not_authorized:
        return 403_or_404_according_to_policy

    return 200 with permitted order fields
```

**Pseudocode illustrates design only.** In practice, you must check issuer, expiry, token type, sender constraints if applicable, protect request headers, and enforce all endpoint rules. `403_or_404_according_to_policy` highlights that you may conceal the existence of sensitive objects.

### TypeScript example: type-checked audience matching function

```typescript
type IntrospectionEvidence = {
  active: unknown;
  aud?: unknown;
  scope?: unknown;
  exp?: unknown;
};

type AuthorizationResult =
  | { allowed: true }
  | {
      allowed: false;
      reason: "inactive" | "wrong_audience" |
              "missing_scope" | "expired";
    };

function checkOrdersToken(
  response: IntrospectionEvidence,
  nowSeconds: number
): AuthorizationResult {
  if (response.active !== true) {
    return { allowed: false, reason: "inactive" };
  }

  const audience =
    typeof response.aud === "string"
      ? [response.aud]
      : Array.isArray(response.aud) ? response.aud : [];

  if (
    !audience.every((entry): entry is string => typeof entry === "string") ||
    !audience.includes("orders-api")
  ) {
    return { allowed: false, reason: "wrong_audience" };
  }

  if (typeof response.scope !== "string") {
    return { allowed: false, reason: "missing_scope" };
  }

  const grantedScopes = new Set(
    response.scope.trim().split(/\s+/).filter(Boolean)
  );

  if (!grantedScopes.has("orders:read")) {
    return { allowed: false, reason: "missing_scope" };
  }

  // Ví dụ này dùng hợp đồng AS-API bắt buộc trả exp.
  if (
    typeof response.exp !== "number" ||
    !Number.isFinite(response.exp) ||
    nowSeconds >= response.exp
  ) {
    return { allowed: false, reason: "expired" };
  }

  return { allowed: true };
}
```

The function only evaluates **a portion of metadata securely obtained via introspection**. It **does not itself perform TLS, AS authentication, issuer validation, token parsing, or data-object authorization**. An `allowed:true` result here is not enough to let the business handler run if the remaining protection layers have not been checked.

In the example, `exp` is mandatory under the application contract; **RFC 7662 does not require every introspection response to contain `exp`**. If the AS does not return `aud`, the RS must have equivalent evidence under the contract or reject under a strict audience policy.

## 10. Scope does not replace resource and audience

Suppose the Client has:

```text
Token T1:
  active = true
  aud    = [orders-api]
  scope  = orders:read

Token T2:
  active = true
  aud    = [billing-api]
  scope  = orders:read
```

At the Orders API, **only T1** passes the audience check. T2's `orders:read` scope does not turn a token intended for the Billing API into an Orders token.

This prevents **token substitution**: using a valid credential issued for **another purpose** at an unauthorized API.

Some systems design scopes tied to each resource, such as `orders:read` and `billing:read`. Even if the naming is easy to tell apart, the RS should still enforce audience validation per contract instead of assuming every token containing `orders` is intended for Orders.

### Do not confuse resource identifier with record ID

Resource indicator `https://orders.example.test/` usually represents the **Orders API**, not specific order `123`. Even when a token is for the Orders API and has `orders:read`, the RS must still check whether the user/client has permission to read order 123.

```text
token.aud    = [orders-api]
token.scope  = orders:read
token.sub    = user-123

request      = GET /v1/orders/456
order#456    = owner=user-456

result       = DENY
```

That is an **object-level authorization** concern. Proper audience checking by the RS keeps tokens from crossing API boundaries; object/tenant checks keep permissions from crossing data boundaries.

## 11. Resource identifier is not issuer, redirect URI, or introspection endpoint

Several URIs look similar but have different roles:

| Value | Example | Role |
| --- | --- | --- |
| **Issuer identifier** | `https://auth.example.test` | Domain issuing tokens |
| **Resource identifier** | `https://orders.example.test/` | Target API the client wants to access |
| **Audience** | `orders-api` | Target API confirmed by the AS in metadata |
| **Authorization endpoint** | `https://auth.example.test/authorize` | Where the client initiates an authorization flow |
| **Token endpoint** | `https://auth.example.test/oauth2/token` | Where the client exchanges a grant for a token |
| **Introspection endpoint** | `https://auth.example.test/oauth2/introspect` | Where the RS queries about a token |
| **Redirect URI** | `https://expense.example.test/callback` | Where the AS returns the authorization response to the client |
| **API endpoint URL** | `https://orders.example.test/v1/orders/123` | A specific operation on the resource |

**Do not send an opaque token to a resource URL as an introspection endpoint.** The RS must call the AS's separately configured introspection endpoint. Likewise, the AS must not treat a resource URI as a redirect URI for returning authorization codes.

The issuer is who issues the token; the resource identifier is where the token is intended to be used. One AS can issue tokens for multiple resources, and one RS may be allowed to accept multiple issuers under a governed identity policy.

## 12. Multiple Resource Servers and the confused deputy problem

Suppose the Orders API needs to call the Billing API to check payment status. The client sends a token **intended for the Orders API** to Orders:

```text
client --> Orders API: token aud=orders-api
Orders API --> Billing API: chuyển nguyên token đó  (sai nếu Billing không phải audience)
```

If the Billing API ignores audience, the Orders token could be accepted at Billing and produce access the client was never granted. This is a form of **cross-resource replay** and can contribute to a **confused deputy** vulnerability.

### Safer approaches

- The Orders API requests its **own access token for the Billing API** using an authorized workload identity.
- When acting on behalf of a user is truly needed, use a **token exchange/delegation** mechanism supported by the AS and RS with appropriate subject, actor, audience, and scope constraints.
- Do not forward incoming tokens to every downstream API by default.
- The Billing API always checks the **Billing audience**, issuer, scope, and its own data permissions.

An API Gateway may introspect on behalf of services, but each service must still ensure verified context is passed across a **secure trust boundary**, preventing clients from forging `X-Audience` or `X-User-ID` to bypass checks.

## 13. Resource identifier in multi-tenant architectures

A multi-tenant system may share a Resource Server:

```text
https://orders.example.test/tenant-a/orders
https://orders.example.test/tenant-b/orders
```

If both tenants are served by the **same Orders API**, the system can share the resource identifier `https://orders.example.test/` and audience `orders-api`, then enforce **tenant authorization** separately.

Another design may create a distinct resource identifier per tenant if that is a security boundary defined by AS/RS. This requires consistent registry, policy, and caching design.

**Do not infer “token has aud=orders-api ⇒ allowed to read every tenant of Orders API”.** Audience is the resource/API boundary; tenant is another authorization boundary.

### When tenant is inside the resource URI

Example per-tenant resource identifiers:

```text
https://orders.example.test/tenants/tenant-a
https://orders.example.test/tenants/tenant-b
```

The AS must check which tenant resource the client is permitted to request. The RS must verify granted metadata matches the policy protecting the target tenant and continue checking owner/role.

Do not construct a resource identifier from an unverified tenant string while bypassing the registry/allowlist, as this can lead to **tokens for another tenant** or **confused deputy**.

## 14. Handling resource and audience errors

### 14.1. AS rejects an invalid resource

RFC 8707 defines the OAuth error `invalid_target` when the target resource is invalid, unknown, or unacceptable under policy.

Example **token endpoint error**:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_target",
  "error_description": "Requested resource is not allowed"
}
```

This is an illustrative token request error; how the AS responds at the authorization endpoint must follow OAuth authorization error mechanisms, and **must not redirect to an unverified URI**. Do not use `invalid_target` to replace all other errors such as `invalid_scope` or `invalid_client`.

### 14.2. RS rejects wrong-audience token

If introspection returns:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["billing-api"]
}
```

The Orders API must reject it. A common API response per RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

If the token is for the Orders API but **lacks the scope** required by the endpoint, the RS typically returns `403 Forbidden` with `insufficient_scope`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

### 14.3. Missing audience in introspection

RFC 7662 specifies `aud` as an optional field. However, if the RS's policy requires audience:

- If the AS–RS contract **requires returning `aud`**, a missing field is a verification failure and must not be allowed.
- If the AS scopes introspection by caller/resource and provides another sufficiently strong audience guarantee, it may rely on that guarantee **under a verified contract**.
- If there is no evidence confirming the token is for the current RS, reject it.

**Do not use “RFC 7662 allows omitting `aud`” to infer that the RS must accept tokens lacking an audience.** That is the difference between **spec-compliant response syntax** and **sufficient evidence for security policy**.

## 15. Introspection caching must be resource-bound

To reduce calls to the AS, the RS may cache introspection metadata. However, caching must not turn a verification for the Orders API into valid evidence for the Billing API.

### Context-bound cache key

An illustrative model:

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  audience_policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Here:

- `trusted_issuer_id` comes from **trusted configuration**, not from the client.
- `resource_server_id` binds metadata to the verifying RS.
- `audience_policy_version` helps invalidate when audience acceptance rules change.
- `HMAC` avoids putting raw bearer tokens into cache keys that might be exposed in logs/monitoring.

This is an implementation choice, not a mandatory OAuth formula.

### TTL, expiration, and revocation

Suppose the AS returns `exp`:

```text
remaining = exp - trusted_now - clock_safety_margin
cache_ttl = max(0, min(configured_ttl, remaining))
```

If a token only has 6 seconds left, the RS should not hold `active=true` for 30 seconds just because the default cache TTL is 30. If `exp` is missing, the RS needs a bounded TTL per the AS contract.

When the AS revokes a token, an RS caching `active=true` **may still accept** the token during the remaining TTL window unless invalidated. Narrowing token audience reduces the impact of token leakage, but does not make **revocation instantaneous**.

**Do not cache introspection timeouts/HTTP 5xx as `active=true`.** Without still-valid evidence, the RS must fail closed.

### Negative caching and resource policy changes

Short caching of `active=false` can help mitigate junk-token flooding attacks, though you must account for newly issued tokens not yet replicated to introspection replicas. When the resource registry or audience policy changes, the cache must be invalidated or its policy version bumped so stale out-of-scope decisions are not reused.

## 16. Comparing opaque tokens with JWTs when checking resource identifiers

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Client specifies resource | `resource` parameter if AS supports RFC 8707 | Can also use `resource`; format-independent |
| RS verifies audience | Via AS introspection/trusted metadata | Via `aud` in JWT after verifying signature and claims |
| Where audience is issued | AS policy upon token issuance | Also AS; metadata may be embedded into JWT |
| Early revocation | AS changes status; RS sees on next introspection, modulo cache | JWT claims do not update automatically; needs short TTL, denylist, or extra lookup |
| Misconfiguration risk | RS ignores `aud` from introspection, cross-RS cache pollution | RS ignores `aud` or trusts unverified JWT |
| Permissions on order/tenant | Still evaluated by RS | Still evaluated by RS |

**Resource identifiers are not a feature exclusive to opaque tokens.** RFC 8707 tells the AS the target resource, while how the RS actually verifies audience depends on how the AS packages or provides token metadata.

### A JWT containing `aud` must also not be trusted immediately

If a client presents a self-crafted JWT with `aud=["orders-api"]`, the RS cannot trust that claim before verifying signature, algorithm, issuer, expiry, and token profile.

Similarly, an opaque token with an `orders_` prefix does not prove it is intended for the Orders API. Audience must come from **authoritative AS evidence** or an agreed verification mechanism.

## 17. End-to-end scenario: one client calling three APIs

**Context:** The **Commerce Aggregator** service calls the Orders, Billing, and Reports APIs, all using the same Authorization Server.

**Illustrative policy:**

| Client request | Resource identifier | Issued audience | Scope |
| --- | --- | --- | --- |
| Read orders | `https://orders.example.test/` | `orders-api` | `orders:read` |
| Read invoices | `https://billing.example.test/` | `billing-api` | `invoices:read` |
| Read reports | `https://reports.example.test/` | `reports-api` | `reports:read` |

### Correct flow

1. Commerce Aggregator requests token `T_orders` for the Orders resource, scope `orders:read`.
2. AS checks client and resource registry, issuing an opaque token with audience `orders-api`.
3. Aggregator calls Orders API; RS introspects `T_orders`, verifies active/audience/scope and tenant permissions.
4. When Billing is needed, Aggregator requests a **separate `T_billing` token** for the Billing resource.
5. Billing API only accepts `aud=billing-api` and appropriate scopes.
6. When Reports is needed, Aggregator uses a separate token with `aud=reports-api`.

### Failure scenario

Aggregator accidentally uses `T_orders` for the Billing API:

```http
GET /v1/invoices/456 HTTP/1.1
Host: billing.example.test
Authorization: Bearer <T_orders>
```

Introspection may return:

```json
{
  "active": true,
  "client_id": "commerce-aggregator",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

The Billing API must reject **even though `active=true`**, because the token is not intended for `billing-api`.

**Key takeaway:** a token must not automatically carry over to another API just because both APIs are operated by the same organization or share an AS. Resource indicators and audiences exist to make this boundary explicit.

## 18. Testing resource identifier and audience

### Test matrix

| Case | Expected outcome |
| --- | --- |
| Client sends valid and permitted Orders resource URI | AS may issue token bound to Orders audience |
| Resource is relative `/orders` | AS rejects because it is not an absolute URI |
| Resource has fragment `#x` | AS rejects |
| Resource not in registry / not permitted for client | AS rejects, possibly `invalid_target` |
| Client sends resource URL belonging to attacker domain | Does not auto-issue token / make network call to that domain |
| Client sends two permitted `resource` parameters | AS handles per multi-resource policy |
| Client requests Billing resource token using a code issued only for Orders | AS rejects resource expansion |
| Token `active=true`, `aud=["orders-api"]` arrives at Orders API | Passes audience layer, proceeds to scope/object checks |
| Token `active=true`, `aud=["billing-api"]` arrives at Orders API | RS rejects |
| Token `active=true`, missing `aud` when contract requires it | RS rejects |
| Token `aud` is number/object violating contract | RS rejects malformed metadata type |
| Token has right audience but missing scope | RS rejects, typically 403 |
| Token right audience and scope, but user belongs to another tenant | RS rejects |
| RS matches audience by hostname prefix | Test catches lookalike-domain risk |
| Gateway forwards client-supplied `X-Audience` | Service does not trust unprotected header |
| Token revoked after being cached active | Behavior within designed TTL/invalidation window |
| AS timeout, RS has no unexpired cache | RS denies access |
| Orders cached result used at Billing | Must be prevented by audience/policy context |
| Resource mapping changes while cache not invalidated | Cache must expire or policy version change |
| API changes hostname behind proxy/gateway | RS keeps checking configured logical audience, ignores Host header |
| Client Credentials token lacks user `sub` | RS applies workload permissions, does not fabricate fake user |

### Given–When–Then tests

```gherkin
Feature: Giới hạn opaque access token theo Resource Server

  Scenario: Token dành cho Orders API
    Given Authorization Server cấp token với aud=orders-api
    And introspection trả active=true và scope=orders:read
    When client gửi token đến Orders API
    Then Orders API có thể tiếp tục kiểm tra quyền trên đơn hàng
    And token không tự cho phép đọc mọi tenant

  Scenario: Token Orders bị dùng ở Billing API
    Given AS trả active=true với aud=orders-api
    When client gửi token đến Billing API
    Then Billing API từ chối vì audience không khớp
    And Billing API không thực hiện tác vụ được bảo vệ

  Scenario: Introspection không có bằng chứng audience cần thiết
    Given RS yêu cầu kiểm tra audience theo hợp đồng
    And introspection trả active=true nhưng thiếu aud
    And không có cơ chế tương đương được tin cậy
    When client yêu cầu API
    Then RS từ chối thay vì tự suy audience hợp lệ
```

`gherkin` only illustrates test ideas, not runnable test code in this lesson.

## 19. Design checklist for AS–Client–RS

- [ ] Canonical resource identifier for each API is managed in a registry.
- [ ] Every resource is an absolute URI without a fragment per RFC 8707.
- [ ] Clients may only request resources matching their registration/permissions.
- [ ] AS never fetches arbitrary resource URLs from client input and avoids SSRF paths.
- [ ] Resource requests and audience mappings are documented in the contract.
- [ ] When using Authorization Code, token requests do not expand resources beyond the authorized grant.
- [ ] When using Client Credentials, AS verifies workload permissions on the resource.
- [ ] With multiple resources, policies for multi-audience tokens vs. separate tokens are explicit.
- [ ] Token audience is stored/returned to the RS by the AS via a trusted verification method.
- [ ] RS matches audience exactly against the API's allowlist.
- [ ] RS never infers audience from scope, HTTP Host, token prefix, or client-supplied headers.
- [ ] RS checks issuer, active, expiry, scope, and object/tenant policy alongside audience.
- [ ] Introspection cache is namespaced by issuer, resource server, and policy.
- [ ] Cache TTL does not exceed token lifetime when `exp` is known; revocation lag is bounded.
- [ ] AS outages or invalid responses never turn into granted access.
- [ ] Tokens for API A are not arbitrarily forwarded to API B.
- [ ] Tests cover mismatch, missing audience, multi-resource, cross-API replay, and proxy/gateway.

## 20. Self-check questions

1. Is `resource` in an authorization request a client request or proof of authorization already granted by the AS?
2. How does a resource identifier differ from `aud` returned by the AS via introspection?
3. Per RFC 8707, may a resource URI contain a fragment? May a relative URI be used?
4. Is the AS required to allow every syntactically valid resource URI?
5. Why can't a token's audience be inferred solely from the `orders:read` scope?
6. What is wrong when a client uses an authorization code issued for Orders to request a Billing token?
7. When an RS receives `active:true` but `aud=billing-api` at the Orders API, what is the right decision?
8. Why can a multi-audience token increase the impact if the token is compromised?
9. Why does the right audience not allow user A to read orders belonging to user B?
10. With an introspection cache, what factors can delay token revocation?
11. Why shouldn't a Resource Server use the Host header as a default audience identifier?
12. How should a service wanting to call another downstream API handle its incoming token?

## 21. Takeaways

**Resource identifier** lets an OAuth client tell the Authorization Server **which protected resource** an access token is requested for. Under **RFC 8707**, the `resource` parameter uses an **absolute URI without a fragment** and must be evaluated by the AS against policy; it does not itself grant access. The AS can use this information to issue an **audience-restricted** token, reducing the risk of token misuse at other APIs.

In an **opaque access token** architecture, the Resource Server typically uses **RFC 7662 introspection** to retrieve token state and metadata. The RS must verify the audience asserted by the AS, not just `active:true`. Audience controls **which API may accept the token**, scope controls **which actions are granted**, and data policies control **whether the subject may access a specific record/tenant**.

Caching, expiration, revocation, and AS outage handling remain part of token security: **a token targeting the right resource that has been revoked, expired, or lacks permissions must still be rejected**.

### Standards references

- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): defines the `resource` parameter, resource URI, multiple resources, and the `invalid_target` error.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization, token endpoint, scopes, grants, and access token usage.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` and `aud` in introspection responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token transmission and `invalid_token` / `insufficient_scope` responses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted configured AS information and endpoints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying `aud` and issuer in JWT access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token scoping and modern OAuth security recommendations.
