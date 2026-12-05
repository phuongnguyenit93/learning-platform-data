# Gateway Audience

**Chapter:** Audience  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In an OAuth 2.0 system, many Clients call APIs through an **API Gateway** before requests reach business services. The Gateway may verify access tokens, enforce security policies, and route requests; sometimes it only acts as a reverse proxy. When designing **opaque access tokens**, the question to answer is: **should the token have the audience of the gateway or of the target API?**

There is no single answer right for every system. **Audience (`aud`) indicates the resource/Resource Server for which the token was issued.** If the gateway genuinely is the Resource Server at the security boundary, the token may target the gateway. If the gateway authenticates on behalf of multiple APIs, each API may have its own audience and the gateway must check against the **actual target API**. If the gateway merely forwards requests, the downstream Resource Server is responsible for verifying its own tokens.

The invariant is that **a token intended for API A must not be used to access API B merely because both pass through the same gateway**, nor should `active: true` in introspection be treated as sufficient to grant access. This lesson dives into gateway audience models, roles of the Authorization Server (AS) and Resource Server (RS), routing, introspection, token exchange, trust boundaries, caching, revocation, and fault tolerance.

## 1. Where does the Gateway sit in the OAuth 2.0 flow?

An example architecture has a single entry point `api.example.test`, sitting in front of `orders-api` and `payments-api`:

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque token"| G["API Gateway"]
    G -->|"GET /orders"| O["orders-api"]
    G -->|"GET /payments"| P["payments-api"]
    G <-->|"Token introspection"| AS["Authorization Server"]
    O -.->|"Kiểm quyền nghiệp vụ"| DB["Dữ liệu đơn hàng"]
    P -.->|"Kiểm quyền nghiệp vụ"| DP["Dữ liệu thanh toán"]
```

Different components have different responsibilities:

| Component | Responsibility |
|---|---|
| **OAuth Client** | Requests access tokens for the resources it needs to call, keeps tokens secret, and sends them over protected channels. |
| **Authorization Server** | Verifies grants, Clients, permissions, scopes, resources/audiences, and lifetimes; issues tokens; provides introspection to authorized callers. |
| **API Gateway** | Routes requests, handles edge authentication/authorization if designed as an RS or policy enforcement point; never manufactures permissions from the request. |
| **Backend Resource Server** | Verifies permissions for endpoints and business data, independently or via an explicit trust contract with the gateway. |

**A gateway is an infrastructure component, not automatically an audience.** Audience is determined by the **protected resource boundary** agreed upon by the AS and RSs, not simply the first hostname a Client connects to.

### Separating three questions

1. **Who receives the HTTP request first?** Possibly the API Gateway.
2. **Which resource was the token issued to call?** This is the **audience** question; it may be `api://orders`, `api://payments`, or `api://platform-gateway`.
3. **Who makes the authorization decision for the request and record?** Possibly both gateway and backend; requires a clearly defined policy.

The three answers do not necessarily point to the same component.

## 2. What exactly is audience?

In an **OAuth 2.0 Token Introspection (RFC 7662)** response, the `aud` field describes the **intended recipients of the token**. The value may be a string or a list of strings depending on the representation supported by the AS. `aud` is *protocol-optional* metadata, but a system needing secure audience binding must have an **AS–RS contract** ensuring the RS receives the necessary data.

Example of two different tokens:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "client_id": "orders-web",
  "exp": 1893456000
}
```

```json
{
  "active": true,
  "aud": ["api://payments"],
  "scope": "payments:read",
  "client_id": "billing-web",
  "exp": 1893456000
}
```

The URIs `api://orders` and `api://payments` are **illustrative system-defined resource identifiers**, not values mandated by OAuth. The AS and APIs must be strictly consistent about the values used.

### Distinguishing audience from other fields

| Field | Answers the question | Example |
|---|---|---|
| **`aud`** | **For which API/resource** was the token issued? | `api://orders`. |
| **`scope`** | **Which actions** can the token perform? | `orders:read`. |
| **`client_id`** | Which Client **requested/is bound to the token**? | `orders-web`. |
| **`sub`** | Which subject does the token represent, if any? | `employee-123`. |
| **`iss` / trusted AS source** | Who issued/manages the token? | `https://auth.example.test`. |
| **`active`** | Does the AS recognize the token as active? | `true` or `false`. |
| **`exp`** | When does the token expire, if provided? | Unix epoch seconds. |

