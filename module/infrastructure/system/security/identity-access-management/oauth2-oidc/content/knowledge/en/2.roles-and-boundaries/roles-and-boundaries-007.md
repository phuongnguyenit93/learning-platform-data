# Trust boundaries between client, provider, and API

## Context and objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Roles and boundaries** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; explore authorization codes, PKCE, scopes, access tokens, and ID tokens; validate tokens, manage sessions, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications.

This is protocol-level security content applicable across many platforms. The roles and boundaries below do not depend on Java, Spring, or Spring Security.

When an application uses OAuth 2.0 or OpenID Connect (OIDC), multiple components participate in one workflow without sharing the same privileges. The user interacts with the client; the client redirects to the provider; the provider authenticates the user and issues tokens; the API receives the token and decides whether to serve the request. Every time data or credentials cross a boundary between two components, it is a point where sender, recipient, purpose, and verification method must be clearly defined.

After this lesson, learners can:

- Identify the responsibilities and authority of users, browsers, OAuth clients, OpenID Providers/authorization servers, and resource servers.
- Explain which component trusts which token type, how it verifies it, and in which cases it rejects it.
- Distinguish a provider's authentication decision from an API's authorization decision.
- Analyze defects such as confusing ID tokens with access tokens, trusting client-sent data, overly broad redirect URI configurations, or validating tokens without checking the right audience.

## Components and responsibilities

OAuth 2.0 defines roles for granting access to resources. OIDC adds an identification and user authentication layer on top of OAuth. A system may deploy the authorization server and OpenID Provider within the same product, yet the logical responsibilities must still be separated.

| Component | Responsibility | What that component cannot unilaterally decide |
|---|---|---|
| Resource owner / user | Owns or controls data; logs in and approves permissions when requested. | Cannot self-create a valid token by sending an arbitrary `user_id` or claim. |
| User agent / browser | Renders login and consent pages and redirects between client and provider. | Not a trustworthy place to keep long-lived secrets; data returning via the browser must be validated. |
| OAuth client | Initiates authorization requests, receives authorization codes, exchanges codes for tokens, and uses tokens per their purpose. | Must not self-confirm users solely from UI data or grant API permissions to itself. |
| Authorization server (AS) | Authenticates clients per client type, authenticates users per policy, handles consent, and issues tokens per allowed grant. | Does not replace the resource server in enforcing all per-resource access policies. |
| OpenID Provider (OP) | OIDC provider role: supplies authentication results, ID tokens, and related endpoints/metadata. Usually the OP is also the AS. | Does not decide for the application all business role rules, record ownership, or API operation permissions. |
| Resource server / API | Protects resources, validates access tokens, and enforces scopes along with API access policies. | Should not accept an ID token as proof of authorization to call an API. |

In a small system, the AS, OP, and API may be operated by the same organization. In a large system, they may belong to different administrative domains. Operating multiple components under the same provider does not erase responsibility boundaries: tokens must still be issued to the right recipient and verified where they are used.

## Map of trust boundaries

The following diagram depicts an OIDC Authorization Code flow that calls an API. Paths passing through the browser are front-channel; code exchanges and token checks typically occur over direct connections between systems.

```mermaid
flowchart LR
    U[User] -->|enters credentials / interacts| B[Browser or user agent]
    B -->|requests application| C[OAuth client / RP]
    C -->|authorization request| B
    B -->|redirects to OP| P[OpenID Provider / Authorization Server]
    P -->|login and consent pages| B
    B -->|authorization response: code, state| C
    C -->|code + PKCE verifier| P
    P -->|ID token and access token| C
    C -->|access token| A[Resource server / API]
    A -->|JWKS or introspection when needed| P
    A -->|policy-checked data| C
```

Each arrow represents a boundary requiring protection. For instance, a browser may be affected by malicious extensions, injected JavaScript, or device-control software; therefore, not all data sent back by the browser can be treated as trustworthy. The client must verify state and bind transactions. The provider only issues codes/tokens after validating the request. The API only serves requests when the access token is valid and API policy permits it.

| Boundary | Data crossing | Questions to answer |
|---|---|---|
| User ↔ client | Login inputs, account choices, form data | Does the client handle sensitive data properly? Does it assume input data is always valid? |
| Client ↔ user agent ↔ provider | Authorization request, redirect URI, `state`, `nonce`, authorization code, and authorization errors | Does the redirect return to the right client? Does the response belong to the exact pending transaction? |
| Client ↔ token endpoint | Authorization code, PKCE verifier, confidential client authentication, and token response | Is the code exchanged by the right client and right redirect URI? Does the client store tokens securely? |
| Provider ↔ client | ID token, metadata, public keys, UserInfo | Does the client verify issuer, signature, audience, expiration, and nonce? |
| Client ↔ API | Access token and resource request | Was the token issued for this API? Are permissions sufficient for the specific action and object? |
| API ↔ provider | JWKS or introspection requests | Does the API use the right issuer and appropriate token status-checking mechanism? |

