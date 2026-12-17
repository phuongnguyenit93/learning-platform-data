# Distinguishing Protocol Completion from Application Session Creation

In the Authorization Code Flow, having the Authorization Server successfully exchange an authorization code and return tokens only completes one step of the OAuth 2.0 protocol. The application must still process and verify the result according to its intended purpose before treating the user as signed into that application. With OpenID Connect (OIDC), the client must verify the ID token and related authentication conditions; only then should the application decide to create a local session. **Completing the code/token exchange does not automatically create an application session.**

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 used for authorization from OIDC used for authentication, and covers authorization codes, PKCE, scope, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses for web, mobile, and service applications. The content is presented at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## 1. Two Distinct Completion Milestones

When a user signs in via OIDC, at least two milestones can be observed:

1. **OAuth/OIDC transaction completes at the protocol layer:** the client receives the authorization code, validates the response, sends the code with `code_verifier` to the token endpoint, and receives the token response. With OIDC, the client must also verify the ID token per the specification before accepting the authentication outcome.
2. **Application session is created:** once the authentication outcome is accepted, the application maps the identity to an internal account per policy, generates a new session identifier, and establishes session state for subsequent requests.

These two milestones are related but not identical. The Authorization Server does not automatically mint a session cookie for your application. Nor does the token endpoint know which session attributes your application needs to store, how long the local session should last, or whether the user is permitted to enter a specific business area.

With pure OAuth 2.0, a client can receive an access token to call APIs without any standardized assertion about end-user identity. Never treat a successful code exchange as proof that the user has logged into the application. When user authentication via an identity provider is needed, use OIDC and verify the ID token. If an application uses OAuth solely to link an external API, it can create a connection/delegation record for an already-authenticated account via its own mechanism, but must never infer login identity from an access token alone.

## 2. Participating Parties and Created States

| Component | Responsibility | Related State or Data |
|---|---|---|
| User | Signs in at the identity provider and approves permissions when needed | Authentication state and consent decision. |
| OpenID Provider / Authorization Server | Authenticates the user per policy, handles authorization requests, issues codes and tokens | Login session at the provider; authorization code; token response. |
| OIDC client / application | Initiates transaction, validates callback, exchanges code, verifies ID token, and creates application session | `state`, PKCE verifier, nonce, verified identity, application session. |
| Resource Server | Receives access tokens and enforces API access permissions | Token validation state, scopes/permissions, and resource access decisions. |
| Application session store | Stores session state managed by the application | Session ID, subject, creation time, expiration, and necessary session attributes. |

In many systems, the OpenID Provider and Authorization Server are operated by the same platform. Even so, the login session at the provider and the application session remain two separate states. Access tokens and refresh tokens also have their own lifecycles and are not alternate names for session cookies.

## 3. Authorization Code Flow with OIDC and PKCE

A typical OIDC login flow includes these steps:

1. The user chooses to sign in. The client generates random `state`; when using OIDC, the client generates `nonce` as required by the profile; the client generates `code_verifier` and computes `code_challenge` for PKCE, typically using `S256`.
2. The client redirects the browser or system user-agent to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, scope containing `openid`, `state`, PKCE challenge, and `nonce` if used.
3. The OpenID Provider authenticates the user. If policy requires, the user reviews and approves consent. The provider returns the browser to the redirect URI with an authorization code and `state`.
4. The client checks that `state` matches the pending transaction, verifies the response came from the expected issuer/authorization server, and handles any errors.
5. The client sends the authorization code to the token endpoint along with `code_verifier`, redirect URI, and client authentication credentials if confidential.
6. The Authorization Server verifies the code is valid, unused, belongs to the matching client and redirect URI, and validates PKCE. If valid, the server returns the token response, potentially containing an ID token, access token, and refresh token.
7. The OIDC client verifies the ID token: signature, issuer, audience, expiration, and nonce, along with any other OIDC-required conditions.
8. After authentication succeeds, the application determines the corresponding internal account, creates a new application session, and sends a cookie or sets session state appropriate for the platform.
9. When API calls are needed, the client sends an access token with the right audience/resource to the Resource Server. The API verifies the token and permissions independently of the application session.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser / user-agent
    participant C as OIDC Application
    participant OP as OpenID Provider / AS
    participant S as Application Session Store
    participant API as Resource Server
    U->>C: Choose sign in
    C->>C: Generate state, nonce, and PKCE
    C->>B: Open authorization endpoint
    B->>OP: Authorization request
    OP->>U: Authenticate and consent if needed
    OP-->>B: Redirect with code and state
    B-->>C: Callback
    C->>C: Check state and response
    C->>OP: Exchange code + code_verifier
    OP-->>C: ID token + access token (+ refresh token)
    C->>C: Verify ID token
    C->>S: Create new application session
    S-->>C: Session ID
    C-->>B: Set session cookie/state
    C->>API: Call API with access token when needed
    API->>API: Verify token and permissions
    API-->>C: API result
