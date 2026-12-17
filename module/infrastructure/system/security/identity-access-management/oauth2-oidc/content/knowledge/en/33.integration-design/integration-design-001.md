# Choosing Flows by Client Type and Access Principal

No single OAuth flow fits every application. Selecting a flow should be based on two independent questions: **whether the client can keep credentials secret**, and **whether the request is acting on behalf of a user or with a workload identity**. The interface type (web, mobile, CLI, keyboardless device) also affects how the user completes login and how the client receives the authorization response.

OAuth 2.0 is an authorization framework. OpenID Connect (OIDC) adds a user authentication layer on top of OAuth 2.0. Therefore, before choosing a flow, determine whether the application only needs an access token to call an API, or also needs to verify user identity via an ID token. One flow can support both purposes, yet access tokens and ID tokens still serve different roles.

Common options include Authorization Code Flow with PKCE for user interaction; Client Credentials for a workload calling an API on its own behalf; Device Authorization Grant for input-constrained devices; and Token Exchange when a service needs a new token for a downstream resource under a delegation policy. A refresh token is a mechanism to maintain access, not an independent login flow.

Within module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, this lesson presents how to choose flows for web, SPA, mobile, CLI, device, and machine-to-machine applications. The scope is general OAuth/OIDC, independent of Java, Spring, or Spring Security.

## Two decision axes: client type and access principal

### Can the client keep a secret?

OAuth distinguishes between a public client and a confidential client by the ability to keep credentials secret.

| Client type | Characteristics | Examples |
| --- | --- | --- |
| Public client | Cannot protect a shared client secret from the device user or anyone who can analyze the client code. | Browser-based SPA, native mobile app, desktop/CLI app distributed to users. |
| Confidential client | Has a controlled execution environment and can protect credentials from end users. | Backend web server, server-side API gateway, backend service with securely managed secrets/keys. |

A client does not become confidential merely because it is compiled, minified, obfuscated, or places a secret in a configuration file bundled with the package. If a user can download the binary or control the runtime, a secret embedded in it can be extracted.

Client type does not depend solely on platform name. A web product can have two components: a JavaScript SPA as a public client, and a backend-for-frontend (BFF) as a confidential client. The two components have different trust boundaries and token storage mechanisms.

### On whose behalf is the request acting?

The second axis is the principal of the permission:

- **User-delegated:** the application calls an API on behalf of a signed-in user. Permissions must be tied to the user's subject, consent/membership, resources, and scopes.
- **Workload identity:** a service or job calls an API using its own workload identity and permissions. No user interaction is needed.
- **Delegated service-to-service:** a service calls another service on behalf of a user while preserving the actor context of the service making the request.
- **Device/user-mediated:** a device displays or collects partial information while the user authenticates/approves on another device.

Do not choose Client Credentials simply because a request goes between two backends. If a backend is performing an operation on behalf of a user and the target API needs to know that user, plain client credentials cannot adequately represent user delegation. Conversely, do not carry user context into a scheduled job that only performs system tasks; a dedicated workload identity is usually clearer.

## Quick flow selection table

| Client and scenario | Typically suitable flow | Principal in access token | Key notes |
| --- | --- | --- | --- |
| Web server with backend, user login | Authorization Code + PKCE; confidential client authentication | User, with granted permissions | Backend holds tokens; use secure session cookie for the browser. |
| SPA running entirely in the browser | Authorization Code + PKCE | User | SPA is a public client; do not embed a client secret. Consider a BFF to reduce token exposure. |
| Mobile/native app, user login | Authorization Code + PKCE via external user-agent | User | Use system browser, registered redirect URI, and dedicated transaction state. |
| Desktop/CLI with browser | Authorization Code + PKCE, often using loopback redirect when appropriate | User | Do not embed a secret; protect local callback and transaction. |
| Smart TV/input-constrained device | Device Authorization Grant | User who completed authentication on another device | Display user code/verification URI; handle polling, expiry, and consent. |
| Backend/service calling API on its own behalf | Client Credentials or equivalent workload identity | Workload/client | Does not represent a user; grant narrow permissions per resource. |
| Service calling another API on behalf of a user | Token Exchange or provider-supported delegation mechanism | User subject and service actor per policy | Downscope audience/scope; do not arbitrarily forward broad tokens. |
| Background device/agent with its own identity | Client Credentials with appropriate workload credential | Workload/device | Prefer rotatable credentials or workload federation; do not use user passwords. |

