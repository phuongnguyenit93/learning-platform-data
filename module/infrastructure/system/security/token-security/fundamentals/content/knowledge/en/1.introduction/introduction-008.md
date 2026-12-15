# Tokens in Web, Mobile, and Service-to-Service Applications

In a system with login and APIs, a **token** is data created by an issuer so a recipient can determine what permissions a request carries, which resource it targets, and whether it is still valid. You can picture an access token like a time-limited access badge: holding a badge does not mean you can open every door; the guard must still check who issued the badge, which door it is for, and whether you have permission to enter that area.

Tokens appear in three familiar environments: web browsers, mobile apps, and backend services calling one another (**service-to-service**, commonly abbreviated S2S or machine-to-machine/M2M). All three share the same principles of authentication and authorization, yet differ in where secrets are stored, how tokens can be protected, login mechanisms, and how leaked tokens are handled.

After this lesson, you will be able to:

- Distinguish **access tokens**, **refresh tokens**, **ID tokens**, **JWT** format, and **opaque tokens**.
- Explain who issues, who uses, and who verifies tokens, along with trust boundaries in OAuth 2.0/OIDC.
- Choose appropriate flows and token storage for web, mobile, and S2S.
- Describe the workflow for issuance, claim verification, renewal, revocation, and responding to stolen or replayed tokens.

## 1. Where Do Tokens Sit in the Trust Model?

An OAuth 2.0 system typically has the following roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity that owns or holds authority over the data | A user managing their own orders |
| **Client** | Application wanting to access resources | Web frontend, mobile app, order-placing backend |
| **Authorization server (AS)** | Authenticates/authorizes per policy and issues tokens | Login and token-issuing server |
| **Resource server (RS)** | API holding data, validating tokens, and deciding whether to allow operations | Orders API |

Crucially, **a client does not automatically gain permissions just because it can send a request**, and **an API must not trust a token merely because the token string looks valid**. The API needs to verify the issuing source, intended recipient, expiration, and required permissions. Afterward, the API must still check business rules, such as whether the user actually owns the queried order.

```mermaid
flowchart LR
    U[User or workload] --> C[Client: web, mobile, or service]
    C -->|Authorization request or client auth| AS[Authorization server]
    AS -->|Issues token| C
    C -->|API request with access token| API[Resource server]
    API -->|Verifies token and resource permissions| DEC{Allowed?}
    DEC -->|Yes| DATA[(Protected data)]
    DEC -->|No| ERR[401 or 403]
```

**OAuth 2.0** primarily describes how a client obtains permission to access resources; **OpenID Connect (OIDC)** adds a user identity authentication layer and ID tokens. An application may use OAuth 2.0 to call APIs without interactive user login, such as in S2S flows.

In the common model, an access token is a **bearer token**: whoever possesses the token string can attempt to exercise the permissions it represents. Therefore, stealing a bearer token can lead to unauthorized access during its validity window. Some systems use **sender-constrained tokens** (e.g., mTLS or DPoP) to bind tokens to a key/certificate; this reduces the ability to replay a copied token, though it does not replace device controls, XSS defense, or authorization checks.

## 2. Do Not Confuse Purpose, Format, and Usage Mechanism

Three independent questions must be answered: **What is the token for? How is the token represented? Who can use the token?**

### 2.1. Classification by Purpose

| Type | Recipient and usage | What not to do |
| --- | --- | --- |
| **Access token** | Client sends to the right API/resource server to request permission for operations; usually short-lived | Do not treat an access token as universal identity proof for all apps |
| **Refresh token** | Client sends to the authorization server to request a new access token, per session and lifecycle policy | Do not send refresh tokens to business APIs |
| **ID token** (OIDC) | OIDC client verifies it to learn the user identity authentication outcome; `aud` is usually the client ID | Do not use an ID token in place of an access token to call APIs |

**Access token** answers: "With what permission scope and at which API can this request be evaluated?". **ID token** answers: "Which user did the authorization server authenticate for this client, and under what conditions?". **Refresh token** helps maintain sessions without requiring the user to log in again every time an access token expires. Not every flow issues refresh tokens; for instance, `client_credentials` usually just requests a new access token.

### 2.2. Classification by Format

