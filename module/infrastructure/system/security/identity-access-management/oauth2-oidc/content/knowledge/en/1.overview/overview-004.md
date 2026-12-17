# How Federated Login, SSO, and API Access Differ

In Identity and Access Management (IAM), the three concepts of **federated login**, **Single Sign-On (SSO)**, and **API access** often appear together. They are related, yet they answer different questions:

- Federated login answers: *How can an application trust the authentication result issued by another identity provider?*
- SSO answers: *After a user signs in once, which other applications can they enter without having to re-enter credentials?*
- API access answers: *Which resources is an application or service allowed to call, and with what permissions?*

Distinguishing these three goals helps in choosing the right protocol, token type, and session management approach. Within the scope of OAuth 2.0 and OpenID Connect (OIDC), OAuth 2.0 provides the authorization mechanism; OIDC adds an identity authentication layer on top of OAuth 2.0. SSO is typically an experience built using a federated identity system and shared sign-in sessions, rather than SSO itself being a separate token protocol.

## 1. The Three Concepts and Their Relationships

### Federated Login

Federated login is the way an application relies on an **Identity Provider (IdP)** to authenticate users. The application needing sign-in is called the **Relying Party (RP)** or OIDC client. The IdP performs user verification, then sends a verifiable message so the RP knows the authenticated identity.

For example, a learning portal lets users sign in using their organizational account. The learning portal redirects the browser to the organization's IdP. The user authenticates at the IdP; the learning portal receives the OIDC result and creates its own sign-in session. The learning portal does not need to receive or store the organizational account's password.

Federated login establishes a trust relationship between the RP and the IdP. Both sides must agree on the issuer, endpoints, signing keys, client ID, redirect URI, and token validation rules. The fact that a user has an account at the IdP does not automatically mean they are granted access to every federated application; the RP must still apply its own account provisioning, role, and access policies.

### Single Sign-On (SSO)

SSO is an experience that allows users to access multiple applications within a trust domain after a single authentication, typically relying on an existing sign-in session at the IdP. When the user opens a second application, the application redirects the browser to the IdP. If the session at the IdP is still valid and policies allow it, the IdP can complete the request without requiring the user to re-enter their password.

SSO typically relies on the following components:

- A central IdP or authentication system capable of serving multiple applications.
- Federation relationships and trust configurations between the IdP and each application.
- An IdP sign-in session maintained in the corresponding browser or authentication environment.
- A protocol for exchanging authentication results, such as OIDC or SAML.

Therefore, **federated login is the mechanism for establishing and exchanging trust about identity; SSO is the sign-in experience created when multiple applications share an authentication system**. An application may support federated login yet the user still has to re-authenticate if the IdP session expires, policy requires stronger authentication, or the application requests a fresh sign-in.

SSO also does not mean a single session shared across all applications. Each application typically creates and manages its own local session after federated authentication succeeds. The IdP session and application sessions have separate lifetimes, cookies, and sign-out rules.

### API Access

API access is when a **client** is granted permission to call a **resource server** to read or modify resources. The client can be a web application, mobile application, background process, or another service. The resource server is the API protecting data or functionality.

OAuth 2.0 enables a client to obtain an **access token** from an Authorization Server (AS) and present that token to the resource server. The token represents the permissions granted to the client, within specific resource boundaries and lifetimes. The API must independently verify the token and decide whether the request is allowed to execute.

API access can occur on behalf of a user or between two services:

- **Delegated access:** the user participates in granting permissions; the client is only allowed to operate within what the user permitted and system policies allow.
- **Machine-to-machine access:** a service authenticates with the AS using the client's own identity, typically via the Client Credentials flow. There is no interactive user sign-in step in this flow.

OAuth 2.0 does not by itself confirm user identity for an application. If an application needs to know which user just signed in, it uses OIDC and verifies an **ID token**. If an application only needs to call an API, it uses an access token appropriate for the target API.

## 2. Quick Comparison