HTTPS protects confidentiality and integrity of data in transit, while authenticating TLS endpoints. HTTPS does not replace token validation, permission checks, redirect verification, or session protection at the application layer.

## Boundary between client and provider

### The client is the requester, the provider is the issuer

The client registers with the provider in advance. Registration details typically include client ID, client type, valid redirect URIs, client authentication method if any, and allowed configurations. Client ID is the application's public identifier; by itself it is not a password and does not prove the sender is the legitimate client.

For a **confidential client**, such as a web app with a backend, the server portion can hold client credentials and use them when calling the token endpoint. Secrets must remain inside a controlled server environment, never sent down to the browser or placed into public source code. For a **public client**, such as an SPA running entirely in the browser or a native app, users can inspect or extract code running on the device. Therefore, a client secret embedded in the application cannot be relied upon to prove client identity; Authorization Code + PKCE is the mechanism that binds the code to the initiated request.

The provider is the party that authenticates the user and decides whether to grant an authorization code/token based on policy, grant, client, scope, and consent. A client must never fabricate an ID token or access token by constructing a JWT with a payload resembling a real token. A token is only meaningful when issued by an issuer trusted by the recipient and passing all verification checks.

### Redirect is a sensitive interface point

In the Authorization Code flow, the provider redirects the browser back to the registered redirect URI along with the authorization code and `state`. The client needs to:

1. Use an exact registered redirect URI; never accept arbitrary addresses controlled by user or query parameters.
2. Generate an unpredictable `state` per transaction, store it bound to the session or transaction, and compare it upon receiving the callback.
3. For OIDC, generate a `nonce` and check the value in the ID token to bind the token to the sent authentication request.
4. Use PKCE with `S256`; keep `code_verifier` secret and send it only to the token endpoint when exchanging the code.
5. Process codes once, handle callback errors and expired transactions; avoid letting codes or tokens appear in logs, analytics, or shared URLs.

`state`, `nonce`, and PKCE protect different relationships. `state` binds the callback to the request initiated by the client and helps prevent CSRF in redirect flows. `nonce` binds the ID token to the OIDC request. PKCE proves the party exchanging the authorization code possesses the corresponding verifier. Using one mechanism does not make the other two redundant.

### The client must verify results from the provider

After exchanging the code, the client receives tokens according to the granted flow and scopes. When an ID token is present, the RP must verify it before using claims to establish a login identity. Splitting and reading a JWT payload is merely decoding, not verification.

The RP must check at minimum:

- Valid signature using the configured key and algorithm for the trusted issuer.
- `iss` matches the configured issuer exactly.
- `aud` contains the RP's client ID; check `azp` when multiple audiences exist or per applicable rules.
- `exp` is still valid and other time conditions are satisfied.
- `nonce` matches the pending transaction if the client sent a nonce.
- Additional conditions required by the application, e.g. `auth_time` when using `max_age`.

The client should discover OIDC metadata from a trusted issuer over HTTPS and fetch keys from the corresponding JWKS URI. Never choose an issuer or key URL based on unverified token contents or callback data. When the provider rotates keys, the client must update keys from metadata and handle retired key IDs safely.

The ID token proves the authentication result to the RP in the OIDC context. It is not a general license for every API. If the client calls the UserInfo endpoint, it sends the access token and checks that `sub` in the response matches the `sub` of the verified ID token.

## Boundary between provider and API

The provider and API can be two independent services. The provider issues access tokens according to audience and granted permissions; the API is the token consumer, responsible for validating tokens and enforcing access policies.

### The API validates access tokens per the API's contract

The API should only accept access tokens issued by a trusted issuer and intended for that API. The validation method depends on token format:

- **JWT access token:** the API verifies the signature using trusted keys, issuer, audience, expiration (`exp`), not-before (`nbf`) if present, and permission claims per the token profile used by the system. If the token follows the JWT access token profile, the API must follow that profile and related metadata.
- **Opaque access token:** the API cannot self-verify by decoding. The API can call a protected introspection endpoint to ask the provider whether the token is active and retrieve relevant information such as client, subject, scope, audience, or expiration per the deployment contract.

Not all access tokens are JWTs. The API should not guess the token format, attempt to decode opaque tokens itself, or mechanically apply the ID token's claim set to access tokens. Exact rules must follow the contract between the issuer and the resource server.

