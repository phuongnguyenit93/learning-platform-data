# Offline Access and Conditions for Issuing Refresh Tokens

In OpenID Connect (OIDC), the **offline_access** scope indicates that the client wants the ability to continue accessing resources when the user is not present at the OpenID Provider (OP). This mechanism is commonly used for background synchronization, completing user-authorized jobs, or updating data on a schedule. To enable this, the authorization server may issue a **refresh token** to the client. The client uses the refresh token at the token endpoint to request a new access token without requiring the user to log in again for each access.

Requesting offline access is not synonymous with indefinite access rights. The offline_access scope does not by itself grant permission to read every API, does not guarantee a refresh token will be issued, and does not bypass consent, time limits, risk policies, or revocation capabilities. The authorization server decides whether to issue a refresh token based on protocol requirements, consent, and system policies.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, it is important to understand the boundary between OIDC authentication, OAuth 2.0 authorization, UserInfo data, and background access permissions. This lesson applies to web, SPA, mobile, and service applications, independent of Java or any specific framework.

## What Needs Does Offline Access Solve?

Normally, access tokens have a finite lifetime. When a token expires, the client needs to obtain a new token. If the user is actively interacting, the application can send them through the authorization flow to re-authenticate and re-approve. However, some tasks need to keep running when the user closes the app or is absent:

- A calendar app syncing events that the user has permitted.
- A storage app finishing an upload or processing a previously initiated background task.
- An integration service periodically fetching new data from a partner API within granted scope.
- A task management app updating statuses of scheduled items.

In these scenarios, the client may need a refresh token. A refresh token lets the client request a new access token at the authorization server without requiring direct user participation every time. That increases risk if the refresh token is stolen, so refresh tokens are usually protected more strictly than access tokens and have separate lifecycle policies.

Offline access does not mean the application is permitted to perform any arbitrary action while the user is absent. Every API request must remain within the granted scopes, audience, resource permissions, and policies. If a task needs new permissions or exceeds the initial consent scope, the client must return to an appropriate authorization flow.

## What Does the offline_access Scope Mean?

OIDC defines the **offline_access** scope for a client to request access when the End-User is not present at the OP. It is a signal in the authorization request for the OP to consider issuing a refresh token according to OIDC rules and its own policies.

An authorization request may include scopes such as:

- **openid**: requests OIDC authentication.
- **profile** or **email**: requests profile claim groups if needed by the feature.
- **calendar.events.read**: example provider-defined API scope for reading calendar events.
- **offline_access**: requests the ability to obtain new access tokens when the user is not present.

API scopes in the example are application conventions, not mandatory standard OAuth scopes. Offline access also does not replace API scopes. For instance, a client needs both offline_access and calendar.events.read if it wants to sync calendars while the user is absent. Offline_access expresses the need to maintain token-refresh capability; calendar.events.read expresses the requested API action.

Requesting a scope does not mean the OP must grant it. The OP may grant fewer permissions, deny offline access, require user consent, or apply restrictions based on client type, account, tenant, risk level, and organizational policy.

## OIDC Conditions When Requesting Offline Access

OIDC Core specifies several important conditions when a client requests offline access:

1. The authorization request must include the **openid** scope since this is an OIDC request.
2. Offline access requests use the Authorization Code Flow with response type **code**. Clients should not request offline access in flows returning tokens directly via the front channel.
3. The OP must ensure appropriate consent for issuing a refresh token. Typically, the client sends **prompt=consent** to ask the OP to explicitly display or process consent. The OP may apply other conditions if it already has a valid basis to process consent under its policies.
4. The OP retains the authority to decide whether to issue a refresh token. The offline_access scope is a request, not an issuance guarantee.
5. The client must protect the refresh token and send it only to the token endpoint of the trusted authorization server.

General example of authorization request parameters:

> response_type=code  
> scope=openid offline_access calendar.events.read  
> prompt=consent  
> state=[random transaction value]  
> code_challenge=[PKCE challenge]  
> code_challenge_method=S256

Clients must check OP metadata and documentation to know which response types, grant types, and PKCE methods are supported. For new applications, use the Authorization Code Flow with PKCE; public clients cannot keep a shared client secret confidential.

## Consent for Offline Access Must Be Transparent

Consent for offline access differs from an ordinary one-time login approval in that the application can continue making requests after the user leaves. Users need to understand which application will continue accessing, which data or features are used, and how to stop access.

The consent UI should explain:

- Name of the application or service being granted permissions.
- Resources and API operations the application requests, such as reading calendar events.
- Why the application needs to run while the user does not have it open.
- Types of background tasks performed and expected frequency if applicable.
- How the user can review or revoke granted permissions.

Do not use a generic phrase like "stay signed in" to disguise background access permissions. Users must distinguish keeping an app UI session alive from allowing the app to continue calling APIs. An app can keep a UI session without offline access; conversely, a background job may need a refresh token even when the user has no UI open.

