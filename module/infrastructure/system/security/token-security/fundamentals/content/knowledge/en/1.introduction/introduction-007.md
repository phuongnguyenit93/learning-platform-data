# Bearer Tokens and the Responsibility to Protect the Token Holder

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **bearer token** works much like an "admission ticket": whichever party holds a valid token can present it to request access.
2. Distinguish the **bearer mechanism** from the **JWT/opaque token format** and the **access token/refresh token purposes** in OAuth 2.0 and OpenID Connect (OIDC).
3. Identify token leakage paths, the consequences of **theft and replay**, and the responsibilities of the client, issuing server, and API.
4. Apply principles of token storage, transmission, verification, permission scoping, and revocation to minimize damage.

## 1. What Is a Bearer Token?

A **bearer token** is a security credential whose right of use is granted to **any party currently holding the token** and presenting it in a manner accepted by the service. An API receiving a bearer token typically does not require the sender to additionally prove possession of a separate cryptographic key bound to that token.

For example, an application calls an API:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
```

Assuming the token is valid and permits reading orders, the API can return data to the sender. If an attacker copies that **exact same token**, they can send a similar request from elsewhere and be treated as an authorized party, within the token's permission scope and lifetime. This is the core property of bearer tokens: **holding the token is sufficient to use it**, unless the system applies an additional sender-constraining mechanism.

A bearer token is **not** a user's password; it is usually a credential issued after an authentication or authorization step. Nevertheless, from a secret-protection standpoint, a valid bearer token must be treated strictly as a credential capable of unlocking access.

### Trust Model

```mermaid
sequenceDiagram
    actor User as User
    participant Client as Application (client)
    participant AS as Authorization Server
    participant API as Resource Server (API)
    User->>Client: Logs in / grants authorization
    Client->>AS: Executes appropriate token issuance flow
    AS-->>Client: Access token (+ refresh token if issued)
    Client->>API: Authorization: Bearer <access_token>
    API->>API: Verifies token and checks resource permissions
    alt Valid and sufficient permissions
        API-->>Client: 200 OK + permitted data
    else Missing, invalid token, or insufficient permissions
        API-->>Client: 401 or 403
    end
```

Three parties have distinct responsibilities:

- **Authorization Server** decides to whom tokens are issued, for which services, with what permissions and lifetimes; manages signing keys, refresh tokens, and appropriate revocation mechanisms.
- **Client (holder and user of the token)** must send the token only to the intended service over a secure channel, manage storage, and prevent malware or third parties from reading it.
- **Resource Server (API receiving the token)** must independently verify the token and access permissions on *every request*; never trust a token just because the client claims it is valid.

Users should also avoid accidentally sharing tokens through screenshots, messages, or support tools, though keeping tokens safe is a **shared system design responsibility** that cannot be pushed entirely onto users.

## 2. Along Which Axes Do Bearer, JWT, Opaque, Access, and Refresh Differ?

These terms frequently appear together yet describe different dimensions:

| Dimension | Concept | Meaning |
|---|---|---|
| **Usage mechanism** | **Bearer token** | Anyone holding the token can present it for access within the granted scope. |
| **Usage mechanism** | **Sender-constrained token** | Token is bound to proof of possession of a key/certificate; merely copying the token alone may not suffice to use it. |
| **Format** | **JWT (JSON Web Token)** | String representing claims; a signed JWT (JWS) can be signature-verified locally by the API. Payload contents of a standard signed JWT are **not encrypted**. |
| **Format** | **Opaque token** | String carrying no meaning to the client; the API confirms via the issuer, such as token introspection or internal lookup. |
| **Purpose** | **Access token** | Grants access to resources/APIs, usually short-lived and scoped by scope/audience. |
| **Purpose** | **Refresh token** | Sent to the token endpoint to obtain new access tokens, not for calling business APIs; requires special protection because it can extend sessions. |
| **Purpose in OIDC** | **ID token** | Informs the client of the user identity authentication outcome; **never used in place of an access token** to call APIs. |

Thus, an **access token can be both a JWT and a bearer token**; an opaque access token can also be a bearer token. "JWT" is not synonymous with "access token," nor does "JWT" inherently guarantee replay protection. Refresh tokens are usually bearer secrets unless bound to the sender via a separate mechanism.

Example claims in an **illustrative JWT access token**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1795000000,
  "exp": 1795000900
}
```