| Aspect | Federated login | SSO | API access |
|---|---|---|---|
| Goal | Trust authentication results from an IdP | Reduce how often users have to sign in | Grant a client permission to use API resources |
| Primary components | IdP and RP | IdP, multiple applications, and sign-in sessions | Client, AS, and resource server |
| Common protocols | OIDC or SAML | OIDC or SAML alongside session mechanisms | OAuth 2.0 |
| Key outcome | Proof of authenticated identity | Multi-application access experience | Access token with defined permissions and scope |
| Control question | Who authenticated the user? | Which session allows skipping re-login? | Which API can the client call and what can it do? |

These concepts can appear together in a single workflow. For instance, OIDC enables a learning portal to perform federated login and leverage an SSO session at the IdP; afterward, OAuth 2.0 issues an access token so the learning portal can call a profile API. A valid authentication result does not automatically grant API access, and a valid access token does not replace an ID token when an application needs to identify the signed-in user.

## 3. Roles of OAuth 2.0 and OpenID Connect

### OAuth 2.0: Authorization

OAuth 2.0 defines how a client receives limited access to protected resources. Core roles include:

- **Resource Owner:** typically the user who owns the data or has the authority to decide on granting permissions.
- **Client:** the application wanting to access resources.
- **Authorization Server:** authenticates the client, processes authorization requests, and issues tokens.
- **Resource Server:** the API that receives tokens and protects resources.

An OAuth request can specify a **scope** to describe the types of permissions the client requests, such as `profile.read` or `invoice.write`. Scopes are input to the authorization decision; having a scope in the request does not guarantee the AS will grant it. The AS may restrict permissions by user, client, resource, organizational policy, or user consent.

OAuth 2.0 does not mandate a single access token format. A token can be an opaque string understood only by the AS, or a structured token like a JSON Web Token (JWT). The resource server must know how to verify the token according to the AS's contract.

### OpenID Connect: Identity Authentication

OIDC is an identity layer built on OAuth 2.0. When a client requests the `openid` scope, the flow becomes an OIDC authentication request. After authentication, the AS issues an **ID token** so the client knows information about the authentication session and the signed-in subject.

An ID token is typically a JWT containing claims such as:

- `iss`: the issuer that issued the token.
- `sub`: subject identifier within the issuer's scope.
- `aud`: the client or intended recipients of the token.
- `exp`: time when the token expires.
- `iat`: time when the token was issued.
- `nonce`: value binding the token to the initial sign-in request if the client sent a nonce.
- `auth_time`, `acr`, or `amr` may provide information about the time and level/method of authentication, depending on configuration and provider.

`sub` is typically the user's stable identifier within the issuer's scope. Email or display name should not be assumed by default to be a unique identifier: emails can change, be reused, or be unverified. When linking accounts, applications should rely on the issuer and subject pair (`iss`, `sub`) according to their identity policy.

The ID token is for the OIDC client to confirm the sign-in result. **Do not send the ID token to an API as an access token.** APIs need an access token issued specifically for that resource server, with the appropriate audience and permissions.

## 4. Authorization Code and PKCE in Federated Login

For modern web and mobile applications, the **Authorization Code** flow combined with **Proof Key for Code Exchange (PKCE)** is a common choice for OIDC sign-in. This flow takes the user through the IdP's authentication page and returns only an authorization code via the redirect URI; the client exchanges the code for tokens at the token endpoint.

Overview of the process:

1. The client generates a random, unpredictable `code_verifier`, stores it temporarily in the sign-in transaction, and computes `code_challenge` using SHA-256 followed by Base64URL encoding (the `S256` method).
2. The client redirects the browser to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, scope including `openid`, `state`, `nonce`, and `code_challenge` along with `code_challenge_method=S256`.
3. The IdP authenticates the user, may require multi-factor authentication, checks policies, and asks for consent when needed.
4. The IdP redirects the browser back to the registered redirect URI, accompanied by the authorization code and the initial `state` value.
5. The client checks `state`, then sends the authorization code along with `code_verifier` to the token endpoint. For confidential clients, the client also authenticates using its registered method.
6. The AS verifies the code, redirect URI, client, and PKCE. If valid, the AS returns an ID token, an access token, and possibly a refresh token depending on permissions, client type, and policies.
7. The client verifies the ID token, creates an application session, and uses the access token to call APIs when needed.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as Application (Client)
    participant I as IdP / Authorization Server
    participant A as API (Resource Server)
    C->>C: Generate code_verifier and code_challenge
    C->>U: Redirect to authorization endpoint
    U->>I: OIDC + PKCE sign-in request
    I->>U: Authenticate and handle consent
    I->>U: Redirect back to app with authorization code
    U->>C: Return code and state
    C->>C: Verify state
    C->>I: Exchange code + code_verifier at token endpoint
    I->>C: ID token + access token (possibly refresh token)
    C->>C: Verify ID token, create application session
    C->>A: Call API with access token
    A->>A: Verify token and permissions
    A-->>C: Return API result
