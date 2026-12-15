# Trust Boundaries Between Client, Authorization Server, and Resource Server

In systems using OAuth 2.0 or OpenID Connect (OIDC), a token often passes through multiple components before an API returns data. The core security question is not merely "is the token valid?", but also **who issued the token, who is allowed to use the token, which API the token was created for, and which component is responsible for making the access decision**. That is the problem of *trust boundaries*.

This lesson focuses on the three roles—**client**, **authorization server**, and **resource server**—while explaining where JWTs, opaque tokens, access tokens, and refresh tokens sit in the trust model, the verification lifecycle, and defenses against token theft or replay.

## 1. What Is a Trust Boundary?

A *trust boundary* is a boundary across which data or requests pass from one principal with a given level of trust, responsibility, or control to another. Whenever a boundary is crossed, the receiving party must independently verify appropriate evidence rather than implicitly trusting data supplied by the sender.

In OAuth 2.0, three primary components carry distinct responsibilities:

| Component | Role | Primary Trust Anchor | What Must Never Be Implicitly Trusted |
| --- | --- | --- | --- |
| **Client** (web, mobile, backend app) | Requests authorization, obtains tokens via the appropriate flow, and uses access tokens to call APIs | Authorization server configuration and validated OAuth/OIDC flow results | Never assume that holding a token automatically grants access to every API |
| **Authorization server (AS)** | Authenticates users when required, evaluates authorization grants, authenticates clients per client type, and issues/manages tokens | Identities, authorization policies, client registrations, and keys/tokens controlled by the AS | Never treat every request containing a `client_id` as coming from a legitimate client |
| **Resource server (RS)** | Receives access tokens, validates them, and enforces resource access policies | Trusted configured AS/issuer **and** the API's own authorization policies | Never treat a client-sent token or a decoded claim as sufficient proof before verification |

The user (*resource owner*) may participate in granting authorization to the client. However, **client is not synonymous with user**: in the `client_credentials` flow, the client is one service calling another without any direct end user. The AS and RS may also be deployed within the same physical system, yet their trust responsibilities remain distinct.

An HTTPS connection protects data in transit; it **does not replace** token verification, audience checks, or authorization at the API. Likewise, two services running in the same VPC or Kubernetes cluster do not make data sent by one service automatically trustworthy to the other.

## 2. Typical Flow: Authorization Code with PKCE

Suppose an order management application wants to call `GET /orders/42` on `orders-api`. With the *authorization code* flow (using PKCE), a typical path looks like this:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server (orders-api)
    U->>C: Requests to view order
    C->>AS: /authorize (client_id, redirect_uri, state, code_challenge)
    AS->>U: Login and consent (when required)
    U-->>AS: Completes
    AS-->>C: Redirect: code, state
    C->>C: Validates state
    C->>AS: POST /token (code, code_verifier)
    Note over C,AS: Confidential clients also authenticate to AS
    AS-->>C: access_token (and other tokens if issued)
    C->>RS: GET /orders/42, Bearer access_token
    RS->>RS: Verifies token and permissions on order 42
    RS-->>C: Data or 401/403 error