| Characteristic | JWT (JSON Web Token) | Opaque token |
| --- | --- | --- |
| Data form | Usually a three-part `header.payload.signature` string for common signed JWTs (JWS) | String without structure for the client/API to parse |
| Where info is obtained | API can verify signature and read claims directly, if designed for that usage | API looks up status/metadata via introspection or a trusted session store |
| Strengths | Local verification, reducing per-request lookup dependency | Easy centralized state management and revocation |
| Trade-offs | Self-contained tokens may remain valid until expiry even after logout; claims are exposed if someone reads the payload | Depends on lookup infrastructure, latency, availability, and caching strategy |

**JWT and opaque are not two permission types**: either can serve as an access token. Similarly, access token and refresh token are **intended purposes**, which do not dictate format by default. Standard signed JWTs only protect integrity and issuer authenticity; **JWT payloads are Base64URL-encoded, not kept secret**. Never place passwords, API keys, or sensitive personal data in claims merely because the token is signed.

Illustrative example of decoded claims in a **JWT access token** (not a real token and not trustworthy without signature verification):

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read orders.write",
  "iat": 1760000000,
  "nbf": 1760000000,
  "exp": 1760000900,
  "jti": "token-id-example-001"
}
```

Common claims:

- `iss` (**issuer**): trusted issuing party; `aud` (**audience**): API or client designated to receive the token; `sub` (**subject**): entity the token describes.
- `iat`, `nbf`, `exp`: issued-at, not-before, and expiration timestamps, in Unix seconds.
- `scope`/`scp`: permission scope (naming and representation defined by the token contract); `roles` and custom permissions do not automatically share semantics across systems.
- `jti`: token identifier, useful for logging/replay screening or revocation lists; the presence of `jti` **does not automatically** prevent replay.
- `cnf` (if present): key confirmation info used for sender-constrained tokens; the API must also verify the corresponding proof of key possession.

## 3. Token Lifecycle from Issuance to Expiration

A typical lifecycle proceeds in this order:

1. **Request initiation**: the application selects the appropriate authorization flow; for users, it may redirect them to the authorization server to log in and grant consent.
2. **Issuance**: the authorization server validates the client, user or workload, policy, scope, and audience before issuing tokens.
3. **Delivery and storage**: the client receives tokens over TLS and stores them in a location protectable for its platform.
4. **Usage**: the client calls the target API, usually with the `Authorization: Bearer <access_token>` header.
5. **Verification**: the resource server verifies the token and authorizes at both the API **and data-object** levels.
6. **Expiration/renewal**: when the access token expires, the client uses a refresh token (if issued) or obtains a new access token via an appropriate flow.
7. **Revocation/session termination**: upon logout, device loss, permission changes, or suspected token exposure, the system handles sessions and tokens according to revocation policy.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization server
    participant API as Resource server
    C->>AS: Authorization Code + PKCE or suitable mechanism
    AS-->>C: Access token (+ refresh token if issued)
    C->>API: GET /orders - Authorization: Bearer access_token
    API->>API: Checks issuer, audience, expiry, scope, and data
    API-->>C: 200 or 401/403
    Note over C,AS: Upon expiration, renew via permitted mechanism
```

Illustrative HTTP request:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...example-only
Accept: application/json
```

**Never place tokens in query strings** like `?access_token=...`: URLs easily enter browser history, proxy logs, analytics, or `Referer` headers. Always use HTTPS; avoid writing raw tokens into logs, traces, error reports, crash reports, or screenshots.

## 4. Tokens in Web Applications

Browsers are a special environment: client-side JavaScript can be affected by XSS, while cookies sent automatically by browsers under domain/path rules can create CSRF risks. Architectural choices determine where tokens are held.

### 4.1. Web with Backend / BFF

With a **backend-for-frontend (BFF)** or server-rendered web application model, the backend handles the login flow, keeps access/refresh tokens server-side, and issues only a protected **session cookie** to the browser. The browser sends the cookie to the backend; the backend verifies the session and then calls APIs using the appropriate access token.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web backend / BFF
    participant AS as Authorization server
    participant API as Orders API
    B->>W: Initiates login
    W->>AS: Authorization Code flow + PKCE
    AS-->>W: Tokens
    W-->>B: Set-Cookie: __Host-session=... (HttpOnly; Secure)
    B->>W: GET /my-orders + session cookie
    W->>W: Verifies session and CSRF defense if needed
    W->>API: Authorization: Bearer access_token
    API-->>W: Authorized data
    W-->>B: Data for UI
```