| Check at the API | Purpose |
|---|---|
| Issuer (`iss`) | Accept tokens only from a preconfigured trusted authorization server. |
| Audience (`aud`) | Ensure the token was issued for the current API, not another client or API. |
| Signature or introspection | Verify that the token was genuinely issued and remains valid under the mechanism in use. |
| Expiration and status | Reject expired, not-yet-valid, or revoked tokens if the mechanism allows checking. |
| Scope/permission | Check permissions required for the endpoint and action. |
| Subject/client context | Identify whether the token represents a user or client, depending on grant and token contract. |

The API should not only check that a token has a valid signature. A valid token with an audience intended for another API must still be rejected. Similarly, an unexpired token missing required scopes or failing resource policies must not be granted access.

### Scopes do not replace business authorization

Scopes express granted permission ranges at the level agreed upon by the provider and API, such as `projects.read` or `payments.write`. Scopes may permit calling a set of features, but the API must still decide whether the caller is authorized to operate on a specific object.

For example, a token with scope `projects.read` may allow calling the read-project endpoint. The API still needs to check whether the project belongs to an organization the user is a member of, whether the user has permission to view that project, and which data fields may be returned. If the API only checks scopes and skips resource ownership, a user could read someone else's data simply by changing an ID in the URL.

The API should also not trust `user_id`, `role`, `tenant_id`, or permission fields sent by the client in regular request bodies/headers. If such information is needed, the API must obtain it from the verified access token or trusted internal data sources/rules. Client-sent data can be input for lookup, but never self-sufficient proof of identity or permissions.

### Access tokens and ID tokens have different recipients

| Token | Issuer | Intended recipient | Usage |
|---|---|---|---|
| ID token | OpenID Provider | RP/client whose client ID is in `aud` | RP verifies the authentication result and identity claims. |
| Access token | Authorization server | Resource server/API designated in the audience or token contract | API verifies token and permissions before returning resources. |
| Refresh token | Authorization server | Client that was issued the token | Client sends to the token endpoint to request new tokens; never sent to business APIs. |

If an API accepts an ID token as an access token, the API may bypass audience validation for itself and mistake an authentication message intended for a client for resource access permission. If a client uses an access token as proof of login without OIDC rules, the client may misinterpret identity from a token designed for an API.

## Boundary between client and API

The client is the party calling the API and typically carries an access token with the request. However, the client is not the final authorization authority. The UI may hide buttons or screens based on known permissions to improve user experience; the API must still perform independent checks on every request.

A sample request:

```http
GET /v1/projects/project-42 HTTP/1.1
Host: api.example
Authorization: Bearer {access_token}
Accept: application/json
```

The API must validate the token and permissions before returning data. Never put bearer tokens in query strings, URLs, navigation parameters, or contents that could be widely logged. A bearer token can be used by anyone holding it, so it must be protected in memory, logs, transit channels, and storage.

Measures to protect the client–API boundary:

- Transmit tokens only over HTTPS and place them in the `Authorization` header per API conventions.
- Restrict token audience, scope, and lifetime to what is necessary.
- Do not write full tokens to logs, traces, error reports, or analytics tools.
- Check permissions on every endpoint and every object; do not rely on the UI hiding functionality.
- Consider sender-constrained tokens such as mTLS or DPoP when supported by the threat model and platform, to reduce the ability to use a token stolen from another device.
- For browsers, configure CORS appropriately, but do not treat CORS as an authentication or authorization mechanism. CORS mainly controls whether JavaScript from another origin may read the response; it does not block every request type or replace access token validation at the API.

## Difference between login session and API access rights

OIDC helps the RP verify that the user was authenticated by the provider. After this step, the RP typically creates its own application session. That session may use a browser cookie or a storage mechanism suitable for the platform. The API still validates the access token every time it receives a request.

The following three states are not identical:

1. **Session at the provider:** whether the user is still logged in with the OP.
2. **Session at the client/RP:** whether the application currently considers the user logged in.
3. **Access rights at the API:** whether the access token is valid and the specific action is allowed by API policy.

A user may log out of an application while the SSO session at the provider remains active. An issued access token may remain valid for some time even after the RP session is destroyed. Conversely, a user may still have an application session while the API rejects requests because the token expired, was revoked, or lacks permissions. Logout design needs to address local sessions, tokens, and provider sessions under clear policies.

Refresh tokens belong to the relationship between client and authorization server. The client uses them at the token endpoint to obtain new access tokens; business APIs do not receive refresh tokens. If a refresh token is leaked, an attacker can maintain access longer, so secure storage, scope limitation, rotation or appropriate sender constraints, and revocation on anomalous reuse detection are needed.

## Public clients, confidential clients, and platforms