The table is a starting point. The authorization server must support the corresponding flow, client registration, and authentication method; the client must comply with provider and resource server policies.

## Authorization Code Flow with PKCE: the default choice for interactive login

When a user needs to log in and the application needs to call APIs on their behalf, Authorization Code Flow with PKCE is the suitable choice for public clients and is also best practice for confidential clients. The user authenticates at the authorization server; the client receives an authorization code via the redirect URI and exchanges the code for tokens.

PKCE binds the code to a random verifier generated by the client for each transaction. The authorization request sends the code challenge; the token request sends the verifier. If the code is intercepted but the attacker lacks the verifier, they cannot exchange the code for tokens.

High-level flow:

1. The client generates `state` and a code verifier; if using OIDC, it generates `nonce`.
2. The client computes the code challenge using S256.
3. The client opens the authorization endpoint in an appropriate browser/user-agent.
4. The user logs in and approves scopes.
5. The authorization server returns the code and `state` to the registered redirect URI.
6. The client verifies `state`, issuer/response, and transaction.
7. The client sends the code along with the verifier to the token endpoint; a confidential client authenticates using its registered method.
8. The authorization server verifies the code and PKCE, then returns tokens.
9. The client verifies the ID token if using OIDC; the access token is sent to the appropriate resource server.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth/OIDC client
    participant B as Browser
    participant AS as Authorization server / OP
    participant API as Resource server
    C->>C: Generate state, verifier, nonce
    C->>B: Open authorization request + S256 challenge
    B->>AS: Authorization request
    AS->>U: Login and consent
    U->>AS: Authenticate / approve
    AS-->>B: Redirect with code + state
    B-->>C: Callback
    C->>C: Verify state and transaction
    C->>AS: Token request + code_verifier
    AS->>AS: Verify code and PKCE
    AS-->>C: Access token / ID token
    C->>C: Verify ID token if OIDC
    C->>API: API request + access token
    API->>API: Verify token and authorization
    API-->>C: Result
~~~

### When is OIDC needed?

If the application needs to know which OP the user authenticated with and receive standardized authentication information, the client requests OIDC using the `openid` scope. The ID token is an assertion of the authentication result intended for the OIDC client; the access token is a credential intended for the resource server.

Do not use an ID token to call an API. Do not infer API permissions merely from the user having an ID token. The resource server needs an access token with the right audience, appropriate scopes/permissions, and verified claims.

If the application only needs API access authorization without needing an OIDC authentication result, an OAuth access token may suffice. Do not add OIDC just because every system has a login screen; clearly identify who performs authentication and what information the client needs to receive.

## Choosing a web model: server-side or SPA/BFF

### Web server with backend

For traditional web applications, the backend can act as a confidential client:

- The browser is redirected to the OP via Authorization Code Flow.
- The backend receives the callback at the registered redirect URI.
- The backend exchanges the code at the token endpoint and authenticates the client.
- The backend holds access/refresh tokens in server-side storage.
- The browser receives a session cookie with appropriate security attributes; tokens do not need to be exposed to JavaScript.

This model is suitable when the backend controls sessions, can protect client credentials, and needs to avoid exposing access/refresh tokens in the browser runtime.

### SPA running in the browser

An SPA is a public client because its JavaScript code and runtime reside on the user's device/context. An SPA should use Authorization Code + PKCE and contain no client secret.

Risks to consider:

- Tokens can be read by malicious code running in the origin or via XSS if stored where JavaScript can access them.
- Tokens in local storage persist across page opens and can be stolen if the origin is compromised.
- Compromised browser tabs, extensions, or dependencies can affect session data.
- CORS is not an OAuth authentication mechanism and does not replace authorization.

