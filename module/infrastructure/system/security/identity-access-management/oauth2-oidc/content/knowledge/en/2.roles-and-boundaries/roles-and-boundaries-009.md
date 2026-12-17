# User authentication vs. client authentication

In a system using OAuth 2.0 or OpenID Connect (OIDC), a user may log in to an identity provider, while an application must prove its own identity to the authorization server. These two things often happen close together in the same flow, yet they answer two different questions:

- **User authentication:** Who is using the application? Does the user control the account and satisfy the authentication requirements?
- **Client authentication:** Which application is sending the request to the authorization server? Can the caller prove authority to represent the registered client?

Distinguishing these two identities is foundational to designing login, token issuance, and service-to-service communication. A user can log in successfully while the client is still not permitted to exchange an authorization code. A client can authenticate successfully with the authorization server without any user logged in, such as in machine-to-machine communication.

## 1. Two different questions and two different principals

The user is the human or principal using the service. The client is software making requests on behalf of the user or on its own behalf. A client can be a web application, mobile app, single-page application running in a browser (SPA), background worker, or backend service.

| Aspect | User authentication | Client authentication |
|---|---|---|
| Authenticated principal | End user. | Registered application or workload. |
| Question | Who is logging in? | Which application is calling? |
| Party usually verifying | OpenID Provider (OP) or Identity Provider (IdP). | Authorization Server at points requiring client authentication, usually the token endpoint. |
| Evidence usable | Password, passkey, security key, MFA, or federated identity session. | Client secret, signature with private key, TLS certificate, or registered client authentication mechanism. |
| Typical outcome | OIDC ID token and user authentication state. | Server accepts request from registered client; may issue tokens per allowed grant. |
| What it does not prove | Does not itself prove the calling application is a trusted client. | Does not prove a user is present or logged in. |

Example: an employee opens a task management app and logs in with a passkey at the OP. The OP authenticates the employee. Afterward, the app's backend sends the authorization code to the token endpoint and uses a client secret or private-key signature to authenticate the application. Thus, the OP verifies the user during login and the Authorization Server verifies the client during code exchange. Both verifications may be performed by the same system, yet the identity, evidence, and goal differ.

`client_id` must also be understood properly. It is a public identifier for a client registration, helping the server know which application configuration a request belongs to. Knowing `client_id` does not prove the sender is that application, just as knowing an account name does not prove the person typing is the account owner. Proving the client requires a configured authentication method or an appropriate binding mechanism suited to the client type.

## 2. Roles of components in OAuth 2.0 and OIDC

The following roles help clarify who verifies whom and where tokens are sent:

- **End User:** the person using the application who can approve allowing the application to access resources.
- **Client:** the application initiating authorization requests, receiving tokens, and calling APIs. The client may act on behalf of a user or on its own behalf.
- **Authorization Server (AS):** handles authorization requests, policies, consent, and token issuance. The AS also authenticates the client when required by the method or client type.
- **OpenID Provider (OP):** role of the server providing OIDC authentication. The OP authenticates users and issues ID tokens to OIDC clients.
- **Resource Owner:** the principal with authority over protected resources; usually the user in user-involved authorization flows.
- **Resource Server (RS):** the API or service protecting resources, receiving access tokens and checking permissions before serving requests.
- **Relying Party (RP):** the name for a client in OIDC; the RP relies on the OP and must validate authentication responses before creating an application session.

One provider can act as both AS and OP simultaneously. Still, issuing access tokens for API authorization and confirming user identity have distinct purposes. OAuth 2.0 defines the authorization framework; OIDC adds a user authentication protocol on top of OAuth 2.0.

```mermaid
flowchart TD
    U[User] -->|Login / MFA| OP[OpenID Provider]
    C[Client / App] -->|Authorization request| AS[Authorization Server]
    OP -->|User authentication result| AS
    AS -->|Authorization code via redirect| C
    C -->|Code + PKCE; client proof if needed| AS
    AS -->|ID token and access token| C
    C -->|Access token| RS[Resource Server / API]
    RS --> P[Validate token and permissions]
```