Consent is not a permanent license. Users can revoke permissions; the OP can revoke refresh tokens; the client can be disabled; organizational policies can change. Applications must handle these cases and notify appropriately when background tasks are no longer permitted.

## When Does an Authorization Server Issue a Refresh Token?

OAuth 2.0 allows an authorization server to issue a refresh token but does not require issuing one in every token response. Issuance depends on grant type, client type, scopes, consent, security policies, and provider capabilities.

Conditions commonly evaluated:

| Condition | Why it matters |
|---|---|
| Client is registered and its type is properly identified | The OP needs to know whether the client is public or confidential and apply corresponding protections |
| Client requests offline_access in OIDC | Signals the need for access when the user is not present |
| Valid consent exists | The user or organizational policy approved continued access by the application |
| Authorization Code Flow is used | Enables back-channel token issuance bound to a verified transaction |
| PKCE is enforced for public clients | Reduces the risk of authorization code theft and unauthorized exchange |
| Requested scopes and resources are valid | The refresh token must not expand permissions beyond the granted authorization |
| Account and risk policies allow it | The OP may restrict offline access by account state, risk level, or governance requirements |
| Client has appropriate credential storage | Refresh tokens are longer-lived credentials than access tokens and require protection |

Some providers require specific client types, pre-approved API access, or consent configuration before issuing refresh tokens. These conditions vary by OP; clients must rely on the provider's official metadata and documentation, not guess that simply adding offline_access guarantees receiving a refresh token.

With Client Credentials, a service may receive a refresh token under the authorization server's specific policy, though this should not be assumed by default. This grant represents a client/workload rather than an interactive user. Whenever possible, a service can obtain a new access token via client authentication per its designed workflow instead of assuming End-User offline consent.

## Where Are Refresh Tokens Used?

Refresh tokens are sent only to the authorization server's token endpoint. Never send a refresh token to the UserInfo endpoint, resource servers, or business APIs. Resource servers accept only access tokens intended for their audience.

Example refresh token request:

> POST /token  
> grant_type=refresh_token  
> refresh_token=[current refresh token]  
> client_id=[registered client]

Confidential clients must authenticate at the token endpoint using their registered method, such as a protected client secret or private_key_jwt. Public clients do not have a confidential client secret; authorization servers must enforce appropriate protections such as refresh token rotation or sender-constrained refresh tokens.

If the request is valid, the authorization server may return a new access token and may return a new refresh token. If the refresh token is no longer valid, was revoked, expired, or does not belong to the calling client, the token endpoint rejects the request, typically with an invalid_grant error. The client must stop background tasks and prompt the user to perform a new authorization flow when needed.

## Refresh Token Rotation and Replay Detection

Refresh tokens typically remain valid longer than access tokens. If a refresh token is copied, an attacker could use it to request new access tokens. A common safeguard is **refresh token rotation**:

1. The client sends the current refresh token to the token endpoint.
2. The authorization server validates the token and grant.
3. The server issues a new access token along with a replacement refresh token.
4. The old refresh token is invalidated.
5. The client securely stores the new refresh token and deletes the old one from active storage.

If an old token is reused after rotation, the authorization server may treat this as a sign that the refresh token was copied. The server may revoke the entire token family associated with the grant or require re-authentication. Specific behavior depends on policy and implementation.

Clients must handle rotation carefully when multiple tasks run concurrently. Two concurrent refresh requests using the same old token can cause the second request to be flagged as a replay. Applications should synchronize refresh operations so only one refresh executes per credential at a time, and persist the new token atomically.

Sender-constrained refresh tokens are another option: the token is bound to a key or certificate that the client must prove possession of. Mechanisms like DPoP or mutual TLS can reduce the value of a standalone stolen token. This is an additional safeguard; the client must still protect keys and the authorization server must verify proofs.

## Lifetimes and Usage Policies for Offline Access

Refresh tokens should not exist indefinitely simply because an application needs to run in the background. The authorization server and client must align on lifecycle policies:

- **Idle timeout**: revoke or invalidate a refresh token if unused for a period of time.
- **Absolute lifetime**: cap total lifetime from issuance, regardless of how frequently the token is used.
- **Rotation**: replace the token on each refresh and detect reuse of old tokens.
- **Reauthentication**: require the user to re-authenticate after a period of time or before sensitive operations.
- **Consent renewal**: require the user to re-confirm when purpose, scopes, or offline access policies change.
- **Revocation**: allow users, administrators, or the system to revoke grants when no longer needed or upon signs of risk.

Clients should run background tasks only at needed frequencies, avoiding continuous refreshing or requesting new tokens prematurely. While an access token remains valid, the client can keep using it for the appropriate resource server. Only when the token expires should the client perform a refresh per policy.

If a user logs out of the UI, the application must clearly define whether background tasks continue running. Logging out of a UI session does not automatically revoke refresh tokens or offline consent. If the product offers a "stop background sync" option, that option must halt tasks, delete local credentials, and call revocation mechanisms if supported.

## Differences by Client Type