```

These steps illustrate three critical boundaries:

1. **Client → AS:** the client must use the proper flow, redirect URI, and PKCE; the AS validates the request, user/grant, and client according to client type.
2. **AS → RS, via the token:** the RS trusts the token only after verifying it came from a trusted issuer, is intended for that RS, is still valid, and satisfies required usage conditions.
3. **Client → RS:** the client presents the token, but **the RS makes the final decision** on whether to allow access to a specific order.

In OIDC, the AS can also act as an *OpenID Provider* and issue an **ID token** to the client to confirm the authentication event. The ID token's recipient is the client; it does not automatically become an access token for calling APIs.

## 3. The Client ↔ Authorization Server Boundary

### 3.1. The AS Does Not Trust Client Identity Just Because It Sees `client_id`

`client_id` is a public identifier assigned during application registration, **not a password**. How a client authenticates depends on its ability to keep secrets confidential:

- **Public clients** such as mobile apps or SPAs running in a browser cannot securely protect an embedded `client_secret` over time. The AS must not rely on such a secret to authenticate the app. The authorization code flow with PKCE binds the code exchange to the party that initiated the request.
- **Confidential clients** such as a backend with secure secret storage can authenticate to the AS using a client secret, private-key JWT, mTLS, or another AS-supported mechanism. PKCE still provides valuable protection in the authorization code flow.

PKCE protects the **authorization code** exchange: the client generates an unpredictable `code_verifier`, sends a `code_challenge` when starting, and presents `code_verifier` when exchanging the code; the AS verifies the match. **PKCE does not prove a public client is confidential or unconditionally trustworthy**, nor does it by itself solve all CSRF or redirect misconfiguration issues.

### 3.2. What Must Be Checked When Crossing the Boundary

| Actor | Checks / Responsibilities | If Skipped |
| --- | --- | --- |
| Client | Use the intended AS; generate and validate `state` bound to the request session; protect `code_verifier` | Login response confusion, session mismatch, or CSRF/mix-up attacks depending on flow |
| AS | Validate registered `client_id`; exact-match redirect URI per registration policy; verify code is unexpired, single-use, and matches client/redirect URI/PKCE | Code used by wrong client, redirected to attacker destination, or replayed |
| AS | Authenticate confidential clients when required; restrict scopes and resource/audience per policy; issue refresh tokens only when appropriate | Over-privileged grants or tokens issued to ineligible parties |
| OIDC Client | Validate ID token per OIDC: issuer, client audience, signature, timestamps, and `nonce` if used | Accepting login results belonging to another session, client, or issuer |

The authorization code travels through browser redirects and exists solely to **exchange for tokens at the AS**; it is not an access token to send to an RS. Codes should be short-lived and single-use. Clients should prevent code/token leakage via logs, URL history, referrers, or tracking tools.

## 4. The Client ↔ Resource Server Boundary

Clients typically send the access token in an HTTP header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

With a **bearer token**, anyone holding the token value can attempt to use it unless additional bindings like mTLS or DPoP are enforced. Therefore, the RS must treat tokens received over the network as **untrusted input** until verification completes. Avoid sending bearer tokens in query strings whenever possible, as URLs frequently appear in browser history, logs, and monitoring systems.

The RS must not replace authentication with a client-supplied header like `X-User-Id: admin`, a `role` field in a JSON request, or the fact that the UI hid a "Delete" button. All of those can be modified on the client. If an API gateway pre-authenticates requests, the RS still needs a clear trust model for the gateway-to-service channel: accept internal identity headers only from an authenticated gateway, block direct access that could spoof headers, and define which service enforces authorization checks.

Even a valid token with the `orders:read` scope does not prove the caller may view **order 42**. The RS must still check the order's owner, organization/tenant, resource state, roles, or applicable business policies.

### Example: Token Validation vs. Data Authorization

The Java snippet below is **design-oriented pseudocode**; `verifier` represents a tested, pre-configured OAuth resource server verifier rather than a specific library:

```java
VerifiedAccessToken token = verifier.verify(
    rawBearerToken,
    "https://auth.example.test", // trusted issuer
    "orders-api"                 // audience accepted by this API
);
// verify must check signature/JWKS or introspection, expiration,
// token type, issuer, audience, and applicable token bindings.

if (!token.hasScope("orders:read")) {
    return forbidden(); // HTTP 403
}

Order order = repository.findById(42);
if (order == null) {
    return notFound();
}

if (!order.tenantId().equals(token.tenantId())
        || !order.ownerUserId().equals(token.subject())) {
    return forbidden(); // Not allowed to view another user's/tenant's order
}

