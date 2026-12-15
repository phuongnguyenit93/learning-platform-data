# Who Issues Tokens and Who Verifies Them?

When an API receives an `Authorization: Bearer ...` string, the first security question is not "can this string be decoded?", but rather: **Who has the authority to issue this token, on what basis does the API trust the token, and what is the token allowed to be used for?** This is the core trust boundary in token security.

In OAuth 2.0 and OpenID Connect (OIDC), the party that **issues** a token and the party that **verifies/consumes** it are typically two different components. In particular, **a valid signature alone is not enough to grant access**: the token must also come from the right issuer, target the right audience, still be valid, and carry permissions appropriate for the requested resource.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify who issues access tokens, refresh tokens, and ID tokens; distinguish the roles of the **Authorization Server**, **OpenID Provider**, **Client**, and **Resource Server**.
- Explain how an API validates JWT-based access tokens using public keys, or validates opaque tokens via introspection.
- Define trust boundaries using `iss` (issuer), `aud` (audience), expiration, scopes, and actual permissions on resources.
- Recognize why ID tokens, refresh tokens, or tokens intended for another API must not be used in place of an access token for the current API.
- Design foundational controls to mitigate token theft, replay, delayed revocation, and verification key misconfiguration.

## 2. Roles in the Trust Model

| Role | Primary Responsibility | What Is Trusted, and Its Limits |
|---|---|---|
| **Resource Owner / End User** | User or resource owner granting authorization according to an appropriate flow. | A successful login does not mean every API must allow every operation. |
| **Client** | Web, mobile, backend application, or service requesting tokens to call an API. | The client **receives and uses** tokens per the protocol; normally a client does not self-issue access tokens that are valid for other APIs. |
| **Authorization Server (AS)** | Authenticates/authorizes according to OAuth 2.0 flows, issues access tokens and potentially refresh tokens; manages policies, keys, and token lifecycle. | It is the issuing authority that the Resource Server has explicitly configured itself to trust. |
| **OpenID Provider (OP)** | Identity provider in OIDC that issues **ID tokens** to the OIDC Client and often also serves as the Authorization Server. | An ID token proves the authentication result to the right client; it is not automatically a ticket to access every API. |
| **Resource Server (RS)** | API holding protected data/business logic; receives access tokens and decides whether to accept or reject requests. | Verifies token validity **and** enforces permissions on the endpoint/resource. |
| **API Gateway** (if present) | May validate tokens at the edge and forward authentication context to downstream services. | Trusted only if the internal path is protected, headers cannot be forged by clients, and downstream services enforce appropriate policies. |

Consider an example system consisting of:

- Authorization Server: `https://auth.example.com`.
- Orders API: `https://orders.example.com`, with audience identifier `orders-api`.
- Payments API: `https://payments.example.com`, with audience identifier `payments-api`.
- Application: `shop-web`, which logs users in and calls permitted APIs.

**Trust relationships must be configured in advance.** The Orders API trusts access tokens issued by `https://auth.example.com` **for the audience `orders-api`**, subject to the Orders API's own authorization policy. A JWT validly signed by another system using that system's key will still not be accepted by default by the Orders API.

### Which Party Is the "Issuer"?

The **Issuer** is the identifier of the system authoritative for issuing tokens. In a JWT, the `iss` claim usually carries this identifier. It is not synonymous with the logged-in user (`sub`), the application calling the API (`client_id`/`azp` depending on the token profile), or the API receiving the token (`aud`).

In a system with multiple identity providers, an application may accept multiple issuers, but **each issuer must be explicitly declared along with its corresponding key set, audience, and policy**. You should never inspect `iss` inside an unverified token and automatically trust whatever URL or key set the token points to.

## 3. Who Issues and Who Verifies Each Token Type?