| Application type | How to handle offline access and refresh tokens |
|---|---|
| Web with backend | The backend can store refresh tokens server-side in a secure vault, bound to user/client and encrypted at rest; the browser holds only a session cookie |
| SPA | Refresh tokens in browser environments carry high risk due to XSS; consider backend-for-frontend or OP-recommended mechanisms. If issued to public clients, rotation or sender constraints are needed per policy |
| Mobile | Store refresh tokens in OS secure storage; use Authorization Code + PKCE via the system browser; handle lost devices, logout, and revocation |
| Service-to-service | Determine whether tokens represent a workload or delegated user; use appropriate client authentication. Do not assume End-User consent or refresh tokens in every grant |

Never embed a client secret in an SPA or mobile application package. PKCE protects the authorization code in the Authorization Code Flow, but does not by itself protect a refresh token after issuance. Each platform needs appropriate storage, access control, and incident handling.

## Error Handling and Permission Revocation

When a refresh token is rejected, the client must not loop requests infinitely. Common scenarios:

| Situation | Appropriate action |
|---|---|
| Refresh token expired or revoked | Stop background tasks; ask the user to log in and re-grant permissions if they wish to continue |
| User revoked consent | Stop background access, delete local tokens, and handle stored data per policy |
| Client disabled or credentials invalid | Report operational error; do not retry using another secret or client ID |
| Rotation detected old token reuse | Treat as a credential incident; invalidate grant per policy, require re-authentication, and investigate |
| New scope exceeds granted permissions | Initiate a new authorization request and obtain appropriate consent; do not attempt to expand the current refresh token |

Authorization servers may support a revocation endpoint per RFC 7009. Clients call this endpoint with the refresh token or access token per advertised capabilities and authenticate the client when required. Revoking a refresh token normally prevents obtaining new access tokens; already-issued access tokens may remain valid until expiration if resource servers lack state checks or immediate revocation mechanisms.

Applications must distinguish deleting a refresh token on the device from revoking the token at the authorization server. Deleting a local copy does not invalidate a copy an attacker previously extracted. When true termination of access is needed, use revocation mechanisms or OP-supported governance workflows.

## Example: Syncing a Calendar When the User Is Not Using the App

A calendar app wants to sync new events every hour:

1. The user logs in via the Authorization Code Flow with PKCE.
2. The client requests scopes openid, calendar.events.read, and offline_access. The app clearly explains that sync tasks may run while the user does not have the app open.
3. The OP authenticates the user, handles consent, and evaluates offline access issuance policies.
4. The client exchanges the authorization code at the token endpoint. The OP may return an access token and a refresh token; if no refresh token is issued, the client must not assume indefinite background sync rights.
5. The backend or mobile app stores the refresh token in platform-appropriate secure storage, limits read access, and does not log the token.
6. When syncing is needed, the client uses a valid access token to call the Calendar API. If the token expired, the client sends the refresh token to the token endpoint to request a new access token.
7. If the OP rotates refresh tokens, the client replaces the old token with the new one and never reuses the old token. If refresh is rejected, the client stops syncing and prompts the user to re-authenticate/re-authorize.
8. When the user turns off background sync, the app stops the schedule, deletes local tokens, and requests the OP to revoke the grant if an endpoint and permissions are available.

This example shows that offline access is a permission with a defined purpose and lifecycle. The application uses it only for the explained and approved task, and must have a clear way to stop when tokens expire or permissions are revoked.

## Mistakes to Avoid

- Assuming adding the offline_access scope guarantees the OP will issue a refresh token.
- Requesting offline access without proper consent or without explaining background tasks.
- Using offline_access as if it were an API data read/write scope.
- Sending refresh tokens to the UserInfo endpoint or resource servers.
- Storing refresh tokens in URLs, logs, analytics, unsuitable local storage, or client source code.
- Sharing one refresh token across multiple clients or environments.
- Failing to implement rotation or sender constraints for public clients when required by policy.
- Allowing concurrent refresh tasks that cause token rotation to be mistaken for replay.
- Treating UI logout as revoking offline access.
- Failing to stop background tasks after a refresh token is revoked or consent is withdrawn.
- Retrying infinitely when the token endpoint returns invalid_grant.
- Assuming revoking a refresh token immediately invalidates all previously issued access tokens.

## Self-Check

1. What request does the offline_access scope signal and how does it differ from an API scope like calendar.events.read?
2. Why does OIDC tie offline access requests to the Authorization Code Flow and consent?
3. Why might an authorization server withhold a refresh token even when the client requested offline_access?
4. To which endpoint is a refresh token sent, and why must it not be sent to resource servers?
5. How does refresh token rotation help detect token copying?
6. Why is logging out of a UI session not equivalent to revoking offline access?
7. When a refresh token is rejected or consent is revoked, how should the client stop and handle background tasks?

Learners master this lesson when they can explain the purpose of offline_access, list conditions affecting refresh token issuance, describe the refresh/rotation/revocation lifecycle, and design background tasks with clear consent, permission limits, and stop mechanisms.
