# Access Tokens, Refresh Tokens, and Identity Tokens

In modern login systems, an application may receive multiple tokens during a single authentication event. Three common types are the **access token**, **refresh token**, and **identity token** (precisely called an **ID token** in OpenID Connect). They are related but serve **three different purposes**: accessing resources, maintaining access rights, and communicating identity authentication results.

This lesson belongs to the **Introduction** section of the token security topic. Its goal is to understand the trust model and lifecycle of tokens in OAuth 2.0/OpenID Connect (OIDC), so you know how to send each token to the right recipient, validate the necessary claims, and avoid mistakes that expose tokens or enable replay attacks.

## 1. Context and Participating Parties

Suppose a user logs into an order management application to view their list of orders:

- **User** (resource owner/end-user): owns the data and performs the login.
- **Client**: web/mobile application wishing to call APIs on the user's behalf.
- **Authorization Server (AS)**: system that issues tokens and handles authorization. When providing OIDC, it also acts as the **OpenID Provider (OP)**.
- **Resource Server (RS)**: the orders API, which actually protects the data and enforces access control.

**OAuth 2.0** standardizes granting access to resources; OAuth 2.0 itself does not define an identity authentication login protocol. **OIDC** adds an authentication layer on top of OAuth 2.0, in which the ID token is a message telling the client which user was authenticated and providing details about that authentication event.

## 2. Comparing the Three Token Types

| Characteristic | Access token | Refresh token | ID token (identity token in OIDC) |
|---|---|---|---|
| Question it answers | Which resources is the client permitted to access? | Can the client obtain a new access token? | Which user was authenticated for this client? |
| Consumer / recipient | **Resource Server** (API) | **Authorization Server** (token endpoint) | **Client** (relying party) |
| Primary use | Authorizing API calls within the granted scope | Extending authorization sessions without forcing the user to log in every time | Authenticating identity and establishing a client-side login session |
| Format | Can be a JWT or an opaque token | Usually an opaque string; format decided by the AS | A **JWT** per OIDC, typically signed |
| Lifetime | Usually short | Can be longer, but subject to expiration, rotation, and revocation | Has `exp`; not used to renew access rights |
| Where it is sent | E.g., `Authorization: Bearer <access_token>` when calling APIs | Sent only to the token endpoint to exchange for tokens | Validated by the client after receiving from the OP; **never** used as a Bearer token for APIs |

**Tokens cannot be classified solely by the appearance of the string.** Both a JWT access token and an ID token can contain claims like `iss`, `sub`, `aud`, and `exp`, yet their **purposes, intended recipients, and validation rules** differ. A JWT with a valid signature can still be the wrong token for the receiving API.

## 3. Access Token: Resource Access Rights

After the client is authorized, the AS issues an access token for the client to present to the API:

```http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer AT_EXAMPLE
```

`AT_EXAMPLE` is purely an illustrative value, not an active token. With a **Bearer token**, whoever holds a valid token can generally use it, so the token must be kept confidential and transmitted over HTTPS.

If the access token is a JWT, claims typically involved in validation include:

| Claim | Meaning to understand |
|---|---|
| `iss` (issuer) | Who issued the token; must be an AS trusted by the API. |
| `aud` (audience) | Which API/resource is intended to accept the token; the orders API must reject tokens meant only for the payments API. |
| `exp`, `nbf` | Expiration and valid-from time (if present). |
| `sub` | Subject of the token; depending on the flow, may represent a user or a client—do not assume it is always a user. |
| `scope` / `scp` | Granted permission scope, e.g., `orders.read`; naming and representation depend on the system/token profile. |
| `client_id`, `azp`, or equivalent claim | Associated client info if provided by the token format/profile; does not replace checking `aud`. |

