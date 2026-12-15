# Roadmap from Token Concepts to Secure Operations

Tokens are a crucial part of authentication, authorization, and communication between modern systems. However, an API receiving a syntactically valid token string **does not mean** the request is permitted to access resources. To design a secure system, you must understand who issued the token, who it was sent to, what it proves, how long it remains valid, and how it can be invalidated.

This lesson belongs to **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**: building a trust model and tracking the full security token lifecycle; distinguishing JWTs, opaque tokens, access tokens, and refresh tokens in OAuth 2.0/OpenID Connect (OIDC); and practicing how to validate claims, scopes, and audiences, manage storage and revocation, and defend against token theft or replay.

## 1. Learning Goals and Study Map

After this lesson, you should be able to:

1. Explain that **a token is a credential issued within a trusted context**, not an "automatically safe password."
2. Distinguish **intended purpose** (access, refresh, ID token) from **representation format** (JWT, opaque).
3. Trace an OAuth 2.0/OIDC flow from login, issuance, usage, and expiration to token revocation.
4. Identify the mandatory checks when an API receives a JWT or opaque access token.
5. Choose appropriate token storage and rotation strategies for web, mobile, and backend.
6. Recognize risks of stolen, replayed, and wrong-audience tokens and build monitoring and response plans.

The learning roadmap has six consecutive stages:

| Stage | Questions to answer | Practical output |
| --- | --- | --- |
| 1. Concepts and trust boundaries | What does a token represent, and who must trust whom? | Diagram client, authorization server, and API |
| 2. Token types and formats | How do access/refresh/ID differ from JWT/opaque? | Classify token patterns |
| 3. Issuance and exchange | When do tokens appear in OAuth 2.0/OIDC? | Describe Authorization Code + PKCE |
| 4. Verification and authorization | What does the API validate before returning data? | Design verification flow and scope checks |
| 5. Storage and revocation | Where do tokens live, and how are they renewed/invalidated? | Propose lifecycle policy |
| 6. Secure operations | How are token incidents detected and handled? | Test suite, observability, and incident response |

## 2. Stage 1 — Properly Understanding Tokens and the Trust Model

### 2.1. What Is a Token?

A **security token** is a value issued by an authoritative component so a recipient can verify certain assertions or access rights within a bounded time and scope. In an OAuth 2.0 system, the **authorization server** (AS) decides token issuance; the **resource server** (RS/API) protects data; the **client** uses granted rights to request resources; the **resource owner** is usually the user who owns the data or has authority to grant access.

Two concepts must be separated:

- **Authentication**: establishing a principal's identity or context. OIDC adds an identity authentication layer on top of OAuth 2.0.
- **Authorization**: deciding what a principal/client is permitted to do on a specific resource. A valid access token may still lack permission to view a particular invoice.

Most access tokens are used under the **bearer** model: whoever currently holds the token can present it. Therefore, stealing a bearer token can lead to unauthorized access within its validity window. Some advanced deployments use **sender-constrained tokens** (such as mTLS or DPoP) to bind tokens to a key holder, reducing replay capability from other devices.

### 2.2. Trust Boundaries

```mermaid
flowchart LR
    U[User] --> C[Client application]
    C -->|Logs in and requests permission| AS[Authorization Server / OIDC Provider]
    AS -->|Issues appropriate token| C
    C -->|Sends access token| API[Resource Server / API]
    API -->|JWT: public keys and issuer info| AS
    API -->|Opaque: introspection if applicable| AS
    API -->|Data after permission check| C
```

**Core trust point:** the API trusts only a pre-configured issuer/authorization server, a token type designed for that API, and **verified** claims. The API must never arbitrarily trust a client-supplied string, even if that string decodes into JSON.

Example: a user logs into a sales app. The authorization server issues an access token whose audience is the orders API and whose scope is `orders:read`. The orders API may allow reading orders the user actually owns; the payments API cannot accept this token simply because the signature is valid.

### 2.3. Tokens and Session Cookies

A session cookie typically holds a **session identifier** for the server to look up state; an access token represents API access permissions. A cookie is a browser transport/storage mechanism, not a permission type equivalent to an access token. In a **Backend for Frontend (BFF)** architecture, the browser may hold only a protected session cookie while the backend keeps access/refresh tokens server-side.

