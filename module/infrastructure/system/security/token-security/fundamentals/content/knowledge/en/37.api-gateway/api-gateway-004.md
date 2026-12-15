# Audience When Relaying Tokens Through an API Gateway

## 1. The Problem: Signature Is Valid, but Can the Token Be Used at the Target API?

In a system with an API Gateway, an access token often traverses multiple components: client application, Gateway, and internal services. The Gateway may validate the token before forwarding a request, yet **a validly issued token does not mean every service receiving it is allowed to accept it**. That is why **audience** (the intended recipient) must be checked.

For example, a client calls `GET /orders/42` via the Gateway and attaches a token issued for Orders API. If the Gateway merely acts as a routing/route-protection point and Orders API is the target resource server, the Gateway may forward the token after checking route security requirements. Conversely, if the token was issued **exclusively for the Gateway**, Orders API must not accept that token even if the Gateway verified its signature successfully.

Within token security, *relaying a token* means passing the exact token received to the next hop (typically `Authorization: Bearer <access-token>`). This preserves `iss`, `aud`, `sub`, `scope`, and the token's constraints. Relaying **does not** alter permissions or intended recipients.

The goal of this lesson is to know **when relaying is safe, when a new target token or token exchange is required, and who is responsible for checking `aud`**.

## 2. What Is `aud` and How Does It Differ from Other Common Claims?

In a JWT, `aud` (audience) identifies one or more recipients for which the token is intended. Per RFC 7519, a JWT processor must reject the JWT if it is not among the listed audiences (when audience checking applies). For JWT access tokens following the RFC 9068 profile, resource servers must verify that the access token's `aud` is intended for them.

An illustrative access token after payload decoding:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-123",
  "aud": "api://orders",
  "client_id": "web-portal",
  "scope": "orders:read orders:write",
  "iat": 1795000000,
  "exp": 1795003600
}
```

The values and timestamps here are illustrative data only, not real tokens or production system configurations.

| Field | What Question Does It Answer? | Can It Replace `aud`? |
| --- | --- | --- |
| `iss` | Who issued the token? | No. The same issuer may issue tokens for many APIs. |
| `sub` | Which subject does the token represent? | No. Knowing the user does not prove the token is meant for this service. |
| `aud` | Which resource/API is the token intended for? | This is the condition defining valid recipients. |
| `scope` or `scp` | What permission scopes were granted to the token? | No. `orders:read` does not turn a token issued for another API into an Orders API token. |
| `client_id` / `azp` | Which client application received or is authorized with the token, depending on spec/token? | No. A trusted client does not make every API an intended audience. |
| `exp`, `nbf` | Is the token within its validity window? | No. An unexpired token can still have the wrong audience. |

`aud` can be a string or an array of strings, such as `"aud": ["api://orders", "api://billing"]`. An API appearing in that array is a **necessary** condition for that API to process the token, though it must still verify issuer, signature or introspection result, expiration, access permissions, and other constraints. Avoid issuing multi-audience tokens merely to reduce token requests: the more resources a token works on, the greater the impact if it is exposed.

**Distinguishing token types:** access tokens are used to call APIs; ID tokens in OpenID Connect prove authentication results to the client, usually have the **client ID** as `aud`, and must never be treated as access tokens to call backends; refresh tokens request new access tokens at the Authorization Server and are never relayed to Resource Servers. JWT and opaque token describe **formats**, not intended usage. Opaque access tokens still have audience policies, even though backends must retrieve details via introspection or an issuer-supported verification mechanism.

## 3. Three Roles Along the Token Path

```mermaid
flowchart LR
    C[Client] -->|Access token| G[API Gateway]
    G -->|Route /orders| O[Orders API]
    G -->|Route /billing| B[Billing API]
    AS[Authorization Server] -.->|Issue token with aud and scope| C
    AS -.->|JWKS or introspection| G
    AS -.->|JWKS or introspection| O
    AS -.->|JWKS or introspection| B
