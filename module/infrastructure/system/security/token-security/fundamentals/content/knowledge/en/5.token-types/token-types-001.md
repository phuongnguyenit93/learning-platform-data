# Access token and usage scope

## Learning objectives

In the **Token types** chapter of the token security module, an **access token** is the credential that an application (client) presents to an API to request access to resources according to the granted permissions. Simply possessing a token **does not mean** having access to every API, every operation, or every record.

After this lesson, you will be able to:

1. Explain the function of an access token in OAuth 2.0/OIDC, distinguishing it from an **ID token**, a **refresh token**, and an **authorization code**.
2. Distinguish three independent axes: **token purpose** (access/refresh/ID), **format** (JWT/opaque), and **usage mechanism** (bearer/sender-constrained).
3. Understand how **scope**, **audience**, and **validity lifetime** limit the usage scope of a token; recognize why scope does not replace resource-level authorization.
4. Describe access token validation requirements at the Resource Server, handling 401/403 errors, secure storage, refresh, and revocation.
5. Analyze scenarios where a token is sent to the wrong API, stolen/replayed, or granted broader permissions than needed.

## 1. What question does an access token answer?

An **access token** represents access rights granted by the system through an appropriate authorization flow. The **Client** sends the access token to the **Resource Server** (API) to prove that the request has an authorization basis; the API must still verify the token and apply its own authorization policy.

For example, a sales application obtains an access token to view a list of orders:

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
~~~

Upon receiving it, `orders-api` needs to answer at least:

- Was the token issued by a **trusted Authorization Server** and is it still valid?
- Is the token **intended for `orders-api`**?
- Does the token have the scope permitted to invoke the **read orders** operation?
- Which **specific orders** is the user or service behind the token authorized to read?

If any mandatory condition is missing, the API must deny the request. A token is not an "all-access pass"; it is only useful within the **trust and permission boundaries** agreed upon by the issuer and the recipient.

### Three easily confused axes

| Classification axis | Examples | Question it answers |
|---|---|---|
| **Purpose** | Access token, refresh token, ID token | What is the token used for and which component is it sent to? |
| **Format** | JWT, opaque token | Does the token carry self-verifiable structured data or is it a string requiring lookup? |
| **Proof of usage rights** | Bearer, sender-constrained | Is merely possessing the token enough to use it, or must possession of a key/certificate also be proved? |

An access token can be a **bearer JWT**, a **bearer opaque token**, or **sender-constrained**. You cannot infer permissions from whether a token string has dots, decodes as JSON, or starts with a prefix.

## 2. Where does an access token sit in OAuth 2.0/OIDC?

**OAuth 2.0** defines an authorization framework for a client to access resources on behalf of a principal or with a service identity within permitted boundaries. **OIDC** adds a user identity authentication layer on top of OAuth 2.0, commonly involving an **ID token**. In both cases, the token presented to a **resource API** is an **access token** appropriate for that API.

Important roles:

| Role | Responsibility |
|---|---|
| **Resource Owner** | Entity controlling the resource; typically the user in user-involved flows. |
| **Client** | Application wanting to access resources: web, mobile, or backend service. |
| **Authorization Server (AS)** | Authenticates/authorizes according to the corresponding flow and issues tokens to the client. |
| **Resource Server (RS)** | API receiving and validating the access token to protect data and operations. |

Example of the **Authorization Code with PKCE** flow for an application with a user:

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API
    U->>C: Open order viewing feature
    C->>AS: Authorization request + scope + PKCE challenge
    AS->>U: Authenticate and obtain authorization decision when needed
    AS-->>C: Authorization code
    C->>AS: Exchange code + PKCE verifier at token endpoint
    AS-->>C: Access token (+ refresh token if issued)
    C->>API: GET /orders, Authorization: Bearer <access_token>
    API->>API: Verify token, audience, scope, and order permissions
    API-->>C: Return only permitted data
~~~

