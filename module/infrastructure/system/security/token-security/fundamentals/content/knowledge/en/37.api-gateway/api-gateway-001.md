# Should the Gateway Verify or Forward Tokens?

In a system with an API Gateway, a request typically passes through the gateway before reaching services such as `orders-api`, `payments-api`, or `profile-api`. When a client sends an access token, you must clearly decide: **does the gateway verify the token, does it forward the token to downstream services, and who is responsible for final authorization?** This is a decision about the system's **trust boundary**, not merely configuring the forwarding of an HTTP header.

This lesson belongs to the **API gateway** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The focus is on protecting the token lifecycle and usage permissions in a multi-service architecture, building on knowledge of JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0, and OpenID Connect (OIDC).

After this lesson, you will be able to:

- Explain the difference between **token authentication**, **API-level authorization**, and **resource-specific authorization**.
- Choose among models where the gateway only forwards, verifies then forwards, passes an identity context, or exchanges tokens for downstream services.
- Identify who needs to validate the signature, issuer, audience, expiration, scope, revocation status, and actual access permissions.
- Design secure identity propagation through the gateway, handle expired/stolen tokens, and test failure paths.

## 1. Token Path and Trust Boundaries

Consider an e-commerce application with three components:

1. **Authorization Server (AS) / Identity Provider (IdP)** issues access tokens via OAuth 2.0 flows, possibly accompanied by an ID token when using OIDC.
2. **API Gateway** is the external entry point, routing `/orders/**` to `orders-api` and `/payments/**` to `payments-api`.
3. **Resource Server** (backend API service) executes business logic, owns data, and decides whether a user has permission to read order 123.

The client sends a request:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

A common flow when the gateway verifies and then forwards the access token:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Authorization Server
    participant O as orders-api
    A-->>C: Issue access token
    C->>G: GET /orders/123 + Bearer token
    Note over G: Verify token and /orders route policy
    G->>O: Forward request + access token
    Note over O: Verify token and permission for order 123
    O-->>G: 200 OK or 403 Forbidden
    G-->>C: Return response