```

- **Authorization Server (AS)** decides token request eligibility, token audience, lifetime, scopes, token exchange policies, and revocation.
- **Gateway** routes, enforces perimeter policies, and may validate tokens and check audience **corresponding to the route**. The Gateway cannot grant Orders API permission simply by stating that it checked the token.
- **Target Resource Server** (Orders/Billing API) must check that the token is intended for **itself**, along with permissions for the specific action. If the architecture delegates verification entirely to the Gateway, there must be explicit trust boundaries and authenticated identity protection; trusting a client-sent header is not enough.

A common misconception: the Gateway does not need to appear in `aud` for **every** token passing through it. When the Gateway only enforces perimeter policies for a backend API, it can check `aud=api://orders` based on the `/orders/**` route; Orders API continues to require that same audience. If the Gateway is a standalone resource server actually consuming tokens issued specifically for itself, it must require the Gateway's audience when processing those tokens; calling another API then requires a token accepted by that API.

## 4. When Is Relaying the Original Access Token Allowed?

Raw token relay can be appropriate when all of the following are true:

1. **Audience matches the receiving API:** e.g., the token has `aud=api://orders` and the request is relayed to Orders API; the Gateway binds audience policies to routes rather than checking one system-wide audience.
2. **Issuer and token are valid:** the JWT signature/key is trusted or the opaque token introspects successfully; the token is unexpired, not denied/revoked per system policy, and token type plus required claims are valid.
3. **Permissions are checked at the operation:** endpoints verify `scope`/role/permission and access to the specific resource. `orders:read` does not grant permission to read *any* other user's order.
4. **Trust model permits forwarding:** the channel to the backend is protected; the Gateway does not broadcast tokens to services that do not need them; policies specify who may handle bearer tokens.
5. **All sender-constrained bindings are preserved:** if the token uses DPoP or mTLS proof-of-possession, it must not be treated like a bearer token that can freely cross hops. Every hop must satisfy key-possession proof and authentication policy.

For example, route `/orders/**` uses target audience `api://orders`. The Gateway checks the user's token before relaying; Orders API independently re-verifies `aud` and `orders:read` for `GET /orders/42`. This works cleanly because the token was intended for Orders API from the start. Do not add `aud=api://gateway` to tokens merely because requests pass through the Gateway.

## 5. When Is Direct Relay Wrong for the Audience?

| Token Sent by Client | Target API | Decision | Rationale |
| --- | --- | --- | --- |
| `aud=api://orders` | Orders API | May relay if other checks pass | Target API is in the token's audience. |
| `aud=api://gateway` | Orders API | **Do not relay original token as Orders credential** | Orders API is not in the audience. |
| `aud=api://orders` | Billing API | **Reject or obtain token with right audience** | Even a matching scope does not fix a wrong audience. |
| `aud=[api://orders, api://billing]` | Billing API | Audience may pass; evaluate remaining policy | Multi-audience issuance requires intent and risk assessment. |
| ID token `aud=web-portal` | Orders API | **Do not use as an API access token** | ID tokens are intended for the OIDC client. |
| Opaque access token, introspection provides no verified audience | Orders API | Do not assume it is valid | Requires a verification/token policy contract clearly defined by AS and resource. |

**Common failure scenario:** the Gateway validates only signature and expiration, then forwards any JWT from a trusted issuer to any microservice. An attacker takes a valid token meant for API A and attempts to call API B. If API B also skips `aud`, the token can be used outside its issuance scope, creating *cross-service token substitution* risk. This is why RFC 8725 recommends audience validation to prevent JWT misuse across contexts when one issuer serves multiple parties.

## 6. Difference Between Relay, Token Exchange, and Requesting a Target-Resource Token

**Relay:** the Gateway forwards the exact same access token. `aud`, `scope`, expiration, and subject remain unchanged. Use only when the target API is already a valid audience and policy permits.

**Requesting an access token for the target resource:** the client or authorized component asks the AS to issue a token targeting the destination API. OAuth 2.0 Resource Indicators (RFC 8707) define the `resource` parameter to indicate the resource the client intends to access, when supported by the AS. For example, a client can request an access token for `https://api.example.com/orders`; the AS determines the actual audience and granted scope per configuration.

