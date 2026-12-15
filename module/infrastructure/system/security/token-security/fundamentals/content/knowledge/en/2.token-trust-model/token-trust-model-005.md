# Audience Restricts Where a Token Is Accepted

## 1. Problem: A Valid Token Is Not Valid at Every API

Suppose an enterprise has three APIs: **Orders API** for viewing orders, **Payments API** for processing payments, and **Reports API** for exporting reports. All three trust the same token-issuing server, such as `https://auth.example.com`.

An application is issued an access token to read orders. If the Payments API checks only that the token has a **valid signature** and is **not expired** and then accepts it, a token intended for the Orders API could be used at the Payments API. This creates **audience confusion** and can enable **cross-service token replay**, especially when permission names overlap across services or an API's authorization checks are lax.

The key solution is binding the token to an **allowed recipient** (*audience*). In a JWT, this recipient is typically represented by the `aud` claim. A resource server must reject tokens not intended for itself, **even if the token has a valid signature, valid issuer, and has not expired**.

> **Main point:** `aud` answers the question **"Who was this token issued for?"**. It is the recipient's trust boundary; a token may be misdirected to any URL, but only the intended `aud` recipient should accept it.

This lesson belongs to the **Trust Model** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The goal is to understand audience across the security token lifecycle, distinguish `aud` from other claims, and identify where audience checks fit within authentication, authorization, and OAuth 2.0/OpenID Connect (OIDC).

## 2. What Is Audience?

**Audience** is the set of recipients a token is intended to serve. In a JWT, the standard registered claim `aud` (*audience*) specifies the intended recipients of the token. According to JWT (RFC 7519), `aud` can be:

- A **string** representing a single recipient.
- An **array of strings** representing multiple recipients.

Example access token intended only for the Orders API:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1893459600
}
```

Example token intentionally issued for **two** APIs:

```json
{
  "iss": "https://auth.example.com",
  "aud": [
    "https://orders-api.example.com",
    "https://reports-api.example.com"
  ],
  "scope": "orders:read reports:read",
  "exp": 1893459600
}
```

These are **illustrative payloads**, not complete signed JWTs. Claims in a payload are trustworthy only **after** the resource server validates the token against its configured profile and trust relationships.

Each API must know its **own allowed audience identifier** in advance, defined by the configuration contract between the authorization server and the resource server. The identifier may be a URI like `https://orders-api.example.com` or a logical string per the system's profile. Using a URI does not necessarily mean the API must be reachable at that address or that the actual HTTP URL must match identically; what matters is that the **identifier value is agreed upon and matched exactly**.

### Acceptance Rules

For the Orders API configured with audience `https://orders-api.example.com`:

| `aud` in Token | Orders API | Explanation |
| --- | --- | --- |
| `"https://orders-api.example.com"` | Accept **for the audience condition** | Exact intended recipient; remaining checks are still required |
| `["https://orders-api.example.com", "https://reports-api.example.com"]` | Accept **for the audience condition** | Orders API is an exact member of the audience set |
| `"https://payments-api.example.com"` | **Reject** | Token was issued for another API |
| `"https://orders-api.example.com.evil.invalid"` | **Reject** | Completely different value despite matching prefix |
| `"https://orders-api.example.com/v2"` | **Reject**, unless configured with that exact value | Audience is an identifier; never infer parent–child path relationships |
| Missing `aud` | **Reject** under an access token profile requiring audience | No proof the token is intended for this API |

**Passing the audience check** does not mean the API immediately grants access. The token must still pass issuer, signature/status, lifetime, permission, and business policy checks.

## 3. Where Does Audience Sit in the Trust Model?

A resource server typically needs to verify **independent boundaries**:

1. **Issuer:** Who issued the token, and does the API trust that issuer?
2. **Token authenticity:** Is the signature valid against a trusted key, or is the opaque token active according to the issuing system?
3. **Audience:** Is the token genuinely **intended for the current API**?
4. **Granted permissions:** Do `scope` or permission attributes allow the requested action?
5. **Data permissions:** Is the subject allowed to act on the **specific record** per system policy?