For example, a profiled JWT access token might carry the following **illustrative** payload:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410900
}
```

The timestamps merely illustrate a 15-minute validity window. **Base64URL encoding of a JWT payload does not mean encryption**: anyone with the JWT string can typically read its contents. Do not put sensitive data inside tokens when unnecessary.

The Resource Server must verify **token trustworthiness** (such as signature/signing key from a trusted issuer for JWTs, or status via introspection for opaque tokens), validate expiration, `iss`, `aud`, and required operation permissions. Afterward, the API still needs to check permissions on the **specific object**, such as ensuring the user may view only orders belonging to authorized accounts. Having `orders.read` does not mean permission to read all orders.

A token with a valid signature but `aud = payments-api` is **invalid for** `orders-api`. Similarly, an ID token whose `aud` equals the client ID does not become an access token merely because the API can verify its signature.

**JWT or opaque?** JWT allows APIs to inspect contents locally when holding the public key and proper validation rules; immediate revocation is harder if the API checks JWTs solely locally. An opaque token is a string that does not self-describe permissions to the API; APIs typically check status and metadata via an AS-provided mechanism such as **OAuth 2.0 Token Introspection**. The choice of format does not change the purpose of an access token.

## 4. Refresh Token: Obtaining New Access Tokens

When an access token expires, the client can use a refresh token (if issued) to send a request to the **AS**, not to the API:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT_1_EXAMPLE&client_id=orders-client
```

Example response:

```json
{
  "access_token": "AT_2_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "RT_2_EXAMPLE",
  "scope": "orders.read"
}
```

This example illustrates **refresh token rotation**: when exchanging `RT_1`, the AS issues `RT_2` and invalidates `RT_1`. If `RT_1` reappears, this may signal that the token was copied and replayed; the AS can revoke the entire linked token chain and require re-authorization per policy. Systems must handle concurrent refresh requests gracefully so race-condition reuse is not mistaken for an attack.

Several important principles:

- Refresh tokens are high-value credentials: anyone who steals one can try to obtain additional access tokens. For **public clients**, OAuth 2.0 security best practices require mechanisms like **rotation** or **sender-constrained tokens** when issuing refresh tokens to detect or limit replay.
- Refresh tokens are bound to the **client** and the granted permissions. Refreshing must not arbitrarily expand into scopes or resources the user never authorized.
- Refresh tokens **are not guaranteed to always exist**. The AS decides whether to issue one and sets limits based on lifetime, inactivity, and risk policy. In OIDC, requesting `offline_access` typically relates to offline access when the user is not present, but does not by itself guarantee the client receives a refresh token.
- For **confidential clients**, the AS also authenticates the client per configured mechanisms; the example request above is simplified to highlight the grant type, not every security requirement for every client.
- If a refresh token expires, is revoked, or is rejected, the client must guide the user through an appropriate authorization/login flow; it cannot create a new refresh token itself.

## 5. ID Token: Authenticating the User to the Client