- `iss` (**issuer**) indicates the expected trusted issuing party.
- `sub` (**subject**) identifies the subject the token describes; it **does not prove** the sender of the HTTP request is actually that subject.
- `aud` (**audience**) restricts which recipient is permitted to use the token, such as `orders-api`.
- `scope` represents the granted permission scope, e.g., `orders:read`.
- `iat` and `exp` indicate issuance and expiration times in Unix time.

Claims become a basis for trust **only after the token has been properly verified**. Reading or Base64URL-decoding the payload is not signature verification. Other claims like `nbf` (not valid before a certain time) or `jti` (token identifier) may be useful depending on policy; merely having `jti` **does not automatically prevent replay** without an accompanying enforcement mechanism.

## 3. Why Must the Token Holder Protect the Token?

Consider this scenario:

1. You log into an order management app. The system issues an access token with scope `orders:read`, valid for 15 minutes.
2. The application accidentally logs the raw `Authorization` string. An unauthorized person reading the logs copies the token.
3. That person calls `GET /api/orders` with the `Authorization: Bearer ...` header before the token expires.
4. If the API relies solely on bearer tokens and the token is still valid, the request can be accepted. A valid signature **proves only that the token was created by a trusted issuer**, not that the party presenting it is the original recipient.

This is **token theft + replay**: an attacker steals a valid token and reuses it. Changing the user's password does not necessarily invalidate already-issued access tokens immediately; the outcome depends on session policy, revocation, and token type. Likewise, clicking "logout" in the UI does not mean every issued bearer token stops working immediately.

Common leakage paths:

| Leakage path | Example | Consequence / primary mitigation |
|---|---|---|
| **Transport channel** | Unencrypted HTTP, misconfigured intermediate proxies | Use HTTPS/TLS end-to-end, secure internal hops, and restrict accessible parties. |
| **URL** | `?access_token=...` in query string | Tokens can leak into history, logs, analytics tools, or shared URLs; prefer the `Authorization` header. |
| **Logs, traces, errors** | Printing full request headers or pasting tokens into support tickets | Redact sensitive fields, limit logging of identifying data and log-reading permissions. |
| **Browser** | XSS reading tokens from `localStorage`/JavaScript | Prevent XSS, reduce JavaScript's ability to read tokens; consider BFF and `HttpOnly` session cookies. |
| **Device and software** | Plaintext token storage, malicious extensions, untrusted SDK packages | Use platform-appropriate secret storage, restrict libraries/extensions and access permissions. |
| **Manual sharing** | Pasting bearer tokens into chat, commits, or screenshots | Never share real tokens; if leaked, handle as a credential compromise incident. |

Even when transmitted over HTTPS, a token can still be stolen from browsers, workstations, logs, or destination servers. **TLS is necessary but not sufficient.**

## 4. Protecting Tokens at Every Stage of the Lifecycle

### 4.1. Issuance: Grant Least Privilege, to the Right Place, for an Appropriate Duration

- Issue tokens only after an appropriate authentication/authorization flow. For interactive OAuth 2.0 browser or mobile apps, **Authorization Code + PKCE** is the standard flow to protect the authorization code.
- Restrict **audience**: an access token for `orders-api` must not be treated as valid by the payments API simply because the same identity system issued it.
- Restrict **scope** to actual needs: `orders:read` differs from `orders:write`; actual permissions must still be checked against the resource, owner, and tenant.
- Set **short access token lifetimes** balancing security and user experience. Short lifetimes narrow the window during which a stolen token remains useful, though they do not prevent abuse while the token is still valid.
- Apply stricter policies to **refresh tokens**: protect storage, manage sessions, and consider rotation or sender binding. Refresh tokens must never be sent to Resource Servers like access tokens.

### 4.2. Storage: Protect According to the Runtime Environment