If the application has a backend, a BFF can be used: the browser only holds a session cookie; the BFF holds tokens and calls APIs. The cookie needs appropriate `Secure`, `HttpOnly`, and `SameSite` settings, along with CSRF defenses for cookie-based requests. A BFF reduces token exposure in JavaScript but does not eliminate the need to protect sessions, CSRF, and XSS.

~~~mermaid
flowchart LR
    subgraph SPA["Pure SPA"]
      JS[Browser JavaScript] -->|Access token| API1[Resource API]
    end
    subgraph BFF["BFF model"]
      Browser[Browser + session cookie] --> BFFNode[BFF backend]
      BFFNode -->|Server-side access token| API2[Resource API]
    end
~~~

Choose a pure SPA when the architecture accepts tokens in the browser and has appropriate protections in place. Choose a BFF when you want to keep OAuth credentials on the backend, can operate server-side sessions, and control browser requests via cookies.

## Mobile and native applications

Native mobile/desktop applications distributed to user devices should be public clients. Use Authorization Code Flow with PKCE, opening an external user-agent (typically the system browser) for the user to authenticate at the OP.

Principles:

- Do not embed a shared client secret in the package.
- Generate a fresh verifier, `state`, and `nonce` for each transaction.
- Use S256.
- Use claimed HTTPS redirects such as Universal Links/App Links when the platform and provider support them; if using a private-use URI scheme, choose a unique scheme per platform rules.
- Verify the callback URI, `state`, and issuer before exchanging the code.
- Keep transaction state resilient enough to recover if the app is terminated by the operating system.
- Store refresh tokens in appropriate OS secure storage; do not write tokens to logs or unnecessary backups.
- Use refresh token rotation or sender-constrained tokens if supported by the provider and required by policy.

An external user-agent prevents the application from directly collecting the user's password and allows the OP to leverage browser sessions/MFA. Do not use an app-controlled embedded web view to mimic the login page.

## Desktop and CLI

A CLI may need user login to access personal resources, or run as a workload without a user. Choose the flow by principal:

- **CLI running on a user's machine with a browser:** Authorization Code + PKCE with loopback redirect when appropriate. The client starts a local listener on loopback with a dynamic port per native apps guidance, receives the callback once, and closes the listener after the transaction.
- **CLI on a device where opening a browser is inconvenient:** Device Authorization Grant may be suitable; the user completes authentication on another device.
- **CLI running automatically in a pipeline/job:** Client Credentials or workload identity; do not require users to enter passwords or authenticate interactively each time.

Do not use a client secret in a widely distributed CLI binary. For automation, use a workload identity, securely managed secrets/keys, or federation with the job runtime platform instead of an employee's personal credentials.

## Input-constrained devices: Device Authorization Grant

Device Authorization Grant (RFC 8628) fits TVs, consoles, IoT devices, or devices where entering passwords/long URLs is difficult. The device requests a device code and user code, then displays a verification URI. The user opens the URI on another phone/computer, enters the user code, logs in, and approves. The device polls the token endpoint at an interval to learn when authorization completes.

Flow:

1. The device sends a device authorization request.
2. The authorization server returns `device_code`, `user_code`, `verification_uri`, `expires_in`, and `interval`.
3. The device displays the URI/code to the user.
4. The user authenticates and grants consent on another device.
5. The device polls the token endpoint per `interval`.
6. The server returns `authorization_pending` until the user completes the step; it may return `slow_down` if polling too fast.
7. Upon approval, the server returns tokens; if the code expires or is denied, the device ends the transaction.

~~~mermaid
sequenceDiagram
    participant D as Constrained device
    participant AS as Authorization server
    actor U as User
    participant P as Phone / PC
    D->>AS: Device authorization request
    AS-->>D: device_code + user_code + verification_uri
    D-->>U: Display URI and user code
    U->>P: Open verification URI
    P->>AS: Enter user code and log in
    AS->>U: Consent
    U->>AS: Approve
    loop Poll per interval
      D->>AS: Token request with device_code
      AS-->>D: authorization_pending / token / error
    end