```

With a **signed JWT**, the gateway usually verifies it locally using trusted public keys and a cached JWKS key set; it does not need to call the AS on every request. With an **opaque token**, the gateway or backend usually has to call an **introspection** endpoint (or use an equivalent verification mechanism provided by the AS). The AS → client arrow in the diagram represents token issuance prior to calling the API; it does not mean the gateway must contact the AS every time.

Three independent questions must be answered in the design:

| Question | Example | Responsible Party |
|---|---|---|
| **Is the token valid?** | Valid signature? Do `iss`, `aud`, `exp` match? Is an opaque token still `active`? | Gateway, backend, or both depending on the trust model |
| **Is the token authorized to call this route?** | `GET /orders` requires `orders:read`; `POST /orders` requires `orders:write` | Often checked early at the gateway; the backend can re-check |
| **Does the principal have permission for this resource?** | Is user A allowed to view order 123 belonging to user B? | **The backend that owns the business logic** and related data |

**Crucial distinction:** a valid token only proves the attributes asserted by the issuer and that usage conditions match. It does not by itself prove that the token holder has permission to access *every* order, every tenant, or every service operation.

## 2. Token Types a Gateway May Encounter

Two classifications that are easily confused:

| Perspective | Token Type | Implications for the Gateway |
|---|---|---|
| **Intended use** | **Access token** | Presented by the client to an API (resource server); the gateway may verify and forward it according to policy |
| | **Refresh token** | Used to request a new access token at the authorization server; must not be forwarded to business APIs |
| | **ID token (OIDC)** | Confirms the authentication event and identity information for the client; **must not be used in place of an access token to call APIs** |
| **Format/reference type** | **JWT** | Token containing claims; if it is a signed JWT, signature and claims must be verified, not merely Base64URL-decoded |
| | **Opaque token** | A string with no locally verifiable meaning to the resource server; typically requires introspection or a verification API provided by the AS |

**JWT and access token are not synonymous**: an access token can be a JWT or opaque. Similarly, an ID token is typically a JWT, but it has a different purpose and `audience` than an access token. A JWT with a valid signature must still be rejected if it was issued for a different client or API.

A Bearer token is a credential where **anyone who possesses the token can present it** within the token's granted permissions. Token exposure can lead to replay; a digital signature only protects integrity and does not prevent someone who stole the token from using it. With **sender-constrained token** mechanisms such as mTLS-bound access tokens or DPoP, the recipient must also verify proof binding the token to the sender's key.

## 3. Four Ways to Organize Responsibility at the Gateway

### 3.1. Forward Only; Backend Verifies

The gateway acts as a router: it preserves `Authorization: Bearer ...` and sends the request to `orders-api`. The backend must perform full authentication and authorization. The gateway must not declare a request authenticated simply because an Authorization header is present.

**Appropriate when:** each backend is an independent resource server with reliable token validation; the gateway mainly handles reverse proxying, routing, and rate limiting. **Risk:** if one backend forgets to verify or a path changes, the system has a vulnerability. The gateway also lacks principal information to enforce policies early.

### 3.2. Gateway Verifies Then Forwards the Access Token

The gateway verifies the token, enforces route/HTTP-method policies, and forwards the **original access token** to the backend. The backend **continues to verify** necessary conditions and controls access to data.

**Appropriate when:** you want to block invalid requests early while preserving independent security boundaries across services. This is often an easily auditable choice for multi-service APIs.

For example: the gateway requires `aud` to contain `orders-api` and `scope` to include `orders:read`; the backend continues by checking whether the user is allowed to view order 123. Backend re-verification is not redundant: it protects against requests bypassing the gateway via another path, gateway misconfiguration, or business policies more complex than scopes.

### 3.3. Gateway Verifies Then Passes **Identity Context** Instead of the Token

The gateway verifies the access token, then passes authenticated information such as `subject`, `tenant`, and `scopes` through an internal context mechanism. The backend relies on this mechanism if the architecture allows delegating authentication to the gateway.

**Mandatory conditions:** the backend only accepts context from a trusted gateway; there is no external path directly into the backend; internal connections are authenticated/protected (e.g., mTLS); all client-supplied identity headers are stripped or overwritten; the context is bound to the request and, when appropriate, signed or origin-verified. The backend must still perform business authorization.

Do not simply trust `X-User-Id: 42` or `X-Roles: admin` because **the client can also forge those headers**. If any link in this chain is skipped, this model easily leads to identity spoofing.

### 3.4. Gateway Exchanges the Token Before Calling Downstream

The gateway can use an appropriate **token exchange**/delegation flow to obtain a new access token with an `audience` and permissions tailored to the target service, instead of using one broad token for every backend. The exchanged token must be issued by a trusted AS; modifying the payload and re-signing it arbitrarily does not constitute a standard delegation flow.

For example, the client presents a token intended for the gateway, and the gateway obtains a token exclusively for `payments-api` with scope `payments:charge` according to granted policy. `payments-api` verifies the new token, subject identity, delegation context, and permission for the transaction.

**Appropriate when:** you need to isolate audiences, downscope privileges, or propagate controlled delegation context across domains. **Trade-off:** introduces delegation management, latency, caching, expiry, and token-exchange error handling.

| Model | Who Verifies at the API Layer? | What Does the Backend Receive? | Key Considerations |
|---|---|---|---|
| Forward only | Backend | Original access token | Every backend must verify properly |
| Verify + forward | Gateway and backend | Original access token | Shared understanding of issuer/audience; backend still enforces object authorization |
| Verify + context | Gateway; backend verifies context origin | Authenticated identity/permissions | Trusted channel, spoofing prevention, and bypass prevention |
| Token exchange | Gateway verifies inbound; backend verifies new token | Access token tailored to the backend | Design delegation, audience, and downscoped permissions |

There is no universal rule that a gateway may **only** verify *or* **only** forward: in practice, a gateway can **both verify and forward**, and the backend remains responsible for protecting its own resources.

## 4. What Must the Gateway Verify?

### 4.1. JWT Access Token

Suppose a JWT access token has the following illustrative payload:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "client_id": "web-frontend",
  "exp": 1893456000,
  "nbf": 1893452400,
  "iat": 1893452400,
  "jti": "access-7b2d"
}
```

