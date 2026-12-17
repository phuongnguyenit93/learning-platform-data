# Distinguishing identity proof, granted permissions, and application session

In a system using OAuth 2.0 and OpenID Connect (OIDC), three security questions often arise at the same time yet must be answered separately: **who is the user and have they authenticated with the identity provider; what is the application allowed to do; and is the application maintaining a login session?** Authentication proof, access permissions, and application sessions are related, but they have different purposes, places of use, and lifecycles.

OAuth 2.0 is an authorization framework: it enables a client to receive limited access to resources. OIDC adds an identity authentication layer on top of OAuth 2.0 and defines the ID token so the client knows the authentication result produced by the OpenID Provider (OP). In a typical architecture, the OP also serves as the authorization server; the API serves as the resource server; and the web or mobile app is the client, commonly called the Relying Party (RP) when using OIDC.

## Three concepts answering three different questions

| Concept | Question answered | Primary consumer | Example |
|---|---|---|---|
| Identity proof — ID token | Which principal did the OP authenticate for this client? | OIDC client/RP | ID token confirms subject `user-123` at the configured issuer |
| Granted permissions — access token and scope | Which APIs is the client permitted to call, and with what permissions? | Resource server/API | Access token allows reading calendar events within the granted scope |
| Application session | Is the application maintaining the user's logged-in state on this application? | The application/RP itself | Session cookie maps to an active login session on the backend |

A person may have authenticated successfully with the OP while the client does not yet have permission to call a specific API. The client may hold a valid application session while the access token has already expired. Conversely, a service access token may be valid even with no user logged into any interface. Therefore, one state cannot be inferred from another.

## ID token: authentication result intended for the client

An ID token is a token issued by the OP to an OIDC client, carrying claims about the authentication result and the authenticated subject. It tells the client which issuer performed the authentication, who the subject is in that issuer's identifier namespace, and which client the token was issued for. ID tokens are typically signed JWTs.

An ID token may contain standard claims such as:

- `iss`: the issuer that issued the token. The client must match this exactly against the issuer it trusts.
- `sub`: subject identifier issued by the issuer. This is the primary identifier for linking accounts within the issuer's scope; email or display name should not be assumed to be stable and unique identifiers.
- `aud`: audience, usually containing the client ID of the RP receiving the ID token.
- `exp`: expiration timestamp; the token is no longer valid after this time.
- `iat`: timestamp when the token was issued.
- `nonce`: value binding the authentication response to the original login request when the client sent a nonce. The client must verify this value per OIDC requirements.

Depending on requests and policies, the token may also include `auth_time`, `acr`, `amr`, `name`, `email`, or other claims. The presence of a claim does not automatically guarantee a strong level of authentication. For example, if the application requires recent authentication or multi-factor authentication, it must request and verify appropriate details per OP policy; that cannot be inferred solely from the existence of an ID token.

The client should only trust an ID token after verifying it per OIDC: verify the signature with the appropriate public key published via metadata/JWKS of a trusted issuer; verify `iss`, `aud`, expiration, and related conditions; verify `nonce` if sent; and apply `azp` rules when required by multi-audience cases. The client must also restrict accepted signing algorithms per secure configuration, never picking an arbitrary algorithm from the token.

The ID token is authentication proof intended for the client. It is not a credential for calling a resource server. An API should not accept an ID token in place of an access token, even if the ID token's signature is valid, because its audience and purpose differ. A valid ID token proves an authentication result within a specific OIDC context; it does not by itself grant permission to read or modify data.

## Access token: access permissions intended for the API

An access token is a credential the client sends to a resource server to request access to resources. The token is tied to permissions granted by the authorization server, usually bounded by scope, audience, lifetime, client, and authorization context. It may represent permissions delegated by a user or permissions of the client itself, depending on grant type and policy.

Access tokens can be JWTs or opaque tokens:

- For JWTs, the resource server typically verifies signature, issuer, audience, expiration, and relevant claims per its trust contract with the authorization server.
- For opaque tokens, the resource server can use introspection or a system-defined checking mechanism to determine whether the token is active and its corresponding permissions.