**Do not replace audience checks with scope checks.** Two APIs can both use a scope named `read`, yet a token issued for one API does not thereby become a valid token for the other.

Audience is also **not a Client callback URL** and not synonymous with `client_id`. A token issued to Client `orders-web` may be intended for `orders-api`; the Client is not the Resource Server for that access token.

## 3. Four audience models with an API Gateway

Before configuring token checks, clearly choose which model the gateway is implementing.

### Model A — Gateway is the sole Resource Server at the edge

The AS issues tokens with audience `api://platform-gateway`. The gateway receives requests, introspects, checks audience/scope, and decides whether to admit requests to services in the trusted network.

```text
Client
  -- token aud=api://platform-gateway -->
Gateway (RS bảo vệ toàn bộ API công khai)
  -- request nội bộ có danh tính đã xác minh -->
Backend service
```

This model can fit when the gateway **is a mandatory authentication/authorization enforcement point**, backends do not accept direct requests from untrusted sources, and there is a contract protecting internal connections and identity payloads.

**Risk:** one shared audience across all routes makes it easy for a token meant for a less sensitive function to be tried on a sensitive route. The gateway must enforce **per-route scopes and policies**, and backends must enforce business permissions. Checking only `aud=api://platform-gateway` is **insufficient**.

If a backend needs to verify access tokens independently as its own RS, a token carrying only the gateway's audience is **not automatically** valid for that backend.

### Model B — Gateway checks tokens on behalf of individual APIs with distinct audiences

The AS issues token `aud=api://orders` for `orders-api`, and a different token `aud=api://payments` for `payments-api`. Based on the configured route, the gateway determines the **expected audience** and verifies the token before forwarding.

```text
Client
  -- GET /orders, token aud=api://orders -->
Gateway (điểm xác minh ở biên cho orders-api)
  -- request được xác minh -->
orders-api
```

Here, the gateway does not need an `api://gateway` audience merely because it receives requests first. It is performing **audience checking for the target Resource Server**. For example:

| External route | Target backend | Expected audience | Required scope |
|---|---|---|---|
| `GET /orders` | `orders-api` | `api://orders` | `orders:read` |
| `POST /orders` | `orders-api` | `api://orders` | `orders:write` |
| `GET /payments` | `payments-api` | `api://payments` | `payments:read` |
| `POST /payments/refund` | `payments-api` | `api://payments` | `payments:refund` |

**Benefit:** a token intended only for orders cannot be used to call payments, even when the gateway uses one shared public hostname.

**Prerequisites:** trusted route mapping, policies with no bypass paths straight to backends, and an explicit contract on whether backends rely on gateway verification or re-verify themselves.

### Model C — Gateway is only a reverse proxy or router

The gateway forwards requests without acting as the token verifier for APIs. Backend `orders-api` is the RS, self-introspecting and checking `aud=api://orders`.

```text
Client -- token aud=api://orders --> Gateway (proxy)
      -- giữ nguyên credential --> orders-api (RS xác minh)
```

When the gateway truly only forwards, **tokens do not have to carry the gateway's audience**. Still, the proxy must avoid leaking tokens via logs, redirects, header forwarding to foreign hosts, or untrusted routing. Backends must perform complete token verification and authorization.

### Model D — Gateway calls another backend using a new token

The gateway receives a token intended for resource A and needs to call resource B. If B is a separate RS, **do not pass the `aud=A` token as-is to B** hoping B will accept it. **OAuth 2.0 Token Exchange (RFC 8693)** may be used if supported by the AS and system, to obtain a new token with the appropriate audience/scope for B.

```text
Client -- token aud=api://orders --> Gateway / orders-api
                      |
             trao đổi token được phép tại AS
                      |
                token aud=api://payments
                      |
                  payments-api
```

Token exchange **does not automatically grant extra permissions**: the AS must authenticate the exchanging party and verify delegation, actor/subject, target, scope, permissions, and policy. Without token exchange, a separate service grant can be used when only service permissions are needed; never “reuse” a user token with the wrong audience.

## 4. Choosing audience when the Client requests an opaque token

