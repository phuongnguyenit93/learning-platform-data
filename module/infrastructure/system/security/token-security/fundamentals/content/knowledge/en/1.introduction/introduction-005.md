# How Tokens Are Created, Transmitted, Verified, and Expire

In systems using **OAuth 2.0/OIDC**, a token is a type of authentication or authorization credential issued within a specific scope and time window. When a client calls an API, the server must determine **who issued the token, who it is intended for, what it may be used for, and whether it is still valid**. Receiving a string that looks like a JWT is insufficient to conclude the request is trustworthy.

This lesson follows the complete token lifecycle: **issuance → transmission to the consumer → verification → usage → expiration, renewal, or revocation**. The focus is on access tokens, refresh tokens, JWTs, and opaque tokens in web, mobile, and API applications.

## 1. Roles and Trust Boundaries

| Component | Role | What must be trusted |
|---|---|---|
| **Resource owner / user** | Logs in and may grant consent for access permissions | Login is controlled by the identity system; never send passwords to business APIs just to use access tokens |
| **Client** | Web, mobile, or backend application calling the API | Receives and protects tokens according to the security capabilities of its client type |
| **Authorization Server (AS)** | Authenticates users, handles authorization grants, issues tokens; in OIDC also acts as OpenID Provider | Acts as the issuer configured as trusted by participating components |
| **Resource Server (API)** | Receives access tokens and protects resources | Must independently verify tokens, check permissions, and verify data ownership |
| **Key store / introspection endpoint** | Provides public keys to verify JWTs or opaque token status | Comes from the legitimate AS over an authenticated, pre-configured connection |

For example, a system has `https://auth.example.test` to issue tokens and `https://api.example.test` serving orders. The API must accept only access tokens issued by the configured issuer **for this exact API**, not arbitrary JWTs with valid signatures from anywhere.

A **bearer token** is a token that whoever possesses it can use to request access, provided server requirements are met. Therefore, stealing a bearer token can be equivalent to stealing access capabilities for as long as the token remains valid. Some systems strengthen protection with **sender-constrained tokens** such as DPoP or mTLS, binding token usage to proof of key possession.

## 2. Distinguishing Token Purpose and Token Format

The following two questions are independent:

- **What is the token used for?** Access tokens, refresh tokens, and ID tokens serve different purposes.
- **How is the token represented?** JWT or opaque are different representation/verification approaches. An access token can be a JWT **or** an opaque token.

| Type | Who uses it and for what? | Key points to remember |
|---|---|---|
| **Access token** | Client sends to Resource Server to call permitted APIs | API verifies issuer, audience, validity, and permissions; lifetime is usually short |
| **Refresh token** | Client sends to the AS token endpoint to request a new access token | Never sent as Bearer to access business APIs; needs strict protection, can be rotated and revoked |
| **ID token (OIDC)** | Client/Relying Party uses to receive info about the authentication event and user identity | Usually a JWT; `aud` is usually the client ID; **does not replace an access token** when calling APIs |
| **JWT (JSON Web Token)** | Format containing claims as JSON, typically protected with JWS | Can be signature-verified at the API when configured properly; signed JWT payload is **not encrypted by default** |
| **Opaque token** | String carrying no claim structure that the client/API can reliably read directly | API typically asks the AS via introspection or looks up state managed by a trusted system |

Example: two access tokens both have permission `orders:read` and both expire in 10 minutes, but one is a signed JWT and the other is a random string. The format difference dictates **how it is verified**, not **access permissions** on its own.

> **Further distinction:** A JWT can be signed (JWS) or encrypted (JWE); the common signed JWT format is `header.payload.signature`. Base64url decoding only lets you read the data; it **does not prove** the data was issued by a trusted issuer. To trust claims, you must execute the verification process appropriate for the token type.

## 3. Flow of Creating, Transmitting, and Using Tokens