After verifying the token, the API must still check scopes and permissions on the specific resource. Scope `calendar.events.read` may permit reading events generally, yet does not necessarily permit reading every user's calendar. Object access permissions, tenants, ownership relationships, and business policies must still be checked at the resource server.

An access token does not necessarily prove a user logged in interactively. In the Client Credentials flow, a token may represent the client itself or a workload/service identity. In that case, there may be no end user, ID token, or interactive consent in that token issuance. Even for tokens issued after a user-involved flow, the API should rely on the access token and resource server policies, rather than using an ID token as a substitute.

The client sends the access token to the resource server over a protected channel, typically in the `Authorization: Bearer ...` header over TLS. Tokens should not be placed in URLs, logs, error messages, or places where they could be inadvertently recorded. A token is a permission-bearing secret: anyone who obtains a bearer token can attempt to use it within the system's validity and policy bounds.

## Application session: login state managed by the application

An application session is the state an application maintains after authenticating a user and deciding to create a local login session. The session may hold or reference the authenticated subject, login time, authentication level, application permissions, and details needed to continue requests. Applications typically identify sessions using an unpredictable random session ID in a cookie or using platform-appropriate secure storage.

An RP's session is not identical to an SSO login session at the OP. The OP may maintain its own session so the user logs in once and accesses multiple clients. When the RP successfully validates an ID token, the RP can create its own local session. These two sessions have independent lifecycles and termination mechanisms: a user logging out of one application is not necessarily logged out of the OP or other applications.

For web apps with a backend, a common design is a cookie carrying only an unpredictable session ID; the backend holds session state and may store access tokens/refresh tokens server-side. Session cookies require appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite`; the app also needs CSRF protections matching how requests are authenticated. On logout, the backend invalidates the server-side session and clears the cookie in the browser.

For SPAs or mobile apps, how state is kept varies by architecture. Public clients should use Authorization Code with PKCE. Mobile apps can use OS-provided secure storage for sensitive data. SPAs need to limit where JavaScript-readable tokens are stored and consider a backend-for-frontend pattern when appropriate. Regardless of the chosen approach, UI session state remains state managed by the application; it does not turn an ID token into an access token or vice versa.

An application session can remain valid after an access token expires. When needed, the client can use a refresh token per policy to obtain a new access token without forcing the user to log in again immediately. A refresh token is a credential for obtaining new tokens, not fresh identity proof and not a session ID. A successful refresh does not replace checking session status, re-authentication policies, or resource server access permissions.

## Typical flow: OIDC login followed by calling an API

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Application / RP
    participant OP as OpenID Provider
    participant API as Resource server
    U->>RP: Selects log in
    RP->>OP: Authorization request (scope openid, state, nonce, PKCE)
    OP->>U: Authenticates user and processes consent when needed
    U->>OP: Completes authentication
    OP-->>RP: Authorization code
    RP->>OP: Exchanges code with PKCE verifier
    OP-->>RP: ID token and access token
    RP->>RP: Validates ID token
    RP->>RP: Creates local application session
    RP->>API: Calls API with access token
    API->>API: Validates token, scope, and resource permissions
    API-->>RP: Data or denial
    RP-->>U: Displays result
```

In the Authorization Code Flow, `openid` in the scope requests OIDC; `state` helps bind the response to the client-initiated request and prevent CSRF in redirect flows; `nonce` binds the ID token to the authentication request; PKCE binds the authorization code exchange to the client that initiated the transaction. After receiving tokens, the RP validates the ID token before creating a local login session. When calling the API, the RP uses the access token intended for the resource server.

The flow above cleanly separates two checks: the RP verifies authentication proof to decide whether to create an application session; the resource server verifies the access token and permissions to decide whether to serve the API request. Success in one step does not replace the other.

## Lifecycle and logout: terminating the right states

