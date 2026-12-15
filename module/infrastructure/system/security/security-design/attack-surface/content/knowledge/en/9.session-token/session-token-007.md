# Refresh Token

A refresh token is a credential issued within an authorization session so a client can request new access tokens when the current access token expires or is no longer usable. As a result, users do not have to log in again every time an access token expires. Refresh tokens typically have longer lifetimes and more privileged usage than access tokens, making their protection, rotation, and revocation a crucial part of the session and token attack surface.

In OAuth 2.0, the client sends the refresh token to the authorization server at the token endpoint to obtain a new access token. Refresh tokens must never be sent to resource servers when calling APIs. If a refresh token is stolen, an attacker can continue obtaining new access tokens within the still-valid grant scope, even after earlier access tokens have expired.

A secure design must control the lifecycle from issuance to expiration or revocation: bind the token to the proper client and user, restrict scopes and resources, store securely, rotate upon use, detect replay, handle concurrency, revoke upon risk events, and audit without exposing token values.

## 1. Distinguishing Access Tokens and Refresh Tokens

The two token types serve distinct purposes:

| Characteristic | Access Token | Refresh Token |
|---|---|---|
| Purpose | Access resource servers or APIs | Request new access tokens from the authorization server |
| Where used | Sent in API requests per issued mechanism | Sent only to the authorization server's token endpoint |
| Lifetime | Typically short | Typically longer than access tokens |
| Scope | Specific API audience, scope, and access permissions | Bound to grant, client, subject, and granted rights |
| Sensitivity | Credential requiring protection | High-value credential because it can mint new access tokens |
| Revocation | May be difficult to revoke immediately if self-contained JWT | Grant, token, or entire token family can be revoked at the authorization server |

Access tokens are typically sent in the `Authorization` header, such as Bearer. Refresh tokens should never appear in URLs, query strings, or requests to business APIs. Clients use them only at the token endpoint over TLS.

Do not treat a refresh token as a long-lived access token. Both tokens need separate usage, storage, and validation rules. Resource servers should reject refresh tokens if a client accidentally sends one to access an API.

## 2. Lifecycle of a Refresh Token

A typical lifecycle includes these stages:

1. **Issuance:** the authorization server issues a refresh token after completing an appropriate authorization flow.
2. **Storage:** the client protects the token according to its platform type and application model.
3. **Usage:** when the access token expires or needs refreshing, the client sends the refresh token to the token endpoint.
4. **Verification:** the authorization server checks the token, client, grant, subject, lifetime, status, and security constraints.
5. **Rotation:** the server issues a new refresh token and invalidates the old token if rotation is enforced.
6. **Session continuation:** the client stores the new tokens securely and uses the new access token to call APIs.
7. **Revocation or expiration:** the token is invalidated on logout, security changes, detected compromise, or expiration.

A token family is the sequence of refresh tokens linked within the same grant or session. When rotation occurs, the new token inherits the context of its predecessor while carrying its own identifier. Tracking the family enables the server to detect when an old token is reused after already being replaced.

Refresh tokens must not exist indefinitely. There should be an absolute lifetime and, when appropriate, an inactivity lifetime. Rotation does not replace expiration; a regularly used token must still expire per policy.

## 3. Refresh Token Flow in OAuth 2.0

When an access token expires, the client can send a request to the token endpoint using the `refresh_token` grant type.

Illustrative request example:

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REDACTED_REFRESH_TOKEN&
client_id=orders-web
~~~

For confidential clients, the authorization server also requires appropriate client authentication, such as authenticating via a registered method. Public clients cannot safeguard static secrets like backends; the server must apply controls suited to the client type, including refresh token rotation or sender-constrained tokens per current security requirements.

A successful response may look like:

~~~json
{
  "access_token": "REDACTED_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "REDACTED_NEW_REFRESH_TOKEN",
  "scope": "orders:read"
}
~~~

If the server applies rotation, the response typically contains a new refresh token. The client must securely replace the old token with the new one. Never continue using the old token after receiving a new one.

Specific fields and behaviors depend on the authorization server, OAuth profile, and deployment policy. The examples above use placeholder values; never put real tokens into documentation, logs, or tickets.

## 4. Risks When a Refresh Token Is Stolen

Refresh tokens carry high value because they can mint new access tokens. Attackers may seek them through various points:

- **XSS:** malicious JavaScript reads tokens from script-accessible storage.
- **Malware or compromised devices:** reading application data, memory, or local stores.
- **Logs and telemetry:** tokens inadvertently appearing in request logs, debug logs, analytics, or crash reports.
- **Backups and sync:** unprotected copies containing old tokens.
- **Proxies or developer tools:** tokens recorded while inspecting requests.
- **Phishing or spoofed pages:** users tricked into entering credentials or authorizing malicious clients.
- **Shared devices:** tokens left stored after a user logs out or hands over a device.
- **Client credentials:** exposed client secrets or signing keys, weakening token endpoint controls.

If a refresh token is a bearer token, any party holding it can attempt to use it unless the server enforces sender constraints or other controls. Thus, protecting tokens on the client and detecting reuse are two vital defensive layers.

## 5. Refresh Token Rotation

Rotation is the mechanism of replacing a refresh token after every successful use. When the client sends the current token, the authorization server issues the next token and marks the old token as used or invalidated.

Workflow:

1. Client sends the current refresh token.
2. Server verifies the token and grant status.
3. Server generates a new access token and the next refresh token.
4. Server records the old token as consumed, linking it to the new token in the same family.
5. Server returns the new tokens to the client.
6. Client saves the new token and removes the old token from storage.

Rotation reduces the useful lifetime of a stolen token. If an attacker uses an old token after it has already been replaced, the server can detect signs of replay.

Refresh tokens should generally be high-entropy opaque strings generated with a cryptographically secure random number generator. The authorization server can store a hash of the token alongside metadata such as token family, client, subject, scope, resource, issuance time, expiration time, and status. Upon receiving a token, the server hashes the submitted value for lookup and comparison, preventing database exposure from directly leaking usable tokens. For high-entropy tokens, an appropriate cryptographic hash can be used; it need not be treated like a user-chosen password.

Token updates must be atomic on the server side. If two requests using the same refresh token arrive nearly simultaneously, the server must not accidentally branch into two valid token chains. Clients must also coordinate so only one refresh flow runs at a time per session.

Do not automatically accept old tokens indefinitely to cope with synchronization errors. If a very brief tolerance window is needed for retried requests or lost responses, restrict it by explicit design, log it for audit, and preserve replay detection capability.

## 6. Reuse Detection and Handling Token Replay

Reuse detection is the ability to recognize when a refresh token that has already been replaced is submitted again. This can indicate either a client sending an old token due to a sync bug, or an attacker using a stolen copy.

With rotation tracking token families, the server can detect:

- A token marked consumed being used again.
- An old token appearing after a new token has been issued.
- A family being used from anomalous contexts.
- A token sent by a different client or sender than originally bound.

Upon detecting suspicious reuse, a common response is revoking the entire token family or related grant, requiring re-authentication, and raising an alert. Impact must be evaluated since reuse can also stem from race conditions within the application.

Applications should prevent multiple tabs or workers from refreshing the same token simultaneously. Single-flight mechanisms, locks, or cross-tab session coordination can be used. When a refresh fails because the token was already replaced, the client should halt automatic retries and transition to an appropriate session recovery flow.

Never simply revoke the old token while continuing to issue new tokens for the same family without investigating the source of reuse. Doing so could preserve access for an attacker holding a token copy.

## 7. Sender-Constrained Refresh Tokens

Sender-constrained tokens bind token usage to a client-held key or identity. An attacker who steals the token string without the corresponding key will struggle to use the token from another device or environment.

Two common mechanisms:

- **Mutual TLS (mTLS):** the token is bound to the client's certificate. When using it, the client proves possession of the corresponding private key.
- **Demonstrating Proof of Possession (DPoP):** the client sends a proof signed with a private key, and the token can be bound to the corresponding public key.

These mechanisms reduce replay risks for bearer tokens, though they do not replace device and key protection. If an attacker compromises both the token and the ability to use the key, sender constraints may not suffice to stop abuse.

When deploying, define key management, key rotation, certificate revocation, proof verification, validity windows, and lost-device handling. Do not invent custom proof schemes when maintained standards and libraries exist.

## 8. Storing Refresh Tokens by Client Type

Storage locations depend on application architecture. The goal is to minimize exposure to untrusted code, other users, or malware.

| Client Type | Storage to Consider | Pitfalls to Avoid |
|---|---|---|
| Web app with backend (BFF) | Keep refresh token server-side; browser holds only a secure session cookie | Sending refresh tokens down to JavaScript unnecessarily |
| Single-page application (SPA) | Prefer BFF architecture; if stored client-side, shorten lifetimes and limit accessibility | Storing long-lived refresh tokens in `localStorage` |
| Mobile application | OS secure storage, Keychain, or Keystore as appropriate | Plaintext in files, logs, or unprotected backups |
| Desktop application | OS credential vault or equivalent protection | Unencrypted config files or registry entries |
| Confidential backend | Secret manager or controlled credential vault with least privilege | Hardcoding in source, images, build variables, or logs |
| Workload/service account | Short-lived credentials or workload identity where feasible | Using user refresh tokens for workloads |

