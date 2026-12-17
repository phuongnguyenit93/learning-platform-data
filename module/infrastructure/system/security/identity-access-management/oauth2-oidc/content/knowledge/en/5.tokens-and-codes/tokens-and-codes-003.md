# Refresh Tokens and the Ability to Obtain New Access Tokens

## Lesson Objectives

After this lesson, learners can explain what refresh tokens are used for, describe how a client exchanges a refresh token for a new access token, distinguish the lifecycle of an access token from that of a refresh token and a login session, recognize refresh token rotation and reuse detection, and select safe storage, revocation, and error-handling approaches for web, mobile, and service applications.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module focuses on identity security and access management: distinguishing OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication; exploring authorization codes, PKCE, scopes, access tokens, and ID tokens; token verification, session management, consent, refresh, and revocation; and defenses for web, mobile, and service applications. The content is at the general protocol and security architecture level, independent of any programming language or framework.

## Why Are Refresh Tokens Needed?

An access token allows a client to call a resource server within the granted scope and lifetime. Because an access token is sensitive information, providers typically set a relatively short lifetime to limit the window in which a stolen token can be abused.

If an access token expires after a short period, users should not have to log in and grant consent again every time the application needs to continue accessing resources. A **refresh token** solves this problem: the client sends the refresh token to the authorization server's token endpoint to request a new access token under the previously approved grant.

A refresh token is not a token used to call APIs. It is a credential sent to the authorization server, typically over HTTPS back-channel communication, to continue a previously granted permission. A resource server should not receive refresh tokens, and a client must not send one in the `Authorization` header when calling APIs.

## Distinguishing Access Tokens, Refresh Tokens, and ID Tokens

| Token Type | Purpose | Where Sent / Used | Lifecycle and Notes |
|---|---|---|---|
| Access token | Grants access to resources within a defined scope and audience. | Client sends to the resource server/API according to API requirements. | Usually shorter-lived than a refresh token. May be a JWT or an opaque token. |
| Refresh token | Requests a new access token under an already granted authorization. | Client sends to the authorization server's token endpoint. | May live longer than an access token, but can still expire, be revoked, or be bound to a client/device. Requires strict protection. |
| ID token | Carries information about the user authentication result in OIDC. | Client receives and verifies according to OIDC rules. | Not used to call APIs and not used as a replacement for refresh tokens. Refreshing an access token does not mean an old ID token is renewed. |

Access tokens and refresh tokens serve two different roles in OAuth 2.0. The ID token belongs to the OIDC authentication layer. Receiving a refresh token does not mean the client performed a new user authentication or is permitted to expand the granted permissions.

Refresh tokens are often opaque strings, though the exact format depends on the authorization server. The client should treat it as a secret even if it cannot decode or read its contents. Never rely on whether a token looks like a JWT or a random string to determine its sensitivity level.

## Flow for Exchanging a Refresh Token for a New Access Token

After the user logs in and grants permissions, the authorization server may issue an access token along with a refresh token. When the access token expires or is close to expiring, the client executes a refresh grant at the token endpoint.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>API: Call API with access token
    API-->>C: Token expired (e.g., HTTP 401)
    C->>AS: POST token endpoint with grant_type=refresh_token
    AS->>AS: Validate refresh token, client, and grant
    AS-->>C: New access token, possibly with new refresh token
    C->>C: Update stored tokens
    C->>API: Retry API call with new access token
    API-->>C: Return resource if token is valid
```

Typical steps:

1. **Receive initial tokens.** After the Authorization Code Flow or another suitable grant, the client receives an access token. The authorization server may additionally issue a refresh token depending on policy, client type, scopes, consent, and provider configuration.
2. **Track the access token.** The client knows the token lifetime via the `expires_in` field in the token response or system-managed expiration metadata. If the access token is a JWT, the `exp` claim may provide the expiration timestamp, though the client must still adhere to the contract of the authorization server and API.
3. **Send the refresh request.** The client sends `grant_type=refresh_token` along with the refresh token to the token endpoint over HTTPS. A confidential client authenticates using its registered method; a public client does not send a client secret embedded in the application.
4. **Authorization server validates.** The server verifies that the token exists, is still valid, has not been revoked, belongs to the appropriate grant, and is used by the proper client per policy. The server may additionally check sender constraints, scopes, or allowed resources.
5. **Receive the response.** If valid, the server issues a new access token and may issue a new refresh token. The client must follow token replacement rules if the server performs rotation.
6. **Update and continue.** The client stores the new access token and the new refresh token if issued, then retries the API call using the new access token. Do not send the refresh token to the resource server.

## Request and Response Structure

A refresh token request typically uses `application/x-www-form-urlencoded`:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_CREDENTIALS

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_VALUE
```