The AS must know where the token will be used to apply resource constraints. When the AS supports **Resource Indicators for OAuth 2.0 (RFC 8707)**, the Client can request a resource via the `resource` parameter.

Example Authorization Code + PKCE request for the orders API:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Here `resource=https://orders.example.test` is an **absolute URI resource indicator** suitable for the example. It does not require the AS to use this exact string as `aud`; **how audience is represented in the token or introspection must follow the AS–RS contract**. A Client does not unilaterally pick an effective audience by sending an arbitrary URI.

### Request scope and resource are two separate proposals

- `scope=orders:read`: Client proposes read permission.
- `resource=https://orders.example.test`: Client proposes where the token will be used.
- AS checks Client/grant/policy, and may reject or grant only a narrower scope.
- Gateway/RS checks the **actually granted audience** and actually granted scopes, never using the two initial request values as proof.

RFC 8707 provides the extension error code `invalid_target` when the proposed resource is invalid, unrecognized, or not permitted. Do not assume every AS accepts a provider-specific `audience` parameter name; verify the deployed AS profile.

### Is one token for multiple audiences safe?

Introspection may describe multiple audiences, for example:

```json
{
  "active": true,
  "aud": ["api://orders", "api://reports"],
  "scope": "orders:read reports:read"
}
```

If the AS genuinely issues a token permitted for both RSs, each RS **can verify the presence of its own audience**. However, one token usable at multiple APIs increases the **blast radius when leaked**. Issue multiple audiences only when there is a legitimate need, consistent policy, and least privilege; prefer narrow-audience tokens whenever possible.

Do not interpret `aud=["api://orders","api://reports"]` as permission to access every gateway route. Each route still requires its corresponding scope and object permissions.

## 5. How does the Gateway verify audience via introspection?

With opaque access tokens, the gateway does not decode `aud` from the token string itself. When designed as the verification point, the gateway calls the AS's configured introspection endpoint and authenticates as an introspection caller.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant O as orders-api
    C->>G: GET /orders với Bearer opaque token
    G->>G: Match route -> expected aud api://orders
    G->>AS: POST /introspect (HTTPS, xác thực gateway/RS)
    AS-->>G: active=true, aud=["api://orders"], scope, exp
    G->>G: Kiểm active, issuer, aud, exp, scope
    alt Đúng audience và đủ điều kiện
        G->>O: Request qua kênh nội bộ được bảo vệ
        O->>O: Kiểm phân quyền nghiệp vụ
        O-->>G: Kết quả
        G-->>C: Kết quả được phép
    else Sai audience hoặc token inactive
        G-->>C: 401 Unauthorized
    else Introspection không sẵn sàng
        G-->>C: Không cấp quyền, có thể 503
    end
```

Client sends:

```http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_DEMO_RANDOM_SECRET
```

Gateway determines route `GET /orders` maps to audience `api://orders`, then introspects:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-gateway-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_SECRET&token_type_hint=access_token
```

AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`exp` is a Unix epoch in seconds, an illustrative example; not the current expiration of a real token.** Per RFC 7662, the `active` field is required in a valid introspection response, whereas `aud`, `scope`, `iss`, and `exp` are optional in the standard. If the gateway contract requires audience, the AS omitting `aud` must be handled as **missing evidence**, never treated as usable across all APIs.

### Checks the gateway must perform

1. **Trust only the right AS/issuer** configured for the token domain, tenant, or route; verify HTTPS and certificates.
2. **`active` must be Boolean `true`**. HTTP 200 does not prove the token is valid if `active: false`.
3. **Match audience per defined route**: a token for `api://payments` must not be accepted at `GET /orders`.
4. **Check scope per operation**: `GET /orders` requires `orders:read`; do not treat `orders:read-all` as equivalent implicitly.
5. **Check expiry/bindings**: `exp`, `nbf`, token type, sender-constraining when the contract applies.
6. **Pass trusted context to backends**, or let backends re-verify; never require backends to trust Client-declared headers.
7. **Do not skip business permissions**: backends must still check tenant, ownership, and conditions on specific records.

An `active: true` response with the wrong audience **must be rejected** even if the token is unexpired and has a matching-looking scope.

## 6. Which audience should be matched at each route?