In browser applications, JavaScript running on the same origin can access `localStorage` and `sessionStorage`. XSS can extract tokens from these locations. The Backend for Frontend (BFF) pattern avoids putting refresh tokens in the browser environment: the backend holds the tokens while the browser uses a session cookie with appropriate `HttpOnly`, `Secure`, and `SameSite` flags. Cookies still require CSRF protection and proper session management.

If an SPA architecture must keep tokens client-side, evaluate XSS risks explicitly, limit permissions, use the Authorization Code Flow with PKCE, and apply rotation or sender constraints for public clients. Never embed client secrets in JavaScript code since users can extract them.

## 9. Restricting Scope, Audience, and Client

A refresh token must remain bound to the exact authorization grant and client that received it. The server must verify:

- Is the client submitting the token the exact client issued the grant?
- Which subject or account does the token belong to?
- Is the grant still valid and unrevoked?
- Are requested scopes within the originally granted permissions?
- Do resources or audiences match the issued purpose?
- Does the client satisfy authentication or sender-constraint checks?

Clients must not use refresh tokens to expand permissions on their own. If a request asks for new scopes, the server may issue them only within the limits allowed by the grant and policy; refresh is not an avenue for arbitrary privilege requests. Similarly, tokens should not be used to obtain access tokens for out-of-scope resources without an authorized grant flow.

Access tokens should be scoped to required audiences and resources. An access token intended for an orders API must not be accepted by an admin API simply because the same authorization server issued it.

## 10. Expiration, Inactivity, and Rotation Policy

Refresh token lifetimes must balance user experience against the risk of lost credentials. Two lifetime types can be applied:

- **Absolute lifetime:** a fixed expiration point counted from when the grant or session was created, never extended indefinitely merely through token usage.
- **Idle lifetime:** expires if no refresh activity occurs within a specified interval.

Rotation swaps the token after each use, but does not necessarily reset the entire absolute lifetime. Policies must clearly state which timestamps the new token inherits or recalculates.

Factors for choosing lifetimes:

- Sensitivity of granted data and permissions.
- Client type and ability to protect the device.
- Presence of rotation or sender constraints.
- Risk of lost or shared devices.
- Feasibility of requiring users to re-authenticate.
- Business requirements and needed session duration.
- Ability to revoke sessions and detect compromise.

Administrative accounts, high-privilege accounts, or applications accessing sensitive data should enforce tighter policies. When risk shifts, step-up authentication may be required instead of silently continuing to refresh.

## 11. Refresh Token Revocation and Logout

Revocation can happen at multiple levels:

- A specific refresh token.
- The entire token family of a session.
- A grant or client authorization.
- All sessions of an account.
- Tokens tied to a lost or suspected-compromised device.

Events typically warranting revocation review:

- User actively logs out.
- User changes password or recovers account.
- MFA or passkeys are reset.
- Account is locked, disabled, or an employee leaves the organization.
- Permissions or roles change significantly.
- Refresh token reuse or signs of theft are detected.
- Client has permissions revoked or is deemed untrusted.
- Device is lost or compromised.

Logout must be defined by scope. Deleting tokens from a device removes only the local copy; it does not guarantee invalidation at the authorization server. Applications should call the revocation mechanism when supported and clear local session data after processing.

Revoking a refresh token does not necessarily invalidate already-issued access tokens immediately. If access tokens are self-contained JWTs, resource servers may continue accepting them until expiry unless state checks, denylists, or revocation events are applied. Consequently, access tokens should have appropriate lifetimes and sensitive APIs may need session or token status verification by design.

## 12. Error Handling, Retries, and Concurrent Requests

Refreshing is a stateful operation. Network failures can occur after the server has rotated the token but before the client receives the response. If the client resends the old token, the server may interpret it as reuse.

Clients must:

- Allow only one active refresh request per session or token family.
- Update to the new token before issuing subsequent requests needing an access token.
- Distinguish transient network errors from invalid or revoked token errors.
- Avoid infinite retries with the same refresh token.
- Execute a pre-designed recovery strategy if the outcome is uncertain after rotation.
- Fall back to re-login when the grant has expired or been revoked.
- Never log tokens when debugging errors.

Servers must update token state atomically and ensure no two concurrent refresh requests can both consume the same token successfully. If a grace period for retries is supported, restrict its duration and context while maintaining the ability to detect tokens used from different senders or outside the allowed window.