A common flow for interactive user applications is **OAuth 2.0 Authorization Code + PKCE**; OIDC adds identity authentication capabilities. The following diagram omits some details such as redirect URIs, AS login session cookies, and client-specific token storage mechanisms:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server

    U->>C: Wants to view order
    C->>AS: Authorization request (scope, state, PKCE challenge)
    AS->>U: Authenticates and asks consent when needed
    AS-->>C: Authorization code via redirect
    C->>AS: Exchanges code + PKCE verifier at token endpoint
    AS-->>C: Access token (+ refresh token, ID token if applicable)
    C->>API: HTTPS + Authorization: Bearer access_token
    API->>API: Checks token, permissions, and resource
    API-->>C: 200 and permitted data
    Note over C,API: After access token expires
    C->>AS: Refresh token grant (if issued)
    AS-->>C: New access token (+ new refresh token if rotation)
    C->>API: Retries call with new access token
~~~

**Every arrow crosses a trust boundary:**

1. The client initiates the authorization flow, generating `state` to protect the callback and using PKCE (`code_challenge`/`code_verifier`, typically with method S256) to protect the authorization code. Only after the AS authenticates and approves the request is a code issued.
2. The client exchanges the code at the token endpoint. An authorization code **is not an access token**; it is short-lived, single-use, and bound to the corresponding authorization request.
3. The AS validates the client, code, redirect URI, PKCE, and policies before issuing appropriate tokens. Refresh tokens and ID tokens **are not always returned**; ID tokens belong to OIDC.
4. The client transmits the **access token** to the API over HTTPS. The API independently verifies the authorization information before accessing data.
5. Once the access token is no longer valid, the client must obtain a new token through an allowed mechanism or restart the login/authorization flow; it cannot simply alter `exp` inside the token and keep using it.

### How Is an Access Token Created?

The AS usually determines token attributes based on user/session, client, permitted rights, API policy, issuance time, and expiration time. For a signed JWT, you can visualize the header and payload via these two illustrative JSON blocks:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-11"
}
~~~

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000600,
  "jti": "at-73f9c2"
}
~~~

The two blocks above are not yet a usable token: real tokens are generated and signed by the AS, and timestamps merely illustrate Unix seconds. `typ: at+jwt` is an example of declaring an access token type per a profile; systems do not necessarily use the same profile or claim names.

| Claim / header | Meaning | How does the API or client use it? |
|---|---|---|
| `iss` | Issuer, issuing source | Accept only configured trusted issuers |
| `sub` | Subject | Used as identity data in the issuer's context; still verify permissions per resource |
| `aud` | Audience, intended recipient | API requires an audience targeted at itself; reject tokens issued for other APIs |
| `exp` | Expiration time | Expires when current time reaches or exceeds `exp`, minus a small configured clock skew |
| `nbf` / `iat` | Not valid before / issued at | Check time validity and reasonableness; never use `iat` in place of `exp` |
| `scope` or `scp` | Granted permissions per AS convention | Verify exact permissions required by the endpoint; do not infer ungranted permissions |
| `client_id` or `azp` | Issued client / authorized party, depending on profile | Used when required by API policy or profile |
| `jti` | Unique JWT identifier if present | Can support tracing, replay detection, or denylisting depending on system design |
| `alg` / `kid` | Signing algorithm / key identifier | Algorithm must be in allowlist; look up keys only from trusted sources |

The names `scope`, `scp`, and non-standard claims depend on the AS/profile. The API must adhere to the agreed **token contract**. Claim data is an input to security decisions; not every claim automatically equates to a permission.

**A JWT signature** helps the Resource Server detect modified content and confirm the token was signed with a key belonging to a trusted issuer. A signature does not mean the payload is secret: avoid putting passwords, other tokens, unnecessary sensitive data, or overly detailed private information into a readable payload.

## 4. Transmitting Tokens Securely Between Components