**Route configuration** is the source of expected audience, not `Host`, `X-Forwarded-Host`, `X-Target-Service`, or a target URL self-set by the user in a header.

Example policy configuration:

```yaml
routes:
  - path: /orders
    methods: [GET]
    service: orders-api
    expected_audience: "api://orders"
    required_scopes: ["orders:read"]
  - path: /orders
    methods: [POST]
    service: orders-api
    expected_audience: "api://orders"
    required_scopes: ["orders:write"]
  - path: /payments
    methods: [GET]
    service: payments-api
    expected_audience: "api://payments"
    required_scopes: ["payments:read"]
```

This is an **illustrative configuration**, not the schema of a specific gateway product. For dynamic routes, the gateway must resolve the **actual routed target resource** before verifying audience and ensure authorization middleware cannot be bypassed via path variants, URL encoding, or rewrite rules.

### Do not match substrings

Wrong example:

```typescript
const aud = "api://orders-admin";

// SAI: audience dành cho orders-admin không phải orders.
const allowed = aud.includes("api://orders"); // true
```

Right example is **matching the full identifier** within a parsed and type-checked audience set:

```typescript
function parseAudiences(value: unknown): ReadonlySet<string> | null {
  if (typeof value === "string" && value.length > 0) {
    return new Set([value]);
  }
  if (Array.isArray(value) &&
      value.length > 0 &&
      value.every((v) => typeof v === "string" && v.length > 0)) {
    return new Set(value);
  }
  return null;
}

const audience = parseAudiences(["api://orders"]);
const canUseForOrders = audience !== null && audience.has("api://orders");
// true
```

Do not use `startsWith`, wildcards, or URI normalization not agreed upon by AS/RS. For instance, `https://orders.example.test` and `https://orders.example.test/` may be **two distinct strings in the audience contract**; if the system wants them equivalent, normalization must be defined and tested at **both AS and RS**, avoiding URL parsing bugs and confused deputies.

## 7. Gateway middleware: checking active, audience, and scope together

A token-checking algorithm at the gateway can be described as follows:

```text
function gateway_authorize(request):
    route = trusted_route_match_and_normalize(request)
    if route not found:
        return 404_or_deny_by_policy

    bearer = extract_single_bearer_from_authorization_header(request)
    if bearer missing_or_malformed:
        return 401

    info = valid_permitted_cache_for_AS_and_route(bearer, route)
    if info absent:
        result = call_configured_AS_introspection(bearer)
        if result.network_error_or_HTTP_error:
            return 503                 # Không có kết luận active
        if not valid_JSON_with_boolean_active(result):
            return 503
        info = result.body
        cache_only_if_policy_permits(result, info)

    if info.active is not boolean_true:
        return 401
    if not trusted_AS_and_tenant_match(route, info):
        return 401
    if not exact_audience_present(info.aud, route.expected_audience):
        return 401
    if not required_time_claims_valid(info):
        return 401
    if not sender_binding_valid_if_required(request, info):
        return 401
    if not required_scopes_present(info.scope, route.required_scopes):
        return 403

    verified_identity = build_internal_identity_context(info, route)
    return forward_via_authenticated_channel(route, verified_identity)
```

The pseudocode assumes the gateway **is delegated token verification for the target RS**, with an explicit metadata contract with the AS. In a pure proxy model, verification lives at the backend RS instead of the gateway. In a gateway-as-sole-RS model, `route.expected_audience` may be the gateway's identifier by design, yet route policies and permission checks still must not be skipped.

### Mandatory configuration decisions

| Situation | Security action |
|---|---|
| `active: false` or token expired. | Reject token, typically HTTP 401. |
| `active: true`, `aud=["api://payments"]` while route is `GET /orders`. | Reject wrong audience, do not forward. |
| `active: true` but `aud` missing under a contract requiring audience. | Deny access; alert AS–gateway config issue. |
| `active: true`, right audience, missing scope. | Reject operation, typically HTTP 403. |
| Introspection JSON fails schema or AS unreachable. | Deny access, possibly HTTP 503 if dependency failure. |
| Route has no configured policy or ambiguous match. | **Deny by default**; never fall back to a shared audience. |

## 8. Gateway to backend: the trust boundary does not stop at audience