**Web browsers:** `localStorage` and `sessionStorage` can be read by same-origin JavaScript. When an XSS vulnerability exists, tokens stored there are at risk of theft. Keeping access tokens in memory reduces long-term persistence, though malicious code running inside the page can still use or read them. A **Backend for Frontend (BFF)** architecture that keeps tokens server-side and uses appropriately configured `HttpOnly`, `Secure`, `SameSite` session cookies generally reduces JavaScript's ability to extract tokens; in return, cookies attach automatically to requests, so **CSRF**, origin checks, and related defenses must be addressed. `HttpOnly` does not eliminate XSS or unauthorized actions triggered by XSS.

**Mobile/desktop apps:** use OS-managed secret storage (such as Keychain or Android Keystore and appropriate secure storage mechanisms); restrict backups, logging, and token copying.

**Backend/services:** store tokens or access credentials in properly managed secret stores/environment variables, restrict read permissions, and never hardcode them in repositories or logs. Forward a token only if the target API explicitly permits that audience and delegation flow; never reuse a token meant for one API to call another.

No single storage location guarantees absolute safety: choices must be based on the threat model, XSS/CSRF controls, token lifetimes, and application architecture.

### 4.3. Transmission and Usage: Each Request Carries Only Necessary Permissions

For bearer access tokens, the common standard transmission method is:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
```

Send only over **HTTPS** to the intended endpoint. Avoid placing tokens in URLs, emails, analytics, error messages, or exposed client configurations. Never send refresh tokens to business APIs and never use ID tokens as API-calling credentials.

CORS only controls whether the browser lets JavaScript read cross-origin responses according to policy; **CORS does not replace token verification or protection against token theft**.

### 4.4. Verification at the API: Valid Does Not Automatically Mean Authorized

On every request, the Resource Server must execute a verification flow matched to the token format:

1. Verify a bearer token is present, properly formatted, and arrived over a secure channel.
2. If it is a **JWT**, verify the signature using a trusted key and allowed algorithm; use trusted issuer/JWKS configuration, never arbitrarily trusting algorithms from the token header. If it is an **opaque token**, use a lookup or introspection mechanism with the authorization server per the chosen architecture.
3. Validate validity conditions: `iss`, `aud`, `exp`, and `nbf` if present; for opaque tokens, check `active` status and required metadata provided by the issuer. A small clock skew may be permitted per policy.
4. Check **token type, scope/permissions, and resource context**: is the user/tenant permitted to view **order 42**? Having `orders:read` alone is not necessarily enough.
5. Deny by default when access is not explicitly granted; never echo the raw token string in logs or error messages.

Logic illustration (pseudocode; must be implemented using vetted validation libraries):

```text
token = get_bearer_token(request)
if token is missing:
    return 401 Unauthorized

metadata = verify_with_trusted_issuer(token)   # JWT verify or opaque introspection
if metadata invalid, expired, or audience != "orders-api":
    return 401 Unauthorized

if "orders:read" not in metadata.scopes:
    return 403 Forbidden

order = load_order(42)
if not permitted(metadata.subject, metadata.tenant, order):
    return 403 Forbidden