```mermaid
flowchart TD
    T["Client sends access token"] --> A{"Valid issuer and token?"}
    A -- "No" --> R["Reject"]
    A -- "Yes" --> B{"Does aud contain this API's identifier?"}
    B -- "No" --> R
    B -- "Yes" --> C{"Unexpired and right token type?"}
    C -- "No" --> R
    C -- "Yes" --> D{"Sufficient scope/permissions for action?"}
    D -- "No" --> R
    D -- "Yes" --> E{"Allowed on specific resource?"}
    E -- "No" --> R
    E -- "Yes" --> F["Allow request"]
```

The order of operations may vary by validation library and architecture; mandatory checks must still execute before claims are used to grant access.

### Distinguishing `aud` from Commonly Confused Fields

| Concept | Question It Resolves | Example | Does It Replace `aud`? |
| --- | --- | --- | --- |
| `iss` (*issuer*) | **Who** issued the token? | `https://auth.example.com` | **No**. One issuer can issue tokens for many APIs |
| `aud` (*audience*) | **Which recipient** is allowed to process this token? | `https://orders-api.example.com` | This is the recipient check |
| `sub` (*subject*) | **Which subject** is the token about? | `user-123` or a client/workload | **No**. Identity does not identify the target API |
| `scope` | **Which permission scopes** were granted to the token? | `orders:read` | **No**. Permissions do not reliably identify the target API |
| `client_id` / `azp` | **Which client** is identified/associated with the token per profile? | `mobile-app` | **No**. The client is the token consumer, not implicitly the receiving API |
| `exp` / `nbf` | Is the token **within its validity window**? | Unix timestamp | **No**. Time does not specify the intended recipient |
| Record ownership check | May the subject access **order #42**? | Owner/tenant/role rules | **No**. `aud` only restricts where the token is accepted |

A common mistake is thinking "trusted issuer + valid scope" is sufficient. If an authorization server issues tokens for multiple resource servers, those two conditions **do not restrict the token to the current resource server**.

## 4. End-to-End Example: Orders API Rejects a Payments API Token

Suppose the authorization server signs two access tokens with the same key and the same issuer:

| Attribute | Token A | Token B |
| --- | --- | --- |
| `iss` | `https://auth.example.com` | `https://auth.example.com` |
| `sub` | `user-123` | `user-123` |
| `aud` | `https://orders-api.example.com` | `https://payments-api.example.com` |
| `scope` | `orders:read` | `payments:read` |
| Signature/lifetime | Valid | Valid |

When the client calls the Orders API:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <token_A>
```

The Orders API validates the token and sees the right `aud`. Next, it must verify `orders:read` and `user-123`'s permission on order 42.

If the same client sends Token B to the Orders API:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <token_B>
```

The Orders API **must reject it** because Token B targets the Payments API. Token B does not "become" an Orders API token just because both APIs trust the same authorization server.

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant C as Client
    participant O as Orders API
    participant P as Payments API
    AS-->>C: Issues token A: aud=Orders
    C->>O: GET /orders with token A
    O->>O: Checks signature, iss, aud=Orders, exp, scope
    O-->>C: Data if authorized
    C->>P: Replays token A
    P->>P: Checks aud: Orders != Payments
    P-->>C: Rejects token with wrong recipient