## 3. Stage 2 — Distinguishing Token Purpose from Token Format

There are **two independent classification axes**. The first states what the token is used for; the second states what form the token takes.

### 3.1. By Purpose

| Type | Who usually uses it? | Function | What not to do |
| --- | --- | --- | --- |
| **Access token** | Client sends to Resource Server/API | Proves API access rights within a scope and time window | Use as a universal login identifier or send to a wrong-audience API |
| **Refresh token** | Client sends to the Authorization Server's token endpoint | Requests a new access token when the old one expires | Send refresh tokens to business APIs; store openly in JavaScript when safer options exist |
| **ID token** (OIDC) | OIDC client/relying party | Contains user authentication outcome and related info | Use an ID token as an access token to call APIs |

An **access token** can exist as a JWT or opaque. A **refresh token** can also use various formats, though clients should typically treat it as an uninterpreted secret string. **ID tokens in OIDC are JWTs**; they must be validated per client-side OIDC rules.

An access token does not necessarily "contain user information"; with client credentials, the subject can be a service. Thus you must separate **client** permissions from **user** permissions and avoid assuming every token represents a logged-in human.

### 3.2. By Format

| Criterion | JWT | Opaque token |
| --- | --- | --- |
| Appearance | Typically a three-part `header.payload.signature` string for common signed JWTs (JWS) | String carrying no structure from which the client can infer meaning |
| How the API verifies | Verifies signature and claims per issuer/audience/token type | Looks up status and metadata via introspection or a trusted lookup mechanism |
| Revocation | Self-contained JWTs usually remain valid until `exp` without extra controls | Can reflect revocation quickly via online lookup; depends on caching and deployment |
| Network dependency during verification | Can be verified locally once valid keys are held | Typically requires calling a verification/status-querying system |
| Key trade-off | Performance and availability vs. revocation latency | Centralized control vs. latency and service dependency |

**JWTs are not encrypted by default.** With common JWS-signed JWTs, payload contents are merely Base64URL-encoded, so anyone holding the token string can read them. Signatures check integrity and issuing source; they do not protect claim confidentiality. Never put passwords, card numbers, or unnecessary sensitive data in the payload.

**Illustrative payload** example of a JWT access token (this is not a valid token for use):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://api.example.test/orders",
  "exp": 1790003600,
  "iat": 1790000000,
  "jti": "token-id-illustrative",
  "scope": "orders:read orders:create"
}
```

Being able to read these fields **does not mean** they are trustworthy; the API may use them only after verification completes.

## 4. Stage 3 — Issuing Tokens via OAuth 2.0 and OIDC

### 4.1. Clear Role Separation

- **OAuth 2.0** is an authorization framework: the client receives rights to access a resource server.
- **OIDC** builds on OAuth 2.0 so clients can authenticate users and receive ID tokens plus identity info per specification.
- The **authorization server** issues tokens and publishes metadata/keys depending on deployment; the **resource server** is independently responsible for verifying tokens before granting access; the **OIDC client** must validate ID tokens according to client-facing conditions.

An OIDC login flow can simultaneously return an **ID token** for the client and an **access token** to call APIs. The two tokens have different recipients and purposes; never swap their roles.

### 4.2. The Authorization Code + PKCE Flow

This is a strong starting point for apps with interactive users, including web and native apps. The app directs the user to the authorization endpoint using the system browser or an appropriate mechanism without collecting passwords directly.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as Authorization Server
    participant R as API
    C->>C: Generates state and PKCE code_verifier/challenge
    C->>A: Redirects permission request + code_challenge
    A->>U: Authenticates and asks consent if needed
    U-->>A: Completes authentication
    A-->>C: Redirects with authorization code and state
    C->>C: Validates state
    C->>A: Exchanges code + code_verifier at token endpoint
    A-->>C: Access token, plus ID/refresh token depending on context
    C->>R: Authorization: Bearer access_token
    R->>R: Verifies token, scope, and resource permissions
    R-->>C: Permitted access result
```

Protections operate at distinct points:

1. **PKCE**: client generates a secret `code_verifier`, sends `code_challenge` (usually using S256) at the start; the token endpoint requires the matching verifier to reduce the risk of an intercepted `code` being exchanged for tokens.
2. **state**: binds the redirect response to the original request, helping prevent session confusion and CSRF in the authorization flow.
3. **redirect URI**: must match registered URIs per authorization server rules; never allow open redirects.
4. **nonce (OIDC)**: if a nonce was sent in the authentication request, the client must verify `nonce` in the ID token per OIDC rules to bind the response to the authentication session.
5. **TLS**: protects code/token exchanges in transit; confidential clients must also authenticate properly at the token endpoint.

Do not use the implicit flow or Resource Owner Password Credentials as defaults for new applications. For service-to-service communication, **Client Credentials** may fit if permissions belong solely to the client rather than representing a user.

### 4.3. Lifecycle of a Token

```mermaid
stateDiagram-v2
    [*] --> Requested: Client requests permission
    Requested --> Issued: AS authenticates/authorizes
    Issued --> Active: Token issued and stored properly
    Active --> Active: API verifies before every request
    Active --> Expired: Past exp
    Active --> Revoked: Revoked/session locked per policy
    Active --> Rotated: Refresh token validly exchanged
    Rotated --> Active: Issues new token
    Expired --> [*]
    Revoked --> [*]
```

**Note:** "Revoked" in the diagram is the desired business state. With self-contained JWT access tokens, a revocation action at the AS **does not automatically** stop all APIs from accepting already-issued JWTs; short lifetimes, denylists, introspection, or equivalent mechanisms are needed if near-instant invalidation is required.

## 5. Stage 4 — Verifying Tokens and Making Authorization Decisions

### 5.1. Core Claims

| Claim / attribute | Meaning | Questions the recipient must verify |
| --- | --- | --- |
| `iss` (issuer) | Issuing party | Does it match the configured trusted issuer? |
| `sub` (subject) | Subject described by the token | Does it fit the request context and data model? |
| `aud` (audience) | Permitted recipients | Is this API within the intended audience? |
| `exp` (expiration) | Expiration time | Is the token still valid at the current time? |
| `nbf` (not before) | Not valid before time | Is the token being used too early? |
| `iat` (issued at) | Issuance time | Is the timestamp reasonable per policy? |
| `jti` (token ID) | Token identifier | Is it used to check revocation/detect anomalies? |
| `scope`/`scp` | Granted permissions/scope, depending on provider | Does it contain the permission needed for this operation? |
| `client_id`, `azp`, or equivalent | Associated client, depending on token profile | Does it match the expected client for the token type? |
| `nonce` (ID token, when used) | Authentication session binding | Does it match the nonce stored by the client? |

Not every claim in the table is mandatory for every token type. They carry meaning only when **specified in the system's token contract/profile**. For instance, `scope` may be a space-delimited string or another structure depending on the provider; business permissions must still be checked at the API afterward.

### 5.2. Verifying JWT Access Tokens in the Proper Order

The API should use a vetted security library with fixed configuration for issuer and token type. A logical flow:

1. Accept the token from a permitted location, usually the `Authorization: Bearer ...` header; enforce size limits and avoid logging tokens.
2. Identify the expected token profile and allow only configured signing algorithms. Unverified JWT header data **must never** determine which issuer, key-download URL, or algorithm the system trusts.
3. Fetch the appropriate key from the JWKS endpoint **bound to the trusted issuer**, and verify signature, algorithm, and key type. Process `kid` only within the trusted key set; never arbitrarily download `jku`/`x5u` URLs supplied inside the token.
4. Verify `iss`, `aud`, `exp`, `nbf`, and mandatory profile attributes. Allow a small, bounded clock skew; never bypass expiry.
5. Ensure this is an **access token meant for this API**, not an ID token or another application's token. If the profile specifies `typ` or a token-classification claim, check it.
6. Check `scope`/permissions granted at the endpoint level; then check per-resource permissions (order owner, tenant, role, business policy).
7. Return `401 Unauthorized` when authentication credentials are missing/invalid; return `403 Forbidden` when authenticated but not permitted to perform the request.

The following pseudocode describes **verification policy**, not a DIY cryptographic library:

```text
validateAccessToken(rawToken, operation, requestedResource):
    expectedIssuer   = trustedConfig.issuer
    expectedAudience = trustedConfig.ordersApiAudience
    verifier         = configuredJwtVerifier(
        jwksFromTrustedIssuer,
        allowedSigningAlgorithms,
        requiredAccessTokenProfile
    )

    claims = verifier.verifySignatureAndRequiredClaims(rawToken)
    require claims.iss == expectedIssuer
    require audienceContains(claims.aud, expectedAudience)
    require isWithinTimeWindow(claims.nbf, claims.exp, boundedClockSkew)
    require isExpectedAccessTokenType(claims)
    require scopeAllows(claims, operation)
    require resourcePolicyAllows(claims.sub, claims, requestedResource)
    return AUTHORIZED
```

Example API call:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
```

Even when a token has `orders:read`, the API must still verify that order `123` belongs to an authorized user/tenant. Scope conveys coarse authorization, **never replacing** object-level access control.

### 5.3. Verifying Opaque Access Tokens

With opaque tokens, the API cannot infer permissions from the string structure. The API verifies via a token introspection endpoint (or equivalent internal verification service), authenticated and protected by TLS. Illustrative response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1790003600,
  "client_id": "web-orders"
}
```

The API verifies `active`, audience, permissions, timestamps, and business policies using the **authenticated introspection result**. If the verification service is unavailable or returns invalid data, protected actions should **fail closed** per system policy; never allow access by guessing.

Introspection results may be cached to reduce latency, though cache TTL creates a window before the API observes revoked states. Choose TTLs based on real risk requirements.

### 5.4. ID Tokens Have a Separate Verification Path

The OIDC client verifies the signature and relevant claims such as `iss`, `aud` (usually containing `client_id`), `exp`, plus `nonce`/`azp` when flow rules require them. **Business APIs never use ID tokens as proof of access permission.** The fact that a client authenticated a user's identity does not mean the user is allowed to read all API resources.

## 6. Stage 5 — Storage, Delivery, Renewal, and Revocation

### 6.1. Protecting Tokens in Storage

| Environment | Preferred approach | Points to protect |
| --- | --- | --- |
| Web with BFF | Backend holds access/refresh tokens; browser receives appropriate `Secure`, `HttpOnly`, `SameSite` session cookie | CSRF, XSS, session fixation, and cookie scoping |
| Single Page Application without BFF | Minimize lifetime/tokens stored in browser; if needed, consider keeping access tokens in memory and choosing a refresh flow per threat model | XSS can use tokens sitting in memory; avoid treating `localStorage` as a safe secret store |
| Native/mobile apps | Use platform key/secret stores (Keychain, Keystore, or equivalent) | Compromised devices, backups, debug logs, deep links |
| Backend/service | Controlled secret manager or secret store; restrict read access; encrypt when needed | Logs, traces, configs, server access, and secret lifecycles |

Always use HTTPS/TLS, never send access/refresh tokens in URL query strings, never write raw tokens into logs/analytics, and never embed tokens in source code or public documentation. With session cookies, `HttpOnly` reduces JavaScript's ability to read the cookie directly, yet **does not inherently stop** unauthorized actions caused by XSS; `SameSite` also does not replace all CSRF controls.

### 6.2. Expiration, Refresh, and Rotation

**Access tokens** should have lifetimes tailored to risk, typically shorter than refresh tokens. When an access token expires, the client can use a **refresh token** at the token endpoint to request new access if policy allows.

**Refresh token rotation** issues a new refresh token upon successful refresh and renders the old token unusable for normal renewal. Reusing an already-rotated token may signal theft; the AS should log it, identify the token family, and apply the designed response. Implementations must handle operations atomically and manage concurrent refresh requests so legitimate actions are not mistaken for attacks.

Refresh tokens must stay bound to the client, scope, and actual permissions; policies may impose absolute lifetimes, inactivity timeouts, revocation on logout/password change, or risk-based revocation. **There is no guarantee** a refresh token is always issued: this depends on the grant, client, provider, and issuance policy.

### 6.3. Revoking Tokens and Signing Keys