When a client requests OIDC (typically with the `openid` scope) and the flow succeeds, the OP issues an **ID token** to the client. An ID token is a JWT used by the client to confirm the authentication outcome. Illustrative payload:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "orders-client",
  "iat": 1795410000,
  "exp": 1795410900,
  "auth_time": 1795409900,
  "nonce": "n-unique-from-request"
}
```

Inside an ID token:

- `iss` identifies the OP; `sub` is the user identifier within the issuer's scope; the **(`iss`, `sub`)** pair is a better basis than email for identifying accounts, because emails can change or be reused.
- `aud` must contain the **client ID of the application receiving the ID token**, not an API ID. If the ID token has multiple audiences, the client must also process `azp` per applicable OIDC rules.
- `exp` and `iat` indicate expiration and issuance times. The client must validate them alongside the signature, allowed algorithms, issuer, and audience.
- `nonce` must be matched against the value sent in the authentication request **when the flow/request uses a nonce**, to bind the response to the exact request and prevent replay. `auth_time` indicates when authentication occurred; it must be checked when `max_age` is requested or when applicable rules demand it.
- Claims like `name`, `email`, `email_verified`, `amr`, and `acr` may appear depending on scopes and policies; do not assume they are present and do not treat them as API-calling permissions.

After validating the ID token, the client may establish an **application login session** (for example, a server-side session cookie). Application sessions and OAuth/OIDC tokens are related concepts but not identical: a session can live under its own policy; an unexpired ID token does not guarantee an access token is still valid, and logging out of the application does not automatically invalidate all issued access tokens.

**Never use an ID token to call an API.** An ID token proves an authentication outcome for a specific client. An API needs an access token with the right audience and permissions, even when both tokens were issued simultaneously and are both validly signed JWTs.

## 6. How Do the Three Tokens Flow Through the System?

A common flow for user-facing apps is **Authorization Code + PKCE**. This is an OIDC example because it requests `openid`; `orders.read` is an illustrative system-defined scope.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Orders API (Resource Server)
    U->>C: Requests to view orders
    C->>AS: Authorization request: openid orders.read + PKCE
    AS->>U: Authenticates and asks consent if needed
    U-->>AS: Completes
    AS-->>C: Authorization code (via redirect)
    C->>AS: Exchanges code + code_verifier at token endpoint
    AS-->>C: Access token + ID token (+ refresh token if issued)
    C->>C: Validates ID token, creates login session
    C->>API: Authorization: Bearer access_token
    API->>API: Validates access token, audience, scope, order permissions
    API-->>C: Permitted order data
    Note over C,AS: When access token expires and refresh token exists
    C->>AS: Refresh token grant
    AS-->>C: New access token (+ rotated refresh token if enabled)
```

There is no requirement that **every** OAuth flow return all three tokens. For instance, the `client_credentials` flow for machine-to-machine communication typically issues an **access token**, with no user logged in, so it does not by default have an ID token or refresh token. In plain OAuth 2.0 flows without OIDC, the AS does not need to issue an ID token.

## 7. Validating Tokens at the Right Place

| Location | Which token is received? | What must be verified |
|---|---|---|
| OIDC Client | ID token | Signature from trusted OP, allowed algorithm, `iss`, `aud` contains client ID, `exp`, `iat`, `nonce`/`auth_time` when applicable; never infer API permissions from ID token. |
| Resource Server | Access token | Signature/introspection metadata, status and expiration, `iss`, `aud` targeted at API, required scope/authority; enforce resource ownership in business logic. |
| Authorization Server | Refresh token | Token is still valid, belongs to permitted client, not revoked/abused, permissions and policy allow renewal. |