| Application type | Key boundaries | Design direction |
|---|---|---|
| Web with backend | The backend can keep client credentials and tokens; the browser should only hold the necessary session. | Backend performs code exchange, validates ID tokens, and manages tokens. Session cookies need `Secure`, `HttpOnly`, appropriate `SameSite`, and CSRF protection. |
| SPA | Code and memory running in the browser can be observed by users or malicious same-origin code. | Treat the SPA as a public client, use Authorization Code + PKCE; consider Backend-for-Frontend so tokens remain on the backend and the browser uses a session cookie. Mitigate XSS impact via content controls and minimizing browser-side tokens. |
| Native/mobile app | The device and app can be inspected; embedded secrets can be extracted. | Use the system browser, Authorization Code + PKCE, app-bound redirect URIs, and OS secure storage. Do not use embedded WebViews to collect provider passwords. |
| Service calling service | Not necessarily an end user; workload identity and workload permissions are central. | Use an appropriate grant like Client Credentials when no user is involved; manage separate workload credentials, audience, and scopes. Do not interpret client-only tokens as user identities. |

An API may receive tokens from multiple clients, but it must clearly define which clients may call the API, which scopes are granted, and whether users must be distinguished from workloads. Do not grant broad permissions to all clients simply because they share one provider.

## Common boundary violation scenarios

| Scenario | Violated boundary | Mitigation |
|---|---|---|
| Client sends `user_id` itself in request and API uses that value as identity | Client is self-asserting user identity | API validates access token, derives subject from trusted source, and checks resource permissions. |
| API accepts any JWT with a valid signature | API fails to check issuer/audience and token contract | Bind trusted issuer, API audience, valid algorithms/keys, expiration, and permissions. |
| API uses ID token to permit calling an endpoint | Confuses token meant for RP with token meant for resource server | Accept only access tokens suited for the API; check audience and scopes. |
| Client decodes ID token and trusts claims without verifying signature | Client treats unverified data as proof | Use trusted OIDC/JWT libraries, verify signature and all required claims. |
| Redirect URI uses wildcards or redirects to a URL provided by request | Attacker may receive authorization code or response | Register specific URIs, match exactly, and eliminate open redirects. |
| Embedding client secret in SPA/mobile | Secret resides within the end user's control domain | Treat the app as a public client, use PKCE; move token handling to backend if credentials must be kept. |
| Relying on CORS to protect an API | CORS is mistaken for authentication or authorization | Validate tokens and permissions at the API; CORS configuration is only a browser access-control layer. |
| Checking only scopes without checking record-level permissions | Broad API permission treated as permission over all resources | Enforce authorization by object, tenant, ownership relationship, and action. |
| Sending refresh token to business API | Token crosses the wrong boundary and risks exposure | Send refresh tokens only to the authorization server's token endpoint; APIs receive only access tokens. |

## Walkthrough example: analyzing a read-project request

Suppose a user logs into a task management app using OIDC. The app needs to read project `project-42` via an API.

1. The app redirects the user to the OP with scope `openid profile` and API scope `projects.read`, while generating `state`, `nonce`, and a PKCE challenge.
2. The OP authenticates the user, handles consent per policy, and returns an authorization code. The client verifies state and exchanges the code with the PKCE verifier.
3. The client validates the ID token from the OP, including signature, issuer, audience, expiration, and nonce. The client links identity using the `(iss, sub)` pair within the issuer's scope.
4. The client sends the access token to the API. The API verifies that the token was issued by a trusted issuer, has audience for the API, is still valid, and carries scope `projects.read`.
5. The API extracts the subject or client context from the verified token, then checks whether the user belongs to the tenant of `project-42` and has permission to read that project.
6. Only when all checks succeed does the API return data. If the token is valid but the user lacks permission on the project, the API must still deny it.

In this example, the OP confirms the authentication result and grants requested permissions; the RP verifies identity and manages the application session; the API validates the access token and enforces policies on the resource. No component can replace the responsibility of another.

## Key principles to remember

- The client requests permissions and uses tokens; the provider authenticates, processes authorization, and issues tokens; the API consumes access tokens and protects resources.
- OIDC ID tokens are for the RP/client to verify authentication results. OAuth access tokens are for the resource server/API to control access. Refresh tokens must only be sent to the token endpoint.
- Tokens must be checked for issuer, audience, expiration, signature or introspection, and token-type contract. A valid signature alone is insufficient.
- Consent and scopes define granted breadth; the API must still check business permissions on individual resources and actions.
- Browsers, user devices, and client-sent data are domains that must be treated as untrusted input. HTTPS, CORS, or hiding UI buttons do not replace server-side authentication and authorization.
- Sessions at the provider, sessions at the application, and access rights at the API have different lifecycles; login, refresh, revocation, and logout designs must account for each domain.