The `client_credentials` flow is another example: the client is an application/service issued a token for itself, not necessarily involving an end user. When authorizing, the API needs to know whether the token represents a **user, service principal, or another principal type** according to the token contract and grant. Never assume every `sub` is a user ID.

### Requesting a scope does not mean being granted that scope

A client can request:

~~~text
scope=orders:read orders:write
~~~

The AS must decide the **actually granted scope**, based on the client, resource, policy, and Resource Owner consent where applicable. The granted scope may be **narrower** than the requested scope. The client must not assume it always receives all permissions it asked for; the API must rely on the verified token, not the initial token request.

Different OAuth 2.0 flows may have different token issuance methods, user interaction requirements, and refresh token issuance eligibility. Do not assume that every successful login guarantees a refresh token.

## 3. Scope: which operations is the token allowed to request?

**Scope** (authorization scope) describes the permission boundaries granted to a token. In OAuth 2.0, scopes are typically represented as space-delimited strings. Scope names and their exact meanings are agreed upon by the issuer and the resource-protecting system; **there is no universal standard list of scopes for every API**.

Example convention for an application:

| Scope | Meaning per `orders-api` contract |
|---|---|
| `orders:read` | Request to read orders that the principal is authorized to view. |
| `orders:write` | Request to create/modify orders allowed to be acted upon, subject to policy. |
| `orders:cancel` | Request to cancel an order if the principal is authorized and the order status permits. |
| `payments:refund` | Request a refund on the payments API, requiring the corresponding policy and audience. |

A scope is **not** a guarantee that every request in that operation group will be allowed. For example:

~~~text
Token has: scope = "orders:read", sub = "user-123", tenant = "tenant-a"
Request:   GET /orders/42
Order 42:  ownerId = "user-999", tenant = "tenant-b"
Result:    DENY, unless there is a valid explicit delegation policy.
~~~

The token satisfies the general requirement of "reading orders" but **does not pass** the ownership check and tenant boundary. From a security modeling perspective, distinguish between:

- **Scope:** the boundary within which API access is granted.
- **Role/permission:** what business role or permissions the principal holds, which may come from a trusted token or the current policy store.
- **Object-level authorization:** what the principal is allowed to do on a **specific resource** such as order 42.
- **Context:** additional conditions such as order state, tenant restrictions, or step-up authentication.

When naming scopes, prefer names expressing **resource + action**, consistent across AS, client, and RS. Avoid granting overly broad scopes like `admin` for a feature that only needs to view order history. Scope strings in OAuth are case-sensitive by specification; "fuzzy" matching, substring matching, or automatic expansion must not replace exact contract matching.

### A proper authorization check flow

~~~text
if token is not valid for this resource server:
    deny as unauthenticated

if "orders:read" not in grantedScopes(token):
    deny insufficient_scope

order = loadOrder(orderId)
if not canRead(principalFromVerifiedToken, order):
    deny forbidden

return authorizedOrderFields(order)
~~~

**Do not use** roles, scopes, or user IDs self-reported by the client in the JSON body or query string as the basis for decisions. Authorization check values must come from the verified token and trusted policy sources.

## 4. Audience: which API is the token intended for?

**Audience** identifies the recipients permitted to accept the token. In a JWT, the `aud` claim typically carries the audience as a string or an array, depending on the profile. With opaque tokens, the audience may be returned by the AS via introspection or an internal lookup mechanism. Not every access token contains JWT claims because **not every access token is a JWT**.

Suppose the same AS issues tokens for two APIs:

~~~text
Access token A: aud = "orders-api",  scope = "orders:read"
Access token B: aud = "billing-api", scope = "payments:refund"
~~~

Token A was issued for `orders-api`. If the application sends token A to `billing-api`, the billing API must **reject** it, even if token A was signed by an AS that the billing API also trusts. A signature only helps verify the issuer/integrity; it **does not transfer usage rights** of the token to a different recipient.