```

The diagram highlights the ordering: callback and code exchange are not the point where the session is created; the application creates a session only after accepting the OIDC outcome. If implementing pure OAuth 2.0 without OIDC, the ID token verification step does not exist, and the client must never treat the access token as proof of sign-in.

## 4. When Is the Protocol Considered Complete?

### On the OAuth 2.0 Side

At the OAuth layer, a successful token endpoint response means the authorization code was exchanged for tokens under the grant. The client must validate the protocol response and handle tokens securely. However, OAuth 2.0 does not define a standardized user authentication result. An access token is an authorization credential for resources, not a login assertion for the client application.

### On the OpenID Connect Side

With OIDC, the client must not treat an HTTP success from the token endpoint as sufficient. It must verify the ID token per OIDC Core. Standard checks include:

- Valid ID token signature using trusted keys bound to the configured issuer.
- `iss` exactly matches the expected issuer.
- `aud` includes the OIDC client's `client_id`; handle `azp` per rules when needed.
- `exp` has not passed, and timing claims such as `iat` are reasonable per policy.
- `nonce` matches the value stored by the client for the transaction if a nonce was sent in the request.
- Additional conditions such as `auth_time` when the request used `max_age`, or `acr`/authentication method requirements per policy.

Only when all mandatory checks pass should the client accept the authentication outcome and proceed to session creation. If the ID token is invalid, never create a session hoping the API will catch the issue later.

## 5. Creating an Application Session After Verification

An application session is state managed by the application to recognize subsequent requests belonging to the same usage session. For web applications with a backend, a common pattern is creating a server-side session record and sending the browser a session cookie containing an unpredictable identifier.

A secure session creation workflow may include:

1. Complete OIDC verification and extract the principal identifier from the `(iss, sub)` pair.
2. Look up the linked internal account or apply new-account provisioning policy. Never use email as a sole linking key without secure verification and account-linking rules.
3. Verify the internal account is active and permitted to sign in; authentication at the IdP does not automatically override application account locks, tenant rules, or access restrictions.
4. Invalidate or replace any pre-authentication session ID to prevent session fixation; generate a fresh session ID with strong entropy.
5. Store minimal required state, such as subject, issuer, authentication time, session creation time, expiration, assurance level if needed, and logout metadata.
6. Set the cookie or platform-appropriate session state. Never put access tokens, refresh tokens, or ID tokens into URLs.
7. Enforce idle and absolute timeouts, rotate the session ID upon privilege changes, and log session events without logging secrets.

The application may store access/refresh tokens server-side to call APIs on behalf of the user. The session cookie then merely references the server-side session; there is no need to send OAuth tokens to the browser on every request. This is the Backend-for-Frontend (BFF) pattern commonly used for backend web apps, though exact architecture should follow the system's threat model.

### Session Cookie Attributes for Web

A session cookie typically needs these attributes:

| Attribute | Purpose |
|---|---|
| `Secure` | Sends the cookie only over HTTPS. |
| `HttpOnly` | Prevents browser JavaScript from reading the cookie directly. |
| `SameSite` | Reduces risk of cookies being sent automatically in certain cross-site contexts; choosing `Lax`, `Strict`, or `None` must align with navigation and callback flows. |
| `Path` | Restricts the URL path to which the cookie is sent. |
| `Domain` | Unless subdomain sharing is needed, avoid setting a broad Domain to limit cookie scope. |
| `Max-Age` / `Expires` | Sets browser-side cookie lifetime; must align with server-side session policy. |

An `HttpOnly` cookie does not by itself prevent CSRF. If the browser automatically sends cookies on cross-site requests, the application still needs appropriate CSRF defenses such as SameSite, anti-CSRF tokens, Origin/Referer checks, and safe state-changing request design.

## 6. IdP Login Session, Application Session, and API Tokens

An OAuth/OIDC system often maintains multiple concurrent states:

| State | Managed By | Used For What? | When Does It End? |
|---|---|---|---|
| IdP / OpenID Provider session | Identity provider | Maintains the user's logged-in state at the provider, potentially enabling SSO. | User signs out at IdP, session expires, admin revokes it, or IdP policy terminates it. |
| Application session (RP session) | Relying party application | Identifies the user across requests within the application. | User logs out, timeout, account locked, or app revokes the session. |
| Access token | Authorization Server; used by client and Resource Server | Grants permission to call APIs within a specific lifetime and scope. | Expires, gets revoked, or Resource Server no longer accepts it. |
| Refresh token | Issued by Authorization Server; protected by client | Requests new access tokens under the granted authorization. | Expires, gets revoked, replaced via rotation, or grant/client is disabled. |
| ID token | Issued by OpenID Provider; verified by client | Conveys the authentication result at issuance time. | `exp` claim expires; token is not a session cookie extending app sessions. |

A user can sign out of an application yet remain signed in at the IdP. Upon returning and clicking sign in, the IdP may perform SSO without prompting for a password, depending on policy. Conversely, an application session can expire while the IdP session persists. Access tokens may also remain valid after local logout if unexpired and the Resource Server does not check real-time revocation status.

Lifetimes should not be mechanically synchronized across all layers. Application sessions typically have their own idle and absolute timeouts; access tokens have lifetimes governed by the Authorization Server; refresh tokens have separate lifecycles and rotation policies. The application must define whether backend tokens are deleted, revoked, or retained according to policy and integration needs when the local session expires.

## 7. Application Sessions Do Not Replace API Authorization Checks

A request carrying a valid session cookie proves the browser is continuing an application session. It does not prove that an API access token remains valid or holds permission for the target resource.

When the backend calls an API on a user's behalf, it must select an appropriate access token and the Resource Server must independently verify the token: signature or status, issuer, audience/resource, expiration, scopes/permissions, and resource-level authorization. An application session may be revoked before an access token expires; the backend must check session validity before sensitive operations and avoid using tokens tied to an invalidated session.

Likewise, holding an access token does not mean a user has an interactive login session in the application UI. A service-to-service client can hold an app-only access token without any interactive user or application session.

## 8. Differences by Application Type

### Web with Backend

The backend typically holds OIDC transaction state, exchanges the code at the token endpoint, verifies the ID token, and creates a server-side session. The browser receives a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags. If the backend stores tokens to call APIs, tokens are kept in server-side secure storage linked to the corresponding session/user.

### Browser-Only Applications

Browser applications are typically public clients and cannot protect a fixed client secret. They use Authorization Code + PKCE. Session state and tokens must be designed with XSS, CSRF, and JavaScript accessibility risks in mind. Avoid storing long-lived refresh tokens where untrusted JavaScript can read them; consider a BFF to keep tokens server-side when architecture permits.

### Native Mobile Applications

Mobile apps should use the system user-agent for Authorization Code + PKCE, validate callbacks, and verify ID tokens. Application session state is managed in-process and may use OS secure storage for credentials that must persist across launches. Never embed client secrets in installation packages. On logout, clear local session data and handle refresh/access tokens per policy.

### Services and Workloads

Machine-to-machine services typically use Client Credentials or workload identity. They may obtain app-only access tokens with no ID token or user session. If a service must act on behalf of a user, use a supported delegation or token exchange mechanism; never fabricate a fake application session for a user.

## 9. Logout and Session Termination

Logout is a process that can involve multiple independent operations:

1. **Local logout:** the application destroys the session record, clears session cookies or local state, invalidates CSRF tokens, and deletes related temporary data.
2. **Token revocation:** if required by policy, the client sends the refresh token or applicable token to the revocation endpoint per RFC 7009. Revoking access tokens depends on Authorization Server support.
3. **Logout at the IdP:** the application can redirect the user to the end-session endpoint per OIDC RP-Initiated Logout when supported by the provider. Use required parameters and validate redirect URIs per specification, avoiding arbitrary redirects.
4. **Notifying other sessions:** if OIDC Front-Channel Logout or Back-Channel Logout is deployed, RPs can receive signals to terminate corresponding sessions per specification and configuration.

Not every local logout must sign the user out of the IdP. For example, a user may wish to exit the current application while keeping SSO active for other apps. Products must decide this behavior explicitly and explain it clearly when necessary.

For self-contained JWT access tokens, revoking at the Authorization Server does not guarantee every Resource Server immediately knows the token was revoked if they only verify signatures and claims locally. Mitigations for the exposure window include short token lifetimes, introspection or shared revocation state, and appropriate token-binding mechanisms. Never claim logout immediately invalidates every access token unless the architecture actually guarantees it.

## 10. Error Handling Before Session Creation

Never create an application session if any mandatory check fails.

| Scenario | Correct Handling |
|---|---|
| `state` mismatches or callback is not tied to a pending transaction | Reject callback, do not exchange code, log a security event. |
| Authorization code expired or already used | Do not attempt reuse; initiate a new transaction if the user continues. |
| PKCE verifier mismatch | Token endpoint rejects; do not create session. |
| Token endpoint returns error or invalid response | Do not create session; handle error per protocol without logging tokens. |
| Invalid ID token signature | Reject authentication outcome; do not create session. |
| `iss` mismatches trusted issuer | Reject; investigate configuration error or issuer mix-up. |
| `aud` does not include client ID | Reject ID token. |
| `nonce` mismatches when requested | Reject ID token and authentication transaction. |
| Expired ID token or invalid time claims | Reject; never create a session from that token. |
| Internal account is locked or disallowed | Do not create application session even though IdP authenticated successfully. |
| Unable to persist session or issue secure cookie | Do not report successful login; handle error and ask to retry when appropriate. |

Callbacks must be handled in ways that avoid exposing codes in logs, analytics, or landing pages. After processing the callback, the application should redirect to a clean internal URL free of authorization codes or sensitive parameters.

## 11. Risks of Confusing the Two Milestones

- **Creating a session before verifying the ID token:** attackers can exploit forged tokens or invalid responses to hijack application sessions.
- **Using an access token as proof of login:** OAuth does not standardize user identity inside access tokens; this risks accepting the wrong subject or an app-only token.
- **Failing to rotate the session ID after authentication:** can lead to session fixation if an attacker knows or forces a pre-login session ID on the victim.
- **Equating the IdP session with the application session:** logout or timeout in one place does not automatically terminate the other.
- **Equating a session cookie with an access token:** cookies maintain the app session while access tokens grant API access; they have different audiences, storage locations, and lifecycles.
- **Retaining tokens after logout without policy:** the backend may keep calling APIs using tokens tied to a destroyed session.
- **Using email as the sole linking identifier:** emails can change or be reassigned; prefer the `(iss, sub)` pair and explicit account-linking procedures.
- **Assuming revocation is always instantaneous:** self-contained JWTs may continue being accepted until expiration if Resource Servers do not check status.

## 12. Session and Protocol Testing Matrix

| Test Case | Expected Outcome |
|---|---|
| Code exchange succeeds, ID token valid, account allowed | App generates a new session ID and establishes session. |
| Code exchange succeeds but ID token has invalid signature | No session created. |
| Valid ID token but wrong `aud` | No session created. |
| Valid ID token but wrong nonce | No session created. |
| OAuth-only access token received without OIDC | Do not infer user identity or create a login session from that token. |
| IdP session active but application session expired | App requires re-login; IdP may SSO per policy. |
| Application session logged out while access token still valid | App session destroyed; backend stops using tokens from the destroyed session per policy. |
| Refresh token revoked | Stop reusing refresh token; handle new authentication/authorization requirement. |
| Pre-login session ID resubmitted after authentication | Session ID must be rotated; old ID is unusable. |
| Cookie missing `Secure` or `HttpOnly` in required environment | Configuration test fails. |
| CSRF request using session cookie | Blocked by appropriate anti-CSRF defenses. |
| User logs out of application | Local session destroyed; IdP logout and token revocation behave per documented policy. |

## 13. Key Takeaways

Exchanging an authorization code for tokens completes the exchange at the OAuth layer. With OIDC, the client must also verify the ID token's issuer, signature, audience, expiration, nonce, and related conditions before accepting the login outcome. Only then does the application map `(iss, sub)` to an internal account, enforce policies, and generate a new session ID for the local session. The IdP session, application session, ID token, access token, and refresh token are distinct states with separate purposes and lifecycles. Local logout does not automatically terminate the IdP session or immediately invalidate all access tokens. When designing web, mobile, and service applications, preserve the boundary between protocol authentication, application sessions, and API access permissions; establish a session only after authentication results are fully verified.

## Standards References

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Authorization Code Grant and token endpoint.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- OpenID Connect Core 1.0 — Authentication, ID Token Validation, and Session Management.
- OpenID Connect RP-Initiated Logout 1.0 — procedure for requesting logout at the OpenID Provider.
- OpenID Connect Front-Channel Logout 1.0 and Back-Channel Logout 1.0 — coordinating session termination across relying parties.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