Even when the gateway has verified the right audience and scope, **should the backend trust that result?** Only when the architecture establishes a genuine trust boundary.

### Approach 1 — Backend verifies tokens itself

The gateway forwards the bearer token over a protected transport to the backend RS. The backend introspects or verifies by an allowed method and **checks the backend's own audience**. This design is straightforward for permissions, though it adds check count/latency unless optimized.

If a token only carries `aud=api://platform-gateway`, backend `orders-api` must not treat that token as intended for `api://orders` merely because the request came from the gateway. Either update the audience contract or use another internal delegation mechanism.

### Approach 2 — Gateway verifies and issues a trusted internal context

The gateway checks the token, then forwards **verified identity/permission information** over a protected gateway→backend channel. Options include:

- Internal mTLS and network policy allowing only identified gateways to call backends;
- Signed/authenticated context bound to issuer, internal audience, expiry, and route;
- Service mesh / API platform mechanisms with an explicit identity assertion contract.

Backends must **reject untrusted direct traffic** and must not treat external Client-supplied `X-User-Id`, `X-Client-Id`, or `X-Scopes` as verified data. The gateway must **strip caller-supplied identity headers** before inserting internal context.

**Important:** backends retain responsibility for **record-level authorization**. The gateway may know `orders:read` but usually lacks enough data to know whether an employee is authorized to read order 42 of another tenant.

### Approach 3 — Token exchange for independent backends

When the backend is an independent RS or the gateway must call multiple services with different permissions, using a new token with the **right audience** is often cleaner:

```text
Incoming token:
  aud = api://orders
  scope = orders:read

AS token exchange theo chính sách:
  subject_token = incoming access token
  target resource = https://reports.example.test
  requested scope = reports:read

Resulting token (nếu AS chấp thuận):
  aud = api://reports
  scope = reports:read
```

Switching access from orders to reports **is not automatically allowed just because the gateway calls token exchange**; the AS must verify delegation rights, actor, new audience, and constraints. In many cases, this exchange request will be **rejected** if no suitable grant exists.

### Special note for sender-constrained tokens

If access tokens are bound with mTLS or DPoP, having the gateway terminate TLS or rewrite URLs when proxying can affect **how sender proof is verified**. Never simply read `active: true` and ignore sender binding. The architecture must define where mTLS/DPoP is verified, how trusted context is forwarded, and whether backends require new tokens/proofs.

## 9. Multiple issuers, tenants, and deployment environments

Audiences may share names across environments or tenants:

```text
Environment A:
  issuer = https://auth.staging.example.test
  audience = api://orders

Environment B:
  issuer = https://auth.example.test
  audience = api://orders
```

A token with audience `api://orders` in staging **must not** work in production just because the audience string matches. The gateway must verify the **source AS/issuer** and tenant boundary per policy.

Mistakes to avoid:

- A gateway serving multiple tenants using **one introspection config/allowlist** without distinguishing issuer and tenant.
- Trusting `iss` or `tenant` sent by the Client in headers to decide which AS a token gets sent to.
- Trusting every AS in the system to issue tokens for every backend.
- Merging introspection caches across issuers when token strings might collide or source attribution is lost.

**The token lookup key may need context** `(trusted_issuer, tenant, token_digest)`, and authorization decisions must bind to route/audience rather than solely the token digest.

## 10. Introspection caching at the gateway: benefits and risks

A gateway is often a high-traffic choke point. Introspecting every request can make the AS a bottleneck or availability dependency. Caching reduces latency but **extends the window during which stale status results are used**.

### Safe caching policy

1. **Obey AS directives**: if the response has `Cache-Control: no-store` or the contract prohibits caching, do not store the result.
2. **Isolate trust context**: cache by token and issuer/tenant/introspection caller; never let a result from AS A be used for AS B.
3. **Never skip audience check after a cache hit**: every new request must still match audience against the target route; a token cached active for `orders-api` does not grant calls to `payments-api`.
4. **Bound TTL** by policy, `exp`, and revocation lag requirements. If `exp` is missing, use a finite TTL per trusted contract or query online.
5. **Do not store raw tokens in exposed logs/keys**. Use HMAC/digest for cache keys; protect metadata responses.
6. **Never cache connection errors as active state**. Timeouts, HTTP 5xx, and schema-invalid JSON responses are not `active: true`.
7. **Consider invalidation** when the AS revokes tokens or disables Clients/tenants; invalidation events must be reliable.