The `Authorization` header in the example applies only to confidential clients registered with the `client_secret_basic` method; the illustrative values are not real credentials. Public clients do not have a client secret to send. Depending on configuration, the client may need to include `scope` to request a narrower scope or resource details according to mechanisms supported by the provider.

A successful response may look like:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "NEW_REFRESH_TOKEN",
  "scope": "calendar.read"
}
```

The fields in the example are placeholder data. `expires_in` indicates the access token lifetime in seconds. `scope` reflects the granted scope if the server returns this field. A new `refresh_token` may appear when the authorization server applies rotation or a token re-issuance policy.

According to OAuth 2.0, if the server issues a new refresh token in the refresh response, the client must discard the old refresh token and replace it with the new one. If the response does not contain a new `refresh_token`, the client continues using the old token per server policy; do not delete it or fabricate a new token on your own. Read the provider's contract carefully and handle successful responses that do not return a new refresh token.

## Permissions Granted During Refresh

A refresh token represents a grant already issued by the authorization server. It is not a way for the client to self-expand permissions. The client can only request scopes aligned with the original grant and server policy.

- If the client does not send `scope` in the refresh request, the server typically applies the scope associated with the refresh token/grant according to OAuth rules and provider policy.
- If the client sends `scope`, the requested scope must fall within what was previously granted by the resource owner. The client can request a narrower scope when only a subset of permissions is still needed.
- A client must not use a refresh token to add new scopes or request permissions beyond initial consent. Obtaining new permissions generally requires a new authorization flow and appropriate consent.
- Some systems bind tokens to specific resources or audiences. On refresh, the client must obey resource constraints and the provider's token issuance policy.

For example: a user granted `calendar.read` and `profile`. Later, the calendar feature no longer needs profile information. The client can continue using a narrower scope if the provider supports it. The client cannot add `calendar.write` simply by sending that scope in a refresh request.

## When Does an Authorization Server Issue a Refresh Token?

OAuth 2.0 does not require every access token issuance to include a refresh token. The authorization server decides based on client type, grant, security policy, consent, long-lived access needs, and provider capabilities.

For user-facing applications, a refresh token is often issued in an Authorization Code Flow when permitted by the provider and when the client requests extended access. In OIDC, the `offline_access` scope is used to request permission to receive a refresh token for non-interactive user access; the OpenID Provider may require explicit consent or apply its own conditions per OIDC and its policies. Sending `offline_access` does not guarantee that the provider will issue a refresh token.

For public clients such as SPAs or mobile apps, the authorization server must apply risk mitigations if it issues refresh tokens. Common mitigations include refresh token rotation or sender-constrained refresh tokens, absolute and idle lifetimes, scope/resource restrictions, and revocation capabilities. Long-lived refresh tokens should not be issued to every client just to avoid asking the user to log in again.

## Refresh Token Rotation

**Refresh token rotation** is a mechanism in which on every successful refresh, the authorization server issues a new refresh token and invalidates the old one. The client must replace the old token with the new one immediately upon receiving the response.

Example:

```text
Before refresh:
  Client holds RT-1
  Server accepts RT-1

Client sends RT-1 to token endpoint

After successful refresh:
  Server issues AT-2 and RT-2
  Server invalidates RT-1
  Client stores AT-2 and RT-2, deletes RT-1