**OAuth 2.0 Token Exchange (RFC 8693):** an authorized component sends its current token to the AS to exchange it for a new token tailored to the backend, potentially narrowing scope and changing audience. Token exchange must be permitted by the AS and restricted to authorized exchangers; it cannot be achieved by editing a JWT payload manually.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant AS as Authorization Server
    participant O as Orders API
    C->>G: GET /orders (access token aud=gateway)
    G->>G: Verify token, check exchange eligibility
    G->>AS: Token exchange, request Orders audience/resource
    AS-->>G: New access token (aud=orders, narrowed permissions)
    G->>O: GET /orders (new access token)
    O->>O: Verify iss, aud, exp, scope, object permissions
    O-->>G: Result
    G-->>C: Result
```

An illustrative server-side token exchange request (`audience`, `resource`, client permissions, and supported parameters depend on the AS):

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-redacted>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<incoming-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=api://orders
&scope=orders:read
```

This is a protocol diagram, **not evidence that every OAuth 2.0 provider supports token exchange**. Exchange can preserve user identity (delegation/on-behalf-of) or represent a service actor; `sub`, actor info, and effective permissions must follow the authorization model rather than assuming the new token inherits all user privileges.

## 7. Designing Audience Checks at the Gateway and Backend

Define the route → expected resource mapping via trusted configuration, for example:

```yaml
routes:
  - path: /orders/**
    upstream: http://orders.internal
    acceptedAudience: api://orders
    requiredScopes:
      GET: [orders:read]
      POST: [orders:write]
  - path: /billing/**
    upstream: http://billing.internal
    acceptedAudience: api://billing
    requiredScopes:
      GET: [billing:read]
```

This is **pseudoconfig**, not the default configuration of a specific Gateway product. Real deployments must handle path and HTTP method normalization, route precedence, rewrites before/after policy evaluation, preventing routes from mismatching or bypassing policies, and storing configurations under change control.

A Gateway verification algorithm for route `/orders/**` can be expressed as:

```text
1. Select trusted route from normalized method + path.
2. Extract bearer access token from supported location; reject missing/malformed tokens.
3. Validate token: issuer, signature + allowed algorithm/key
   or introspection, exp/nbf, status, and appropriate token type.
4. expectedAudience = config[route].acceptedAudience.
5. If expectedAudience is not in the verified aud: REJECT.
6. Check applicable scope/permission and contextual conditions.
7. If relay is allowed by policy: forward token to the right upstream.
   If a new token is needed: exchange per policy or reject.
8. Backend validates its own token and authorizes per resource.
```

In a JWT, `aud` may be a string or an array; JWT libraries normalize this value for validators. Do not match using `contains` on a **raw string** (for example, `api://order` falsely matching `api://orders`) and do not allow arbitrary wildcards. Audience must match the exact identifier/entity agreed upon by the AS and the API.

Pseudocode clearly showing the order **authenticate first, authorize second**:

```java
// Jwt has been decoded AND verified for signature, issuer, and expiry by the validator.
String expectedAudience = routeConfig.getAcceptedAudience();
if (!jwt.getAudience().contains(expectedAudience)) {
    throw new InvalidBearerTokenException("Unexpected token audience");
}
if (!permissions.allow(jwt, request, routeConfig)) {
    throw new AccessDeniedException("Insufficient permission");
}
// Only now apply the route's relay or token exchange policy.
```

This Java snippet is illustrative logic only. `jwt.getAudience()` is safe for this decision **only after** the token has been fully validated per resource server configuration. Calling `JWT.decode(...)` alone is not verification; Base64URL decoding does not prove claims are trustworthy.

At the backend, audience checking is an independent layer of defense: Orders API trusts only preconfigured issuers, accepts `aud=api://orders` per the issuance contract, checks scopes, and enforces authorization on the actual `orderId`. If the Gateway enforces `aud=api://orders` while the backend accepts any `aud`, a misconfigured route or a request reaching the backend via another path can still become a vulnerability.

## 8. Security Details Accompanying Audience

### 8.1. JWTs, JWKS, and Opaque Tokens