For Bearer access tokens, the standard transmission method is an HTTP header:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Actual packets must travel over **HTTPS** and connections must be properly authenticated. The API extracts the token from the agreed header location and verifies it before processing the resource.

Important practical rules:

- **Do not put access/refresh tokens in URL queries** like `?access_token=...`. URLs easily leak into logs, browsing history, analytics, and referrer headers.
- **Do not log raw tokens** in application logs, error messages, error trackers, or analytics. If event correlation is needed, use a request ID or a token identifier that reduces secret exposure risk.
- **Do not send refresh tokens to business APIs.** Refresh tokens are solely for the AS token endpoint, barring a specially defined design.
- **Do not equate cookies with Bearer headers.** If the backend uses cookies to maintain sessions or keep tokens server-side, cookies should use appropriate `Secure`, `HttpOnly`, and `SameSite` attributes alongside CSRF protections for state-changing actions. An `HttpOnly` cookie reduces JavaScript's ability to read the token, yet XSS can still trigger actions under the user's session.
- **CORS does not replace token validation and authorization.** CORS controls a browser's ability to read cross-origin responses; the API must protect requests itself even when callers are not browsers.

### Where Should Tokens Be Stored?

| Environment | Approach | Rationale |
|---|---|---|
| Web using Backend-for-Frontend (BFF) | Keep tokens on the backend; browser holds a secure session cookie | Reduces JavaScript's ability to directly access tokens |
| Browser SPA without BFF | Prefer storing access tokens in memory; design clear session maintenance and secure refresh | `localStorage`/`sessionStorage` can be read by JavaScript under XSS; memory also does not fully eliminate XSS impact |
| Native mobile | Use Keychain/Keystore or OS-provided secure secret storage | Limits token exposure from ordinary storage areas |
| Backend / service-to-service | Store credentials, keys, and tokens in a secrets management environment with restricted access | Avoid placing sensitive data in source code, logs, or public config files |

No token storage location compensates for XSS vulnerabilities, CORS misconfigurations, device theft, or overly broad backend permissions. Combine short lifetimes, minimal scopes, session protections, and anomaly monitoring.

## 5. Resource Server Verifies the Access Token

The verification workflow must match the **token format** and the AS contract.

### 5.1. For Signed JWT Access Tokens

The API verifies in a logical order:

1. **Extract the token from the proper location** and reject requests that are missing, malformed, or unsupported.
2. **Parse structure to determine how to verify**, without trusting any claim yet. Allow only configured signing algorithms; reject `alg: none` or algorithm switches suggested by untrusted input.
3. **Verify the signature** using the proper key of a trusted issuer. If the AS publishes JWKS, the API must fetch from the configured address and control caching/rotation. `kid` may only select a key within the trusted set, never serve as a reason to automatically fetch an arbitrary URL from the header.
4. **Verify token context:** exact `iss`, `aud` includes this API, matching token type/profile, `exp` not expired, `nbf` reached, and other contract conditions. Allow only a small clock skew if needed.
5. **Check permissions:** the token has required scopes/roles, matching client/tenant, and the user is authorized to act on the **specific data object**.
6. **Enforce additional state requirements** if the system needs to detect revoked or replayed tokens (such as a denylist, session state, or sender constraint).

Illustrative pseudocode (function names are conceptual, not a specific library API):

~~~text
function authorizeGetOrder(httpRequest, orderId):
    bearer = readBearerFromAuthorizationHeader(httpRequest)
    if bearer is missing:
        return 401

    claims = validateSignedAccessJwt(
        bearer,
        trustedIssuer = "https://auth.example.test",
        expectedAudience = "https://api.example.test",
        allowedAlgorithms = ["RS256"],
        trustedIssuerKeySet = configuredJWKS,
        smallClockSkew = 30_seconds
    )
    if claims invalid or tokenType not accepted:
        return 401

    if "orders:read" not in grantedScopes(claims):
        return 403

    order = loadOrder(orderId)
    if order does not exist:
        return 404

    if not canReadThisOrder(claims.sub, order, claims):
        return 403

    return 200, order