Example TTL formula when the AS permits caching:

```text
remaining_token_lifetime = max(0, exp - now)
effective_ttl = min(
    local_max_cache_ttl,
    AS_permitted_cache_ttl,
    remaining_token_lifetime
)

if response_is_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` is a header/contract limit if present, **not a default RFC 7662 field**. If a token has 8 seconds left before expiry while the gateway caches `active: true` for 60 seconds, the gateway could admit requests after the token expires — a security bug.

### Revocation lag

A token for `api://payments` may be revoked by the AS immediately when theft is suspected, while the gateway caches `active: true` for 30 seconds. Without invalidation, the gateway may keep accepting it until the cache expires. “Immediate revocation” requirements must be translated into an acceptable SLA/lag and tested in practice.

## 11. Fail closed and errors at the gateway

The gateway must distinguish between a **rejected token** and **lack of token verification evidence**.

| Situation | Conclusion | Typically appropriate response |
|---|---|---|
| No Bearer token or invalid token. | No accepted credential present. | **401 Unauthorized** with `WWW-Authenticate: Bearer` when appropriate. |
| Token `active: false`. | AS does not recognize token as active. | **401 Unauthorized**. |
| Token `active: true` but audience mismatches route. | Token is not intended for this resource. | **401 Unauthorized** per token policy; do not forward. |
| Token active, right audience, missing required scope. | Token verified but lacks action permission. | **403 Forbidden**, possibly `insufficient_scope`. |
| Token active, right scope/audience, backend denies record. | Lacks business authorization. | **403 Forbidden** or code per backend policy. |
| Introspection timeout / AS returns 5xx. | Status not yet verified. | **Deny access**, typically **503 Service Unavailable**. |
| AS rejects gateway credentials at introspection endpoint. | AuthN/AuthZ error between gateway and AS. | Deny access; fix config, monitor incident. |
| Unknown target route or missing audience config. | No trusted policy. | Deny by default; never fall back to a shared audience. |

Example 401 when token is wrong/not intended for the API:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example 403 when scope is missing:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

**Fail closed** means denying access when valid evidence is lacking; it **does not require returning HTTP 401** for infrastructure failures. 503 can be better when the AS is unavailable because the Client did not necessarily send a bad token.

Operational measures: bounded timeouts, retries with backoff/jitter where suitable, circuit breakers, concurrency limits, monitoring introspection outcomes and wrong-audience rejection rates. Never enable a mode that “lets all requests through when AS fails”.

## 12. Comparing opaque and JWT access tokens at the gateway

Audience is a **token-format-independent** security rule:

| Aspect | Opaque access token | Self-contained JWT access token |
|---|---|---|
| How gateway learns audience | Typically from AS introspection. | Can come from `aud` claim in a JWT whose signature and related claims are verified. |
| Checking active/revoked status | AS can return `active` on introspect; cache affects freshness. | Local signature/`exp` check does not detect revocation automatically; may need extra status check. |
| Risk of wrong API | Token meant for A accepted at B if `aud` check skipped. | Same as opaque; valid signature **does not replace audience check**. |
| Secrecy protection | Opaque hides metadata from holders of the raw string. | Signed JWTs usually have readable payloads; signing does not encrypt data. |
| Verification latency | May depend on network and AS. | Can verify at gateway, but requires managing issuers/keys/JWKS and policy bindings. |

**Do not trust `aud` in an unverified JWT**; likewise, do not trust `aud` sent by a Client alongside an opaque token in a custom header. Only use metadata from a trusted AS/issuer source per the verification contract.

## 13. Testing audience for the gateway

Suppose the gateway has two routes:

- `GET /orders`: expected audience `api://orders`, required scope `orders:read`.
- `GET /payments`: expected audience `api://payments`, required scope `payments:read`.