Illustrative cookie:

```http
Set-Cookie: __Host-session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`HttpOnly` prevents JavaScript from reading the cookie directly; `Secure` sends the cookie only over HTTPS; `SameSite` helps reduce certain CSRF scenarios. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`, helping curb cookie scope misconfiguration. State-changing operations still require **appropriate CSRF defenses** (such as CSRF tokens and Origin checks), alongside XSS defenses via output escaping, CSP, and script controls. `HttpOnly` or `SameSite` should not be viewed as complete solutions for every attack.

A BFF fits when an application has a trusted backend to manage sessions and needs to minimize OAuth token exposure to JavaScript. Session cookies **differ from access tokens**: the cookie identifies the session between browser and BFF, whereas the access token is used between BFF and API.

### 4.2. Single-Page Application (SPA) Calling APIs Directly

A pure-frontend SPA is a **public client**: its JavaScript code cannot securely hold a `client_secret`. The standard flow is **Authorization Code + PKCE** with `state` to prevent response swapping, and `nonce` when linking OIDC authentication results. The client sends the user to the authorization server, receives an authorization code via redirect, and exchanges the code with `code_verifier`.

If an SPA receives access tokens directly, **keeping tokens in application memory** generally reduces long-term persistence on the device compared to `localStorage`; the trade-off is losing the token on page reload. Both `localStorage` and `sessionStorage` can be read by JavaScript during XSS. For long-lived sessions, prefer a BFF architecture; using refresh tokens in an SPA requires meeting authorization server policies, such as rotation or sender-constraining and appropriate storage/lifetime bounds. Do not treat PKCE as a defense against access token theft after issuance.

If the frontend and API have different origins, CORS must be configured accurately. **CORS does not replace authentication/authorization**, does not prove a request is trusted, and does not protect already-leaked tokens.

### 4.3. Real-World Web Example

A user opens an order management page. The browser holds only the BFF session cookie; the backend maps the session to an access token with `aud=orders-api` and scope `orders.read`. When the user views `/orders/42`, the API validates the token, then checks whether order `42` belongs to user `sub` or whether valid management permissions apply. The `orders.read` scope **only permits evaluating read operations**; it does not permit viewing anyone's orders.

## 5. Tokens in Mobile Applications

Android/iOS apps installed on user devices are also **public clients**. Anyone can extract or reverse-engineer the installation package, so embedding a `client_secret`, shared signing key, or backend password in the app does not create a reliable secret.

The standard user login workflow is:

1. Launch **Authorization Code + PKCE** via an OS-supported system browser component (such as Android Custom Tabs or iOS `ASWebAuthenticationSession`), rather than collecting passwords directly in an embedded WebView.
2. Validate `state`; define exact redirect URIs, preferring **claimed HTTPS redirects** (Android App Links/iOS Universal Links) where appropriate. With OIDC, validate the ID token, `nonce`, and applicable authentication constraints.
3. Keep short-lived access tokens in memory when feasible; protect refresh tokens/long-lived credentials using **Android Keystore** or **iOS Keychain** with matching access policies.
4. Send access tokens to the intended API over TLS; renew as needed, handle expired tokens, and never put tokens in logs, notifications, unprotected caches, or uncontrolled backups.
5. On logout, device loss, or signs of account compromise, delete local credentials **and** request server-side session/refresh token revocation as supported.

Keys in Keystore/Keychain reduce extraction risk from storage, yet an app running on a compromised device can still be abused. Biometric authentication can serve as a **local unlock mechanism**, not automatic user verification to the authorization server. For high-assurance protection, consider device-bound keys, DPoP/mTLS, risk detection, and session policies; evaluate implementation feasibility on each platform.

**Scenario:** a delivery app has an access token that expires after a short interval. When the driver reopens the app, the client can use a securely stored refresh token to obtain a new access token; if the refresh token was revoked because the account was locked, the app must prompt for re-login. The client must never extend access token validity on its own.