A system may simultaneously hold an OP session, an RP session, and access tokens/refresh tokens. These states do not automatically expire at the same time. When a user logs out of an application, the RP should invalidate its local session and clear corresponding session cookies or credentials. If the product requires logging out of SSO, the RP can redirect to the OP's end-session mechanism or use supported OIDC logout mechanisms. Logout support and effects depend on OP and client configuration.

Revoking tokens is a different action from ending an application session. A client or system can request the authorization server to revoke refresh tokens or access tokens via a revocation mechanism when supported. With self-contained JWT access tokens, a resource server may continue accepting a token until it expires unless additional revocation or status checks exist. Therefore, short token lifetimes, refresh token protection, rotation, reuse detection, and session status checks are vital parts of the design.

When access needs to be terminated urgently, the system must specify clearly which states need ending: the RP session, the SSO session at the OP, refresh tokens, access tokens, or all related states. Merely deleting a browser cookie does not revoke copied tokens. Merely revoking a refresh token does not necessarily invalidate already-issued self-contained access tokens immediately. Logout and incident response procedures must handle each layer properly according to system capabilities.

## Example: a task management application

Mai logs into a task management application using an identity provider account. The application is the RP; the provider is the OP; the task API is the resource server.

1. The OP authenticates Mai and returns an authorization code to the app via the Authorization Code flow with PKCE.
2. The app exchanges the code for an ID token and an access token. The app validates the ID token, specifically checking issuer, audience, signature, expiration, and nonce.
3. Based on the verified subject, the app creates its own session. The browser holds a secure session cookie; the backend maps the cookie to Mai's session.
4. When Mai views her task list, the backend sends the access token to the API. The API validates the token, the task-read scope, and Mai's permissions on the requested workspace.
5. If the access token expires while the application session remains valid, the backend can use a refresh token per policy to obtain a new access token. The API still checks the new token on every request.
6. When Mai logs out, the app terminates the local session. If SSO logout or token revocation is needed, the system performs the corresponding operations with the OP and authorization server.

If the access token is leaked, an attacker can attempt to call the API within the token's bounds even if Mai closed her browser. If the session cookie is leaked, an attacker can attempt to hijack the RP session even while the access token stays on the backend. These two risks require separate protections: protecting tokens, cookies, and sessions; limiting permissions; anomaly detection; and revoking or invalidating the appropriate states.

## Misconceptions to avoid

- **Using an ID token to call APIs:** wrong purpose and typically wrong audience. The API requires an access token intended specifically for that resource server.
- **Using an access token as login proof for the UI:** access tokens serve authorization; their format and claims do not necessarily provide appropriate authentication proof for an RP.
- **Assuming having a token means having an application session:** tokens may exist before the app creates a local session, or after a session has been terminated.
- **Assuming an active application session means all APIs are allowed:** the API must still validate the access token, scope, and permissions on resources.
- **Assuming logout equates to revoking all tokens:** ending local cookies/sessions, ending SSO, and revoking tokens are separate operations.
- **Assuming every access token is tied to a user:** tokens from Client Credentials can represent a client or service.
- **Using email as the sole unique identifier:** link identities using the issuer and subject pair (`iss`, `sub`) per the OP's identity model.

These boundaries apply across web apps, SPAs, mobile apps, and services. Frameworks can assist with protocol handling, yet each component must still use the right credential type and take responsibility for the sessions or resources it manages.

## Self-check

1. Why is an ID token suitable for an RP to verify a login result yet unsuitable for calling an API?
2. An access token has a valid data-read scope. Why must the resource server still check permissions on a specific workspace or record?
3. A user logged out of a web app, but a copied access token has not expired yet. What has ended and what may still remain valid?
4. In Client Credentials, whom or which component can an access token represent if there is no end user?
5. Distinguish deleting a session cookie, terminating an SSO session at the OP, and revoking a refresh token.

Learners master this topic when they can identify the right credential type for each component, explain why authentication, authorization, and session management must be verified separately, and describe how to terminate each state during logout or incident response.