```

Especially with **bearer tokens**, any party that obtains the token string can try presenting it. Audience is a layer that limits **where a stolen token can be accepted**, though it does not by itself stop token theft or transmission. HTTPS/TLS, secure token storage, short lifetimes, revocation, and sender-constraining mechanisms like DPoP/mTLS remain essential.

## 5. Audience in JWTs, Opaque Tokens, and OAuth 2.0/OIDC

### 5.1. JWT Access Tokens

With a JWT access token, the resource server can validate `aud` after verifying the signature using trusted keys and confirming the right token profile. In **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, the `aud` claim indicates the designated resource server or resource servers.

This lets the API validate tokens locally against an explicit configuration. However, **a valid signature does not replace audience validation**. The API must configure its expected audience rather than taking this value from an arbitrary caller-supplied field.

### 5.2. Opaque Access Tokens

An opaque token is a value that the resource server does not decode locally to derive claims. The API typically validates it via **token introspection** or an authoritative status lookup.

An introspection response may include `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, etc., depending on the system and profile. Example:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "sub": "user-123",
  "exp": 1893459600
}
```

Here `active: true` **does not automatically mean** the token works for every API. The Orders API must still verify that the token was issued for itself, using the audience field or an **equivalent recipient binding** guaranteed by the authorization server. If a profile requires audience and introspection does not provide trusted verification data, the API must not treat the token as a universal token.

Introspection details—including resource server authentication and response protection—must follow the system's protocol and configuration. Never trust introspection responses from unauthenticated sources.

### 5.3. OAuth 2.0 and `resource`

OAuth 2.0 is an **authorization** framework. It lets a client obtain access tokens to call resource servers. **Resource Indicators for OAuth 2.0 (RFC 8707)** defines the `resource` request parameter so a client can indicate the intended resource/API to access. For example, an authorization or token request might contain:

```text
resource=https://orders-api.example.com
scope=orders:read
```

The authorization server evaluates the request, policies, and consent before issuing a token bound to the matching audience. **The client does not set `aud` directly to escalate privileges**: the client merely requests a resource, while the authorization server decides whether to issue a token for that resource.

Not every OAuth provider implements the `resource` parameter or maps it directly into `aud` the same way. Systems must rely on the specific contract/profile between the authorization server and the APIs. For example, an issuer might use a logical API name rather than an external URL.

### 5.4. OIDC ID Tokens: Audience Is Usually the Client

In OIDC, an **ID token** informs the client of the identity authentication result. The `aud` of an ID token must include the **client ID of the relying party/client** per OIDC rules:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "customer-portal-client",
  "exp": 1893459600
}
```

By contrast, `aud` of an **access token for the Orders API** identifies the target resource server/API. Therefore:

- The **OIDC client** validates the ID token per OIDC requirements, including issuer, client audience, signature, lifetime, and flow-specific constraints.
- The **Orders API** validates the **access token** per the API's profile, including Orders API audience and access permissions.

**Never use an ID token as an access token** merely because both are JWTs. That is a **token substitution / cross-JWT confusion** bug. Fields such as `typ`, specific profiles, issuer, audience, and issuance semantics must be checked consistently to reduce confusion. In OIDC contexts, `azp` has its own handling rules when needed; it **does not replace** an access token's audience.

### 5.5. Do Refresh Tokens Have an Audience?

Refresh tokens are presented by the client to the **authorization server/token endpoint** to request new access tokens, not to call the Orders API or Payments API. A refresh token's format may be opaque or structured; you cannot assume it always carries an `aud` like a JWT access token.

A resource server must **reject a refresh token as an API credential**, even if a sender deliberately places it in the `Authorization` header. The authorization server is responsible for binding refresh tokens to the client, session, permission scope, granted resources, and rotation/revocation policies.

## 6. Audience Verification Workflow at the Resource Server

Each API should have a **predefined verification configuration**. Example for the Orders API:

```yaml
# Conceptual configuration example, framework-agnostic
trusted_issuer: "https://auth.example.com"
expected_audience: "https://orders-api.example.com"
accepted_token_kind: "access_token"
allowed_signing_algorithms:
  - "RS256"
required_scope_for_get_order: "orders:read"
```

Configuration values must come from the deployment environment, trust policy, or validated metadata; never accept `expected_audience` sent by a client as a per-request parameter.

Pseudocode illustrating a processing path for a **signed JWT access token**:

```text
function authorizeGetOrder(rawToken, orderId):
    # verifyJwt must use trusted configured keys and algorithms.
    token = verifyJwtSignatureAndProfile(rawToken, trustedIssuerKeys, allowedAlgorithms)
    if token.invalid:
        reject("invalid_token")

    claims = token.verifiedClaims
    if claims.iss != TRUSTED_ISSUER:
        reject("invalid_issuer")
    if claims.aud is missing or not containsExactAudience(claims.aud, ORDERS_API_AUDIENCE):
        reject("invalid_audience")
    if claims.exp is missing or now >= claims.exp:
        reject("expired_token")
    if claims.nbf exists and now < claims.nbf:
        reject("token_not_yet_valid")
    if not isExpectedAccessTokenType(token):
        reject("wrong_token_type")
    if "orders:read" not in parseScopes(claims.scope):
        reject("insufficient_scope")

    identity = resolveSubjectAccordingToTokenProfile(claims)
    if not canReadOrder(identity, orderId):
        reject("forbidden")

    return loadOrder(orderId)
```

This pseudocode is intentionally not a complete JWT verifier: `verifyJwtSignatureAndProfile` must also check formatting, algorithm constraints, key validity, issuer/key binding, and other profile constraints. Vetted libraries/SDKs should handle cryptographic verification; business code should add audience and policy-based authorization validators.