| Token Type | Who Issues It? | Who Receives and Verifies It? | Primary Purpose |
|---|---|---|---|
| **JWT access token** | Authorization Server | Resource Server (API), or a delegated API protection component | Grants permission to call a set of APIs/actions according to audience, scope, and policy. |
| **Opaque access token** | Authorization Server | Resource Server verifies via **token introspection** or a trusted lookup mechanism | Same purpose as a JWT access token, but the token string itself does not expose claims for the API to read directly. |
| **Refresh token** | Authorization Server | **Authorization Server** when the client exchanges it for a new access token | Maintains an authorization session; not used to call business APIs. |
| **ID token (OIDC)** | OpenID Provider | **OIDC Client** with the corresponding `client_id`, per OIDC rules | Communicates user authentication results to the client; does not replace an access token. |
| **Application session cookie** | Session-managing application (or related session system) | That same application or corresponding session layer | Tracks an application session; not implicitly an OAuth access token. |

Important notes:

1. **JWT** is a token format that can carry claims and be signed (JWS) or encrypted (JWE); **opaque** describes a token that the recipient does not need to or cannot interpret locally. **Access** and **refresh** describe *intended usage*. These two classifications are independent: an access token can be a JWT or opaque; a refresh token should normally be treated by the client as an opaque secret string not to be parsed.
2. OAuth 2.0 **does not require** an access token to be a JWT. Never rely on dots in the string or Base64URL decoding to conclude that a token is valid.
3. Some tokens are issued **on behalf of a user** (e.g., authorization code flow), while others are issued **to an application/service itself** (e.g., `client_credentials`). In the latter case, do not assume `sub` represents an end user.
4. Even when the same Authorization Server issues both an ID token and an access token, **their intended recipients and verification rule sets remain different**.

## 4. Typical Flow: Who Does What in Sequence?

The following diagram illustrates an application using **Authorization Code + PKCE**, a JWT access token, and an API using public keys published by the issuer.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client (application)
    participant AS as Authorization Server / OP
    participant API as Resource Server (API)
    U->>C: Initiates login
    C->>AS: Authorization request (scope, state, PKCE challenge)
    AS->>U: Authenticates and handles consent/authorization
    AS-->>C: Authorization code via redirect
    C->>AS: Exchanges code + PKCE verifier (+ client auth if needed)
    AS-->>C: Access token, possibly with refresh/ID token
    C->>API: GET /orders + Bearer access token
    API->>API: Verifies signature, iss, aud, exp/nbf, scope
    Note over API,AS: API uses configured keys / trusted JWKS
    API-->>C: 200 if token is valid and authorized; otherwise 401/403
~~~

Reading the diagram by trust boundaries:

1. **The client does not issue access tokens**. The client requests tokens; the AS decides whether to issue them based on grant type, client identity, granted permissions, and policy.
2. **The API does not trust the client simply because the client claims "already logged in"**. The API verifies using evidence issued by the AS and its own policies.
3. If the access token is an asymmetrically signed JWT, the API typically verifies the signature **locally** using the issuer's public key. It is not required to send the token back to the AS on every request.
4. **The signing key (private key) stays at the AS**; the public key is used only for verification. Distributing public keys via JWKS allows multiple APIs to verify tokens without holding the signing secret.
5. PKCE binds the authorization code exchange to the client that initiated the flow, reducing the risk of authorization code interception and unauthorized exchange; PKCE **does not by itself solve** theft of an already-issued access token.

In OpenID Connect, if the request includes the `openid` scope and the flow meets ID token issuance conditions, the OP may additionally issue an ID token **for the client**. The client validates the ID token per OIDC, while the API continues to use the access token specifically intended for the API.

## 5. JWT Access Tokens: What Does the Resource Server Verify?

A JWT access token typically has the structure `header.payload.signature` when using JWS compact serialization. The header and payload use Base64URL encoding, **not encryption that protects confidentiality**.

Example decoded payload using illustrative values:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-742",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders:read orders:create",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "access-93c8"
}
~~~

Claims depend on the token profile and system contract. Not every access token has all of the fields above; `scope` may be represented in another form, and `client_id` is not a mandatory claim in every JWT. Always verify against the issuer configuration, actual token conventions, and applicable profile standards such as JWT Profile for OAuth 2.0 Access Tokens (RFC 9068).

### 5.1. Verification Steps to Perform