The diagram shows the user interacting with the OP to authenticate. The client receives OIDC results and executes OAuth requests. When exchanging the code, the client may have to prove application identity. Afterward, the resource server checks the access token to decide access rights. The fact that a user logged in should never be a reason for an API to skip token or permission checks.

## 3. Public clients and confidential clients

OAuth 2.0 classifies clients by their ability to keep credentials secret:

| Client type | Characteristics | Examples | Client authentication approach |
|---|---|---|---|
| **Confidential client** | Has a controlled environment to keep credentials secret. | Web app backend, server-side service, background app with a protected keystore. | Can use client secret, `private_key_jwt`, mTLS, or a method supported by the AS. |
| **Public client** | Cannot keep static credentials secret from the user or anyone controlling the device. | Native mobile app, SPA running in browser, desktop app distributed to users. | Does not rely on an embedded client secret; uses Authorization Code with PKCE and other controls. |

A mobile app can use the operating system's secure storage to protect per-user tokens, but that does not turn a shared `client_secret` packaged in the app into a confidential client secret. Anyone with device access or who analyzes the installation package can extract the shared value. Likewise, JavaScript code sent to the browser can be read by users, so a secret placed in frontend code is no longer secret.

Client type is determined by the ability to protect credentials in the real-world environment, not merely by programming language, platform name, or whether the app has a UI. A single product may consist of multiple clients: the frontend is a public client, while the backend is a confidential client. Each component requires a client registration and policy matching its role.

### A client secret is not a user password

`client_secret` belongs to an application registration, not to an employee or customer account. It is used by the client to prove to the AS that a request comes from a party authorized to use that client's credentials. Never ask users to enter a client secret, never use a user password as a client secret, and never share one secret across multiple independent applications.

For confidential clients, secrets must be kept in a server-side secret store with restricted read access, never placed in source code, public images, logs, or configurations sent to browsers. There must be processes for secret rotation, replacement, and revocation. Where possible, asymmetric key or certificate methods can reduce the need to distribute a shared secret.

## 4. User authentication in OIDC

In an OIDC flow, the client redirects the browser or user agent to the OP/AS's authorization endpoint. The user authenticates directly with the OP per the provider's policy: password, passkey, security key, multi-factor authentication, federated login, or another method. The client should not collect the OP password and forward it to the provider itself.

After authenticating and handling consent if needed, the OP returns an authorization code to the registered redirect URI. The client exchanges the code at the token endpoint. When the request includes the `openid` scope and conditions are valid, the response may contain an ID token. The client must verify the ID token against trusted OIDC configuration before considering the user logged in.

The ID token is authentication evidence intended for the OIDC client. Key claims may include:

- `iss`: the issuer that issued the token, typically the OP.
- `sub`: subject identifier of the user within the issuer's scope.
- `aud`: client or intended recipients permitted to use the ID token.
- `exp`, `iat`: expiration and issuance times.
- `nonce`: value binding the ID token to a specific authentication request if the client sent a nonce.
- `auth_time`, `acr`, `amr`: information related to authentication time and context/method, if provided by the OP per request and policy.

The client verifies the signature using trusted keys, issuer, audience, expiration, and nonce per OIDC rules. When recent authentication or a specific assurance level is required, the application must request and check appropriate claims and authentication requirements; the mere existence of an ID token does not imply the user just entered a password or completed MFA. Authentication assurance levels should not be inferred merely from the login UI or from an unchecked claim.

OIDC also does not require the client to receive the user's password. The RP receives the authentication result per the protocol, verifies the token, and establishes its own application session. This keeps user credentials handled at the OP and reduces the number of systems holding passwords.

## 5. Client authentication in OAuth 2.0

Client authentication typically takes place when the client sends a request to the token endpoint, especially for confidential clients. The AS uses the registered method to verify the caller. Common methods include:

| Method | How it proves identity | Operational notes |
|---|---|---|
| `client_secret_basic` | Client sends client ID and secret via HTTP Basic over TLS. | Secret must be protected on the backend and rotated as needed. |
| `client_secret_post` | Client sends client ID and secret in the request body. | Use only when required/supported by the AS; avoid credentials appearing in request body logs. |
| `private_key_jwt` | Client creates a JWT assertion signed with a registered private key; AS verifies with public key. | Protect the private key, check audience, expiration, and prevent assertion replay. |
| Mutual TLS (mTLS) | Client proves possession of a TLS certificate during the connection to the AS. | Requires certificate management, rotation, and TLS configuration across involved components. |
| No client authentication (`none`) | Public client sends registered client ID with no shared secret. | Not cryptographic proof of the app; requires PKCE and transaction bindings. |

The accepted method depends on client type, registration, and AS configuration. The client must use the exact registered method, never choosing algorithms or keys from untrusted data in the request. TLS protects transport, but does not replace protocol-level client authentication.

### `private_key_jwt` is client proof, not an ID token

With `private_key_jwt`, the client signs a JWT assertion with a private key and sends the assertion to the token endpoint as client authentication proof. The AS verifies the signature with the registered public key; the audience must match the token endpoint, the validity period must be short, and the assertion needs a unique identifier or replay prevention per configuration.

This JWT assertion has the client as its subject and client authentication as its purpose. An OIDC ID token has the user as its subject and conveying the authentication result to the RP as its purpose. Both may use JWT format, yet they are not interchangeable. Check token type, issuer, audience, purpose, and corresponding validation rules accurately.

## 6. Authorization Code Flow: two verifications in one journey

Authorization Code Flow combines a user granting permission with a client exchanging a code for tokens. In OIDC, the client adds the `openid` scope to request user authentication. General sequence:

1. The client generates `state`, `nonce` (when using OIDC), and a PKCE `code_verifier`/`code_challenge` pair.
2. The client redirects the browser to the authorization endpoint with `client_id`, `redirect_uri`, `response_type=code`, scope, and required parameters.
3. The OP authenticates the user and handles consent/policy. This is the user authentication step; it does not authenticate the client with a client secret.
4. The OP redirects the browser to the registered redirect URI with the authorization code and state. The client checks state and callback validity.
5. The client sends the code along with `code_verifier` to the token endpoint. A confidential client also uses its registered client authentication method; a public client has no shared secret and relies on PKCE and other bindings.
6. The AS validates the code, client, redirect URI, PKCE, and client authentication if applicable. If valid, the AS returns tokens.
7. The client verifies the ID token if this is an OIDC flow, creates an application session, and uses the access token to call APIs. The resource server validates the access token and access permissions.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as OP / Authorization Server
    participant API as Resource Server
    C->>AS: Authorization request + client_id + PKCE challenge
    AS->>U: Requests login / MFA / consent
    U->>AS: User authentication credentials
    AS-->>C: Redirects to callback with authorization code + state
    C->>C: Checks state
    C->>AS: Token request + code + code_verifier
    Note over C,AS: Confidential client performs client authentication here if required
    AS-->>C: ID token (OIDC) + access token (+ refresh token if issued)
    C->>C: Validates ID token and creates session
    C->>API: API request + access token
    API->>API: Validates token, audience, and permissions
    API-->>C: Permitted resource