~~~mermaid
flowchart LR
    AS["Authorization Server"] --> A["Token A: aud orders-api"]
    AS --> B["Token B: aud billing-api"]
    A --> Orders["Orders API: verify and authorize"]
    A -. wrong audience .-> Billing["Billing API: reject A"]
    B --> Billing
~~~

### Audience and scope complement each other

| Check | Meaning | When missing |
|---|---|---|
| **Issuer** | Who is trusted by the API to issue tokens? | The string could be a forged token or from another organization. |
| **Audience** | Is the current API an authorized recipient? | Prone to **token substitution/confusion** across services. |
| **Scope** | What categories of actions is the token authorized to request? | A valid token can be used outside its authorized scope. |
| **Resource permissions** | Is the principal permitted to act on the specific data? | Prone to **BOLA/IDOR** and cross-tenant access. |

In OAuth 2.0, **Resource Indicators** (RFC 8707) allow a client to specify the target resource when requesting a token, if supported by the AS. In a multi-API architecture, issue tokens restricted to the required resource rather than defaulting to one access token used everywhere. A token with multiple audiences should only be accepted if the system **intentionally supports and fully controls** that case.

When a backend needs to call a downstream API, it must not arbitrarily forward the incoming access token to another API. It may need a separate token, a service authorization flow, or an AS-supported **token exchange**, with a new audience and scope appropriate for the target purpose.

## 5. How does an access token differ from a refresh token and an ID token?

| Criterion | **Access token** | **Refresh token** | **ID token (OIDC)** |
|---|---|---|---|
| **Used for** | Calling Resource Servers/APIs per granted permissions. | Requesting a new access token at the token endpoint. | Informing the **client** of the user authentication result. |
| **Recipient** | API matching the appropriate audience. | Authorization Server/token endpoint. | Designated OIDC client. |
| **Lifetime** | Typically short to reduce the abuse window; policy-dependent. | Can be longer, subject to rotation/expiration/revocation conditions. | According to OIDC authentication session policy. |
| **Contents** | JWT or opaque; may carry or reference scope, audience. | Usually an AS-managed secret; structure should not be inferred. | JWT with OIDC authentication claims per profile. |
| **Should not do** | Use at an API not listed in audience. | Send directly to a business API. | Use in place of an access token for API authorization decisions. |

An **authorization code** also differs from the three above: it is a short-lived, single-use code in an authorization flow for the client to exchange for tokens at the token endpoint. Do not send an authorization code to an API as an access token.

A common mistake is "an ID token is also a JWT and contains `sub` and `email`, so it can be used to call APIs." This conclusion is wrong because **the ID token is intended for the client** and has a different audience/purpose. Similarly, a refresh token is valuable for extending sessions but **is not a direct credential for calling APIs**.

## 6. How do JWT and opaque formats affect API verification?

### JWT access token

A JWT can carry claims for the API to verify locally using a trusted signature. Example **illustrative payload**, not a real token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

Fields to understand:

- `iss`: issuer. The API must compare this against a **configured trusted issuer**.
- `sub`: principal/subject described by the token; can be a user or a service depending on the flow.
- `aud`: API/recipient permitted to accept the token.
- `scope`: granted authorization scope; representation may vary by profile.
- `iat`, `nbf`, `exp`: issued-at time, not-before time, and expiration time (Unix time).
- `client_id`: client issued the token; does not replace user identity.

**Base64URL decoding is not JWT verification.** The API must verify the signature using an appropriate key belonging to a trusted issuer, restrict allowed algorithms, check issuer/audience/time/purpose, and only then use claims for authorization. Do not trust key-providing URLs or algorithms requested by the token when that source is not yet trusted.

In particular, standard signed JWS JWTs **do not encrypt the payload**. Do not put passwords, payment info, or secrets into claims assuming only the intended recipient can read them. Signatures protect integrity and origin within the corresponding trust model; they **do not automatically ensure confidentiality**.

### Opaque access token