| Scenario | Expected outcome |
|---|---|
| Active token, `aud=["api://orders"]`, `scope=orders:read` at `GET /orders`. | Gateway passes token step; backend proceeds to check data permissions. |
| Same token at `GET /payments`. | **Reject wrong audience**, even though both routes pass through one gateway. |
| Active token, `aud=["api://payments"]` at `GET /orders`. | Reject token not intended for orders API. |
| Active token, `aud=["api://orders"]` without `orders:read`. | Reject insufficient scope, typically 403. |
| Active token, right audience, `exp <= now`. | Reject expired token. |
| Token `active: false` even if audience and scope previously matched. | Reject, typically 401. |
| Active token missing `aud` when route requires audience. | Deny access; raise integration alert. |
| `aud` has wrong type, e.g., number or JSON object. | Deny access; do not coerce types arbitrarily. |
| `aud=["api://orders-admin"]` on route `api://orders`. | Do not admit via prefix/substring match. |
| Token issued by staging AS, `aud=api://orders`, calling production gateway. | Reject wrong issuer/trust domain. |
| Client sends `X-Expected-Audience: api://payments` on orders request. | Ignore self-declared value; take audience from route policy. |
| Cached active token from orders route used by Client to call payments. | Check audience for payments route and reject. |
| Gateway finds no matching route/policy. | Deny by default, never skip token checks. |
| AS timeout, gateway lacks permitted unexpired cache. | Do not forward to backend, handle dependency failure. |
| Gateway forwards Client-sent `X-User-Id`. | Stripped/untrusted; backend receives only trusted context. |
| Gateway uses `aud=A` token to call independent backend B. | Backend B rejects or requires another token exchange/credential with `aud=B`. |

### Practical case: same gateway but wrong audience

**Context:** Gateway `api.example.test` has two routes `/orders` and `/payments`. The AS issues an opaque token to `orders-web` with `aud=["api://orders"]`, `scope="orders:read"`. A developer checks only `active: true` and lets all routes through.

**Vulnerability:** the orders app's token can be tried against payments if the gateway does not check audience per route. If endpoints also use generic scopes like `read`, the risk of **cross-resource token substitution** rises sharply.

**Remediation design:** define expected audience per configured route, perform exact matching on AS introspection metadata, check operation-specific scopes, enforce business authorization, and isolate backends from unauthenticated requests.

**Self-check questions:**

1. **Must the Gateway receiving the first request require `aud=gateway`?** No. It depends on whether the gateway is the target RS or verifies on behalf of downstream RSs.
2. **Does a token with `aud=api://orders` work for `api://payments` because they share a hostname?** No.
3. **Is `active: true` enough to route a request?** No; audience, scope, expiration, issuer, and other conditions must be checked.
4. **If the gateway only forwards, who checks audience?** The target RS, unless the system explicitly delegates verification to the gateway via a secure contract.
5. **What must a gateway do to call API B when holding a token intended for API A?** Use a token with the right audience obtained through an AS-authorized grant/exchange, rather than forwarding a wrong-target token.

## 14. Deployment checklist and takeaways

Before taking a gateway to production, verify:

1. **Clear architecture chosen**: gateway as RS, verifying on behalf of individual APIs, or pure reverse proxy.
2. **Expected audience defined** per API/route or for the gateway as RS under contract with the AS.
3. **Issuer and tenant bound**; do not trust any token solely on a matching `aud` string.
4. **Verified `active`, audience, scope, and expiry** from trusted introspection or equivalent verification source, never from Client-declared headers.
5. **Route mapping protected** against rewrite/path bypasses with deny-by-default when policy is missing.
6. **Gateway→backend contract defined**: backend self-verifies, receives authenticated context, or receives a new right-audience token; always checks record permissions.
7. **Sender binding checked** when using mTLS/DPoP; proof is not lost during proxying.
8. **Caching and revocation verified**: finite TTL, never exceeding `exp`, honoring `no-store`, revocation lag measured.
9. **AS outages rehearsed**: timeouts/5xx never turn into allow; logs contain no bearer tokens, sensitive metadata, or introspection credentials.
10. **Cross-route/cross-tenant/cross-issuer tested**, including tokens used against the wrong backend.

**Remember:** Gateway audience is not determined by the gateway's name, but by the **Resource Server role and protected resource contract**. A gateway may verify `aud` on behalf of target APIs, yet must never turn every token passing through it into a token usable for every route. **Opaque tokens + introspection** provide authoritative state lookup; actual security still depends on checking audience, scope, expiration, revocation, trust boundaries, and business authorization.

### Standards references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
