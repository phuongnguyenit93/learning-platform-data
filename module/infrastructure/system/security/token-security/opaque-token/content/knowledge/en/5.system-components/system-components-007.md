# Identity Provider

An **Identity Provider (IdP)** is the component responsible for **authenticating the identity** of a user or organization and providing trustworthy identity information to applications. When a user logs in using a corporate account, passkey, or multi-factor method, the IdP determines which identity was authenticated and in what context.

In an OAuth 2.0 system, the IdP typically operates alongside an **Authorization Server (AS)**. The Authorization Server executes authorization protocols, issues access tokens, and may provide **token introspection** so Resource Servers can check the validity of **opaque access tokens**. Both roles often reside in the same product, yet are **not synonymous in responsibility**: the IdP authenticates *who is logging in*; the Authorization Server decides *what permissions the client is granted and which tokens may be issued*; the Resource Server decides *whether the request may access a specific resource*.

This lesson focuses on the Identity Provider as an architectural component: its relationship with OAuth 2.0 and OpenID Connect (OIDC), opaque token issuance flow, identity and session management, scope/audience, token revocation, caching, and fault tolerance.

## 1. What Is an Identity Provider and What Problem Does It Solve?

If every application stored passwords, authenticated users, managed sessions, handled MFA, and ran account recovery on its own, an organization would have to maintain numerous duplicated datasets and security policies. An IdP centralizes these functions so applications rely on **authentication results from one trusted source**, instead of handling the entire identity lifecycle themselves.

An IdP may handle:

- **Identity management:** maintaining accounts, stable identifiers, groups, organizations, and integration with user directories such as LDAP or Active Directory.
- **Authentication:** verifying passwords, passkeys, security keys, multi-factor authentication (MFA), and risk-based sign-in policies.
- **Single Sign-On (SSO):** allowing one IdP login session to span multiple applications per policy.
- **Identity federation:** accepting authentication proof from another IdP through protocols such as OIDC or SAML.
- **Session and identity event management:** logout, account locking, session invalidation, anomalous login detection, and appropriate audit logging.
- **Providing identity attributes:** subject, display name, verified email, groups, or tenant information; disclosing only necessary and permitted data.

The benefit of an IdP does not lie in every API having to call the IdP to know who the user is. Depending on the protocol, applications obtain information from ID tokens, server-side sessions, or calls to an identity service. Business APIs typically rely on **access tokens issued by the Authorization Server**, with independent verification policies.

### An Intuitive Example

A company has three applications: Order Management, Inventory Management, and Reporting. Employees sign in at the company's IdP. After the IdP authenticates them successfully, each application proceeds with OAuth 2.0/OIDC flows to receive tokens with its **own scope and audience**. A user having signed in successfully does not mean they are allowed to create payment orders or access every order.

## 2. Distinguishing IdP, Authorization Server, Client, and Resource Server

| Component | Primary Responsibility | What Data Does It Receive and Process? |
|---|---|---|
| **Identity Provider** | Authenticating users, maintaining identities and login sessions | Credentials, MFA factors, authentication policies, identity attributes |
| **Authorization Server** | Processing OAuth 2.0 authorization grants, issuing and managing tokens, providing introspection/revocation if supported | Authorization requests, grants, scopes, audience/resource, tokens |
| **Client** | Application requesting access on behalf of a user or using its own identity | Authorization code, access token, possibly refresh token and ID token |
| **Resource Server** | Protecting APIs, verifying access tokens, and enforcing authorization on resources | Bearer access tokens, introspection results or JWT claims, business data |
| **User Agent** | Browser or environment where the user interacts with login and consent | IdP session cookies, redirects, login pages; does not itself become a trusted place to verify access tokens |

**Three commonly confused concepts:**

1. **Authentication:** proving who a subject is. This is the core role of the IdP.
2. **Authorization:** deciding which resources and operations a client may access. The Authorization Server issues tokens per grant; the Resource Server must still check permissions on every request.
3. **Token validation:** determining whether an access token from a trusted issuer is still valid and intended for the API. The Resource Server performs this via introspection or JWT verification, depending on token format and system contract.