These timestamps are illustrative only. The gateway must not treat a decoded payload as trustworthy until the entire token has been verified.

Practical checklist:

1. **Issuer and signature:** only accept `iss` values in the trusted configuration list; fetch public keys from the JWKS configured for that issuer; verify the signature using algorithms **fixed as allowed by policy**, rather than blindly following the `alg` proposed by the token. Reject `alg=none` in contexts requiring a signed JWT.
2. **Keys and key rotation:** use `kid` to select a key within the trusted JWKS set; cache and refresh keys in a controlled manner. Never allow `kid`, `jku`, `x5u`, or URLs inside the token to cause the gateway to fetch keys from an arbitrary host chosen by the sender.
3. **Issuer and audience:** match `iss` exactly and require `aud` to contain the resource server appropriate for the route. A valid signature with `aud=profile-api` must not be used to call `orders-api`. With multiple issuers/tenants, bind explicit issuer–key–audience configurations; do not allow key substitution across issuers.
4. **Time bounds:** require `exp` to be unexpired; check `nbf` and any necessary `iat` constraints. If clock skew is applied, keep it tightly bounded by policy; do not extend validity indefinitely.
5. **Token type and purpose:** when the token profile includes `typ` or a claim identifying the token type, enforce the exact rule; do not accept an ID token or refresh token as an access token. A generic JWT decoding library is not enough to determine intended usage.
6. **Route policy:** check scopes/permissions matching **method + route**, in addition to `aud`. For example, `GET /orders/123` requires `orders:read`, and `POST /orders` requires `orders:write`.
7. **Additional context:** if tenant, client, `cnf` (sender constraint), or revocation status checks are required, verify them via a specifically designed mechanism. `jti` is only a token identifier and **does not automatically mean** the token has been checked for revocation.

A token with `scope=orders:read` only indicates permissions granted at the corresponding scope level; it does not prove the user can view *any* order. Ownership, tenant, and ACL policies live at the resource layer of `orders-api`. Explicitly define the scope format (space-delimited string or issuer-defined format) and avoid substring checks like "contains `read`".

### 4.2. Opaque Access Token

An opaque token has no trustworthy payload for the gateway to read on its own. If the AS supports OAuth 2.0 introspection, the gateway sends the token to the protected endpoint, authenticates itself as required by the AS, and receives the corresponding data:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "web-frontend",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

After receiving `active: true`, the gateway **must still** check `audience`, `scope`, expiration, and context policies based on the data provided by the AS. Do not assume every introspection server returns all claims: if a field needed for a decision is missing, there must be a deny policy or an explicitly designed supplementary mechanism.

Operational choices to define:

- **Latency and availability:** introspection is a call dependent on the AS. On connection loss/timeout, do not automatically allow unauthenticated requests (**fail closed**).
- **Caching:** results may be cached for a short, bounded time, but the cache duration must not exceed token expiration and must account for revocation latency targets. Caching `active: true` for too long lets revoked tokens continue to work.
- **Channel security:** introspection uses HTTPS; the gateway stores its own credentials securely; never log raw tokens or sensitive payloads.
- **Backend responsibility:** if the gateway forwards opaque tokens to the backend, the backend needs its own verification method or an explicit trust mechanism with the gateway. The backend cannot "read claims" from an arbitrary opaque string.

## 5. Audience, Scope, and Permissions with Multiple Backends

**Audience (`aud`)** answers "for **which resource server** was the token issued?", while **scope** expresses the granted permission boundaries. These are two complementary layers of checks.

Example of the same user calling two APIs:

| Request | Expected Audience | Minimum Scope | Who Verifies Record-Level Permission? |
|---|---|---|---|
| `GET /orders/123` | `orders-api` | `orders:read` | `orders-api` |
| `POST /orders` | `orders-api` | `orders:write` | `orders-api` |
| `GET /payments/555` | `payments-api` | `payments:read` | `payments-api` |

Do not accept just any JWT with a valid signature across all services. If the system intentionally issues an access token with multiple audiences, **each** resource server must still verify that it is an allowed audience; also weigh the blast radius if the token is stolen. Token exchange or narrow-audience tokens can reduce unintended usage scope.

In systems where the token only has an audience for the gateway, backends **should not** assume that token is also meant for them. You must define a trusted delegation model (such as the gateway acting as the resource server and passing verified context) or exchange the token for a backend audience. Avoid turning audience-check "exceptions" into a habit of skipping audience checks across all services.

Another anti-pattern is deciding permissions solely from the path: `GET /orders/123` passed the `orders:read` scope check, yet `orders-api` must still verify whether `sub=user-42` is allowed to access order 123, belongs to the right tenant, and meets data-state rules. Never rely on a client-passed `userId` in query/path parameters to replace the verified principal.

## 6. Secure Header Forwarding and Identity Context

### Forwarding the Original Access Token

In a verify-and-forward gateway model, preserve the required token in a single valid Authorization header over TLS to the backend. Avoid putting tokens in URLs, query strings, or logs. The gateway must handle ambiguous Authorization headers (such as duplicate headers or malformed syntax) consistently and reject cases where credentials cannot be uniquely determined.

Do not forward ID tokens or refresh tokens to business backends. Do not issue overly broad tokens just for "microservice convenience." If the gateway calls downstream **on behalf of the gateway itself** (machine-to-machine), clearly separate service credentials from user permissions; downstream services must not confuse a service identity with user delegation.

### Passing Identity via Internal Headers

Suppose a client sends a request containing:

```http
GET /orders/123 HTTP/1.1
Authorization: Bearer <access-token>
X-Authenticated-User: admin
X-Authenticated-Scopes: orders:write
```

If the gateway simply forwards the two `X-Authenticated-*` headers and the backend trusts them, the sender escalates their own privileges. In an internal-context propagation model, the gateway must **strip or overwrite** all headers that could represent identity before constructing context from the **verified** token. At the same time:

1. Block direct access to the backend from untrusted networks and authenticate the gateway → backend connection (prefer mTLS when appropriate).
2. Establish verifiable origin/context rules; consider signed, short-lived context messages bound to the request in multi-proxy/multi-hop environments.
3. Never grant administrative rights merely because of a free-form `X-Roles` header. The backend must enforce agreed-upon policies and check resource permissions.
4. Separate tracing headers (`traceparent`, correlation ID) from identity headers. A trace ID is not proof of authentication.
5. Audit all other entry points such as internal workers, debug ports, secondary ingresses, and health/admin endpoints; bypass paths can invalidate the gateway trust model.

## 7. Reference Flow for a Request

The pseudocode below illustrates how to separate verification, routing, and authorization. It is **not a complete authentication library**:

```text
handle(request):
    route = matchRoute(request.method, normalizePath(request.path))
    if route is null:
        return 404

    token = parseSingleBearerAuthorizationHeader(request.headers)
    if token is missing or malformed:
        return 401

    if route.tokenFormat == "JWT":
        principal = verifyJwtWithTrustedIssuerAndKeys(
            token,
            allowedAlgorithms = route.allowedAlgorithms,
            expectedIssuer = route.issuer,
            expectedAudience = route.audience,
            validateExpiryAndNotBefore = true
        )
    else:
        principal = introspectAtTrustedAuthorizationServer(token)
        require(principal.active == true)
        require(principal.audience contains route.audience)
        require(principal.expiry is valid)

    if principal is invalid:
        return 401
    if not hasRequiredScopes(principal, route.requiredScopes):
        return 403

    removeUntrustedIdentityHeaders(request)
    forwarded = buildDownstreamRequest(request, route)

    if route.forwardingMode == "ACCESS_TOKEN":
        forwarded.Authorization = "Bearer " + token
    else if route.forwardingMode == "TRUSTED_CONTEXT":
        forwarded.identityContext = issueVerifiedInternalContext(principal)
    else if route.forwardingMode == "TOKEN_EXCHANGE":
        forwarded.Authorization = "Bearer " +
            exchangeForAudience(principal, route.audience)

    return sendOverAuthenticatedChannel(forwarded)

ordersApi(request):
    authenticated = verifyTokenOrTrustedContext(request)
    requirePermission(authenticated, "orders:read")
    requireOrderVisibleToSubjectAndTenant(request.orderId, authenticated)
    return readOrder(request.orderId)
```