- **Opaque tokens**: can be revoked so introspection returns `active: false`, with delay depending on caching/system behavior.
- **Self-contained JWT access tokens**: early invalidation requires extra mechanisms such as a `jti` denylist, session versioning, introspection, or shorter TTLs.
- **Refresh tokens**: revoke at the AS to block obtaining new access tokens; already-issued access tokens remain subject to their own validity rules.
- **Signing keys**: rotate keys on schedule; publish new public keys before signing with them, keep old keys long enough to verify still-valid tokens, and maintain emergency procedures if a key leaks. During verification, handle JWKS caching/connectivity loss with bounds and avoid automatically trusting keys outside the configured issuer.

Logging out of the UI, clearing cookies, revoking refresh tokens, and invalidating all existing access tokens are **distinct actions**. Clearly define the product's logout expectations and verify behavior across client, AS, and API.

## 7. Stage 6 — Threats, Defenses, and Operations

### 7.1. Common Design Mistakes

| Threat / flaw | Consequence | Priority controls |
| --- | --- | --- |
| Token exposed via XSS, logs, URLs, or device | Others can present the bearer token | Minimize storage/logging, XSS hardening, CSP, TLS, bounded TTL and scope |
| Replay of stolen token | Unauthorized requests still appear valid | Sender constraints where suitable; short TTL; anomaly detection and revocation |
| Missing `aud` or `iss` check | Tokens from other systems/APIs accepted by mistake | Pin issuer/audience via per-API configuration |
| Trusting `alg`, `jku`, or keys from unverified data | Bypassing or swapping signature verification | Algorithm allowlist and JWKS tied to trusted issuer |
| Using ID token instead of access token | Conflating user authentication with API access permission | Enforce exact token type and profile |
| Access token with overly broad scope | One incident impacts many resources | Least privilege, narrow audience, resource-level authorization |
| Refresh token reused after rotation | Session may be compromised | Reuse detection, token family revocation, and investigation |
| Introspection cached too long | Revoked token keeps getting accepted | Small TTL aligned with risk and cache-invalidation strategy |
| Clock errors or key configuration mistakes | Wrongly rejecting valid tokens or accepting expired ones | Clock sync, bounded skew, key rotation testing |

### 7.2. Real-World Scenario: A Token Used in the Wrong Place

An order management app receives an access token with `aud = orders-api`, `scope = orders:read`. A user attempts to send that exact token to `billing-api`.

- If `billing-api` checks only the signature, the token may be accepted by mistake even though it was not issued for billing.
- If the API checks `iss`, `aud`, token type, and scope, the token will be rejected at the authentication/authorization boundary.
- Even at `orders-api`, a request to read someone else's order must still be blocked by ownership/tenant policies.

This scenario shows that **a valid signature is a necessary condition, not sufficient to grant access**.

### 7.3. Observing the System Without Leaking Secrets

Track these signal groups: issuance and refresh counts; verification failures by cause (issuer, audience, expiry, signature, scope); revoked token counts; refresh token reuse; anomalous spikes by client, network region, or account; introspection error rates; JWKS/introspection latency and key rotation events.

For investigations, structured logs should contain only **safe metadata** such as request IDs, error codes, normalized issuers, client IDs per policy, and hashed/truncated token IDs when genuinely needed. Avoid logging full JWTs, refresh tokens, authorization codes, client secrets, or unnecessary identifying data. Restrict log access and retention.

### 7.4. Incident Response Workflow When Token Compromise Is Suspected

1. **Scope**: identify affected clients, users, sessions, token families, audiences, and timeframes from trusted metadata; minimize copying raw tokens.
2. **Contain**: revoke refresh tokens/sessions and invalidate tokens per system mechanisms; if signing key exposure is suspected, trigger emergency key rotation.
3. **Assess remaining validity**: check whether JWT access tokens remain live until `exp` or whether APIs enforce a denylist/introspection; never assume logout immediately blocked all requests.
4. **Investigate leak source**: check XSS, redirects, logs, secret stores, access permissions, and reuse indicators; fix the root cause.
5. **Recover and monitor**: re-issue necessary sessions/permissions, watch for verification errors and anomalous access, and update operational runbooks.

## 8. Roadmap Exercises

Build a hypothetical model consisting of `auth.example.test` (AS), `orders-api`, `billing-api`, and the web app `storefront`. No real tokens or real user accounts are needed.