**OAuth 2.0 is an authorization framework and does not itself provide a standard login protocol for applications.** When an application needs federated login and user identity, **OpenID Connect** adds an authentication layer on top of OAuth 2.0. In OIDC, the component that authenticates and issues ID tokens is called an **OpenID Provider (OP)**, a specific IdP role. Not every IdP is an OpenID Provider and not every Authorization Server provides OIDC.

## 3. Two Architectural Arrangements for the IdP

### 3.1. IdP and Authorization Server as One Platform

This is a common model in enterprise systems. One identity platform provides login/MFA/SSO while also issuing OAuth access tokens and potentially offering an introspection endpoint.

```mermaid
flowchart LR
    U[Người dùng] --> C[Client ứng dụng]
    C -->|OIDC / OAuth 2.0| I[IdP + Authorization Server]
    I -->|Xác thực và consent| U
    I -->|Opaque access token| C
    C -->|Bearer token| R[Resource Server]
    R -->|Introspection| I
    I -->|active, scope, aud, exp| R
```

The advantage is that account, session, token issuance, and revocation policies can be managed centrally. However, the IdP/AS becomes a critical operational component: an outage at the token endpoint or introspection endpoint can affect new logins, token refreshes, or token verification.

### 3.2. External IdP and Separate Internal Authorization Server

An organization may authenticate users via an **external enterprise IdP**, while an **internal Authorization Server** issues access tokens used for the product's own APIs.

```mermaid
flowchart LR
    U[Người dùng] --> C[Ứng dụng]
    C -->|Đăng nhập qua federation| E[IdP doanh nghiệp]
    E -->|Bằng chứng danh tính| A[Authorization Server nội bộ]
    A -->|Opaque access token cho API nội bộ| C
    C -->|Bearer token| R[Orders API]
    R -->|Introspection token do AS nội bộ phát hành| A
    A -->|active, scope, aud| R
```

The diagram is a **logical model**: in actual deployments, redirects, callbacks, authorization code exchanges, or assertions between components depend on the federation protocol. One must not take a JWT string or assertion from an external IdP and assume by default that it is an access token intended for internal APIs.

When separating the two roles, the internal Authorization Server needs to:

- Verify the source and content of proof from the external IdP according to the trusted federation protocol.
- Map the external subject to an internal account/tenant, avoiding reliance on email addresses that may change or collide.
- Check client access permissions, consent, and product policies.
- Issue tokens with the **issuer, audience, scope, and lifecycle** of the internal system itself.
- Define how account locking or session termination from the external IdP affects internal grants/access tokens.

Locking an account at an external IdP **does not automatically** revoke all opaque access tokens already issued by the internal Authorization Server, unless the system has state synchronization or an appropriate validity policy.

## 4. OIDC Login Flow Combined with Opaque Access Tokens

Consider a web application whose Resource Server is `Orders API`. The Client uses **Authorization Code + PKCE**. The IdP platform simultaneously serves as the Authorization Server and OpenID Provider.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client web
    participant I as IdP / Authorization Server
    participant R as Orders API
    U->>C: Mở ứng dụng cần đăng nhập
    C->>I: Redirect /authorize, scope, state, PKCE
    I->>U: Đăng nhập, MFA nếu cần, consent
    U->>I: Hoàn thành xác thực và đồng ý
    I-->>C: Redirect về redirect_uri với authorization code + state
    C->>I: POST /token, code + code_verifier
    I-->>C: Opaque access token, ID token nếu OIDC, refresh token nếu được cấp
    C->>R: GET /orders + Bearer opaque_access_token
    R->>I: POST /introspect (xác thực Resource Server)
    I-->>R: active=true, aud, scope, exp, sub...
    R->>R: Kiểm tra audience, scope và quyền trên đơn hàng
    R-->>C: 200 OK hoặc 401/403