### Exact Matching Rules

- If `aud` is a **string**, verify an **exact equality match** with the allowed audience identifier.
- If `aud` is an **array**, verify it contains an **element equal** to the allowed audience identifier.
- If missing, wrong type, empty, or unmatched in a profile requiring audience, **reject**.
- Never use prefix, suffix, or substring checks, or invent wildcards like `*.example.com`, unless a protocol explicitly defines another matching method and it has been evaluated separately. For standard JWTs, use exact string comparison.
- Never match against the HTTP request's `Host` header or `Origin` to infer `aud`. Audience is an agreed token identifier; `Host`/routing and CORS are separate mechanisms.

Per RFC 7519, `StringOrURI` comparisons use case-sensitive string-matching semantics and do not normalize URIs by default. For example, `https://orders-api.example.com` and `https://orders-api.example.com/` can be **two different audiences** under system comparison rules.

### Error Responses to the Client

In a Bearer token API, a missing or invalid token typically yields **HTTP 401**, optionally with a challenge per RFC 6750; a valid token lacking granted permissions typically yields **HTTP 403** with `insufficient_scope` in appropriate contexts. Exact error categorization depends on middleware and profile. Never expose raw tokens, keys, sensitive claims, or overly detailed internal reasons in responses or logs.

## 7. Architectural Scenarios Requiring Explicit Audience Design

### 7.1. One Authorization Server, Multiple APIs

This is where audience matters most. Each API has its own identifier, for example:

| Resource Server | Expected Audience | Example Scopes |
| --- | --- | --- |
| Orders API | `https://orders-api.example.com` | `orders:read`, `orders:write` |
| Payments API | `https://payments-api.example.com` | `payments:read`, `payments:refund` |
| Reports API | `https://reports-api.example.com` | `reports:export` |

A token carrying `orders:read` with `aud` set to Payments API must still be rejected by the Orders API. Scope and audience answer **two distinct questions**, and both are mandatory per policy.

### 7.2. Tokens with Multiple Audiences

JWT permits `aud` to be an array. Issuing a token for multiple APIs can be valid when intentional and every party shares an appropriate trust contract. However, a multi-audience token can be accepted in **more places** if leaked.

To limit incident blast radius, **single-resource-server (or bounded resource-group) access tokens** are generally preferred. Use multi-audience tokens only when genuinely required by policy and business needs. Never add every API to `aud` by default for integration convenience.

### 7.3. API Gateways and Downstream Services

A gateway may validate tokens before forwarding requests to internal services. You must clearly decide **which component is the actual resource server**, **which audience applies at each boundary**, and **what authentication evidence downstream services rely on**.

- If the gateway enforces authentication and authorization, downstream services must be protected from direct access bypassing the gateway and must trust the channel/identity forwarded by the gateway through a secure mechanism.
- If downstream services also receive the access token and make independent security decisions, they must validate the audience matching themselves or the designed resource server boundary.
- Never assume that gateway signature verification allows every internal service to skip its own controls.

### 7.4. Service-to-Service and Downstream API Calls

Suppose the Orders API receives a token from a client and then needs to call the Payments API. A token with `aud = Orders` is **not automatically valid at Payments**. Passing the raw bearer token onward to Payments and asking Payments to skip audience validation is dangerous.

Depending on business goals, options include: having the Orders API acquire a **dedicated token for Payments** via a service authorization mechanism, using **OAuth 2.0 Token Exchange** (if supported by the authorization server) to obtain a token with the right audience and permissions, or following an explicitly defined delegation architecture. When a service acts on behalf of a user, preserve the required delegation context without unauthorized privilege escalation.

### 7.5. Environment and Tenant Isolation

The same API may run in `dev`, `staging`, and `production`. If environments share issuers/keys or lack audience separation, a token from a less-protected environment could be replayed in another environment. Design issuer, audience, client, and key boundaries per environment.

In multi-tenant systems, audience **does not replace tenant isolation**. Even with the right API audience, the resource server must still verify the tenant and data permissions. Never assume a valid `aud` allows a user to view data belonging to any tenant.

## 8. Common Security Mistakes