| Condition | Question the API Must Answer | If Invalid |
|---|---|---|
| **Key source and algorithm** | Was the token signed with an allowed algorithm, using a verification key bound to a **trusted issuer**? | Reject |
| **Signature / integrity** | Have the claims been modified after signing? | Reject |
| **`iss`** | Is the issuer in the list of issuing authorities accepted by the API? | Reject |
| **`aud`** | Is this API genuinely an intended recipient of the token? | Reject |
| **`exp`, `nbf`, timestamps** | Has the token not yet expired and has it reached its valid-from time? | Reject |
| **Token type, token profile** | Is this an **access token** appropriate for the API, rather than an ID/refresh token? | Reject |
| **`scope` and fine-grained permissions** | Does the token carry the required permission for the endpoint, and does the subject have permission for the specific resource? | Reject if lacking permission |
| **Additional policies** | Are tenant, client, account status, device constraints, denylist, etc., satisfied? | Per policy, typically reject |

For example, `GET /orders/42` requires the `orders:read` scope. The token above has this scope, but the API **must still verify** that order 42 belongs to `user-742` or that the user is authorized to view that order. A scope permits a **category of action**; it does not replace per-object authorization checks.

Distinguish these axes clearly:

- **Authentication**: which subject/authentication session does the token represent according to protocol semantics?
- **Token validation**: was the token issued by a trusted source, is it still valid, and is it intended for this API?
- **Authorization**: do the subject, client, scope, roles, and relationship to the resource permit this specific operation?

### 5.2. Placing Trust in the Right Public Key

An AS can expose a **JWKS** (JSON Web Key Set) containing public keys and `kid` (key ID). When verifying a JWT:

1. Configure the **trusted issuer** and that issuer's metadata/JWKS location over a TLS-protected channel, or use a trusted discovery mechanism bound to the issuer.
2. Read `kid` to select a key from the **already-trusted key set**. `kid` is only a key-lookup hint, not proof of the issuing authority.
3. Explicitly allow only the algorithms/key types matching your configuration. Never accept `alg: none` arbitrarily, and never let the token switch between HMAC and RSA/ECDSA in a way that causes key confusion.
4. Use a standard library to verify the signature and check issuer/audience/timestamps and token profile before using any claims for authorization decisions.
5. Cache the JWKS with an appropriate refresh/rotation mechanism. When the AS rotates keys, the API must be able to fetch the new key while also handling the overlap period between old and new keys.

**Do not fetch keys directly from an arbitrary URL in the token header** (such as `jku` or `x5u`) unless it is strictly bound to a trusted source. An attacker can self-sign a token and point the API to a public key controlled by the attacker.

With symmetrically signed tokens (HMAC), both issuer and verifier share the secret. This expands the trust boundary: any system holding the secret to verify tokens also has the ability to **forge valid signatures**. For multiple independent APIs, asymmetric signing generally provides clearer separation between signing authority and verification authority.

### 5.3. Illustrative API Verification Flow

The following pseudocode illustrates the **decision order**, not a guide to implementing cryptographic libraries yourself:

~~~text
accessToken = readBearerToken(request.Authorization)
if accessToken is missing:
    return 401

claims = trustedJwtLibrary.verify(
    token = accessToken,
    issuer = "https://auth.example.com",
    audience = "orders-api",
    allowedAlgorithms = configuredAlgorithms,
    trustedJwks = configuredIssuerJwks,
    requiredTokenProfile = configuredAccessTokenProfile
)
if verification fails:
    return 401

if "orders:read" not in claims.scopes:
    return 403

order = orderRepository.findById(42)
if order is absent:
    return 404
if not policy.canReadOrder(subject=claims.sub, order=order):
    return 403

return 200 with order
~~~

An easily overlooked detail: a signature verification library **may not automatically validate audience or scope** unless you configure it. Clearly identify which validator handles `iss`, `aud`, timestamps, and token type, and define authorization checks on the Resource Server. In Spring Security, an OAuth2 Resource Server configuration can authenticate JWTs, but you must add an audience validator and endpoint authorization rules as required by the application.

## 6. Opaque Access Tokens: Verification via Introspection