return ok(order);
```

If the token is missing or invalid, the RS typically returns **401 Unauthorized** with appropriate challenge metadata; if authenticated but lacking permissions, it typically returns **403 Forbidden**. Returning 404 instead of 403 in some cases to avoid leaking resource existence is a policy choice.

This example assumes the token represents a **user** and contains a verified tenant attribute. For a `client_credentials` token, `sub` may represent the client or a service principal, so it must not be assumed to be an end-user ID. In that case, a separate service-to-service policy must apply.

## 5. The Authorization Server ↔ Resource Server Boundary

The RS **does not need to trust who the client is in order to trust an access token**. It needs to trust the **issuer** and the token validation process executed by the RS itself. There are two common approaches, depending on token format and architecture:

### 5.1. JWT Access Tokens

JWT is a token **format** carrying claims; access token is a usage **role/purpose**. An access token can be a JWT, but not every JWT is an access token. A signed JWT (JWS) normally has a payload readable after Base64URL decoding, because **a signature guarantees integrity/provenance within the scope of trusted keys, not confidentiality encryption of the contents**.

Illustrative payload of a JWT access token:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "client_id": "shop-web",
  "tenant_id": "tenant-a",
  "iat": 1893456000,
  "exp": 1893459600
}
```

This is only an example of claims; extension claim names, scope representation, and the meaning of `sub` depend on the issuer's profile/token contract. `iat` and `exp` are Unix timestamps in seconds. **Decoding valid JSON does not mean the token is valid**: first you must verify the signature, keys, algorithm, and semantic conditions.

The RS performs at minimum the following checks per the system's token contract:

1. **Issuer (`iss`):** exact issuer trusted by the RS; reject tokens from unapproved environments, tenants, or AS instances.
2. **Signature and algorithm:** verify using public keys obtained from the trusted issuer's configuration/metadata/JWKS; restrict allowed algorithms. Never fetch keys from an arbitrary URL specified in the token header, and never accept `alg: none` for tokens requiring signatures.
3. **Audience (`aud`):** the token was issued for `orders-api`, not another API. This is a critical barrier against replaying a token from service A to service B.
4. **Lifetime:** `exp` has not passed; `nbf` (if present) is active; handle clock skew within a reasonable bound.
5. **Type and purpose:** accept only access tokens matching the agreed profile; do not treat an ID token or refresh token as an access token.
6. **Scope and additional constraints:** required scopes/permissions, token binding (`cnf`) if present, and relevant tenant or client per policy; then enforce authorization on the specific resource.

`kid` in the JWT header is only a **hint for selecting a key from the trusted key set**, not permission to connect to an external address suggested by the token. The system must also handle key rotation safely and bound key caching appropriately.

### 5.2. Opaque Access Tokens

An opaque token is a string that the RS cannot interpret on its own by decoding. A common approach is for the RS to call the AS's **token introspection endpoint** over a protected channel using an allowed authentication mechanism:

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Token introspection (RS authenticates to AS)
    AS-->>RS: active, scope, aud, iss, sub... (per profile)
    RS->>RS: Checks active, audience, scope, and resource permissions
    RS-->>C: API result