| Mistake | Possible Consequence | Prevention |
| --- | --- | --- |
| Checking only signature and `exp` | Token valid for API A is replayed at API B | Enforce audience verification at every resource server |
| Accepting any token with a trusted `iss` | One issuer serves many apps/APIs, causing recipient confusion | Combine issuer + audience + token type + permissions |
| Accepting missing `aud` for "compatibility" | API loses proof that the token targets it | Define a clear profile and reject when audience cannot be proven |
| Using `contains` on the audience string | `orders-api.example.com.evil.invalid` may be accepted by mistake | Perform **exact** audience value comparisons, even inside arrays |
| Reading expected audience from the token or request | Client chooses its own validation criterion | Configure fixed/trusted expected audience per API |
| Using an ID token to call an API | API accepts a JWT whose `aud` is a client ID, confusing token types | Separate ID token and access token validators |
| Issuing tokens for all APIs at once | Widens where a leaked bearer token works | Minimize audiences and scopes to what is necessary |
| Not checking behind the gateway | Direct network paths can bypass checks | Secure internal paths and verify/authorize at the proper boundaries |
| Treating `aud` as data authorization | Token for the right API can still access unauthorized records | Check scopes and object-level policies |
| Blindly forwarding upstream tokens downstream | Token meant for the first service is misused downstream | Use dedicated tokens/token exchange and enforce audience binding |

## 9. Testing Audience Before Taking an API Live

Assume the Orders API accepts issuer `https://auth.example.com` and audience `https://orders-api.example.com`, and requires `orders:read` for `GET /orders/42`. All tokens in the table, unless noted otherwise, have valid signatures and lifetimes.

| Test Case | Expected Result | What It Proves |
| --- | --- | --- |
| Valid `aud`, `scope` has `orders:read`, subject owns order | **Allow** | Simultaneously satisfies audience, permission, and data policy |
| `aud` is Payments API | **Reject** | Does not accept tokens intended for another resource |
| `aud` is an array containing Orders API | **Passes audience check** | Checks exact array membership, then continues checking permissions |
| `aud` string has an extra suffix/path | **Reject** | No prefix or substring matching |
| Missing `aud` | **Reject** | Enforces profile requiring audience |
| Right `aud` but different issuer | **Reject** | Audience does not replace issuer trust |
| Right `aud` but invalid signature or expired | **Reject** | Token must be valid overall |
| Right `aud` but missing `orders:read` | **Reject** | Audience does not replace action permissions |
| Right `aud`, right scope, but user does not own the order | **Reject** | Record-level authorization is an independent step |
| OIDC ID token with `aud` equal to client ID | **Reject at Orders API** | API accepts only access tokens of the right type and audience |

When testing in practice, use test tokens issued by a test environment and inspect **HTTP responses, redacted rejection logs, and behavior at both the gateway and target service**. Never place real bearer tokens in bug reports, screenshots, or application logs.

## 10. Design Self-Assessment

Before concluding that an API controls audience properly, answer these questions:

1. **Identifier:** What is the exact audience for this API, and who manages that configuration?
2. **Issuance:** Through what flow does the authorization server issue tokens for the right resource? Which resources may clients request per policy?
3. **Verification:** Do all request paths validate the right issuer, token validity, token type, and audience?
4. **String matching:** Does the validator handle both string and array `aud` values and reject missing, wrong-type, or merely similar strings?
5. **Authorization:** After audience, does the API check scopes and permissions on the specific resource?
6. **Paths:** Do the gateway, internal services, service-to-service calls, and environments share a clear audience contract?
7. **Incidents:** If a token is stolen, which resource servers can accept it and how long is the exposure window?

**Remember:** `iss` states who issued it, `aud` states **who may receive it**, `scope` states **what actions are permitted**, and business policy states **what may be done on which data**. A secure resource server must verify the appropriate conditions at each trust boundary. Audience restricts token acceptance across APIs and underpins issuance design, claims validation, least privilege, and limiting the impact of token theft or replay.

### Related Standards for Further Study

- **RFC 7519 — JSON Web Token (JWT):** defines `aud` and string/array representations.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claim conventions for JWT access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** how clients indicate the intended resource.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking status and metadata of opaque/introspected tokens.
- **RFC 8725 — JSON Web Token Best Current Practices:** reducing misconfiguration and token type/recipient confusion.
- **OpenID Connect Core:** audience and ID token validation workflow at OIDC clients.