## 6. Service-to-Service (S2S) Tokens

In S2S, two workloads communicate without interactive user login. For example, `inventory-service` needs to call `pricing-api` to fetch internal prices. The trusted principal here is typically a **service/workload identity**, not a human user.

OAuth 2.0's **Client Credentials grant** is a common choice: the service authenticates to the authorization server using an allowed method (such as mTLS, private-key JWT, or protected identity credentials), requests appropriate scopes and audiences, and receives an access token. For workloads running on supported platforms, prefer **workload identity/managed identity** and short-lived credentials to reduce the need to store long-lived client secrets.

```mermaid
sequenceDiagram
    participant INV as inventory-service
    participant AS as Authorization server
    participant PRICE as pricing-api
    INV->>AS: client_credentials + workload auth
    AS-->>INV: Access token (aud=pricing-api, scope=prices.read)
    INV->>PRICE: GET /internal/prices + Bearer token
    PRICE->>PRICE: Verifies token and service permissions
    PRICE-->>INV: Permitted prices
```

Illustrative **token request** body (simplified, omitting client authentication mechanism):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=prices.read
```

In practice, the authorization server must also authenticate the client; merely sending `grant_type` and `scope` as shown is **not enough** to receive a token. Some systems route `audience` via a separate parameter or resource configuration; follow the exact authorization server contract.

Principles specific to S2S:

- **Least privilege:** grant only `prices.read` on `pricing-api` if the service only reads prices; avoid tokens usable across every API.
- **Identity separation:** distinguish service-representing tokens from user-representing tokens; log which service called rather than sharing one technical account across the whole system.
- **Never store secrets in source code/images:** manage keys and credentials via a secret manager or workload identity, rotate them, and restrict read access.
- **Manage lifecycle proactively:** obtain tokens as needed, cache securely keyed by exact audience/scope, renew ahead of expiry with a sensible buffer, and avoid concurrent stampedes of renewal requests. With `client_credentials`, typically request a new access token instead of using a refresh token.
- **Restrict forwarding:** service A receiving a token meant for A must not arbitrarily pass that token to call B if `aud` does not include B. When acting on behalf of a user across a service chain, use a proper delegation/token exchange mechanism (e.g., token exchange/on-behalf-of) to preserve subject context, audience, and permissions.

**Scenario:** `order-service` receives a user request and needs to place an order through `shipping-service`. If business logic requires identifying both the user and the service acting on their behalf, a pure `client_credentials` S2S token may **not** carry sufficient user context. Explicitly design delegation, claims, and auditing; never assume `sub` is always a user ID.

## 7. How Does the Resource Server Verify the Access Token?

The API must define its **token contract**: trusted issuer, audience, token type, allowed signing algorithms/keys, required scopes, and data authorization rules. Parsing results from an unverified JWT are **not** trustworthy inputs for authorization.

### 7.1. If It Is a JWT Access Token

1. Accept bearer tokens only from permitted protocol locations, usually the `Authorization` header, and require HTTPS.
2. Verify the **signature** with a key belonging to a pre-configured trusted issuer, typically fetched via the trusted issuer's JWKS; cache and refresh keys under controlled rotation.
3. Accept only **allowed algorithms**; do not trust algorithms self-declared in the token header, never accept `alg=none`, and never use URLs/keys from the token header to arbitrarily fetch untrusted keys.
4. Check exact `iss`, `aud`, `exp`, `nbf` (and `iat` if policy requires), with a small, explicit clock skew margin. Check token type/`typ` or access token profile when specified to prevent confusion with ID tokens.
5. Determine API-level permissions (`scope`, `scp`, roles per contract) and **per-resource permissions**: owner, tenant, order state, business policies.
6. If the token is key/certificate-bound, verify the corresponding proof of possession for **that exact request**.

Pseudocode for an order-reading endpoint:

```text
token = readBearerToken(request.Authorization)
claims = verifyAccessToken(
    token,
    trustedIssuer = "https://auth.example.com",
    expectedAudience = "https://api.example.com/orders",
    allowedAlgorithms = ["RS256"],
    trustedKeySet = configuredIssuerJwks
)

if claims is invalid or expired:
    return 401 Unauthorized