An opaque token is a string from which the client and API should not infer permissions based on appearance. The API can verify it through a controlled state store or AS **token introspection** (RFC 7662), then check the `active` status and metadata such as audience, scope, subject, and expiration if needed.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Orders API
    participant AS as Authorization Server
    C->>API: Authorization: Bearer <opaque token>
    API->>AS: Introspection over trusted connection and authentication
    AS-->>API: active, aud, scope, sub, exp (if provided)
    API->>API: Check metadata + order permissions
    API-->>C: Allow or deny
~~~

**`active: true` does not replace audience or per-object authorization.** If introspection omits an attribute required by API policy, the API must not default to assuming the token has permission. Caching introspection improves performance but can **delay revocation enforcement**; an appropriate cache duration must be determined.

### Practical comparison

| Criterion | Signed JWT access token | Opaque access token |
|---|---|---|
| Common verification method | API verifies signature and claims, potentially locally. | API calls introspection/lookup at a trusted source. |
| Network dependency during verification | Potentially lower if a valid JWKS cache exists. | May need to query the AS or state store. |
| Immediate revocation | Not inherent if only checking signature and `exp`. | Can support centralized status checking, depending on cache. |
| Content exposure | JWS payload is readable even with a valid signature. | Contents are not self-describing to token holders. |
| Resource-level permission evaluation | **Always performed by the API.** | **Always performed by the API.** |

There is no universally superior format: the choice depends on the ecosystem, revocation capabilities, latency requirements, limits on data in tokens, and trust design.

## 7. How does a Resource Server validate an access token?

The workflow below is **control pseudocode** and does not replace a vetted OAuth/JWT library:

~~~text
handle(GET /orders/{id}, request):
    token = parseAuthorizationBearer(request)
    if token missing or malformed:
        return 401

    policy = trustedConfigFor("orders-api")
    verified = verifyAccessToken(token, policy)
        # JWT: trusted issuer/key/algorithm, signature, claims
        # opaque: trusted introspection/lookup, active + metadata
    if verified invalid, wrong audience, expired or inactive:
        return 401

    if policy.requiresSenderProof and not verifySenderProof(request, token):
        return 401

    if "orders:read" not in verified.scopes:
        return 403

    order = loadOrder(id)
    if order not found:
        return 404
    if not canRead(verified.principal, order, currentPolicy):
        return 403  # or 404 per resource-hiding policy

    return 200 with permittedOrderFields(order)
~~~

**Decision point:** an access token accepted at the initial authentication/authorization layer **does not mean** the request is authorized at the record level. The `orders:read` scope does not automatically grant permission on order 42, tenant B, or data restricted due to business state.

### HTTP 401 and 403 when using bearer tokens

| Scenario | Common response |
|---|---|
| Missing token on a protected resource | **401 Unauthorized** with an appropriate `WWW-Authenticate` challenge. |
| Invalid signature, expired, rejected, or wrong audience token | **401 Unauthorized**; for bearer, the `invalid_token` error may be used. |
| Valid token but insufficient scope | **403 Forbidden**; for bearer, `insufficient_scope` and required scope per policy may be used. |
| Has scope but not allowed to view the specific record | **403** or **404** if hiding the record's existence is required. |

Illustrative responses following the bearer challenge mechanism:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
~~~

Do not echo back the raw token or sensitive details about the principal. A client may request a new access token upon expiration errors within policy limits, but **must not loop infinitely** on 403 because lack of permission is not necessarily resolved by refreshing.

## 8. Limiting token usage throughout its lifecycle

### Issuing according to the principle of least privilege

- Restrict **audience** to the Resource Server that actually needs it.
- Grant only the **scopes** needed for the current functionality; separate read, write, and sensitive operations where appropriate.
- Set a **validity lifetime** that is just long enough, typically short for bearer access tokens because an exposed token can be reused before expiration.
- Optionally bind the token to a client or key/certificate per policy; do not assume every access token is purely bearer.
- Do not rely on unverified `sub`, scope, or role, even if the JWT payload is clearly readable.

### Storing and transmitting in the right places

**In transit**, clients typically send the access token in the header:

~~~http
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
~~~