For JWT access tokens, verify the signature, allowed algorithms, keys obtained from a trusted issuer (e.g., JWKS), `iss`, `aud`, `exp`, `nbf`, and fields required by the profile/token contract. Select keys by issuer rather than fetching keys/URLs arbitrarily from token claims; reject `alg=none` or unconfigured algorithms. If the system uses the RFC 9068 JWT access token profile, require the appropriate access-token JWT type (`typ=at+jwt`/`application/at+jwt` depending on representation) to avoid token type confusion, alongside required profile claims.

For opaque tokens, the Gateway/backend cannot read `aud` directly from the token string. The AS may provide introspection (RFC 7662) returning `active`, scope, audience, and metadata per supported capabilities. Never guess audience from token length, prefix, or scope names. If introspection or the provider contract cannot identify the target API, adjust the AS/policy before allowing relay.

### 8.2. Token Theft, Replay, and Permission Limits

Audience narrows where a token will be accepted, yet it **does not prevent replay at that valid audience**. An exposed bearer token can still be used by someone else against Orders API until it expires or is revoked per the active mechanism. Additional controls include TLS, suitably short access token lifetimes, scope/resource narrowing, controlling token storage, never logging tokens, and detection/revocation mechanisms if supported.

With sender-constrained tokens (mTLS or DPoP), the backend must verify proof of key possession as required. A DPoP proof binds the HTTP method and target URI (`htm`, `htu`), so a proof generated by the client for the Gateway URL is not automatically valid at the backend URL. The Gateway must handle hop termination/verification properly and issue/exchange appropriate tokens or proofs; merely forwarding the DPoP token and old proof header typically breaks the binding. Likewise, an mTLS-bound token cannot automatically treat the Gateway → backend mTLS connection as the original client's key possession.

### 8.3. Identity Source Disputes and Internal Hops

Backends must not trust `X-User-Id`, `X-Roles`, or `X-Forwarded-Access-Token` simply because a request arrives over an internal network. If the architecture propagates identity via headers, the Gateway must strip forged client headers, sign/authenticate the identity info or protect it over a trusted channel, and the backend must accept it only from authorized components. Those headers do not turn a wrong-audience access token into a right-audience token.

The Gateway should only send tokens to authorized upstreams. Do not leak unnecessary bearer tokens into logs, tracing baggage, query strings, external-domain redirects, or auxiliary services. When calling a further service (Orders → Inventory), Inventory must either be defined as a valid audience or a new token must be obtained/exchanged per delegation policy.

## 9. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only signature/`exp`, ignoring `aud` | Token issued for another API can be misused out of context | Mandate audience validation per route and at the resource server. |
| Gateway forces every token to carry `aud=api://gateway` and relays to all backends | Backends lack matching audience | Request target-API tokens or use token exchange; clarify Gateway role. |
| Matching `aud` via substring or wildcard | Unintended resources accepted erroneously | Match exact validated audience elements. |
| Treating scope `orders:read` as sufficient | Scope does not identify the target resource | Check `aud` first, then check scope and resource permissions. |
| Forwarding ID tokens/refresh tokens to backends | Wrong token type used, increased secret-exposure risk | Use only access tokens intended for that API. |
| Manually editing the `aud` claim in a JWT | Signature breaks; accepting it is a critical design flaw | Have the AS issue/exchange a new token. |
| Relying solely on Gateway verification while leaving backends public | Gateway policies can be bypassed | Restrict access paths and enforce authn/authz at the backend, or adopt a provable trust model. |
| Relaying DPoP/mTLS-bound tokens as ordinary bearer tokens | Proof-of-possession is lost and token binding breaks | Design per-hop proof validation or exchange when needed. |
| Picking audience from client-controlled input | Client can steer tokens to unauthorized upstreams | Route → audience/upstream must come from controlled policy configuration. |

**Practical HTTP status codes:** Missing, invalid-signature, expired, or wrong-audience tokens typically receive `401 Unauthorized` with appropriate bearer error info (`invalid_token`); tokens valid for the resource but lacking scope/permission typically result in `403 Forbidden` (`insufficient_scope` may be used for missing scopes). Never return token details or signing secrets in responses.

## 10. Request-Path Decision Examples

Suppose the system has `api://orders` and `api://billing`, and the Gateway routes both endpoint groups:

**Scenario A — Relay with matching audience.** Client obtains an access token with `aud=api://orders`, `scope=orders:read` and calls `GET /orders/42`. The Gateway verifies the token, checks the `/orders/**` route audience, and relays to Orders API. The backend re-verifies and checks whether the user truly has permission to read order `42`. The request can succeed if every step passes.

**Scenario B — Reusing a token to call another API.** Client takes the token from Scenario A and calls `GET /billing/invoices`. The Gateway expects `api://billing`, yet the token only contains `api://orders`; reject. Adding `billing:read` via a client-supplied parameter or renaming the endpoint does not change the signed audience.

**Scenario C — Token intended solely for the Gateway.** The Gateway receives an access token with `aud=api://gateway` to perform its own workflow; that workflow needs Orders API. If the Gateway is authorized by the AS for token exchange, it requests a new token with `aud=api://orders` and minimum required scope. Orders API checks the new token rather than relying on the Gateway's inbound token.

**Scenario D — Backend calling another backend.** Orders API is handling a user request and needs to call Inventory API. The original token only has `aud=api://orders`, so do not relay it onward as an Inventory credential. Use delegation/token exchange or a service access token for Inventory per business requirements and AS policy; do not impersonate the user without authorization.

**Scenario E — Opaque token.** Client sends an opaque access token. The Gateway introspects the token with the AS, confirming the token is `active` and checking its specific audience. If the audience is Billing API while the route is Orders API, reject even though introspection returned `active=true`: *active does not mean right audience*.

## 11. Implementation and Testing Checklist

Before moving to production, the engineering team should be able to answer: (1) which audience identifier each route/API has and who configures it; (2) which audiences the AS issues when clients request tokens; (3) on *whose* behalf the Gateway verifies tokens; (4) whether backends check audience independently; (5) if audiences differ, how exchange or requesting a new token is supported; (6) at which hop object authorization and sender-constrained tokens are enforced.

Testing should include the following control cases:

| Test | Key Input | Expected Outcome |
| --- | --- | --- |
| T1 | Access token with valid `iss`, signature, expiry, `aud=orders`, matching scope to `/orders` | Passes token verification; object authorization makes final decision. |
| T2 | JWT with valid signature but `aud=billing` to `/orders` | Rejected due to wrong audience. |
| T3 | JWT `aud=orders` missing `orders:read` for GET | Rejected due to insufficient permission/scope. |
| T4 | ID token with `aud=web-portal` sent as bearer token to Orders | Rejected due to wrong token type/audience. |
| T5 | JWT with `aud` manually modified | Rejected because signature verification fails. |
| T6 | JWT `aud=[billing, orders]` from trusted AS, allowed by policy | Audience may pass; all other verification steps remain mandatory. |
| T7 | Expired token or introspection `active=false` | Rejected even when audience matches. |
| T8 | Right-audience token accessing an unowned order | Rejected at resource authorization step. |
| T9 | DPoP/mTLS-bound token lacking valid proof at receiving hop | Rejected per sender-constrained token policy. |
| T10 | Route rewrite or alternate path leading to another backend | Route → audience mapping must not be bypassed. |

When observing the system, log only safe metadata such as route ID, verified issuer, expected audience, verification error code, and correlation ID; avoid logging raw access tokens, refresh tokens, Authorization headers, or claims containing unnecessary sensitive data.

## 12. Takeaways and Standard References

**Core rule:** *A bearer token should only be processed by the resource for which the Authorization Server intended it.* The Gateway may relay an access token when the backend is in the verified audience and policy allows. If the backend is not in the audience, you must reject or use an appropriate token issuance/exchange flow. `aud` answers **who the token is for**; `scope` and resource authorization answer **what the bearer can do**. Both must be checked.

Reference documents for real-world implementations:

- [RFC 7519 — JSON Web Token (JWT), Section 4.1.3 `aud`](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.3): meaning of audience in JWT.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing token confusion and validating context constraints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): structure and verification of JWT access tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for a specified resource.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens by audience/resource and AS policy.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access token status and metadata.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): binding tokens with proof-of-possession.