An opaque token may look like a random string such as `mQ2n...`. The Resource Server should not infer permissions from this string. If the system uses OAuth 2.0 Token Introspection (RFC 7662), the API calls the introspection endpoint provided by the AS.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Resource Server
    participant AS as Authorization Server
    C->>API: Bearer opaque access token
    API->>AS: Introspect token (TLS channel, RS authenticates to AS)
    AS->>AS: Checks existence, validity, revocation status
    AS-->>API: active + metadata (or active:false)
    API->>API: Checks audience, scope, subject, business policy
    API-->>C: Allow or deny
~~~

Example introspection response when the token is active:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

Fields other than `active` depend on the Authorization Server and its metadata disclosure policy. When `active: false`, the API must reject the request without guessing why or trusting stale authorization data. When `active: true`, the API **must still verify** that the token is intended for itself and carries sufficient permissions based on the introspection data returned by the system.

To trust this response, the Resource Server must trust the **correct AS endpoint**, protect the connection with TLS, and typically **authenticate itself as the Resource Server** when introspecting tokens. Caching responses can reduce latency but delays the effective enforcement of revocations. The API must choose a cache duration appropriate to its risk level.

| Aspect | Self-Contained Verified JWT | Opaque + Introspection |
|---|---|---|
| How the API checks | Library verifies signature/claims using keys from issuer | Queries Authorization Server and checks returned metadata |
| Network dependency on AS per request | Usually no, once keys are cached | Usually yes, unless cached or using another lookup architecture |
| Early revocation | Hard to see immediately without a denylist, status list, or extra mechanism | Can be reflected sooner if introspection returns fresh status; caching adds delay |
| Token metadata visible to client | JWT payload is readable when unencrypted | Token string generally does not expose claims |
| Primary complexity | Proper verification, key management, issuer/audience, and JWT lifecycle | AS availability, introspection auth, latency, caching, and error handling |

Neither format is automatically "more secure" in every scenario. The choice depends on revocation requirements, system distribution, latency, token protection capabilities, and verification policies.

## 7. Refresh Tokens and ID Tokens Have Different Trust Paths

### 7.1. Refresh Token: Client Sends It Back to the Authorization Server

A refresh token is issued by the AS to eligible clients to obtain new access tokens when the old one expires. The client sends the refresh token to the **AS token endpoint**, in a manner appropriate to the client type and AS policy. **A Resource Server must not accept a refresh token as an access token.**

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Refresh token grant (+ client authentication if applicable)
    AS->>AS: Validates refresh token, client, session, and policy
    AS-->>C: New access token (+ rotated refresh token if applicable)
    C->>API: Bearer new access token
    API-->>C: Result after verifying access token
~~~

Because refresh tokens usually live longer than access tokens, they require strict protection: store them securely for the runtime environment, prevent exposure via JavaScript/XSS or logs, and use **refresh token rotation** or **sender-constraining** according to the client model. When rotation is enabled, a valid token exchange can invalidate the previous refresh token; reuse of an already-rotated token is a signal of suspected theft and may trigger revocation of the entire token family.

### 7.2. ID Token: OpenID Provider Sends It to the Right Client

An ID token is an OIDC token (typically a JWT) describing a user authentication event. Its `aud` claim normally targets the **OIDC `client_id`**, such as `shop-web`, rather than `orders-api`. The client must validate the issuer, signature, audience, and timestamps; depending on the flow and OIDC context, it must also check `nonce`, `azp`, and related conditions.

**Common mistake:** An API accepts an ID token because `sub` identifies a real user and the OP signature is valid. This confuses a **token intended for the client** with an **authorization token for the API**; the API must require an appropriate access token. Adding `role` to an ID token does not turn it into an access token either.

## 8. Practical Scenarios to Test Trust Boundaries

Suppose the Orders API requires an access token from `https://auth.example.com`, audience `orders-api`, and scope `orders:read`.