~~~

The `canReadThisOrder` function is critical. A token with `orders:read` does not automatically permit reading **every order of every user**. The API still needs to check ownership, tenant, or record-level policies.

**Do not perform the following flawed verification:**

~~~text
payload = base64urlDecode(token.middlePart)
if payload.exp > now:
    allowRequest()
~~~

This approach trusts the payload without verifying the signature, issuer, audience, token type, and permissions; an attacker can craft an arbitrary string with desired claims.

### 5.2. For Opaque Access Tokens

An opaque token has no claims for the API to read and validate directly. A common approach is for the API to call the AS's **token introspection endpoint**, using a secure connection and server-to-server credentials:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CREDENTIALS_FOR_AUTHENTICATED_RESOURCE_SERVER>

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Illustrative response when the token is active:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://api.example.test",
  "scope": "orders:read",
  "client_id": "orders-web",
  "exp": 1800000600
}
~~~

The API proceeds only if `active` is `true` **and** the result is trustworthy, intended for this exact API, and contains the required permissions; exact fields depend on the AS. An `active: false` response means access must not be granted using that token. Introspection does not replace resource-level permission checks.

Caching introspection results can reduce latency but makes revocation less immediate: a revoked token may remain usable until the cache expires. If caching, cap the TTL per policy and **never exceed `exp`**.

### 5.3. Avoid Confusing ID Tokens and Access Tokens

An OIDC ID token describes user authentication **for the client**. The client must validate the ID token per OIDC rules (including issuer, audience/client ID, signature, timestamps, and `nonce` if used). Business APIs **must not** accept an ID token in place of an access token simply because the ID token has a `sub` and a valid signature.

For example: an ID token has `aud: "orders-web"`, whereas the API configures its expected audience as `https://api.example.test`. Even when both tokens are issued by `auth.example.test`, each token has a distinct recipient and purpose.

### 5.4. Responses When Verification Fails

| Scenario | Typically appropriate response | Client behavior |
|---|---|---|
| Missing, invalid, revoked, or expired access token | `401 Unauthorized`; optionally include `WWW-Authenticate: Bearer` and appropriate error code | Check whether a new valid token can be requested or re-login is needed |
| Valid token lacking `orders:read` permission | `403 Forbidden`, optionally reporting `insufficient_scope` | Do not refresh in an infinite loop; actual granted permissions are needed |
| Valid token and sufficient scope, but user does not own the order | `403` or `404` per policy to avoid leaking resource existence | Do not treat this as a token expiration error |
| AS/JWKS/introspection temporarily unavailable | Handle infrastructure failure per fail-safe policy; never fail open | May retry with backoff if appropriate, avoiding loops |

Never expose tokens or secrets in error messages. Distinguish **authentication** errors (unusable token) from **authorization** errors (authenticated token lacking permission).

## 6. When an Access Token Expires

Access tokens typically have short lifetimes to narrow the abuse window if leaked. Illustrative example of a 10-minute access token issuance policy:

~~~text
10:00  AS issues access token, iat = 10:00, exp = 10:10
10:03  Client calls API -> token valid, permissions checked
10:09  Client may proactively request a new token if policy permits
10:10  Token reaches exp -> API rejects old token (except minor clock skew)
10:11  Client uses newly issued access token to continue calling API
~~~

The 10-minute lifetime, early renewal window, and clock skew are **examples**, not a universal standard for every system. Actual values depend on risk level, UX requirements, and session policy.

Several principles:

- `exp` is the absolute expiration time of **that specific token** and cannot be extended by modifying the payload on the client.
- Only a small, explicitly configured clock skew should be tolerated; do not turn leeway into multiple minutes to bypass expiration policy.
- An API must still reject expired tokens even when requests arrive from a client that previously called successfully.
- `401` does not always mean an expired token: it can also mean invalid signature, wrong issuer, wrong audience, or revoked token. Clients should handle the exact cause and limit retry attempts.