Operations such as path normalization, claim verification, permission checks, and context creation must be performed by tested security components with fail-closed behavior on errors. Do not hand-roll JWT parsing with `split(".")` followed by JSON decoding and consider it authenticated. If a route does not require a token (e.g., a public endpoint), declare a separate public policy so permissions are not accidentally widened.

**Illustrative** policy example (not the default configuration syntax of any specific gateway product):

```yaml
trustedIssuers:
  orders:
    issuer: https://id.example.com
    jwksUri: https://id.example.com/.well-known/jwks.json
    allowedAlgorithms: [RS256]

routes:
  - method: GET
    path: /orders/**
    upstream: orders-api
    requiredAudience: orders-api
    requiredScopes: [orders:read]
    forwardingMode: ACCESS_TOKEN
    issuerRef: orders

  - method: POST
    path: /orders
    upstream: orders-api
    requiredAudience: orders-api
    requiredScopes: [orders:write]
    forwardingMode: ACCESS_TOKEN
    issuerRef: orders
```

Real-world policies must properly handle route precedence, paths that become equivalent after normalization, encoded paths, HTTP methods, CORS preflight, and unauthenticated exemption endpoints. Never let a rule like "`/orders/**` requires `orders:read`" implicitly allow write operations as well.

## 8. Revocation, Refresh, and Replay Protection

**A signed JWT verified offline is not automatically invalidated when a user logs out.** As long as the signature is valid and the token has not expired, the gateway may still accept the token even if the AS has marked the login session as revoked. Choose mechanisms matching the risk level: short-lived access tokens, distributed `jti` revocation lists, session/authorization-version checks, or introspection/reference tokens for sensitive APIs. Each option trades off availability, latency, and revocation freshness.

**Opaque tokens with introspection** can return `active=false` after revocation, yet cached results at the gateway/backend can still delay revocation enforcement. Explicitly define "how quickly revocation takes effect" instead of assuming it is instantaneous.

**Refresh tokens** should only go to the appropriate component of the authorization flow (the AS or a session-managing BFF); never send them to `orders-api` or `payments-api`. Refresh token rotation, reuse detection, and token-family revocation help limit damage when a refresh token is stolen. Only issue refresh tokens to clients and flows that meet security policy; do not use a refresh token as a Bearer token to call a resource server.

For browsers, a commonly considered pattern is **Backend for Frontend (BFF)**, which keeps tokens server-side and issues `Secure`, `HttpOnly`, and appropriately `SameSite` session cookies; if cookies are sent automatically, CSRF must be handled according to the application model. If an SPA holds access tokens itself, minimize token lifetime and strongly defend against XSS; storing tokens in `localStorage` exposes them to JavaScript access if XSS occurs. All tokens must be protected in transit, at rest, and in logs.

**Stolen Bearer tokens can be replayed.** Beyond short TTLs and secure storage, high-risk APIs can apply sender-constrained access tokens such as mTLS or DPoP. In that case, the gateway/backend must also verify the binding proof according to the profile in use, not just the JWT access token. With DPoP, handle `htu`/`htm`, freshness, nonce, or `jti` replay protection depending on the profile, while ensuring URLs/methods are normalized accurately across reverse proxies.