if "orders.read" not in parseScopes(claims.scope):
    return 403 Forbidden

order = loadOrder(request.path.orderId)
if order is missing:
    return 404 Not Found
if !policy.canReadOrder(claims.sub, claims.tenant, order):
    return 403 Forbidden   // or 404 to avoid leaking existence

return 200 OK with order
```

This is pseudocode: `verifyAccessToken` must be performed by a trusted token verification library along with token-profile-specific checks. Never roll your own cryptography/signature verification. `401 Unauthorized` typically indicates **missing or invalid authentication credentials**; `403 Forbidden` indicates **authenticated but lacking permissions**.

### 7.2. If It Is an Opaque Access Token

The API cannot infer permissions from the string's shape. It contacts the authorization server or a trusted verification component via **token introspection** (if the system uses this mechanism), typically receiving info such as `active`, `scope`, `client_id`, `sub`, `aud`, and `exp` per issuance policy. The API must validate the introspection result—especially `active=true`, exact audience, and authorization conditions. The introspection channel must be protected and the resource server authenticated to the authorization server as required.

Caching introspection results reduces latency but introduces a revocation delay window. Therefore, cache TTL must fit security requirements; an `active=true` response from an older lookup does not guarantee the token remains valid at all subsequent moments.

### 7.3. Claims Do Not Replace Business Policies

A token with `scope=orders.read` only says the client may ask the API to read orders. It **does not** automatically allow reading `/orders/42`. The API must check `sub`, tenant, owner/manager roles, and object status based on current data. In multi-tenant systems, never take `tenant_id` from a client parameter and treat it as authority; match it against server-side identity and policy.

## 8. Where Should Tokens Be Stored for Each Environment?

| Environment | Typical approach | Risks to mitigate |
| --- | --- | --- |
| **Web with BFF** | Browser holds `Secure`, `HttpOnly`, `SameSite` session cookie; BFF stores access/refresh tokens server-side with controls | XSS, CSRF, session theft, cookie misconfiguration |
| **Pure-frontend SPA** | Short-lived access token in memory; refresh token only if AS supports suitable protection policies, preferring migration to BFF when feasible | XSS reading or abusing tokens, difficulty preserving sessions safely across reloads |
| **Mobile** | Access token in memory; long-lived credentials in Keychain/Keystore and deleted on logout | Compromised device, backup/log token leaks, redirect hijacking |
| **S2S backend** | Temporary access token in bounded memory/cache; keys/credentials in secret manager or workload identity | Secrets leaking via CI/CD, logs, images; overly broad service permissions |

In every environment, minimize copies, lifetime, components/users able to read the token, and attached data. **Storage encryption helps but does not cure runtime environment compromises**; if an attacker can execute code inside the client's own context, they can abuse legitimate calls.

## 9. Expiration, Refresh, Revocation, and Logout

### Access Token Expiration

Use short access token lifetimes sufficient to balance performance and user experience. For example, **5–15 minutes is purely an illustrative option**, not a mandatory threshold for all systems. Suitable TTL depends on sensitivity, revocation capability, leakage risk, and renewal cost.

With **self-contained JWTs verified offline by APIs**, deleting a session on the authorization server **does not automatically** invalidate issued JWTs before `exp`. If near-instant revocation is required, the system needs additional mechanisms such as a `jti`/session denylist, centralized status checks, policy-enforcing gateways, or very short token lifetimes. Rotating signing keys has broad blast radius and should not be used to log out individual users.

With **opaque tokens**, the authorization server can reflect invalidation in introspection; actual propagation speed still depends on caching and how APIs apply revocation state.

### Refresh Tokens and Rotation

Refresh tokens normally live longer than access tokens and must be protected more strictly. With **refresh token rotation**, each time a client uses a valid refresh token to renew, the authorization server issues a new token and invalidates the previous refresh token. If an old token is reused, the system can detect signs of copying and revoke the entire linked token group (**token family**) or session per policy. Concurrent refresh requests must be handled atomically so race conditions do not trigger false alarms.

A thorough logout or incident response workflow may include: destroying the local BFF/mobile session, revoking the refresh token/authorization grant at the authorization server, invalidating server-side sessions, and deciding how to block unexpired access tokens. **Simply deleting tokens on a device does not guarantee a stolen token stops working.**

Role changes or account lockouts must also be considered: claims in an older JWT may reflect **permissions at issuance time**. Sensitive privileges may require querying current policies or session revocation mechanisms rather than relying solely on stale claims.

## 10. Core Attack Patterns and Defenses

| Risk | Example | Primary controls |
| --- | --- | --- |
| **Token theft** | XSS reading tokens from `localStorage`, malware reading tokens, logs recording raw bearer tokens | Minimize storage locations/lifetimes, harden browsers/devices, avoid logging, store securely and enable revocation |
| **Replay** | Attacker reuses an unexpired bearer token | TLS, short-lived tokens, abuse detection, DPoP/mTLS where suitable; for proof tokens verify timestamps/nonces or replay-blocking `jti` per profile |
| **Token substitution / audience confusion** | Token issued for API A accepted by API B | Check `iss`, `aud`, token type, and scope at each API; never use ID tokens as access tokens |
| **Forged JWT / key confusion** | API accepts `alg=none` or keys from untrusted sources | Standard libraries, algorithm allowlists, pre-configured issuer/JWKS, managed key rotation |
| **CSRF with cookies** | Another website triggers password change on a logged-in session | CSRF tokens, Origin checks, proper `SameSite`, never use GET for state-changing actions |
| **Object-level privilege abuse (IDOR/BOLA)** | Having `orders.read` and swapping IDs to view someone else's order | Enforce owner, tenant, and object-level policies on the server |
| **S2S credential exposure** | `client_secret` committed in repo, logs, or container images | Workload identity, secret manager, minimal scopes, key rotation, and monitoring |
| **Refresh token theft** | Attacker endlessly extends a hijacked session | Refresh token rotation, session caps, reuse detection, token family revocation, anomaly detection |

**Defense in depth** is essential: PKCE protects authorization code exchange; TLS protects transit; token verification protects the API gateway; object-level authorization protects data; rotation/revocation shrinks the post-incident abuse window. No single control replaces the others.

## 11. Comparing All Three Architectures on the Same Problem

Suppose a company has an order management system, a driver app, and an inventory checking service.

| Scenario | Who requests the token? | Who holds the token? | What must the API check? |
| --- | --- | --- | --- |
| **Employee on web** | BFF after user logs in via Authorization Code + PKCE | BFF holds OAuth tokens; browser holds session cookie | Token meant for Orders API, `orders.read`, order-reading rights per tenant/user |
| **Driver on mobile** | Mobile public client with Authorization Code + PKCE | App holds short-lived access token; refresh token in secure storage | Token meant for Delivery API, appropriate scope, whether delivery job is assigned to that driver |
| **Inventory calling Pricing API** | `inventory-service` via Client Credentials | Backend holds token in memory/cache | Issuer, Pricing API audience, `prices.read`, service permissions |

The same `Authorization: Bearer ...` string pattern may appear on all three call paths, yet **issuing source, subject, audience, permission scope, storage location, and renewal method** differ. Designing around this context prevents using one overly broad token across the entire system.

## 12. Design Questionnaire Before Deployment

Before deploying tokens to production, you should be able to answer these questions:

1. **Who is the subject?** A logged-in user or an autonomous workload? Must user context be preserved across multiple service hops?
2. **What kind of client is it?** A browser/mobile public client or a backend confidential client? Are any secrets genuinely kept server-side?
3. **What is the token used for?** Access, refresh, or ID token? Which API is the audience and what is the minimal scope?
4. **Who issues and who verifies?** Which issuer/JWKS or introspection endpoint is trusted? How are signature, expiration, and audience-mismatch errors handled?
5. **How is the token stored and transported?** Session cookie, memory, Keychain/Keystore, or workload identity? Could it leak via logs, URLs, backups, or analytics?
6. **How does the session end?** What is the access token TTL, is refresh rotation enabled, how instant is revocation, and who detects token reuse?
7. **Where are granular permissions checked?** Does the API verify owner/tenant/object rules in addition to scopes and roles?

A secure implementation does not stop at asking "is the token valid?"—it also answers: **to whom was this token issued, for which exact API, to perform what operations on which specific resources, for how long, and how is that access terminated when needed?**

## Standard References for Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