```

Rotation reduces the value of a stolen refresh token: once the legitimate token is used, the old copy becomes unusable. If both an attacker and the legitimate client attempt to use the same refresh token, the authorization server can detect reuse of the old token. Depending on implementation, the server may revoke the entire token family or related grant and require the user to re-authenticate.

Rotation must be executed as an atomic update operation on the client side. If the client receives the new token but keeps the old token stored, the next refresh may fail. If the client deletes the old token before saving the new one and the app crashes mid-operation, the user may have to log in again. Therefore, the new token should be persisted successfully before removing the old one using a safe storage mechanism, while avoiding uncontrolled concurrent refreshes of the same token by multiple processes.

## Detecting Refresh Token Reuse

When rotation is enabled, an old refresh token being resent after it has already been replaced can be a sign that the token was copied. For example, the legitimate client used RT-1 to obtain RT-2; later, another party reuses RT-1. The authorization server cannot always tell which party is legitimate, so a safe policy may revoke the entire token family associated with that grant.

This introduces a trade-off: a synchronization bug on the client can look like token theft. Applications need to:

- Ensure only one refresh flow is active at a time for the same token or session.
- Synchronize refresh token updates when multiple tabs, processes, workers, or devices share state.
- Avoid automatically retrying indefinitely with a refresh token that was just rejected.
- When receiving an error indicating the refresh token is no longer valid, terminate the related session per policy, clear old credentials, and require re-login if necessary.
- Log abnormal events without writing token values into logs.

For multi-tab or multi-instance applications, a locking or coordination mechanism may be needed so one refresh completes and updates the new token before another process uses it. Synchronization design must account for timeouts and network errors: the client does not always know whether the server already processed the refresh when the connection drops mid-flight. When the outcome is uncertain, avoid arbitrarily resending the old token repeatedly; follow the provider's recovery policy and require the user to log in again if needed.

## Refresh Token Lifetime and Lifecycle

A refresh token may live longer than an access token, but it is not a permanent secret. An authorization server can enforce several limits:

- **Absolute lifetime:** a fixed expiration timestamp from when the token or grant was created.
- **Idle lifetime:** expires if the token is not used within a given period.
- **Rotation:** the old token becomes invalid after being replaced by a new token.
- **Grant/session policy:** the token is revoked when the user revokes consent, an administrator disables the account, or the login session is terminated per policy.
- **Risk-based revocation:** the token is invalidated when anomalous behavior or a security incident is detected.

A successful refresh does not necessarily extend the login session at the OpenID Provider, does not guarantee renewal of the ID token, and does not mean the user is still actively interacting. A refresh token only allows continuing previously granted permissions under server-defined conditions. Applications must distinguish token lifetime, local session lifetime, and login state at the provider.

## Storing and Protecting Refresh Tokens

A refresh token can allow obtaining new access tokens over an extended period, so if stolen it can be more dangerous than a short-lived access token. Storage depends on application type and threat model:

| Application Type | Common Protection Approach | Risks to Address |
|---|---|---|
| Web with backend/BFF | Keep refresh tokens server-side in controlled storage; browser holds only a secure session cookie. | Token leakage via logs, backups, server access, or abused BFF endpoints; requires CSRF protection and session management. |
| SPA | Avoid storing refresh tokens in the JavaScript environment; if supported by the provider, consider BFF. If the SPA holds tokens directly, require rotation or sender constraints and appropriate lifetimes. | XSS or third-party JavaScript can steal the token; local storage persists long-term and can be read by same-origin scripts. |
| Mobile | Store in OS-provided secure storage when possible, restrict access permissions, and protect the device. | Rooted/jailbroken devices, insecure backups, debugging, logs, or shared devices can leak tokens. |
| Background services | Store in a secret manager or workload credential store; restrict permissions by service identity. | Leakage via config files, images, logged environment variables, overly broad workload permissions, or deployment pipelines. |

General principles:

- Send refresh tokens only to the token endpoint of a trusted issuer over HTTPS.
- Do not place refresh tokens in URLs, query strings, fragments, inappropriate cookies, or analytics data.
- Do not write tokens into logs, crash reports, telemetry, error screenshots, or support messages.
- Encrypt data at rest where appropriate and restrict which components can read the token.
- Do not share refresh tokens across multiple clients or environments unless explicitly designed for that by the provider.
- Upon logout or disconnection, delete client-side tokens and call the appropriate revocation mechanism if needed.

Encrypting tokens at rest does not solve every risk: the application still has to decrypt them to use them, so access control, XSS protection, process isolation, device security, and log hygiene remain critical.

## Refresh Token Revocation and Logout

Users or administrators may need to terminate an application's access. OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to ask the authorization server to revoke tokens. Providers may support revoking refresh tokens, access tokens, or related tokens depending on policy.

When a user disconnects an application, the process typically includes:

1. Stopping new API requests using that connection's credentials.
2. Sending the refresh token to the revocation endpoint if the provider supports it and the client has sufficient credentials to do so.
3. Deleting the refresh token, access token, and related session/token data from client storage.
4. Clearing or terminating the application session as requested by the user.
5. Updating the connection state so the application does not keep trying to refresh with the revoked token.

Revoking a refresh token can prevent the client from obtaining new access tokens, though it does not always make currently valid access tokens disappear immediately. If the resource server verifies JWTs purely locally, a token may continue to be accepted until expiration unless additional revocation or state checks exist. Therefore, systems need reasonable access token lifetimes and a revocation strategy aligned with security requirements.

Logging out of an application also does not automatically log out of the OpenID Provider or revoke all grants. Applications must clearly distinguish and implement local session deletion, provider session termination, and access permission revocation.

## Handling Errors During Refresh

The token endpoint may return errors because the refresh token has expired, been revoked, is invalid, does not belong to the client, no longer matches the grant, or because client authentication failed. Common errors:

| Error | Common Meaning | Handling Approach |
|---|---|---|
| `invalid_grant` | The refresh token is invalid, expired, revoked, mismatches grant/client, or cannot be used in the current transaction. | Do not retry indefinitely. Delete or mark the token unusable per policy, check state, and require re-login when needed. |
| `invalid_client` | Client authentication failed or client credentials are invalid. | Check authentication method and client configuration on the trusted side; do not log secrets. |
| `invalid_scope` | The requested scope is invalid or exceeds granted permissions. | Use the originally granted scope or request new permissions through an appropriate authorization flow. |
| `temporarily_unavailable` or network error | The provider or connection is temporarily unavailable. | Apply bounded retries with backoff and jitter; avoid concurrent refresh across multiple processes. Determine transaction outcome before retrying the old token. |

Not every HTTP 401 error from an API means the access token has expired. The API may reject due to wrong audience, missing scope, a revoked token, or access policy. The client needs to inspect error codes and response details according to the API contract; do not automatically refresh in every case, as that can mask configuration errors or create request loops.

If a refresh token is no longer valid, the safe user experience is usually to terminate the necessary session and route the user back to the login flow. Do not try to recover by relaxing checks, accepting old tokens, or requesting broader permissions.

## Example: Long-Running Calendar Reading Application

A user connects a calendar app to their provider account. The app requests calendar read scope and, if supported by the provider and approved by the user, offline access to receive a refresh token. After Authorization Code Flow with PKCE, the backend receives a short-lived access token and a refresh token.

When the access token expires, the backend sends the refresh token to the token endpoint. The provider validates the token and issues a new access token along with a replacement refresh token. The backend updates its token store atomically and calls the calendar API with the new access token. The browser holds only the application session cookie and never receives the refresh token.

Later, the user visits the connection management page and revokes the app's permissions. The backend stops using the tokens, calls the revocation endpoint if available, deletes stored tokens, and marks the connection disconnected. If an old refresh token is reused after rotation, the provider may revoke the related token family; the application logs the event and prompts the user to re-authenticate.

## Common Misconceptions

**"A refresh token is a long-lived access token."** Incorrect. Refresh tokens are sent to the authorization server to request new access tokens; resource servers do not accept refresh tokens to grant access to resources.

**"With a refresh token, the user will never have to log in again."** Incorrect. Tokens can expire, be revoked, trigger reuse detection, or be invalidated by account and provider policies.

**"Refresh token rotation only needs to be enabled on the server."** Incorrect. The client must accurately replace the old token with the new one, synchronize processes, and handle lost responses. If the client reuses an old token, the server may treat it as a sign of theft.

**"A successful refresh means consent has been expanded."** Incorrect. Refresh continues an existing grant. To obtain new scopes, the client usually must run a new authorization flow and obtain appropriate consent.

**"Revoking a refresh token invalidates all access tokens immediately."** That cannot be assumed by default. The validity of existing access tokens depends on how the resource server verifies tokens and what revocation mechanisms are deployed.

## Self-Check

1. Why do access tokens typically have short lifetimes while refresh tokens can live longer?
2. Which component is a refresh token sent to? Why must it not be sent to the resource server?
3. If the authorization server returns a new refresh token, how must the client handle the old token?
4. How does refresh token rotation help detect token theft and reuse?
5. Why can multiple tabs or processes refreshing the same token concurrently cause errors?
6. Does revoking a refresh token guarantee that already-issued access tokens are invalidated immediately? Why or why not?
7. Where should a backend web app, SPA, and mobile app store refresh tokens, and what needs to be protected?

When designing a refresh mechanism, determine who is permitted to hold the refresh token, which grant and issuer it belongs to, its lifetime and rotation policy, how token updates are synchronized, and what happens when the token expires or is revoked. A secure refresh flow must protect refresh tokens as high-value credentials while allowing the application to end sessions and prompt the user to re-authenticate when the token can no longer be trusted.