```

`active: true` only indicates that the token is considered active by the AS in the introspection context. The RS must still match the **right audience/resource, permissions, and principal** per its contract with the AS. The RS must protect the credentials used with the introspection endpoint and balance timeouts/caching between performance, availability, and how quickly token revocation takes effect.

| Characteristic | Self-Verified JWT Access Token at RS | Opaque Access Token with Introspection |
| --- | --- | --- |
| Issuing authority verification | Signature, issuer, and trusted metadata/keys | Response from AS over a trusted endpoint and authentication |
| Need to query AS on each API call? | Usually no, unless additional status checks are performed | Depends on caching policy; typically the RS needs to look up status |
| Revocation before expiration | Requires additional mechanisms such as denylist, status check, or shorter lifetimes | Can be reflected via introspection, depending on caching and AS |
| Key risks to manage | Incorrect claim/key validation, stale permissions persisting until expiration | Dependency on AS, latency, status caching, and introspection security |

Neither JWT nor opaque tokens determine security by themselves: **the verification pipeline, key management, lifetimes, authorization checks, and token storage** determine the outcome.

## 6. Access Token, Refresh Token, ID Token: Who May Receive Which?

A common boundary error is misusing tokens simply because they all look like "security character strings".

| Type | Purpose | Intended Recipient / Verifier | What Must Not Be Done |
| --- | --- | --- | --- |
| **Access token** | Presents authorization to access resources/APIs | Target RS, per allowed issuer and audience | Take a token for API A and send it to API B if B is not in the audience |
| **Refresh token** | Requests new access tokens per AS policy | AS token endpoint; stored and used by the client per client type | Send a refresh token to a resource server |
| **ID token (OIDC)** | Provides user authentication claims to the client | Client/Relying Party, per OIDC rules | Use as a bearer access token to call APIs |
| **Authorization code** | Short-lived code for the client to exchange for tokens | AS token endpoint along with matching PKCE/client info | Use as a long-lived credential or API call token |
| **Session cookie** | Maintains a session with the specific app/AS that issued it | Server bound to the session and corresponding cookie rules | Assume an AS login cookie grants RS access |

Access tokens generally carry permissions **granted to a client for a resource**; refresh tokens typically have a more sensitive scope because they can obtain new tokens. When implementing refresh tokens, consider rotation, *reuse detection* for rotated tokens, client binding, and lifetime policies. Public clients require refresh token protections aligned with their actual ability to hold secrets.

In OIDC, the client validates the ID token for **login**, while the RS validates the access token for the **API**. Both checks may use JWT technology, yet they differ in **audience, purpose, and policy**. Separating them prevents *token substitution*: a token valid in context A being misused in context B.

## 7. Trust Boundaries in the Browser and Internal Services

### 7.1. Browser ↔ Frontend/Backend

JavaScript running in a browser operates in an environment exposed to XSS, malicious extensions, or user tampering. Never embed a client secret in a SPA, JavaScript bundle, or mobile app and treat it as confidential. Tokens stored in `localStorage` or `sessionStorage` can be read by malicious same-origin JavaScript; keeping tokens in memory limits persistence but does not by itself eliminate XSS impact.

The **Backend for Frontend (BFF)** pattern can keep access/refresh tokens on the backend and use `HttpOnly`, `Secure`, `SameSite` session cookies for the browser. This prevents JavaScript from directly reading tokens; you must still enforce **CSRF** protections for cookie-based actions, XSS defenses, CORS configuration, session protection, and API authorization. `HttpOnly` does not make an application immune to XSS: malicious scripts can still send requests under the user's session.

**CORS is not an authentication/authorization system**: it restricts certain ways browsers let JavaScript read cross-origin responses, rather than proving the authorization of any request received by the RS. Every API must still verify tokens and enforce authorization server-side.

### 7.2. Service A ↔ Service B

In microservices, `payment-service` may be a client of `inventory-api` while also acting as an RS for other apps. Each hop is a boundary:

- If service A calls B using `client_credentials`, B must validate the access token intended for **B**, the granted service scopes, and B's policies; make no automatic assumption about an end user.
- If A needs to call B **on behalf of a user**, there must be an explicit delegation mechanism (e.g., AS-supported token exchange/delegation) and an appropriate audience. Never blindly forward an access token issued only for A.
- Never trust `X-User-Id` or `X-Tenant-Id` headers passed across multiple hops from an unauthenticated source. Each hop must know which party establishes and protects identity context.

In multi-tenant systems, the `(iss, sub)` pair typically needs to be considered together to distinguish identifiers across issuers; tenant claims must also be verified and compared against the tenant owning the data. Broad scopes like `orders:read` **do not replace** cross-tenant isolation checks.

## 8. Improper Boundary Crossings and Mitigations

| Scenario | Broken Boundary | Appropriate Mitigation |
| --- | --- | --- |
| API only `decode`s JWT and trusts `role=admin` | Client → RS: trusting unverified claims | Verify signature/issuer/audience/lifetime and enforce server-side authorization |
| Token for `billing-api` accepted by `orders-api` | AS → RS: ignoring audience | Every RS must validate its own `aud`/resource |
| Frontend sends ID token instead of access token | Client → RS: token purpose confusion | Distinguish token type/profile, audience, and enforce the right contract |
| Token leaked via URL, logs, XSS, or lost device | Attacker obtains bearer token | HTTPS, minimize logging, protect storage, short TTL, revoke when needed; consider mTLS/DPoP |
| Attacker replays freshly stolen bearer token | No proof caller is the legitimate owner | Sender-constrained tokens (mTLS/DPoP) where appropriate, proof verification, and replay protection |
| Refresh token stolen and reused repeatedly | Client ↔ AS: long-lived credential exposed | Protect refresh tokens, rotation/reuse detection, revoke token family upon abuse |
| API allows viewing another tenant's order just because scope matches | RS ↔ business data: missing object-level authorization | Check owner, tenant, and per-resource policy |
| RS selects key from an arbitrary URL supplied in JWT header | RS ↔ key source: uncontrolled issuer expansion | Pin trusted issuer/JWKS, allowlist algorithms, controlled key rotation |
| User permissions revoked while JWT is still unexpired | AS ↔ RS: issuance-time permissions differ from current permissions | Appropriate TTL, dynamic permission lookup, revocation/denylist, or introspection per risk |

**mTLS** and **DPoP** can bind an access token to the token user's key/certificate (*sender-constrained token*). When using DPoP, the RS/AS must verify the proof against the request (HTTP method, URI, timestamp, `jti`/nonce per policy) and the key bound to the token; simply adding a header without verifying the binding does not stop replay. These mechanisms reduce reuse of leaked tokens, though they do not replace fixing the root cause of token leakage.

## 9. When Tokens Are Renewed or Revoked, Who Is Responsible?

Tokens have a lifecycle: **issuance → storage → presentation → verification → expiration or revocation**. Trust changes over time:

1. **AS issues:** constrains audience, scopes, lifetime, token type, and permitted clients. Never grant broad permissions merely because a client requests them.
2. **Client stores:** prevents exposure of access/refresh tokens via logs, analytics, URLs, or unsuitable storage. Choose storage suited to mobile, SPA, or backend; restrict internal access.
3. **RS verifies on every use:** must evaluate token status per the chosen mechanism; a previously valid token is not guaranteed to remain valid.
4. **AS handles renewal/revocation:** refresh tokens are exchanged at the AS and may be rotated or invalidated; the RS does not turn an access token into a refresh token.
5. **RS reflects permission changes:** self-verified JWTs may continue to be accepted until expiration unless a denylist or extra checks exist. Introspection can reflect revocation sooner, depending on cache duration and AS availability.

Example: an administrator revokes a user's `orders:read` permission at 10:00, while an already-issued JWT access token expires at 10:10. If the RS checks only signature, `exp`, and scopes inside the token, the stale permission may remain usable until 10:10. Systems requiring immediate revocation need additional controls such as current-permission lookup at the RS, introspection, or a revocation list. Never promise that "JWTs are automatically invalidated the moment a user logs out."

## 10. Checklist for Designing Token-Protected APIs

Before shipping a token flow to production, clearly answer:

- **Who is the client?** Public or confidential? If authorization code flow, are PKCE, `state`, redirect URIs, and client authentication implemented properly?
- **Who is the trusted issuer?** Has the RS configured a fixed issuer and JWKS/introspection source with algorithm controls and key rotation?
- **Who is the access token for?** Does the RS verify `aud`, token type, `exp`/`nbf`, scopes, and proof-of-possession bindings if applicable?
- **Who enforces resource authorization?** Are user/service principal, owner, tenant, and action checked against the actual target object?
- **Where do tokens live?** Could access/refresh tokens leak into URLs, logs, frontend client secrets, or XSS-accessible storage?
- **What happens if a token is stolen, replayed, or revoked?** Are TTLs, rotation, reuse detection, caching/introspection policies, and incident response in place?
- **Are there multiple APIs or tenants?** Can tokens be forwarded to the wrong audience, misattributed across issuers, or trusted via unverified identity headers across boundaries?

### Conclusion

**The client requests and presents tokens; the authorization server issues and manages token-bound trust; the resource server independently verifies tokens and decides resource access.** Each party trusts only evidence within its scope. Keeping these three boundaries sharp prevents accepting ID tokens by mistake, skipping audience checks, trusting unverified claims, leaking refresh tokens, and loose authorization in OAuth 2.0/OIDC.

**Technical standards for further reading:** OAuth 2.0 Bearer Token Usage (RFC 6750), PKCE (RFC 7636), Token Introspection (RFC 7662), Token Revocation (RFC 7009), JWT Best Current Practices (RFC 8725), JWT Profile for OAuth 2.0 Access Tokens (RFC 9068), OAuth 2.0 Security Best Current Practice (RFC 9700), and OpenID Connect Core.