Errors like `invalid_grant` must be handled without disclosing to unauthorized parties whether a token exists, remains valid, or belongs to a specific account. Clients should stop repeating refresh attempts upon receiving errors confirming the grant is no longer valid.

## 13. Logging, Monitoring, and Anomaly Detection

Refresh token events are vital signals for detecting session hijacking. Audit logs should capture sufficient metadata for investigation:

- Client ID and subject or account identifier per policy.
- Token family ID or non-authenticating internal identifier.
- Timestamp, outcome, and grant type.
- Granted scopes and resources.
- Verified client authentication method or sender constraint.
- Device or session context at an appropriate level.
- Token rotation, reuse, revocation, and expiration events.
- Revocation reason and initiating system or actor.
- Correlation ID linking events between the authorization server and application.

Do not log raw refresh token values, access tokens, client secrets, private keys, or authorization codes. If linking tokens in logs is needed, use an internal ID or securely generated fingerprint rather than storing replayable tokens.

Signals to monitor:

- An old refresh token reused after rotation.
- A token family appearing from an unusual client or sender.
- Spikes in refresh volume or `invalid_grant` errors.
- Refreshes after prolonged inactivity or from a new device.
- Multiple accounts refreshing from a single anomalous source.
- Refresh tokens used after logout, password reset, or account disablement.
- Clients requesting scopes or resources outside normal behavior.
- A session refreshing continuously without plausible user activity.

Do not conclude compromise solely from an IP address change, as mobile networks, VPNs, or proxies can naturally alter IPs. Combine multiple signals and context before locking sessions or requiring re-authentication.

## 14. Example: Rotation and Reuse Detection

Suppose an application holds refresh token R1. When the access token expires, the application sends R1 to the authorization server. The server validates the grant, issues a new access token along with refresh token R2, and marks R1 as used.

If the application saves R2 and continues operating, the flow proceeds normally. However, if another party holds a copy of R1 and attempts to use it afterward, the server detects that R1 has already been replaced. This indicates potential replay.

Reference response:

1. Log the reuse event and related token family.
2. Revoke the family or grant per policy.
3. Reject issuing a new access token from the old token.
4. Notify or require the user to re-authenticate.
5. Review sessions, devices, clients, and activity near the time of occurrence.
6. Check for race conditions caused by multiple tabs or concurrent retries.
7. If theft is indicated, revoke related credentials and escalate to incident response.
8. Preserve evidence and update session state.

If the event stems from a race condition, fix client-side refresh coordination and server-side state handling. Never simply disable reuse detection, as doing so eliminates a critical signal of copied tokens.

## 15. Secure Refresh Token Implementation Checklist

When designing or reviewing refresh tokens, verify:

- [ ] Refresh tokens are sent only to the authorization server over TLS, never to resource servers.
- [ ] Tokens have strong entropy and are bound to the proper client, subject, grant, and session.
- [ ] Absolute lifetimes and inactivity expiration policies exist.
- [ ] Public clients use rotation or sender-constrained refresh tokens per appropriate security models.
- [ ] Old tokens are invalidated after rotation and the server tracks token families.
- [ ] Reuse detection has a defined response, including revoking the family or grant when appropriate.
- [ ] Clients prevent concurrent refresh requests and handle retries cleanly.
- [ ] Tokens are stored in platform-appropriate vaults; never hardcoded or saved in plaintext in insecure locations.
- [ ] Browsers prefer BFF or architectures limiting JavaScript access to refresh tokens.
- [ ] Session cookies carry protective attributes and CSRF controls.
- [ ] Scopes and audiences cannot be arbitrarily expanded via refresh.
- [ ] Client authentication or sender constraints are verified at the token endpoint when applicable.
- [ ] Logout, password reset, MFA reset, account disablement, and compromise events trigger proper revocation.
- [ ] Access tokens have lifetimes and state-checking mechanisms commensurate with risk.
- [ ] Logs contain no tokens, secrets, authorization codes, or private keys.
- [ ] Alerts exist for reuse, anomalous refreshes, and post-revocation token usage.
- [ ] Testing covers rotation, replay, race conditions, expiration, revocation, and connectivity loss.
- [ ] Documentation and inventory record owner, client, grant, resource, policy, and operational procedures.

Refresh tokens maintain sessions without forcing users to re-authenticate constantly, yet they also introduce high-value, long-lived credentials. When tokens are properly bound to clients and grants, stored securely, rotated with tracking, monitored for reuse, bounded in lifetime, and synchronized with account lifecycle revocation, organizations can mitigate theft and session abuse risks while preserving a seamless login experience.