| Scenario | Decision | Explanation |
|---|---|---|
| Valid signature, `iss`, `aud`, and lifetime; has `orders:read`; user can view order | **Allow** | Meets both validation and authorization requirements. |
| JWT validly signed by a different issuer | **Reject** | Signature is valid for an authority **not trusted by the API**. |
| JWT from trusted issuer but `aud: payments-api` | **Reject** | Token is intended for the Payments API, not Orders. |
| Payload `scope` changed to `orders:admin` without re-signing | **Reject** | Signature verification fails. |
| Expired token that previously had valid scope | **Reject** | Past permissions do not extend token validity. |
| Valid token with only `orders:read` calling `DELETE /orders/42` | **Reject** | Insufficient granted scope/action. |
| Token has scope to read orders, but order 42 belongs to another user | **Reject** | Resource-level authorization check fails. |
| Client sends an ID token or refresh token to the API | **Reject** | Wrong token purpose and wrong intended recipient. |
| Unexpired JWT with valid signature, but user was just locked | **Per status-checking policy** | A JWT signature is not automatically aware of account lockouts; requires a status mechanism or short token lifetime. |
| Stolen access token replayed intact by attacker | **May pass signature check** | A bearer token proves *possession* of the token, not who the holder is; theft/replay mitigations are needed. |

### Multi-Tenant Case

If an API serves multiple organizations, a token with the right `aud` is still not enough. The API must ensure the issuer/tenant in the token matches the tenant being accessed, and that the subject has an authorized relationship with that organization's data. Never accept a client-supplied `tenantId` in the URL and treat a "valid login" claim as sufficient permission to access that tenant.

### API Gateway Token Verification Case

A gateway can block invalid requests before they reach microservices. However, if downstream services trust headers like `X-User-Id`/`X-Scope` injected by the gateway, you must ensure external clients **cannot spoof trusted headers**, internal connections are authenticated, and services trust only the designated gateway. Ownership, tenant, and business authorization checks still generally belong to the service owning the resource.

## 9. Revocation, Expiration, and Replay Protection

**Expiration** and **revocation** are two distinct events:

- `exp` causes the verifier to reject the token after the expiration timestamp, provided clocks and validators operate properly.
- Revocation is a state-change decision **before** `exp`. An already-issued self-contained JWT usually does not "know" about revocation if the API only checks the signature and `exp`.
- An introspected opaque token can reflect revocation status sooner; however, introspection caching can extend the acceptance window.

Combine controls based on risk:

1. **Short-lived access tokens**, minimal audience and scope: reduces the exploitation window and blast radius upon leakage.
2. **Protected, rotated, or client-bound refresh tokens**: limits repeated token acquisition.
3. **Session or token revocation**: via AS state, introspection, revocation list/`jti`, token version, or equivalent mechanism when immediate invalidation is required.
4. **Sender-constrained access tokens** (e.g., mTLS or DPoP, when supported by the architecture): the API additionally verifies proof of key possession from the sender. This reduces the usability of simply copied tokens, provided token binding rules, proof verification, timestamps, request target, and replay protection are implemented properly.
5. **Transport and storage protection**: always use HTTPS; keep bearer tokens out of URLs, logs, analytics, or error messages; enforce XSS/CSRF controls and client-appropriate storage.
6. **Bounded clock skew**: allow only a small, intentional leeway rather than extending lifetimes indefinitely; synchronize server clocks.

Key takeaway: **A stolen bearer token can still be used during its validity window** even with a completely valid signature. Cryptographic verification confirms who issued the token and whether its contents were altered; it does not by itself confirm the current sender is the legitimate subject.

## 10. Common Design Mistakes

| Mistake | Why Is It Dangerous? | How to Fix |
|---|---|---|
| Only Base64URL-decoding JWT and trusting `sub` and `roles` | Anyone can craft an unsigned payload. | Verify the signature with a trusted library before using claims. |
| Checking signature but omitting `aud` | A token issued for system A can be replayed against system B. | Validate that the audience includes the current API. |
| Trusting a key URL embedded inside an unverified token | Attackers can point to keys they generated themselves. | Trust only configured issuers/JWKS or bound discovery metadata. |
| Letting the token dictate the verification algorithm | Can enable `none` algorithm bypasses or HMAC/public-key confusion. | Configure an algorithm allowlist and matching key types. |
| Accepting an ID token as an access token | Conflates client login proof with API authorization. | Separate validators, audiences, and token profiles. |
| Accepting an access token with the right scope but skipping ownership checks | Users can read or modify other users' resources. | Enforce resource-specific authorization on the backend. |
| Using long-lived JWTs and assuming logout revokes them immediately | APIs may keep accepting old tokens until expiration. | Define a clear expiration and revocation strategy. |
| Logging bearer tokens or placing them in URLs | Exposes tokens via observability pipelines, history, proxies, and referrers. | Redact tokens and use the `Authorization` header over HTTPS. |
| Services trusting any identity header sent in a request | Attackers can impersonate users behind the gateway. | Strip/overwrite headers at the edge and authenticate internal callers. |
| Treating `client_credentials` as a logged-in user | Assigns user privileges to a machine identity. | Distinguish client principals from end users and authorize accordingly. |