~~~

Device codes and user codes have expiration limits. The device must limit polling, respect `interval`/`slow_down`, accurately display which device/account is requesting permissions, and prevent users from being tricked into entering a user code on an untrusted page. Users must check consent details to avoid phishing or confirming the wrong device.

## Workloads and service-to-service: Client Credentials

Client Credentials Grant is suitable when a workload calls an API on its own behalf using its own permissions, without representing a user. The client authenticates with the authorization server using its registered method and receives an access token for the resource.

Example:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic WORKLOAD_CLIENT_AUTH

grant_type=client_credentials&
scope=reports.generate
~~~

Illustrative example. A confidential client should use a strong client authentication method supported by the provider, such as `private_key_jwt` or mTLS; avoid shared static secrets when better options exist. In cloud/CI/CD environments, workload identity federation can exchange the runtime environment's identity for a credential accepted by the authorization server, reducing the need to store long-lived secrets.

The access token typically represents the client/workload, not a signed-in user. APIs should apply workload-specific scopes and policies, including resource, tenant, environment, and action limits. Do not use client credentials to simulate user delegation or bypass user permission checks.

### When not to use Client Credentials?

Do not use this grant if the resource server needs to know which user the action is performed on behalf of and must check user consent, membership, or permissions. Client credentials authenticate the workload; they do not automatically carry user permissions.

If an operation involves both user context and a service actor, consider Token Exchange or a delegation mechanism supported by the authorization server. The output token must carry the proper subject/actor, the target resource's audience, and scopes downscoped per policy.

## Service calling a service on behalf of a user: Token Exchange

A request may originate from a user, pass through the Order service, and reach the Billing service. Billing needs to know the user is the subject while Order service is the direct actor. Token Exchange under RFC 8693 enables the authorization server to exchange an input subject token for a new token intended for the Billing API per policy.

An input token with audience Order should not be arbitrarily forwarded to Billing. The Order service authenticates to the authorization server, sends the subject token, and requests a token with audience Billing and minimal scopes. The authorization server evaluates subject, actor, resource, tenant, and delegation policy before issuing the token.

~~~mermaid
sequenceDiagram
    participant U as User client
    participant O as Order service
    participant AS as Authorization server
    participant B as Billing API
    U->>O: Request + token aud=Order
    O->>O: Validate subject token
    O->>AS: Token Exchange + client authentication
    AS->>AS: Check subject, actor, audience, scope
    AS-->>O: Token aud=Billing, scope=payment.initiate
    O->>B: Request + exchanged token
    B->>B: Validate token and business policy
    B-->>O: Result
    O-->>U: Response
~~~

Token Exchange does not downscope automatically. The authorization server must enforce policy; the resource server still verifies issuer, audience, expiration, scopes, and permissions on the data object. If a service does not need user context, dedicated Client Credentials may be simpler and more appropriate.

## Refresh tokens: maintaining sessions, not a new login flow

A refresh token allows a client to request a new access token when the old access token expires without requiring the user to log in again immediately. It is typically issued when policy/provider permits and the client genuinely needs longer-lived sessions.

Deciding whether to issue a refresh token requires considering:

- Can the client protect the refresh token?
- Does the application need offline access or long-lived sessions?
- Does the provider support rotation or sender constraints?
- Is there reuse detection and token family revocation?
- Can users/admins view and revoke sessions/devices/grants?
- Can the client store the token in appropriate secure storage?

Public clients need refresh token protections such as rotation or sender-constraining per best practices and provider capabilities. Confidential clients must keep tokens server-side, protect the credential store, and limit permissions. Do not request offline access or refresh tokens merely for convenience; lifetime and scope should match actual need.

## Choosing client authentication for confidential clients

A confidential client must authenticate to the token endpoint using its registered method. Options include:

| Method | Characteristics | When to consider |
| --- | --- | --- |
| Client secret | Shared secret between client and authorization server. | Small systems or when required by provider; requires secure storage, rotation, and secret protection. |
| `private_key_jwt` | Client signs an assertion with a private key; server verifies with a registered public key. | Wanting to avoid sending a shared secret and having key management infrastructure. |
| Mutual TLS (mTLS) | Client proves identity via certificate at the TLS layer. | Infrastructure controls certificate lifecycle and end-to-end mTLS. |
| Workload identity federation | Provider trusts an identity assertion from a configured runtime environment. | Cloud, CI/CD, or workloads with platform-provided identities. |

Not every provider supports every method. Clients must use the registered method and only send credentials to a token endpoint verified from a trusted issuer. Never embed private keys or secrets in a public client.

## Flows not to choose for new applications

### Implicit Grant

Implicit Grant returns the access token directly in the authorization response instead of exchanging an authorization code at the token endpoint. This model risks exposing tokens via browser history, URL fragments, redirects, and browser-side surfaces. Modern Best Current Practice favors Authorization Code Flow with PKCE for public clients; do not choose implicit for new deployments.

### Resource Owner Password Credentials Grant

Resource Owner Password Credentials (ROPC) requires the client to collect the user's username/password and send them to the authorization server. This forces the client to handle passwords, makes supporting MFA, passkeys, federation, and modern authentication policies difficult, and expands phishing/credential exposure surfaces. RFC 9700 recommends against using ROPC. New applications should not collect OP passwords to exchange for tokens.

### Client secret in a public client

Do not embed a client secret in an SPA, mobile app, or user-distributed CLI. Obfuscation, encrypting inside the package, or renaming variables does not turn a secret into a confidential credential. Public clients use PKCE and appropriate binding mechanisms.

## Flow selection decision tree

~~~mermaid
flowchart TD
    A[Does the app need to call a resource?] --> B{Is there user interaction?}
    B -- No --> C{Does the workload call with its own permissions?}
    C -- Yes --> D[Client Credentials / workload identity]
    C -- No --> E[Define delegation or workload context]
    B -- Yes --> F{Can the device open a browser?}
    F -- No / constrained input --> G[Device Authorization Grant]
    F -- Yes --> H{Is the client public or confidential?}
    H -- Public --> I[Authorization Code + PKCE]
    H -- Confidential --> J[Authorization Code + PKCE + client authentication]
    I --> K{Does the next service need user context?}
    J --> K
    K -- Yes --> L[Token Exchange / delegation per policy]
    K -- No --> M[Use access token with right audience]
~~~

The decision tree is initial guidance. Also review SSO requirements, client registration, resource indicators, sender-constrained tokens, consent, and authorization server capabilities.

## Flow selection examples by product

| Product/scenario | Recommended choice | Reason |
| --- | --- | --- |
| Enterprise admin portal with backend | Authorization Code + PKCE; backend is a confidential client | Backend holds tokens and client authentication; browser only holds a session cookie. |
| Task management SPA calling APIs | Authorization Code + PKCE or BFF | SPA holds no secret; BFF fits when tokens are preferred server-side. |
| Mobile app viewing personal calendar | Authorization Code + PKCE | User interacts in system browser; app receives callback securely. |
| TV signing into streaming service | Device Authorization Grant | User enters code on phone/PC instead of typing password with a remote. |
| CLI accessing personal account | Authorization Code + PKCE via loopback or Device Authorization | User authenticates interactively; CLI needs no embedded secret. |
| Nightly report aggregation job | Client Credentials/workload identity | Job is a workload principal with no interactive user. |
| Order service calling Billing on user's behalf | Token Exchange if provider supports it | Billing needs user subject and service actor, with narrow audience/scope. |
| Agent deploying to cloud | Workload identity federation or workload credential | Avoids storing long-lived user credentials in pipelines. |

## Token validation and authorization checks after choosing a flow

A successful flow does not mean a request is automatically permitted. The client and resource server have distinct responsibilities:

- The OIDC client verifies the ID token for issuer, signature, audience, expiration, nonce, and required claims.
- The resource server verifies the access token for issuer, audience/resource, signature or introspection, expiration, and policy.
- Scopes/roles are only part of authorization; APIs must check tenant, ownership, object state, and business rules.
- Tokens must not be used for resources with a different audience.
- Do not use an ID token as an access token.
- When a token is revoked, the resource server needs a mechanism to recognize changes within SLA: short TTL, introspection, denylist, or revocation events.