```

**Interpretation by responsibility boundary:**

1. **Client initiates:** directs the user to the authorization endpoint; passes `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and `code_challenge` per PKCE.
2. **IdP authenticates:** identifies the user, checks credentials/MFA, applies session policies, and displays consent when needed.
3. **Authorization Server approves grant:** verifies client, redirect URI, granted permissions, and issues a short-lived authorization code.
4. **Client exchanges code:** sends the authorization code along with `code_verifier` to the token endpoint per client type; receives an access token and possibly an ID token and refresh token.
5. **Resource Server verifies access token:** for opaque tokens, calls introspection on the right trusted Authorization Server or uses a still-valid cached result.
6. **Resource Server authorizes:** even when `active: true`, the API must check audience, scope, and permissions on specific data.

In step 1, `state` helps bind the authorization response to the initial request, and `PKCE S256` protects the authorization code against interception. With OIDC, the client must also **verify the ID token** by issuer, signature, audience, expiration, and `nonce` when `nonce` was sent in the request; these measures serve different purposes.

### 4.1. Access Token, ID Token, and Refresh Token Are Not Interchangeable

| Token | Purpose | Recipient / Verification Point |
|---|---|---|
| **Opaque access token** | Authorizing calls to a Resource Server | API uses introspection or a trusted lookup source |
| **ID token (OIDC)** | Reporting the authentication event and result to the client | Client verifies signature and OIDC claims; usually a JWT |
| **Refresh token** | Requesting a new access token while the grant remains valid | Sent only to the Authorization Server's token endpoint |

For example, an application can receive a **JWT ID token** and an **opaque access token** in the same token endpoint response. This is completely normal: here the JWT helps the client verify the login outcome; the opaque token helps the API check access permissions. **Do not put the ID token into the Bearer header when calling Orders API** just because the ID token contains `sub` and `email`.

## 5. HTTP Examples: IdP, Token Endpoint, and Introspection

Suppose an application has `client_id=orders-web`, and the API requires scope `orders:read` and audience `https://api.example.test/orders`. The addresses and values below are illustrative only and **are not real credentials**.

### 5.1. Authorization Request (Abbreviated)

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<random-state>&code_challenge=<S256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
```

In a real deployment, the client must request the resource/audience properly using the method supported by the provider, such as `resource` per RFC 8707. Do not assume all IdPs understand the same custom parameter.

### 5.2. Exchanging Authorization Code for Tokens

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=orders-web&code_verifier=<original-pkce-verifier>
```

The request illustrates how a **public client** can send `client_id` without a client secret. For a **confidential client**, the Authorization Server also requires an appropriate client authentication method, such as HTTP Basic, private_key_jwt, or mTLS per configuration.

The response may have the structure:

```json
{
  "access_token": "opaque-access-token-demo-AT1",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "id_token": "<signed-oidc-id-token>",
  "refresh_token": "<opaque-refresh-token-if-issued>"
}
```

`expires_in` states the **access token** lifetime in seconds; it is not a mandatory lifetime for the refresh token. The Authorization Server may omit issuing a refresh token, and only issues an ID token when executing valid OIDC. Responses containing tokens must be protected against unintended caching, e.g., `Cache-Control: no-store`.

### 5.3. Resource Server Querying Introspection

The API receives:

```http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer opaque-access-token-demo-AT1
```