## 11. Practice Exercise: Defining an API Trust Policy

Suppose you are building the `inventory-api` and accepting access tokens from a shared Authorization Server. Write a configuration/policy following this template:

~~~yaml
resourceServer: inventory-api
trustedIssuer: https://auth.example.com
acceptedAudience: inventory-api
tokenPurpose: access_token
jwtVerification:
  trustedKeys: issuer-managed-jwks
  allowedAlgorithms: [RS256]
  validate: [signature, iss, aud, exp, nbf, token_type]
routes:
  "GET /stock/{id}":
    requiredScope: stock:read
    extraChecks: caller_can_access_warehouse
  "POST /stock/{id}/adjust":
    requiredScope: stock:adjust
    extraChecks: caller_can_adjust_warehouse
~~~

This is an **illustrative policy template**, not a drop-in configuration for Spring Security or any specific product. Actual checks must rely on your library and the issuer's token profile.

**Answer these three questions yourself:**

1. A token has a valid signature from the AS, but `aud` is `billing-api`: does the inventory API accept it?  
   **No.** The audience does not match even though it is from the same issuer.
2. A token has `aud: inventory-api` and `scope: stock:read`, but the user requests a warehouse belonging to another organization: is reading allowed?  
   **No.** A scope does not replace authorization checks on the actual warehouse.
3. The user logs out, the access JWT still has 10 minutes left, and the API only verifies locally: is the token guaranteed to be rejected immediately?  
   **Not necessarily.** An additional revocation or status-check mechanism is required, or else the remaining validity window must be accepted per design policy.

## 12. Implementation Checklist

- [ ] Clearly identified **who issues** each token type and **who the intended recipient** is.
- [ ] API accepts only trusted issuers, trusted keys, allowed algorithms, and the proper token profile.
- [ ] API verifies signature or introspection, `iss`, `aud`, time validity, and required claims.
- [ ] API enforces endpoint scopes/permissions and data-level ownership/tenant checks.
- [ ] ID tokens and refresh tokens are never accepted as access tokens.
- [ ] Designed JWKS key rotation, cache duration, and error handling when the issuer/introspection fails.
- [ ] Accounted for TTL, revocation, refresh token rotation, secure storage, and protection against leakage/replay.
- [ ] Negative tests exist for wrong issuer, wrong audience, invalid signature, expiration, insufficient permissions, cross-tenant access, and wrong token purpose.
- [ ] Logs contain only necessary audit metadata (e.g., error codes, request IDs, safely handled identifiers), never raw tokens.

**Remember:** The Authorization Server/OpenID Provider has authority to **issue** tokens; the Resource Server is responsible for **verifying access tokens and deciding resource access**; the OIDC Client validates **ID tokens**; and the Authorization Server validates **refresh tokens** during token exchange. Every trust decision must rest on configured issuers, intended audiences, validity, and explicit authorization policies.

### Standards for Further Reference

- **RFC 6749** — The OAuth 2.0 Authorization Framework: roles, grants, and access/refresh tokens.
- **RFC 6750** — OAuth 2.0 Bearer Token Usage: bearer token usage and common risks.
- **RFC 7636** — Proof Key for Code Exchange (PKCE).
- **RFC 7662** — OAuth 2.0 Token Introspection.
- **RFC 7519** — JSON Web Token (JWT); **RFC 7517** — JSON Web Key (JWK).
- **RFC 9068** — JWT Profile for OAuth 2.0 Access Tokens.
- **OpenID Connect Core 1.0** — ID tokens and ID token verification rules.
- **RFC 9449** — OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **RFC 9700** — Best Current Practice for OAuth 2.0 Security.