## 7. Refresh Tokens and Token Rotation

When issued a refresh token by the AS and permitted to use this grant, the client can send the refresh token to the **token endpoint** to obtain a new access token without making the user log in again every time an access token expires.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh token RT1
    AS->>AS: Validates RT1, client, and session/policy
    AS-->>C: Access token AT2 and refresh token RT2
    Note over C,AS: RT1 is invalidated if refresh token rotation is enabled
    C->>AS: Refresh token RT2
    AS-->>C: Access token AT3 and refresh token RT3
~~~

**Refresh token rotation** is a mechanism that replaces an old refresh token with a new one after a single successful use. When the AS detects anomalous reuse of an already-used refresh token, policy may invalidate the entire related token chain/session to curb abuse. This is especially valuable for public clients incapable of securely holding a client secret.

Cases that must be handled:

- **Multiple requests encountering expiration simultaneously:** the client should coordinate to avoid concurrently sending the same single-use refresh token, as doing so can trigger errors or reuse detection.
- **Refresh fails with `invalid_grant`:** the token may be expired, revoked, invalid, or already rotated; clear the unusable token state and start a new login/authorization flow when needed.
- **Refresh tokens also have lifetimes/session policies:** renewing access tokens does not mean the user stays logged in forever.
- **A leaked refresh token is more dangerous than a short-lived access token:** an attacker can attempt to obtain multiple new access tokens, requiring secure storage, rotation, or sender constraints depending on client capabilities and AS policy.

## 8. Revocation, Logout, and Permission Changes

**Expiration** and **revocation** are two distinct events. Expiration is based on timestamps recorded in the token or server state; revocation occurs when the AS/application decides to terminate validity ahead of schedule—for example, when a user logs out, changes password, loses a device, or has permissions removed.

| Verification mechanism | How can revocation take effect? | Limitations |
|---|---|---|
| **Opaque + introspection/state lookup** | AS can immediately report `active: false` after revocation | Caching at the API may delay effect |
| **Purely self-verified JWT (stateless)** | Signature remains valid until `exp`; token does not know about logout on its own | Stopping early requires denylist, session/version checks, event distribution, or short lifetimes |
| **Stateful refresh token** | AS can reject the next refresh attempt and invalidate the linked session | Already-issued access tokens may remain usable until blocked/expired |
| **Sender-constrained token** | Difficult to use a copied token without proof of key possession | Does not fully replace expiration and revocation policies |

A secure **logout** generally needs to terminate the application session, delete client-side credentials, and ask the AS to revoke refresh tokens where supported. Yet clearing tokens from the browser **does not make a stolen copy disappear**. Similarly, changing user permissions in a database does not alter scopes inside an already-issued JWT; the API must choose a permission-refresh/state-checking policy suited to revocation needs.

## 9. Common Risks and Mitigations

| Risk | How it occurs | Key mitigations |
|---|---|---|
| **Token theft** | XSS, logs, URLs, compromised devices, poor storage | HTTPS, secure token storage, no secret logging, short-lived access tokens, minimal scopes |
| **Replay** | Attacker reuses exposed Bearer tokens or refresh tokens | Refresh rotation/reuse detection, DPoP/mTLS when applicable, anomaly detection |
| **Token confusion** | Sending an ID token or API A's token to API B | Check token type, `iss`, `aud`, profile, and permissions |
| **Forged JWT / validation flaws** | Decode-only, accepting insecure algorithms, trusting arbitrary `jku` | Verify signatures with trusted configured keys/algorithms, validate claims |
| **Overly broad permissions** | Scopes exceeding needs, or missing object ownership checks | Least privilege, enforce endpoint and record-level authorization |
| **Authorization code interception/injection** | Callback lacking binding to original request | Authorization Code + PKCE S256, verify `state` and exact redirect URI |
| **CSRF when using cookies** | Browser automatically attaches cookies to unintended requests | Appropriate `SameSite`, CSRF tokens/origin checks, XSS prevention |
| **Clock skew/expired keys** | API wrongly rejects valid tokens or accepts tokens it shouldn't | Time synchronization, minimal skew, controlled JWKS rotation |