The Resource Server calls the introspection endpoint using TLS and authenticates itself with separately issued credentials:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token-demo-AT1>&token_type_hint=access_token
```

Illustrative response:

```json
{
  "active": true,
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "iat": 1796400000,
  "exp": 1796400600
}
```

`active` is the base field in RFC 7662; other fields depend on the token, Authorization Server configuration, and data policy for the introspecting party. The API must not assume every response includes all of `sub`, `aud`, `exp`, or `iss`; if metadata mandated by API policy is missing, the API must deny or apply another designed verification mechanism.

If the token is expired, revoked, or invalid, the Authorization Server may return:

```json
{"active": false}
```

**Do not be confused:** HTTP `200` containing `active: false` is a valid introspection answer, yet the token is not valid. HTTP `401` from the **introspection endpoint** may indicate the Resource Server calling introspection was not properly authenticated; it is not proof that the user's access token was invalidated.

### 5.4. The Final Decision Resides at the Resource Server

Minimum checks:

1. Trust the exact configured Authorization Server/issuer; do not choose the inspection endpoint from arbitrary data supplied by the client.
2. Check that `active` is boolean `true` and the token is within its lifetime based on available information.
3. Check that `aud` is intended for Orders API; a token intended for Billing API must be rejected even if still active.
4. Check the `orders:read` scope on read endpoints; write endpoints require a different scope, e.g., `orders:write`.
5. Check data permissions: whether user `user-123` has permissions on the specific order, whether the tenant matches, and whether product policy permits it.

**Successful authentication at the IdP does not grant permission to access every API.** The IdP provides identity proof; the Authorization Server issues tokens within the grant scope; the Resource Server enforces permissions on the actual request.

## 6. Scope, Audience, and Identity When Multiple Applications Share an IdP

SSO delivers convenient login, yet each API must maintain its own permission boundaries.

Suppose an employee accesses three applications sharing the same IdP:

| Application | Expected Audience | Example Scope | What Can It Do? |
|---|---|---|---|
| Sales App | `orders-api` | `orders:read` | Read permitted orders |
| Inventory App | `inventory-api` | `stock:read` | View permitted inventory |
| Payments App | `payment-api` | `payments:create` | Create payments when business policy allows |

An access token with `aud=orders-api` and `scope=orders:read` is **invalid for** `payment-api`. The payment API must not bypass audience checks just because it sees the same user logged in at the IdP.

Some IdPs emit enterprise group or role information. That information helps construct policies but requires semantic verification:

- **Scope** describes permissions granted to a client for an API, not all permissions of the user across the organization.
- **Audience** restricts which Resource Server can use the token.
- **Role/Group** is an identity or application attribute; it is meaningful only when the data source, update timing, and mapping policy are defined.
- **Subject (`sub`)** identifies the principal within the issuer's namespace; when federating multiple IdPs, identify by the pair **(issuer, subject)** rather than relying solely on email.
- **Tenant/Organization** must be checked when accessing multi-tenant data; a valid scope still does not allow cross-tenant access.

If an application wants a new permission, such as `payments:create`, it must go through an authorization process permitted by the Authorization Server. One cannot simply add scopes to an introspection request or alter client-side claims to escalate privileges.

## 7. IdP and the Account, Session, and Token Lifecycle

In operations, at least **three states** must be distinguished:

1. **Account at the IdP:** active, locked, requiring MFA, or deleted.
2. **Login session at the IdP:** still valid for SSO or logged out/expired.
3. **Authorization grant and token:** whether the client still holds valid permissions; whether the access token/refresh token has been revoked or expired.

These three states are often related but **do not change simultaneously by default**. For instance, a user logging out of app A does not necessarily end SSO at the IdP, and locking an account at the IdP does not automatically revoke every issued access token unless the AS has a state synchronization mechanism.

### 7.1. Revocation Models

- **Application logout:** the client deletes local sessions and stored tokens; if policy requires, calls the revocation endpoint to revoke refresh tokens and related access tokens.
- **SSO logout:** terminates the session at the IdP, potentially using OIDC logout mechanisms when supported; application sessions and tokens must have their own handling policies.
- **Account lock:** the IdP rejects new logins; the AS should determine whether active grants and tokens must be revoked or invalidated upon introspection.
- **Grant revocation:** prevents continued use of granted permissions; this can lead to rejecting refresh tokens or access tokens depending on design.

RFC 7009 defines the token revocation endpoint. Revoking a **refresh token** primarily prevents issuing new access tokens; existing access tokens are not always invalidated immediately without an associated revocation policy.

### 7.2. Revocation Latency Due to Caching

Suppose:

```text
10:00:00  IdP khóa tài khoản nhân viên.
10:00:01  Authorization Server đánh dấu opaque access token bị vô hiệu.
10:00:02  Orders API còn cache introspection active=true, TTL 20 giây.
10:00:20  Cache cũ hết hạn; API introspect lại và nhận active=false.
```

If the API already cached the state before revocation, it **can continue accepting the token during the cache window**. Therefore, a goal like “user lockout takes effect within at most 5 seconds” must be translated into concrete configurations and requirements for **IdP → AS state sync**, **cache TTL**, invalidation mechanisms, and actual access paths.

For highly sensitive APIs, short cache TTLs, proactive cache eviction, or transaction-time status checks can be used. Actual revocation time must be measured across multiple instances instead of relying solely on a single machine's configuration.

## 8. IdP with OAuth Opaque Tokens: Security Requirements

### 8.1. Protecting IdP Accounts and Sessions

The IdP is a high-value attack target. An account compromise here can lead to access across many applications. Therefore, it is necessary to:

- Prefer phishing-resistant authentication such as passkeys/WebAuthn when appropriate; enforce MFA for situations requiring it.
- Rate-limit password attempts, detect anomalous logins, and control account recovery.
- Protect session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags, preventing CSRF and session fixation per web security models.
- Require re-authentication or elevated authentication (`step-up authentication`) for high-risk operations, if product policy requires.
- Monitor changes to authentication methods, password resets, device registrations, and critical permission changes.

### 8.2. Protecting OAuth/OIDC Flows

- Clients must register exact `redirect_uri` values, validate `state`, implement PKCE S256, and validate ID tokens per OIDC when using OIDC.
- The token endpoint requires confidential client authentication using a supported method; public clients cannot keep a `client_secret` packaged inside the app secure.
- The Authorization Server does not issue scopes/audiences exceeding the grant or client policy; re-evaluate session state and consent when needed.
- Access tokens and refresh tokens must not appear in URLs, logs, or analytics systems; protect transport channels with TLS.
- When issuing bearer tokens, defend against theft and replay; **sender-constrained tokens** such as mTLS-bound tokens or DPoP can be used if architecture and providers support them.

### 8.3. Protecting the Introspection Endpoint

The introspection endpoint is not a public API for anyone to query token status:

1. Only authorized Resource Servers or clients may call it, with appropriate authentication and authorization.
2. Enforce TLS, rate limits, anomalous access monitoring, and protection of caller credentials.
3. Minimize returned metadata by caller and policy: an API does not need every sensitive user attribute.
4. Do not return detailed information that lets attackers use introspection as a token enumeration tool.
5. Do not log raw tokens; safe identifiers or fingerprints/HMACs can be recorded for event correlation.

With opaque tokens, the Authorization Server typically stores token state on the server. Tokens must be generated using a cryptographic randomness source with sufficiently high entropy; a **hash/HMAC of the token** can be stored instead of the raw string when designing the lookup store. Do not create tokens from sequential IDs or predictable user information.

## 9. Federation, Multi-Tenant, and Multiple IdPs

A B2B application may support logins from many customers' IdPs. In that case, the complexity is no longer just password authentication, but **identity mapping and determining trusted issuers**.

For example, two enterprises both have a user with email `admin@example.test` in test data. If the system uses email alone as the primary key, it can mistakenly link users across organizations. A more stable identifier is:

```text
internal_principal = map(tenant_id, external_issuer, external_subject)
```

When an external IdP sends an OIDC ID token or SAML assertion, the federation layer must verify the proof per protocol: signature, issuer, audience/recipient, expiration, nonce, or replay conditions when applicable, then map the subject and tenant. **Do not grab an arbitrary JWT string from the browser and trust the `sub` inside it.**

Two commonly used models:

- **One internal Authorization Server:** accepts verified proof from multiple enterprise IdPs and issues opaque access tokens with an internal issuer. Resource Servers only introspect tokens from this issuer. This approach simplifies policies and permission mapping across applications.
- **Multiple trusted Authorization Servers:** each issuer issues tokens for specific APIs. Resource Servers must configure an issuer allowlist and appropriate verification **per issuer**, preventing token confusion across organizations, audiences, and clients.

Do not infer the introspection endpoint solely from untrusted data in a token. Opaque tokens usually do not expose an issuer; the issuing source must be determined via **route/tenant/client configuration or a trusted broker layer**, rather than sequentially trying every IdP with an unauthenticated bearer token.

When using multiple IdPs, consider **deprovisioning sync**, name/email changes, federated logout, enterprise group permissions, federation key rotation, and external IdP unavailability.

## 10. Fault Tolerance: IdP or Authorization Server Outages

A centralized IdP/AS reduces identity management effort but also concentrates operational risk. One must know at which step the system fails, because **login**, **token issuance**, **token refresh**, and **introspection** are distinct processing paths.

| Incident | Consequence | Safe Handling |
|---|---|---|
| IdP login page unavailable | New users cannot authenticate or complete SSO | Report disruption; do not bypass login/MFA |
| Token endpoint encounters errors | Client cannot exchange codes or refresh tokens | Bounded retries, backoff; do not self-create tokens or extend `exp` |
| Introspection times out, no valid cache | API cannot verify the opaque token | **Fail closed**, may return `503` per API contract |
| Introspection returns `active: false` | Token is invalid | Reject access token, typically `401 Unauthorized` |
| Introspection returns `active: true` but lacks scope | Token lacks sufficient permissions | Reject operation, typically `403 Forbidden` |
| Introspection response fails authentication | API lacks authority to query token state | Handle caller/config error; do not treat user token as automatically invalid |
| External IdP goes down while internal AS stays up | New logins or re-authentication may be disrupted | Evaluate policy for using already-authenticated sessions/grants; do not trust unverified assertions |
| Account-lock sync channel is delayed | Old tokens may still remain active | Monitor sync lag, revoke, and set appropriate TTL bounds |

### 10.1. Introspection Cache Is a Performance Tool, Not an Eternal Source of Truth

If an API caches `active: true` results, cache duration should be based on revocation requirements and not exceed the token's remaining lifetime:

```text
ttl_cache = min(ttl_chinh_sach, max(0, exp - now))
```

This is an illustrative formula when `exp` is present. If `exp` is absent, the Resource Server needs an independent, sufficiently tight TTL cap rather than assuming “valid forever.” The cache should distinguish **active results**, **inactive results**, and **unverifiable errors**; timeouts/`5xx` are not `active: false` and must not be turned into negative cache entries that misrepresent token state.

The cache key should factor in the token and trusted verification context such as issuer/audience/Resource Server; avoid writing raw tokens into logs or uncontrolled shared caches. Multiple instances require consistent design and measurement of revocation impact.

### 10.2. Increasing Availability at the Right Layer

Common measures include:

- Running multiple instances for critical IdP and AS functions, with health checks and load balancing.
- Using state/session/token stores with backup and recovery mechanisms, controlling revocation consistency.
- Separating load limits for login, token endpoint, and introspection so a large refresh wave does not affect the entire system.
- Setting reasonable timeouts, bounded retries, rate limits, and circuit breakers; ensuring logs/metrics do not leak credentials.
- Designing rotation workflows for ID token/JWT signing keys, TLS certificates, and introspection credentials without excessive service interruption.

**Fail closed** may render part of an API temporarily unavailable when introspection fails. That choice must be explicitly reflected in service objectives and contingency plans, rather than silently allowing unverified tokens.

## 11. Practical Scenario: Locking an Employee in a Multi-API System

Suppose an enterprise uses the `Corporate Identity` IdP. An employee logs into the `Operations Portal` application and receives an opaque access token for `Orders API`, scope `orders:read`, audience `orders-api`. That same user has not been granted `payments:create` for `Payments API`.

| Situation | Responsible Component | Expected Result |
|---|---|---|
| Employee logs in with MFA | IdP | Verifies identity, creates session per policy |
| Portal requests access token | Authorization Server | Issues opaque token for `orders-api` with `orders:read` per grant |
| Portal calls `GET /orders` | Orders API | Introspects token, checks `active`, `aud`, `scope`, and data permissions |
| Portal uses same token to call `POST /payments` | Payments API | Rejects due to mismatched audience/scope |
| Administrator locks account | IdP and state sync mechanism to AS | Blocks new logins, applies grant termination/revocation rules |
| Portal continues sending old token | Orders API and Authorization Server | Rejects once revocation status is reflected; subject to cache TTL |
| Introspection cannot reach AS | Orders API | Uses unexpired cache if allowed; otherwise denies safely |

From a design perspective, **the IdP decides whether the employee is still authenticated**; **the Authorization Server decides whether the token is still valid and the grant still accepted**; **Orders API decides whether that token may read the requested order**. A secure system must connect all three policy layers without conflating their responsibilities.

## 12. Checklist for Deploying an Identity Provider for Opaque Token Systems

### Identity and Federation

1. Define trusted IdPs/OPs, clear issuers, identity sources, and the mapping mechanism from `(issuer, subject)` to internal accounts/tenants.
2. Protect login with MFA policies, session controls, risk detection, and account recovery workflows; apply least privilege to IdP administration.
3. Define how account locking, SSO logout, user deletion, and group changes affect grants, refresh tokens, and access tokens.

### OAuth 2.0 and Access Control

4. Separate the roles of IdP, Authorization Server, Client, and Resource Server, even when they run within a single product.
5. Use Authorization Code + PKCE for user-facing clients when appropriate; verify `state`, `redirect_uri`, and ID tokens per OIDC.
6. Issue unpredictable, time-limited opaque access tokens; define scope, audience, and issuer source for each Resource Server.
7. Protect the token endpoint, introspection endpoint, and revocation endpoint with TLS, caller authentication when required, authorization, and rate limiting.
8. Resource Servers must check `active`, audience, scope, expiration, and resource permissions, never accepting a token merely because the user completed SSO.

### Operations, Revocation, and Observability

9. Define revocation effectiveness targets, including IdP → AS synchronization, introspection cache TTL, and multiple instances.
10. Design timeouts, retries, and fail-closed behavior for AS outages; do not treat introspection errors as inactive tokens, and do not continue granting access without valid evidence.
11. Monitor failed logins, token issuance/revocation, introspection errors, cache hit/miss, revocation latency, tenant mapping errors, and identity change events.
12. Avoid writing raw tokens/credentials to logs, minimize personal data in introspection, and apply appropriate data retention, access, and deletion policies.

## 13. Common Misconceptions

**“Identity Provider and Authorization Server are always one and the same.”** False. One product can handle both, but authenticating identity and issuing permissions/tokens are distinct responsibilities; in federation they are often handled by separate systems.

**“Logging in successfully through the IdP means permission to call every API.”** False. Resource Servers must check audience, scope, resource permissions, and access token status.

**“An ID token has `sub`, so it can be used instead of an opaque access token.”** False. ID tokens serve authentication for the OIDC client; access tokens are the credentials to call Resource Servers. Do not misuse tokens across purposes.

**“Locking a user at the IdP invalidates all access tokens immediately.”** Not by default. A mechanism to update state at the Authorization Server and handle introspection caching is required. Already issued tokens may remain effective for a window of time.

**“Opaque tokens don't need verification, only a validly shaped string.”** False. APIs must verify status and metadata from a trusted source. An opaque token does not self-carry proof of access rights that an API can infer by decoding.

**“When introspection fails, return `active: true` so the system isn't disrupted.”** False. That grants access for an unverified credential. **Unexpired** positive cache may be used if policy permits; without valid evidence, fail closed.

**“Two IdPs with the same email definitely mean the same person.”** False. Issuer, subject, tenant, and a trustworthy account-linking workflow must be considered.

## 14. Conclusion

An **Identity Provider** is the platform for managing and authenticating identities, commonly paired with an **Authorization Server** to support federated login, SSO, and token issuance in OAuth 2.0/OIDC systems. In an architecture using **opaque access tokens**, the Authorization Server holds state and provides introspection; the **Resource Server** uses that data to verify tokens, check audience/scope, and enforce business permissions.

Proper design must connect **account lifecycle**, **IdP sessions**, **authorization grants**, **tokens**, **introspection caches**, and **API policies**. When responsibility boundaries are clear, the system can deliver both a unified login experience and resource-scoped access limits while maintaining revocation and fault tolerance per security requirements.

**Reference standards:** RFC 6749 (OAuth 2.0), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7636 (PKCE), RFC 7662 (Token Introspection), RFC 8414 (Authorization Server Metadata), RFC 8707 (Resource Indicators), RFC 9068 (JWT Access Token Profile), RFC 9700 (OAuth 2.0 Security Best Current Practice), OpenID Connect Core, and OpenID Connect Discovery.