Use HTTPS/TLS; do not send tokens to untrusted domains and avoid putting tokens in URL queries, logs, error tracking, analytics, browser history, or support tickets. RFC 6750 describes several ways to transmit bearer tokens; **the `Authorization` header is the preferred method** for normal API usage. Do not send refresh tokens to Resource Servers.

**In the browser**, access tokens in `localStorage`/`sessionStorage` can be read by same-origin JavaScript and are easily exposed upon XSS. Keeping tokens in memory reduces persistence, yet XSS can still read or use them while the page is running. A **Backend for Frontend (BFF)** architecture can keep tokens on the server and use appropriately configured `HttpOnly`, `Secure`, `SameSite` session cookies, though CSRF and XSS must still be evaluated and mitigated per the corresponding model. `HttpOnly` does not make a page immune to XSS.

**On mobile/desktop**, use platform-appropriate secret storage and restrict unprotected logs/backups. **On the backend**, keep tokens/secrets in a secret management store, grant least-privilege access, and avoid committing them to repositories.

### Refresh, expiration, logout, and revocation

When an access token expires, the client must have a valid way to obtain a new token, such as repeating the authorization flow or using a **refresh token if issued**. Refresh tokens are only sent to the AS **token endpoint**; the system should protect them specially and apply rotation/sender-constraining appropriate to the client type and risk level.

Key takeaways:

- **Expiration** limits how long a stolen token can be used; it does not stop abuse while the token remains valid.
- **Logging out** of a client does not by default immediately invalidate all issued access tokens.
- **Revoking** tokens requires an explicit mechanism. Opaque tokens may allow easier status lookup if introspection is not cached too long; locally self-verified JWTs typically remain valid until `exp` unless the API has a denylist, session check, introspection, or additional state policy.
- **Role or membership changes** can cause stale claims to not reflect current permissions; sensitive actions need a refresh/policy-reconciliation strategy.

Do not design extremely long-lived access tokens just to spare the client from requesting new ones; doing so extends the window during which an attacker can use a leaked token.

## 9. Stolen tokens: how do bearer and sender-constrained differ?

With a **bearer access token**, anyone holding a valid token can present it. The API cannot deduce that the current sender is the original recipient solely from a JWT signature or an opaque string having `active: true`.

~~~mermaid
sequenceDiagram
    participant U as Legitimate Client
    participant A as Attacker
    participant API as Resource Server
    Note over U,A: Bearer token leaked via logs, XSS, or device
    U->>API: Bearer access token
    API-->>U: Allowed if sufficient permissions
    A->>API: Replay the same bearer access token
    API-->>A: May be allowed if token is still valid and authorized
~~~

To reduce risk:

| Measure | Effect | Limitation |
|---|---|---|
| TLS, XSS prevention, secret log redaction, secure storage | Reduces risk of theft. | No absolute guarantee if the endpoint/device is compromised. |
| Narrow scope/audience | Limits the types of operations and APIs an attacker can use. | Does not prevent operations within the granted scope. |
| Short-lived access tokens and revocation | Narrows the window of abuse. | Revocation or cache delays may exist. |
| **DPoP** or **mTLS certificate-bound token** | Binds the token to proof of possession of the sender's key/certificate. | If the attacker has both the token and key-usage rights, risk remains. |

DPoP (RFC 9449) uses a signed proof tied to the request and client's key; mTLS (RFC 8705) can bind a token to the client certificate. The Resource Server must verify the corresponding proof, not just the token. This is a **sender-constrained** mechanism; it differs from pure bearer tokens in that copying the token alone may not suffice for replay.

**Signed JWTs do not inherently prevent replay.** `jti`, if present, is just an identifier; appropriate policy and state tracking/proof verification are required to use it for replay detection where needed.

## 10. Common mistakes when scoping access tokens