## 9. Common Pitfalls and Expected Behavior

| Scenario | Risk if Handled Incorrectly | Appropriate Response |
|---|---|---|
| Missing token, invalid signature, expired, invalid issuer or audience | Unauthenticated request treated as verified | Reject with **401 Unauthorized**, do not forward downstream |
| Valid access token but missing `orders:write` on `POST /orders` | Read permission assumed to grant write permission | Reject with **403 Forbidden** |
| Has `orders:read` but requests another principal's order | IDOR / broken object-level authorization | Backend verifies ownership/tenant/ACL and denies per policy |
| Token issued for `profile-api` presented to `payments-api` | Token used against wrong recipient (**confused deputy**) | Enforce per-route audience checks and backend audience checks |
| Client sends `X-Authenticated-User: admin` | Identity spoofing via header | Strip/overwrite client headers; trust only authenticated internal sources |
| Backend reachable directly bypassing the gateway | Gateway authentication policy bypassed | Protect ingress, internal network, and enforce authentication at backend |
| Revoked JWT that has not yet expired | Post-logout/revocation access window | Short TTL, revocation strategy, and awareness of cache bounds |
| JWKS key rotation | Mass failures for valid requests, or wrong key selected | Controlled cache/refresh, issuer pinning, never fetch keys from token-supplied URLs |
| Introspection timeout | System inadvertently lets requests through when AS fails | Fail closed; emit metrics/alerts, never log tokens |
| Duplicate Authorization headers or token in URL | Divergent parsing between proxy and backend, log exposure | Reject ambiguous headers; allow only standard header/token channels |

With OAuth Bearer, the gateway can return a `WWW-Authenticate: Bearer` header and an appropriate error code; avoid returning claims, keys, tokens, or internal details to the client. Depending on anti-enumeration policies, the backend may use a different status code for unauthorized objects, but must never turn an unauthorized case into a success.

## 10. Pre-Production Checklist

- **Trust scope:** all entry points to backends are controlled; forwarding/context/exchange model is explicitly defined; gateway and backends know who verifies and who authorizes.
- **Token purpose enforcement:** only accept access tokens for APIs; issuer, key, algorithm, token type, audience, and timestamps are verified per route.
- **Layered authorization:** check scopes by HTTP method + route, and ownership/tenant permissions per resource at the backend.
- **Transport:** use TLS/mTLS appropriately, never trust client identity headers, never put tokens in URLs/logs/tracing, and never forward refresh/ID tokens to APIs.
- **Lifecycle:** align access token TTL, refresh rotation, JWKS/introspection cache policy, revocation capability, and maximum revocation enforcement delay.
- **Errors and observability:** fail closed on verification failures; monitor 401/403 rates, introspection timeouts, signature verification failures, key changes, and anomalies per client/route without logging token contents.
- **Negative-path testing:** expired tokens, wrong `aud`/`iss`, modified `alg`/`kid`, missing scopes, cross-tenant access, spoofed headers, direct backend calls, replaying revoked tokens, and AS unavailability.

### Reasoning Exercise

A user holds a JWT access token with `aud=["orders-api"]` and `scope="orders:read"`. The client sends `GET /orders/123` through the gateway. The gateway verifies the signature, issuer, audience, expiration, and scope, and all pass; it then forwards the token to `orders-api`. Order 123 belongs to a different tenant.

**Correct outcome:** the gateway may let the request proceed because the token satisfies the route policy, but `orders-api` must reject reading the order because the tenant/ownership check fails. Both layers are performing their exact responsibilities; gateway acceptance of a token is not a blanket guarantee of access to every record.

The core takeaway of **"Should the Gateway Verify or Forward Tokens?"** is to **clearly separate every trust decision**: who verifies the token, which service the token is intended for, who enforces route-level permissions, who governs data-level access, and how the token/identity context crosses each boundary. A secure design must answer that entire chain of questions, even when both the gateway and backend verify the same access token.