**Exercise A — Trust map.** Draw a diagram of the client, AS, and two APIs. Annotate who issues tokens, who the audience is, who holds verification keys, and where data ownership decisions are made. Pass when you can explain why `orders-api` and `billing-api` must not share one audience merely for configuration convenience.

**Exercise B — Reading token context.** Given a hypothetical token with `iss = https://auth.example.test`, `aud = orders-api`, `scope = orders:read`, and an unexpired `exp`, state the outcomes of three requests: viewing the owner's order, editing an order, and viewing an invoice at billing. Pass when you explain the differing outcomes via audience, scope, and object-level permissions.

**Exercise C — Issuance and refresh flows.** Write out the Authorization Code + PKCE steps; pinpoint where `state`, `code_verifier`, and ID token checks (under OIDC) occur. Then describe a valid refresh, a refresh reusing an old token, and how it is detected/handled.

**Exercise D — Verification test design.** Create an API test matrix covering at least: invalid signature, wrong issuer, wrong audience, missing scope, expired token, before `nbf`, ID token sent to API, opaque token `active: false`, valid token accessing another user's order, and introspection failure. Pass when all invalid cases are rejected for the exact right reason; never fail open.

**Exercise E — Operations.** Choose an architecture (web BFF, SPA, or mobile), and document policies for storage, TTL, refresh rotation, revocation, and logging. Simulate an access token leak and answer: how long does the token remain usable, which mechanisms stop it early, and which signals raise an alert?

## 9. Production Readiness Checklist

Before deploying token mechanisms to an environment with real data, verify:

- [ ] **Trusted issuers**, audiences, and token types are defined for every API/client.
- [ ] OAuth 2.0/OIDC flows, PKCE, `state`, redirect URIs, and `nonce` (when applicable) are tested.
- [ ] APIs verify signature/active status, `iss`, `aud`, timestamps, and token profile using vetted libraries.
- [ ] Both **scope/permissions** and **specific resource permissions**, including tenant boundaries, are checked.
- [ ] Access/refresh/ID tokens are never used interchangeably; service-to-service flows do not assume a user exists.
- [ ] Tokens travel over TLS and are stored suitably for the threat model; raw tokens never appear in logs, URLs, or repos.
- [ ] Access tokens have appropriate lifetimes; refresh tokens have lifecycles, rotation/reuse detection, and policy-driven revocation.
- [ ] The effect of logout/revocation on **unexpired access tokens** is explicitly defined.
- [ ] JWKS, key rotation, introspection caching, clock skew, and connectivity outages are tested.
- [ ] Anomalous access alerts, token-leak response procedures, and recovery playbooks are in place.

## 10. Knowledge Self-Check

**Question 1. Are JWT and access token opposing types?** No. Access token is a **purpose**; JWT is a **format**. An access token can be a JWT or opaque.

**Question 2. Why can a JWT with a valid signature still be rejected?** Because `iss`, `aud`, `exp`, token type, scope, or resource permissions may fail requirements.

**Question 3. Can an ID token be used to call APIs instead of an access token?** No, and the API must reject it per the token contract: an ID token proves an authentication event to an OIDC client, not API resource access rights.

**Question 4. Does revoking a refresh token immediately invalidate all issued JWT access tokens?** No. The API needs a separate mechanism for early revocation; otherwise, self-contained JWTs may continue being accepted until expiration.

**Question 5. Why must refresh tokens be strictly protected?** Because whoever holds a refresh token can obtain new access tokens within policy limits, prolonging an incident beyond the exposure of a short-lived access token.

**Question 6. Does checking scope replace checking resource ownership?** No. Scope defines permissions broadly; the API must still check whether the subject has rights to the specific resource.

## 11. Connecting to Advanced Topics

Once you have mastered this roadmap, study in depth in order: (1) JWS/JWE structure and key management; (2) how OAuth 2.0 issues tokens for each client type; (3) OIDC ID tokens, discovery, and claims; (4) scopes, RBAC/ABAC, and resource-level authorization; (5) refresh token rotation, token revocation, and introspection; (6) replay defense with DPoP/mTLS and security monitoring.

A solid token design always answers five questions before allowing a request: **Who issued it? Who is it for? Is it still valid? What operations does it allow? Does the principal have rights to this exact resource?** That is the foundation for moving from token concepts to operating secure authentication and authorization systems.