In particular, do not let a gateway validate a token and forward an unprotected identity header to a backend. The backend must verify the token or receive identity context over an authenticated internal channel with integrity and explicit design.

## Questions to answer before implementation

1. Who is the principal of the request: a user, a workload, or a service delegating on behalf of a user?
2. Can the client keep a secret/private key safe in its execution environment?
3. Does the user need interactive login or consent?
4. Does the device have a browser and trustworthy redirect URI?
5. Which resource server will receive the access token, and what is the specific audience?
6. What are the minimal scopes needed?
7. Does the application need an ID token to verify OIDC login?
8. Are refresh tokens/offline access needed; if so, how are they stored and rotated?
9. Do downstream services need to preserve subject and actor context?
10. Does the provider support PKCE, Device Authorization, Token Exchange, mTLS/DPoP, or workload federation?
11. How quickly must permissions be revoked, and how does the resource server learn of revocation?
12. Are there tenant, issuer, or account contexts that require isolation?

## Security checklist by flow

| Group | Required controls |
| --- | --- |
| Authorization Code | Exact redirect URI, single-use code, token endpoint bound to issuer. |
| PKCE | Per-transaction random verifier, S256 challenge, never send verifier in redirect. |
| State | Randomly generated, matched on callback, and consumed once. |
| OIDC nonce | Generated per transaction and verified in the ID token. |
| Public client | No embedded client secret; protect tokens and callbacks on device/browser. |
| Confidential client | Client authentication per registration; protect and rotate keys/secrets. |
| Device flow | Expiring user code, interval-compliant polling, verify consent and device. |
| Client Credentials | Narrow workload permissions, never impersonate a user; securely managed credentials. |
| Token Exchange | Verify subject/actor, audience/resource, downscope, and delegation policy. |
| Refresh token | Issue only when needed; rotation/sender constraint; reuse detection and family revocation. |
| Resource server | Verify issuer, audience, expiry, scope, tenant, and object permissions. |
| Logging | Never log authorization codes, access tokens, refresh tokens, ID tokens, verifiers, or client secrets. |

## Common flow selection mistakes

- **Choosing a flow solely by platform.** Must evaluate public/confidential client status and subject/workload context.
- **Treating mobile/SPA as confidential because a client secret is in the package.** These remain public clients; use PKCE.
- **Using Client Credentials for operations on behalf of a user.** The token does not inherently represent the user subject or consent.
- **Using Authorization Code when there is no user interaction and the job only needs workload permissions.** Client Credentials/workload identity is usually more suitable.
- **Using Device Authorization for an app with a convenient browser without reason.** Choose the simpler flow matching the device's UX/security.
- **Using implicit or ROPC for new applications.** Prefer Authorization Code + PKCE or the appropriate workload/device flow.
- **Treating refresh tokens as mandatory.** Request them only when long sessions/offline access are needed with corresponding protections.
- **Forwarding raw bearer tokens across every service.** Use the proper audience or token exchange/downscoping per policy.
- **Using an ID token to call APIs.** APIs only accept access tokens matching the audience/resource.
- **Assuming scopes replace business authorization.** Check tenant, ownership, and data state at the resource server.
- **Skipping client authentication on confidential clients.** Use the registered method and trusted endpoints.
- **Having no revocation plan.** Define TTL, introspection/event/denylist, and SLA before issuing tokens.

Choosing an OAuth/OIDC flow starts with the client type and request principal. Public clients such as SPAs, mobile apps, and user-distributed CLIs typically use Authorization Code with PKCE; confidential web backends add client authentication; input-constrained devices can use Device Authorization; workloads calling APIs on their own behalf use Client Credentials or workload identity; services needing to preserve user context on downstream calls can use Token Exchange per policy. After selecting the flow, proceed to define audience, scope, token lifetime, storage, refresh, and revocation to ensure tokens only grant the right permissions to the right principal and resource.