```

### What Does PKCE Protect?

PKCE binds the authorization code to the transaction initiated by the client. If an attacker intercepts the code on the redirect path without having the `code_verifier`, they cannot exchange that code for tokens. PKCE is especially important for public clients such as mobile apps and browser-based apps, as these clients cannot reliably keep a client secret confidential.

PKCE does not replace all other safeguards. Clients still need to:

- Use HTTPS and strictly registered redirect URIs; avoid broad wildcards or redirects to untrusted domains.
- Generate an unpredictable `state` and verify the returned value to bind the response to the initial request, reducing CSRF and login CSRF risks.
- Use `nonce` in OIDC and verify this claim in the ID token if sent.
- Accept authorization codes only once, within a short lifetime, and for the right client/redirect URI.
- Prefer `S256`; do not use the `plain` method when SHA-256 can be used.
- Do not write codes, verifiers, or tokens into logs, access analytics URLs, or monitoring tools.

`state`, `nonce`, and PKCE serve related but different purposes. `state` binds the response to the client's request; `nonce` binds the ID token to the OIDC authentication request; PKCE proves that the party exchanging the code holds the verifier of the initiated transaction.

## 5. Scopes, Access Tokens, and ID Tokens

### Scopes Express Requested Permissions

Scopes are strings defined by the AS and API system to describe permissions. For example:

```text
openid profile email
orders.read orders.create
```

In OIDC, `openid` activates the authentication request. `profile` and `email` request certain profile claim groups according to OIDC rules and provider policy. Scopes like `orders.read` are example permissions intended for an API; the actual meaning must be agreed upon by the AS and the API.

Scopes should follow the principle of least privilege: request only the permissions needed for the feature being executed. An application that only views orders should not ask for permission to edit or delete orders. APIs also need to check permissions on individual resources and actions; broad scopes should not be treated as proof that a user is allowed to view every record.

Scopes do not necessarily equate to application roles. An `admin` role might be an internal concept; a `users.read` scope is a permission granted to the client to call an API. A system can combine scopes, user attributes, tenant, resource ownership relationships, and business policies to make the final decision.

### Access Tokens Are for APIs

An access token is a credential the client sends to the resource server, typically via a header:

```http
Authorization: Bearer <access_token>
```

A token may contain or represent information such as issuer, subject, audience, scope, client, expiration, and token identifier. Not every access token is a JWT; clients should not decode tokens themselves and infer permissions unless the AS contract specifies so.

An access token has a defined audience. An API needs to reject tokens issued for another API or client, even if the token's signature is valid. Bearer tokens can be used by any party holding them, so keeping tokens secret and reducing theft risks is very important.

### ID Tokens Are for the Signing-In Client

An ID token tells the client which subject the IdP authenticated and in what context. The client verifies the token according to OIDC and then uses `iss` and `sub` to identify the linked account. Claims such as name or email should only be used with appropriate purpose and trust level.

| Criterion | ID token | Access token |
|---|---|---|
| Purpose | Confirm authentication result for the OIDC client | Grant resource server access permissions |
| Primary recipient | Client with the matching `client_id` | API/resource server with the matching audience |
| Question answered | Which user was authenticated? | Which resources is the client allowed to access? |
| Where used | Client verifies when completing sign-in | Client sends to the designated API |
| What not to do | Use as a bearer token to call APIs | Use instead of an ID token to prove sign-in to the client |

## 6. Token Verification and Decisions at the API

A token sent to an API does not mean the request is already permitted. The resource server needs to verify the validity of the token and then apply access control on resources.

For signed JWTs, the API needs to check at least:

1. **Signature:** use trusted keys fetched from the issuer's configuration or JWKS endpoint; support key rotation and accept only explicitly configured algorithms.
2. **Issuer (`iss`):** must match the authorization server the API trusts.
3. **Audience (`aud`):** must include the current API. Do not accept tokens intended for another application.
4. **Expiration:** check `exp`, and `nbf` if present; allow only small clock skew per policy.
5. **Token type and context:** distinguish access tokens from ID tokens, checking claims or headers according to the agreed token profile.
6. **Permissions:** check scopes or equivalent permissions, then continue checking permissions on specific objects, tenants, and actions.

Do not trust an algorithm solely because the token declares it. The API must have an algorithm allowlist, validate key configurations, and handle key rotation or revocation safely. If the AS issues opaque tokens, the API can use a protected introspection mechanism to ask the AS whether the token is still active and what attributes it has. Introspection requires considering latency, availability, and caching.

Verifying a signature only proves the token was issued by the party holding the corresponding key and has not been altered. It does not by itself prove that the current caller is a legitimate user, that the token has not been stolen, or that the user has permission for a specific record. The API still needs transport authentication, business authorization checks, rate limiting, and secure logging.

## 7. Sign-In Sessions, Consent, Refresh, and Revocation

### Distinguishing Sessions and Token Lifecycles

In a system with SSO and APIs, three types of state can exist simultaneously:

- **Session at the IdP:** indicates that the browser or authentication app has an active sign-in session with the identity provider.
- **Session at the application:** created by each RP after verifying the OIDC result; typically maintained using a session cookie or secure application storage mechanism.
- **API token lifecycle:** access tokens and refresh tokens issued by the AS for the client to access APIs.

These states are related but do not synchronize automatically. Signing out of an application may only clear the local session; it does not necessarily sign out of the IdP or revoke tokens across all APIs. Conversely, an expired IdP session does not necessarily immediately delete the session cookie an application has created. Designs must clearly define local sign-out, global sign-out, expiration, and re-authentication behaviors.

For web applications, session cookies should be configured with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes; rotate the session ID after sign-in or privilege elevation to avoid session fixation. Apply inactivity timeouts and absolute lifetimes, and protect sensitive actions with re-authentication when needed. For cookies sent automatically by the browser, appropriate CSRF defenses are still needed.

### Consent and Permission Limits

Consent is the user's agreement to the permissions requested by a client when policy requires asking permission. The consent page should state which application is requesting which permissions, express permissions in plain language, and avoid causing confusion. The AS may remember consent to avoid prompting again on subsequent visits, while allowing users to view or revoke permissions according to policy.

Consent does not replace API authorization checks. Organizations can apply governance policies, administrator permissions, or restrictions by data type even when the user has consented. Clients should request minimal scopes and only ask for additional permissions when there is an actual need.

### Refresh Tokens

Access tokens typically have a relatively short lifetime. When one expires, the client can use a refresh token to obtain a new access token without forcing the user to sign in again immediately. Refresh tokens are high-value because they can sustain access longer than access tokens; they must be protected more tightly and sent only to the AS's token endpoint.

Important measures include:

- Issue refresh tokens only when the client type and policy permit.
- Store refresh tokens in secure storage appropriate for the platform; avoid putting them in URLs or logs.
- For public clients, prefer **refresh token rotation**: on each use, the AS issues a new token and invalidates the old one.
- Detect reuse of old refresh tokens; this may trigger revoking the entire related token family and requiring re-authentication.
- Limit lifetimes, scope, client, and usage context; consider binding tokens to a client or device using appropriate mechanisms.

Web applications running completely in the browser should consider the Backend for Frontend (BFF) pattern. The BFF keeps tokens on the server side and the browser only keeps a protected session cookie. This approach reduces exposing tokens directly to JavaScript, though XSS, CSRF, and session controls must still be enforced.

### Token Revocation and Sign-Out

OAuth 2.0 Token Revocation allows a client to send a request to revoke a token to the AS. Systems can also revoke refresh tokens, terminate IdP sessions, clear application sessions, or disable compromised credentials.

There is an important limitation: if an API only verifies self-contained JWT signatures and does not query the AS again, already-issued tokens may continue to be accepted until they expire. Therefore, revoking a refresh token does not necessarily invalidate current access tokens immediately. To reduce the risk window, systems can use short-lived access tokens, introspection, or state-checking/denylist mechanisms for cases requiring rapid revocation. Each choice has trade-offs in latency, availability, and complexity.

SSO sign-out needs to be designed as a separate process. The application must clear its local session; if signing out of the IdP or other applications is required, the relevant logout mechanisms must be configured and notifications handled reliably. One should not promise that a “sign out” button has ended all sessions if the system only deletes a single application's cookie.

## 8. Common Risks and Defenses

| Risk | Consequence | Primary defense |
|---|---|---|
| Authorization code theft | Attackers attempt to exchange the code for tokens | Authorization Code + PKCE, HTTPS, short-lived and single-use codes |
| CSRF or login CSRF | Attaching the wrong sign-in session or forcing a user into an unintended account | Random `state`, response verification, secure cookies, and proper redirect controls |
| Insecure redirect URI | Codes or tokens redirected to unintended destinations | Exact URI registration, no broad wildcards, controlling redirect targets |
| Token exposure via logs, URLs, or browsers | Others use the token as a bearer credential | Do not log tokens, avoid URLs, limit storage locations, HTTPS, and short lifetimes |
| XSS | Malicious scripts can manipulate sessions or steal tokens accessible to JavaScript | Output encoding, CSP, reducing JavaScript access to tokens, consider BFF |
| Misusing ID token as access token | APIs accept the wrong credential type or use flawed verification design | Verify token type, issuer, and audience according to each role |
| Missing `iss`, `aud`, or expiration checks | Accepting tokens issued for another system or already expired | Verify all claims and signatures per trusted configuration |
| Stolen refresh token | Attackers maintain access after the access token expires | Secure storage, rotation, reuse detection, and revocation |
| Session fixation or overly long sessions | Attackers hijack or reuse sessions | Rotate session ID after sign-in, timeouts, revocation, and re-authentication |
| Overly broad scopes | Data leakage or operations exceeding requirements | Least privilege, clear consent, and per-resource authorization checks |

Cross-cutting principles:

- Use HTTPS across the entire path between client, IdP, AS, and API.
- Do not build custom authentication protocols or handle passwords directly when a trusted IdP can be used.
- Do not treat tokens as secrets that can be logged for debugging convenience; logs should only store sanitized transaction IDs or identifiers.
- Verify redirect URIs, issuer, audience, signatures, expiration, and transaction state at the responsible components.
- Protect signing keys, client configurations, and server secrets; rotate keys and secrets according to procedure.
- Limit token permissions and lifetimes; maintain procedures for when devices, accounts, or tokens are compromised.
- Do not rely on email or display name to automatically merge two accounts without an explicit verification process and linking policy.

## 9. Applying by Application Type

### Server-Side Web Applications

Web applications with a backend typically use Authorization Code + PKCE with OIDC. The backend holds the client secret if the client is registered as confidential, performs the code exchange, and verifies the ID token. After sign-in, the backend creates a local session using a secure cookie. When calling APIs, the backend can keep access tokens server-side or use an intermediary service to manage tokens.

If the browser calls APIs directly, token storage locations, XSS risks, CORS, and token refresh methods must be evaluated. The BFF pattern often helps keep access tokens on the server side and simplifies browser session controls.

### Single-Page Applications (SPAs)

An SPA is a public client because code running in the browser cannot keep a client secret. SPAs should use Authorization Code + PKCE and not embed long-lived secrets in JavaScript code. Strict redirect URI configuration, protecting tokens from malicious scripts, and considering BFF if architecture permits are necessary.

Storing tokens in `localStorage` allows tokens to be read by same-origin scripts if XSS occurs. `HttpOnly` cookies reduce JavaScript's ability to read cookies but require proper CSRF and session design. No storage location eliminates all risks; choices must be based on the application's threat model.

### Mobile Applications

Mobile applications typically use the system browser or system authentication session so users enter credentials at the IdP. Use Authorization Code + PKCE, a redirect URI under application control (e.g., verified app/universal links), and store refresh tokens in OS-provided secure storage. Do not embed a client secret in the installation package because users can extract it.

Avoid building custom sign-in screens mimicking the IdP page inside a WebView if doing so loses the protections and authentication experience of the system browser. Securely handle the return transition from browser to app, verifying `state`, PKCE, and relevant OIDC values.

### Background Services and Machine-to-Machine Communication

A service calling an API under its own identity typically uses Client Credentials. The AS authenticates the client and issues an access token with the right audience and scopes; there is no ID token because there is no user sign-in session in this flow. Client secrets, private keys, or certificates must be stored in a secrets management system and have a rotation procedure.

If a service needs to act on behalf of a user, an appropriate delegated authorization model for the system must be chosen, rather than simulating a user sign-in session using the service's credentials. For systems with high assurance requirements, binding tokens to clients with mTLS or DPoP can be considered when supported by both the AS and resource server.

## 10. Comprehensive Example: Learning Portal Using SSO and Calling APIs

Suppose an organization has a central IdP, a learning portal, and a course management API.

1. The user opens the learning portal. The portal redirects the browser to the IdP using OIDC Authorization Code + PKCE.
2. The IdP authenticates the user. If the browser already has a valid SSO session, the IdP may skip asking for the password again, depending on policy.
3. The portal receives the code, exchanges it for tokens, verifies the ID token, and links the account by issuer and subject.
4. The portal creates its own application session. The user can continue using the portal even though the IdP session and portal session have different lifetimes.
5. When the user opens the course list, the portal uses an access token with the API's audience and course-read scope to call the API.
6. The API verifies the signature or introspection, issuer, audience, expiration, and scopes; then checks whether the user is permitted to view courses belonging to the corresponding class or tenant.
7. When the access token expires, the client can use a refresh token if issued. If the user signs out, the portal deletes the local session and executes the configured logout/revocation steps.

In this example, SSO reduces the number of sign-ins; OIDC confirms identity at the portal; OAuth 2.0 grants API calling permissions; the API remains responsible for checking permissions on each resource. These four pieces are interconnected but do not replace one another.

## 11. How to Choose the Right Mechanism

- If the goal is **signing users in with an account from another organization or provider**, use OIDC with a trusted IdP; use plain OAuth 2.0 only when strictly authorization is needed.
- If the goal is **users signing in once to access multiple applications**, implement SSO by federating applications with an IdP and clearly designing lifetimes, authentication levels, and logout behaviors.
- If the goal is **calling APIs on behalf of a user**, use an access token issued via an appropriate flow, typically Authorization Code + PKCE for interactive applications.
- If the goal is **a service calling APIs under its own identity**, consider Client Credentials and grant minimal scopes.
- If an API needs to know user identity, design the API to accept an access token with the appropriate subject context; do not forward ID tokens to APIs as a substitute for the authorization step.

## 12. Standard References to Consult

- **OAuth 2.0 – RFC 6749:** authorization framework and roles, endpoints, grants.
- **Proof Key for Code Exchange – RFC 7636:** PKCE mechanism protecting authorization codes.
- **OAuth 2.0 Token Revocation – RFC 7009:** token revocation endpoint and behavior.
- **OpenID Connect Core 1.0:** authentication flow, ID tokens, claims, and token validation.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** modern security recommendations for OAuth systems.

When implementing, cross-reference the standard versions and configuration documentation of the provider being used. Details such as token types, custom claims, introspection methods, consent policies, and logout may differ across systems; applications and APIs must agree on a specific contract before going into operation.