| Misconception/mistake | Problem | Correct understanding |
|---|---|---|
| "The JWT has `role=admin`, so it works on any API." | Fails to check issuer, audience, token type, and resource policy. | Always verify tokens for the current API; permissions do not automatically cross service boundaries. |
| "Having `orders:read` means viewing every order." | Ignores ownership, tenant, and state. | Scope is only one layer; object-level authorization is required. |
| "A refresh token is a stronger access token." | Used in the wrong place; increases risk of extending hijacked sessions. | Refresh tokens only serve to request new tokens at the AS. |
| "OIDC ID tokens also work with APIs." | Confuses token purpose. | APIs require access tokens with the correct audience. |
| "Opaque tokens look properly formatted, so they are real." | Strings have no self-verifiable meaning. | Look up/introspect against a trusted source. |
| "Signed JWTs cannot be read by anyone." | Signed JWS does not encrypt contents. | Do not put secrets in payloads without proper confidentiality protection. |
| "Logging out or changing password invalidates all old access tokens immediately." | Depends on revocation/session policy. | Design explicit TTL, state, and revocation. |
| "The frontend hides the edit button, so the API doesn't need to check." | Callers can send HTTP requests directly. | Enforce final decisions and block unauthorized actions on the backend. |
| "Signed by the same AS, so tokens can be passed across microservices." | Prone to token confusion and unintended privilege expansion. | Match audience per RS; exchange/issue separate tokens when needed. |

## 11. Reasoning scenarios

**Scenario A — Right scope, wrong audience.** A client has a JWT access token with `scope=orders:read`, `aud=orders-api` and calls `billing-api`. Billing API verifies the signature from the same AS. Should it be processed?

**Explanation:** No. The token is intended for `orders-api`; a token validly issued for `billing-api` is needed, while also satisfying that API's scope and permissions.

**Scenario B — Same tenant, different owner.** Token has `aud=orders-api`, `scope=orders:read`, `sub=user-123`. Order 42 belongs to `user-456` in the same tenant. Can the API return order 42 just because it's the same tenant?

**Explanation:** No, unless business policy permits shared reading or support permissions have been granted. Permissions must be checked on the **specific order**.

**Scenario C — Refresh token sent to an API.** A client sends a refresh token value in the `Authorization: Bearer ...` header when calling `GET /orders`. What should the API do?

**Explanation:** Reject it. Refresh tokens are not for Resource Servers; they must be protected and used only at the token endpoint in allowed flows.

**Scenario D — Unexpired JWT after logout.** The client clears the session and token in the browser, but an attacker previously copied the access token. The API only checks signature and `exp`. Can the attacker use the token?

**Explanation:** Possibly, until expiration or until a revocation mechanism enforced by the API takes effect. Deleting tokens client-side cannot retract already-exposed copies.

**Scenario E — Active opaque token with missing scope.** Introspection returns `active=true`, `aud=orders-api`, `scope=orders:read`. The client requests `POST /orders/42/cancel`. What happens?

**Explanation:** Reject if the cancel policy requires `orders:cancel` and appropriate object permissions. `active` and matching audience alone are not enough.

## Access token design checklist

1. **Right purpose:** only supported access tokens may be used to call APIs; do not substitute ID/refresh tokens.
2. **Right recipient:** verify trusted issuer, target audience, and token type per profile.
3. **Right permissions:** match actually granted scopes, valid permissions/roles, and resource/tenant policies.
4. **Right time:** check expiration, start time, revocation status, and permission changes as required.
5. **Right sender when needed:** verify proof for DPoP/mTLS if using sender-constrained tokens.
6. **Protect across lifecycle:** TLS, appropriate storage, logs free of tokens, suitable TTL, refresh token protection, and an exposure response plan.

## Key takeaways

**Access tokens are used to request access to a Resource Server according to granted permissions.** **Audience** restricts where a token is accepted; **scope** restricts what types of actions are authorized; **API authorization** decides whether the principal has permissions on a specific resource. JWT and opaque are representations, while bearer and sender-constrained are usage mechanisms. Tokens must be verified, protected, time-bounded, and paired with an appropriate revocation strategy; a valid access token **does not automatically open every door**.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