A bearer token typically indicates only **granted access capability**. It does not prove the sender is the account owner or still on the original device. For high-assurance requirements such as financial transactions or administrative actions, consider session checks, re-authentication, multi-factor authentication, or per-transaction controls.

## 10. Real-World Example: Viewing an Order End to End

Suppose a user opens a shopping app, logs in via the AS, and wants to view order `123`.

**Step 1 — Issuance.** The client uses Authorization Code + PKCE to complete the authorization flow. The AS issues an access token for `https://api.example.test` with `scope: "orders:read"` and a short lifetime. If policy permits, the AS also issues a refresh token to the client.

**Step 2 — Transmission.** The client calls `GET https://api.example.test/orders/123` over HTTPS, sending the access token in the `Authorization: Bearer ...` header.

**Step 3 — Verification.** The API verifies the JWT or introspects the opaque token; validates issuer, audience, timestamps, and `orders:read` permission, then retrieves the order. Even with a valid access token, the API returns data only if the user is permitted to view order `123`.

**Step 4 — Expiration.** Once the access token expires, the API can respond with `401`. The client is configured to request a new token according to AS rules; the client cannot self-extend validity by editing claims.

**Step 5 — Rotation and revocation.** If refresh token rotation is enabled, the client uses RT1 once and receives RT2. When the user logs out or the AS suspects RT1 was replayed, the AS can revoke the associated token/session chain. The API must handle access token revocation timing based on the mechanism implemented in the system, especially if access tokens are self-verified JWTs.

### Practice Reasoning Through Scenarios

| Scenario | Conclusion |
|---|---|
| JWT has valid signature, but `aud` is the payments API while the request hits the orders API | **Deny**: audience mismatch |
| JWT is decoded showing a valid `sub`, but the signature has not been verified | **Deny**: untrusted payload |
| Valid access token with `orders:read`, but the order belongs to another user | **Deny**: missing resource permissions |
| Access token expired, refresh token still valid | **Can** request a new access token at the AS, per client and AS policy |
| Client clears access token from memory, attacker still holds a copy of the old token | The copy may continue working until expiration or until blocked by an appropriate revocation mechanism |
| The same rotated refresh token is submitted again | AS may treat it as reuse/replay and reject it, potentially revoking the session chain depending on policy |

## 11. Implementation Checklist and Takeaways

Before putting a token-protected API into production, confirm:

1. **Correct token purpose:** access tokens for APIs; ID tokens for OIDC clients; refresh tokens go only to the AS.
2. **Correct issuer and recipient:** issuer and audience are explicitly configured; API never trusts unverified claims.
3. **Correct timing:** always check `exp`, `nbf` if present, synchronize clocks, and restrict skew.
4. **Correct permissions:** check scopes/roles and per-resource permissions; never grant access based solely on `sub`.
5. **Correct transmission and storage:** HTTPS, proper headers, never place tokens in URLs/logs, protect tokens appropriately for the client type.
6. **Correct session termination:** handle refresh rotation, refresh errors, logout, revocation, and access token revocation latency.
7. **Correct operations:** controlled signing key rotation, monitor verification errors, detect abuse, avoid infinite retry/refresh loops.

**Key point to remember:** a token has value only within a **specific trust model** encompassing issuer, recipient, purpose, permissions, time, and state. A properly created token that is poorly transmitted or stored can still be stolen; a securely transmitted token whose API fails to check `aud` or resource permissions can still lead to unauthorized access.