```

The key takeaway is that user authentication and client authentication can happen within the same login event, yet they are not one step. The OP verifies the user when handling the authorization request; the AS verifies the client when the client exchanges the code if required by client type/method. For public clients, PKCE binds the code to the party holding the verifier. PKCE is not an independent client authentication mechanism and does not replace registered client authentication methods for confidential clients.

### What does PKCE protect?

PKCE creates a pair of values for each transaction. The client keeps `code_verifier` secret throughout the transaction and sends `code_challenge` to the authorization endpoint. When exchanging the code, the client sends the verifier; the AS recomputes the challenge and compares. An attacker who intercepts the authorization code without the verifier cannot exchange the code for tokens.

PKCE primarily prevents authorization code theft or injection. It does not prove who the user is, does not replace ID token validation, does not replace confidential client authentication, and does not make an improper redirect URI safe. It must be combined with TLS, strictly registered redirect URIs, state, nonce, and session controls.

## 7. Client Credentials: a client can obtain tokens without a user

In machine-to-machine communication, a service may need to call an API to perform background work, synchronize data, or run scheduled jobs. No end user participates directly. With OAuth 2.0, the Client Credentials flow allows a confidential client to authenticate with the AS and request an access token representing the client or workload itself.

Example: a report-generation service calls a storage API to write results. The service uses a registered workload identity to obtain an access token with a restricted scope such as `reports.write`. The API verifies that the token is meant for that API, still valid, and has permission to write reports. There is no user ID token in this flow because there is no user authentication session to represent.

Client Credentials is not a substitute for user login. Do not use it to fabricate a fake user session or attribute a service's actions to an employee. If both the initiator and the executing service need to be recorded, the system must design an authorization and audit mechanism that clearly distinguishes both principals.

Client Credentials also does not mean every API should grant broad permissions to clients. The AS must restrict which clients can use this grant, scopes, audiences, token lifetimes, and per-workload policies. The resource server must check permissions on each action. When supported by the environment, workload identity, asymmetric keys, or mTLS can be used instead of shared static secrets.

## 8. Access tokens can represent a user or a client

An access token is a credential for the resource server to decide whether to permit resource access. A token may express permissions delegated by a user or permissions of the client itself, depending on the grant, issuer, and token profile. Therefore, an API should not assume every access token represents a human user.

| Scenario | Represented identity/authorization | Consequences for auditing and authorization |
|---|---|---|
| Authorization Code with user | Client accesses on behalf of the user per granted permissions. | Log both user and client when token info/policy permits. |
| Client Credentials | Client/workload accesses using its own permissions. | Log workload/service account; do not attribute by default to an end user. |
| Token exchange or advanced delegation | May contain subject, initiating client, and delegation chain. | Follow the issuer's profile and claims; do not guess relationships from claim names. |

If an access token is a JWT, the API needs to validate signature, issuer, audience, expiration, token type, and permission claims per the agreed contract. If the token is opaque, the API can use introspection or a status lookup mechanism provided by the AS. Claims like `sub` or identity claims carry meaning according to the token profile; never assume `sub` is always a human or always a client.

An ID token is not an access token. An ID token is issued to an OIDC client to convey user authentication results; an access token is issued for a resource server to access APIs. Using an ID token in place of an access token can cause the API to accept the wrong recipient and confuse the token's purpose.

## 9. Common misconceptions and risks

| Misconception/risk | Why it is dangerous | Mitigation |
|---|---|---|
| Treating `client_id` as a secret | Anyone knowing the ID can claim to be the client without extra controls. | Treat client ID as a public identifier; apply client authentication or PKCE appropriately. |
| Embedding client secret in SPA or mobile app | Secret can be extracted and used to impersonate the client. | Register as public client; do not rely on embedded secrets; use PKCE. |
| Treating successful user login as authenticated client | User account and application are two independent principals. | Verify client at the token endpoint using its registered method. |
| Treating successful client auth as a logged-in user | Client Credentials can operate with no user present. | Use OIDC when user identity is needed; verify the ID token. |
| Using client secret as a user password | Exposes application secrets and breaks responsibility boundaries. | Separate client secret stores from user account authentication systems. |
| Using ID token to call APIs | Token has audience and purpose intended for the RP. | Send access tokens to APIs and verify the API's audience. |
| Skipping PKCE because a client secret exists | Codes can still be intercepted or flows misconfigured; PKCE guards a distinct risk. | Use PKCE for Authorization Code Flow, even when the client authenticates. |
| Accepting tokens without verifying type and audience | Tokens meant for another client or API could be misused out of context. | Verify issuer, audience, expiration, token type, and permissions per contract. |
| Sharing one client across multiple applications | Hard to scope permissions, revoke, audit, and investigate incidents per app. | Register separate clients per app/environment and grant least privilege. |
| Failing to rotate or revoke client credentials | Leaked secrets/keys can continue being used. | Manage lifecycle of secrets, keys, and certificates; revoke immediately on suspected exposure. |

Additional measures:

- Register specific redirect URIs, strictly validate callbacks, and prevent open redirects.
- Generate random state, bind it to the login session, and verify on callback; use nonce in OIDC and match against the ID token.
- Use Authorization Code with PKCE (`S256`) for user-facing apps, especially public clients.
- Restrict grants, scopes, and audiences per client; never grant permissions based solely on app name or client-asserted info.
- Protect client secrets, private keys, and certificates in an appropriate store; restrict who/what processes can access them and log rotations.
- Use TLS for endpoints; never put authorization codes, access tokens, refresh tokens, or client secrets in URLs or logs.
- Check permissions at the resource server for every resource and action, even when the client hides functionality in the UI.
- Monitor failed client authentications, anomalous secret/key usage, wrong-audience tokens, and unexpected scope usage.

## 10. Choosing a model by application type

| Application | User authentication | Client authentication / how tokens are obtained |
|---|---|---|
| Web app with backend | OIDC at OP; backend validates ID token then creates app session. | Backend is usually a confidential client; authenticates at token endpoint using registered method. |
| Browser-based SPA | OIDC via browser; client verifies response per configuration. | Public client; uses Authorization Code + PKCE, no embedded client secret. Consider BFF to keep tokens server-side. |
| Mobile app | OIDC via system browser or appropriate user agent. | Public client; uses Authorization Code + PKCE, protects tokens using OS secure storage. |
| Backend service calling API on behalf of user | User authenticates via OIDC and grants permission to client. | Confidential client backend authenticates when exchanging code; access token represents delegated permissions. |
| Service calling service | Typically no user in the transaction. | Use Client Credentials or workload identity; token represents client/workload with limited permissions. |
| Widely distributed desktop app | User authenticates via OP. | Usually a public client; do not treat secrets packaged in the app as confidential; use PKCE. |

For a web app with a backend, frontend and backend may be two components with different trust boundaries. The frontend does not need to know the client secret; the backend holds credentials and tokens, while the browser receives a session cookie with appropriate protective attributes. For SPAs or mobile apps, PKCE binds the authorization code to the client's transaction. For service-to-service calls, workload identity helps the AS identify the workload without simulating a user.

## 11. Consolidated example: employee using an app and a background service

A company has a mobile task management app and a background report-aggregation service.

When an employee opens the app, the mobile app initiates an OIDC Authorization Code Flow with PKCE. The employee authenticates at the OP with a passkey and approves the needed scopes. The OP redirects the code back to the app. The app sends the code along with the verifier to the token endpoint; because the mobile app is a public client, it does not send a shared client secret. The AS checks PKCE, the code, and transaction bindings, then returns an ID token and an access token. The app validates the ID token to know the user logged in, then uses the access token to call the API. The API validates the token and checks the employee's permission to read tasks.

At night, the report-aggregation service runs automatically. No employee logs into this transaction. The service uses a registered workload identity to authenticate with the AS via its configured method and requests an access token via Client Credentials. The token represents the service and only has permission to write reports. The API logs the service as the calling principal, without attributing that action to the employee who used the app earlier.

Both transactions may access the same API system, yet the identities, grants, and permissions differ. If audit logs only record "called API" without distinguishing user and workload, the operations team will struggle to investigate who initiated an action, which component executed it, and which permissions were used.

## 12. Key principles to remember

1. User authentication answers "who is logging in?"; client authentication answers "which application is sending the request?".
2. `client_id` is the client's public identifier, not authentication proof and not a secret.
3. Public clients cannot reliably keep shared secrets; confidential clients can use protected secrets, private keys, or certificates.
4. In OIDC, the OP authenticates the user and the client validates the ID token; client authentication is a separate step, typically at the token endpoint.
5. Authorization Code with PKCE protects the code exchange. PKCE does not authenticate the user and does not replace confidential client authentication methods.
6. Client Credentials issues tokens for the client/workload itself, not creating a user login session.
7. Access tokens may represent user or client permissions depending on the grant and profile; APIs must verify the exact token, audience, and permissions.
8. Separate registrations, secrets, permissions, and logs per client so incidents can be scoped, revoked, and investigated clearly.

When designing an access flow, identify the user, client, issuer, and resource server separately; specify what each party must prove, to whom, and at which step. This separation ensures the system never confuses human login with software identity, while keeping API access permissions aligned with the granted principal and purpose.