return 200 OK with authorized order data
```

A useful distinction:

- **401 Unauthorized**: missing or invalid authentication credentials, such as a missing, expired, or invalid-signature token (typically accompanied by an appropriate `WWW-Authenticate` header).
- **403 Forbidden**: the sender was authenticated but has **insufficient permissions** to perform the action.

Exact status codes may follow resource-hiding policies, but the API must never return sensitive data merely because a token is validly signed.

### 4.5. Expiration, Renewal, and Revocation

With **short-lived access tokens**, the application requests a new token when needed via an authorized process; an access token should never be extended indefinitely. **Refresh tokens**, when issued, usually live longer and are sent separately to the token endpoint. **Refresh token rotation** issues a new refresh token on each use and invalidates the old one; detecting reuse of an old token can indicate theft and lead to revoking the entire session chain per policy.

**Revocation** must be evaluated according to how the API verifies tokens:

- **Opaque tokens** checked via centralized state lookups can be invalidated promptly once the system updates state and the API checks again; latency depends on caching/introspection policies.
- **Locally self-verified JWTs** typically continue to be accepted until `exp` if the API checks only signature and expiration. Early revocation requires adding mechanisms such as a denylist, session/version checks, introspection, or alternative lifecycle strategies.

When token compromise is suspected: revoke the related session and refresh tokens if supported, prevent unauthorized re-issuance, inspect access logs, remediate the leak source, and rotate necessary credentials. Never assume that changing a password or closing the browser invalidates all old access tokens.

## 5. How Can Replay Be Prevented?

Different groups of controls solve different problems:

| Group | Mechanism | What to understand |
|---|---|---|
| **Reduce leakage likelihood** | HTTPS; XSS controls; secure storage; no token logging | Makes tokens harder to steal, though an already-leaked token can still be replayed. |
| **Limit damage upon leakage** | Short TTL; narrow scope/audience; revocation; anomaly monitoring | Limits access duration and scope; does not inherently block immediate replay. |
| **Sender binding** | **DPoP** or **mutual TLS (mTLS)** under appropriate OAuth designs | API checks proof bound to the client's key/certificate, making copying the access token alone usually insufficient to use it. |
| **Single-use controls in specialized cases** | Nonce, `jti` deduplication, time windows, state tracking | Effective only if the receiver actually checks and records usage; incurs state overhead and does not apply by default to all access tokens. |

**DPoP** uses a proof signed with the client's key to bind requests to the token; **mTLS** can bind tokens to a client certificate. These are **sender-constrained tokens**, meaning they are hardened beyond pure bearer characteristics. They still require protecting the private key: if an attacker compromises both the token *and* the ability to use the key (such as controlling the application), risk remains.

Do not assume "signed JWT," "having `jti`," or "using HTTPS" automatically solves all replay risks.

## 6. Division of Responsibilities in Real-World Systems

| Role | Minimum responsibilities |
|---|---|
| **User / operator** | Never intentionally share tokens; report immediately if a token is pasted publicly or account compromise is suspected. |
| **Application holding tokens** | Use HTTPS; send tokens only to the right audience; avoid logging; choose suitable storage; handle expiration, renewal, and logout. |
| **Authorization Server** | Authenticate and issue tokens per policy; restrict scope/audience/TTL; protect keys; manage refresh tokens and revocation. |
| **Resource Server** | Verify tokens, issuer, audience, expiration, and per-resource permissions; reject wrong-type or wrong-purpose tokens. |
| **Security / operations platform** | Protect logging, tracing, secrets, and infrastructure; detect anomalous behavior and support incident response when tokens leak. |

Good design always assumes a token **can** be exposed at some stage. Defense in depth makes it harder for attackers to steal tokens, harder to escalate privileges, and leaves them less time to exploit.

## 7. Self-Check Scenarios

**Scenario A:** A developer sees a JWT containing `sub: "admin"` and calls the API with it, even though the JWT has expired. Should it be allowed? **No.** The API must verify signature, issuer, audience, validity window, and resource permissions. A readable string of claims is not trustworthy proof.

**Scenario B:** An access token for `orders-api` has scope `orders:read`, but is sent to `payments-api`. What must happen? **The Payments API must reject it** due to audience mismatch, even if the signature from the same authorization server is valid.

**Scenario C:** A user logs out, but a copied JWT access token still has 8 minutes before expiration. Can the token still be used? **Possibly yes**, if the API checks only signature/time and lacks an immediate revocation mechanism. Hence TTL and revocation must be designed to match risk.

**Scenario D:** An application stores a bearer token in an `HttpOnly` cookie—is it completely immune to XSS and CSRF? **No.** Cookies make it harder for JavaScript to read the raw token string, but XSS can still trigger actions within the session; automatically sent cookies also require appropriate CSRF defenses.

## Takeaways

**Bearer is how a token is used; JWT/opaque is how it is represented; access/refresh/ID token is its purpose.** Anyone who obtains a valid bearer token can exploit its granted permissions while the token remains valid. Therefore, systems must protect tokens across issuance, storage, transmission, verification, renewal, and revocation; restrict audience, scope, and lifetime; and consider sender-constrained tokens where replay risk is high.

### Technical References for Further Reading

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