With JWTs, **decoding the payload is not token validation**. The verifying component must validate the signature with a trusted key from a configured issuer, enforce an allowed algorithm list (never arbitrarily trusting the token's self-declared `alg`), and verify token type/audience to avoid confusion between JWTs. Under the **JWT access token** profile of RFC 9068, a `typ` such as `at+jwt` helps distinguish tokens; do not assume every JWT access token from every provider includes this header. Signing keys must support safe rotation.

When an API uses opaque access tokens, looking at the token string reveals no permissions; the API needs an AS-backed confirmation mechanism, such as verifying `active`, audience, and scope from introspection. Invalid or unauthenticated tokens typically yield **401 Unauthorized**; valid tokens with insufficient permissions typically yield **403 Forbidden**.

## 8. Storage, Revocation, and Defending Against Token Theft

1. **Reduce value if leaked:** use short-lived access tokens, narrow audiences, and minimal scopes; avoid granting unnecessarily broad permissions. Never treat `scope` alone as enough to skip business permission checks.
2. **Protect in transit:** always use HTTPS; send Bearer access tokens in the `Authorization` header. Avoid putting tokens in URLs, history, logs, analytics, error messages, or monitoring tools.
3. **Protect at rest:** store refresh tokens server-side when architecture allows, such as the Backend for Frontend (BFF) model. For browser apps, consider `HttpOnly`, `Secure`, appropriately configured `SameSite` session cookies alongside CSRF defenses. `localStorage` can be read by malicious scripts during XSS. Native apps should use OS secret stores like Keychain/Keystore.
4. **Limit replay:** use PKCE in the Authorization Code flow and appropriate request-binding mechanisms (`state`, `nonce` when applicable). For tokens, **refresh token rotation** and/or sender constraints like **DPoP** or mTLS can be used when supported by infrastructure. Rotation helps detect refresh token reuse; sender constraints make stolen tokens hard to use from another device.
5. **Revocation and session termination:** the AS should support revoking refresh tokens upon logout, device loss, or detected risk; OAuth 2.0 defines **Token Revocation** (RFC 7009). Independently validated JWT access tokens may remain valid until `exp` without additional revocation/lookup mechanisms; opaque tokens can be rejected by the AS via introspection. OIDC logout, grant revocation, and session deletion are operations that must be coordinated, not a single call guaranteed to clear every token everywhere.

A classic incident: an attacker extracts a refresh token from logs. Even if the current access token is about to expire, the attacker can attempt to fetch new tokens. Reducing the lifetime of **only** the access token does not fully resolve this risk; you must secure the refresh token, bound its lifecycle, apply rotation/sender constraints, detect reuse, and revoke appropriately.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Once logged in, just send the ID token to the API." | ID tokens are for the client; APIs accept only access tokens with matching audience and permissions. |
| "Access tokens are always JWTs." | OAuth 2.0 mandates no format; access tokens can be opaque. |
| "A JWT with a valid signature must be accepted by the API." | Must also verify issuer, audience, token type, expiration, permissions, and business context. |
| "A refresh token is just a long-lived access token." | Refresh tokens are used solely with the AS to obtain new tokens, not for calling resource APIs. |
| "`scope=openid` means the app can read all user info." | `openid` enables OIDC; additional info depends on scopes, claims, and consent/access policies. |
| "Having a refresh token keeps the login active forever." | Refresh tokens can expire, rotate, be revoked, or not be issued at all. |
| "Logout immediately invalidates all JWT access tokens." | Depends on lifetimes, revocation mechanisms, and how the API verifies tokens. |

## 10. Scenario Exercises and Self-Check

**Scenario A — Wrong recipient:** a client receives an ID token with `aud = orders-client` and sends that token to `orders-api`. The API must reject it even if the JWT is validly signed, because this is an ID token meant for the client rather than an access token for the API.

**Scenario B — Wrong permission scope:** an API receives a valid access token with `aud = orders-api`, `scope = orders.read`. A user requests to view someone else's order. The API must deny the request if the user lacks permission for that order: a token with a read scope does not bypass object-level authorization checks.

**Scenario C — Refresh token leak:** an access token has expired, and an old refresh token is reused after a rotation. The AS must treat this as a suspicious event and may block/revoke the refresh token chain and require re-authentication per policy.

Answer three questions on your own: **(1)** Who must receive and validate each token type? **(2)** Why do `aud` values of an access token and an ID token usually differ? **(3)** Why is shortening access token lifetime insufficient if a refresh token is leaked?

## 11. Takeaways

- **Access token** is proof of resource access permission: **client → Resource Server**.
- **Refresh token** is the credential to request new access tokens: **client → Authorization Server**.
- **ID token** is the authentication result in OIDC: **OpenID Provider → client**, not a permit to call APIs.
- **Audience, issuer, expiration, scope, and token type** determine whether a token fits the recipient; JWT format or a valid signature alone is not enough.
- **Lifecycle and replay defense** must cover storage, transmission, rotation/sender constraints, and revocation—not merely access token lifetime.

### Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, access tokens, refresh tokens, and token endpoint.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, claims, and ID token validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, refresh token rotation/sender constraints, and attack mitigations.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): standardized JWT access token profile format.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token status verification and revocation.
