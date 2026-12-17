# Do Not Extend Application Sessions Just Because Old Tokens Exist

An application's login session and the lifecycle of OAuth 2.0/OpenID Connect (OIDC) tokens are related yet independent mechanisms. An access token may still be valid, a refresh token may still exchange for new tokens, or a Single Sign-On (SSO) session at the OpenID Provider (OP) may still exist; none of those automatically mean the application's local login session should continue. Applications must enforce their own session lifetimes based on user activity, feature sensitivity, and security policy.

If an application treats a successful token refresh or non-expired tokens as a sign that the user is still active, a session could stay alive indefinitely even after the user leaves the device. An attacker holding a stolen session cookie or an unlocked device could continue using that session far longer than intended. Therefore, distinguish **token validity**, **application session lifetime**, and **OP SSO session lifetime**, and ensure refresh tokens do not inadvertently reset the application session's inactivity timer.

## 1. Three non-identical lifecycles

A typical OIDC system maintains at least three distinct states:

| Component | Managed by | Purpose | When expired/terminated |
|---|---|---|---|
| Access token | Authorization server and resource server per token policy | Authorizes calling APIs within granted audience and scopes. | API rejects expired tokens; client may request a new token if the grant and refresh token remain valid. |
| Refresh token | Authorization server; stored and used by client per grant | Requests new access tokens without requiring interactive login every time. | Cannot refresh further; requires re-login/re-authorization per policy. |
| Application session | The application itself or its backend | Maintains local login state, cookie/session ID, permissions, and user context. | Application requires re-login or re-authentication when the session expires or is revoked. |
| SSO session at OP | OpenID Provider | Enables the OP to recognize the logged-in user and support login for other clients. | OP requires re-authentication; application must handle subsequent login outcomes. |

An unexpired access token only indicates the token may still be accepted by a resource server under its policy. A valid refresh token only indicates the client can request new tokens. Neither proves the user was recently active in the application. Likewise, an active OP SSO session does not require the application to keep its local session open.

Example: a user logs into an HR portal, then closes their laptop and walks away. The backend may still refresh an access token so a background job finishes. That successful refresh is not user activity and should not extend the browser session's inactivity window.

## 2. Distinguishing idle timeout and absolute timeout

Application session policies typically combine two limits:

- **Idle timeout:** the session expires if there is no valid user activity within a given period. Valid activity can reset the idle timer per policy.
- **Absolute timeout:** the session expires at a fixed point measured from creation or last authentication, regardless of ongoing user activity.

Idle timeout limits how long an unattended session can be exploited. Absolute timeout prevents a session from living forever due to continuous user interaction or automated extensions. Once either limit is reached, the application must end the session or require re-authentication per policy.

Illustrative policy examples:

| Application type | Example idle timeout | Example absolute timeout | Notes |
|---|---:|---:|---|
| General informational app | 30 minutes | 12 hours | Adjustable based on risk and device environment. |
| Admin portal | 10 minutes | 4 hours | Require re-authentication before sensitive actions. |
| Financial transaction app | 5–10 minutes | 1–2 hours | May require stepped-up authentication per transaction. |

These numbers are design illustrations, not universal mandates. Organizations must choose values based on data classification, device posture, threat model, regulatory requirements, and user experience.

Do not treat a token refresh, background health check, polling, or automated API call as user activity that resets the idle timeout. Only meaningful, user-attributed actions—such as authenticated UI interactions per policy—should update the activity timestamp. Avoid letting background scripts or an open idle tab keep a session alive indefinitely.

## 3. Why unexpired tokens must not extend application sessions

Access tokens and refresh tokens serve resource access, whereas the application session represents local login state. If an application relies on tokens to decide whether the session is alive, the following scenarios can extend sessions unintentionally:

- The backend automatically refreshes the access token whenever it approaches expiry.
- An SPA runs a background timer to fetch new tokens even without user interaction.
- A mobile app performs background sync and counts the sync as user activity.
- An API task or health check continuously updates the session's last-accessed timestamp.
- A refresh token with sliding expiration gets extended on every use.

Those operations may be necessary to finish work or preserve API access, yet they do not prove the user is still present. If every refresh resets the idle timeout, a session can survive until the refresh token expires—or indefinitely if the provider allows continuous rotation and extension.

The right design keeps the application session clock independent. When a token refresh succeeds, update token records and required grant state, but do not change `last_user_activity_at` or `absolute_expires_at` solely because of the refresh. Once the application session expires, valid tokens must never silently restore the browser session.

## 4. Data model and session expiration checks

An application can store minimal session state as follows:

```text
application_session
-------------------
session_id_hash
internal_user_id
created_at
authenticated_at
last_user_activity_at
idle_expires_at
absolute_expires_at
reauthentication_required
revoked_at
```

`session_id_hash` represents the protected session identifier; plaintext session cookies do not need to be stored. `last_user_activity_at` updates only on valid user activity. `idle_expires_at` is computed from the idle timeout policy. `absolute_expires_at` is fixed upon session creation and never pushed forward by token refreshes or background tasks.

Example validation logic:

```text
validate_application_session(session, now):
    if session.revoked_at is not null:
        reject_session()

    if now >= session.absolute_expires_at:
        expire_session()

    if now >= session.idle_expires_at:
        expire_session()

    if session.reauthentication_required:
        require_reauthentication()

    accept_session()
```

When the user performs a valid activity:

```text
record_user_activity(session, now):
    require_session_not_expired(session, now)
    session.last_user_activity_at = now
    session.idle_expires_at = min(
        now + configured_idle_timeout,
        session.absolute_expires_at
    )
```

These snippets are conceptual pseudocode. In distributed systems, session updates require synchronization and race-condition controls. Concurrent requests must never overwrite the absolute timeout ceiling or resurrect a revoked session. System clocks must be synchronized; use the server clock as the source of truth rather than trusting timestamps sent by browsers or devices.

## 5. Refresh tokens must follow their own lifecycle

Refresh tokens are used at the token endpoint with the `refresh_token` grant. The authorization server validates the token, client, grant, scopes, and policy before issuing a new access token. With refresh token rotation, the server can issue a new refresh token and invalidate the old one; detecting reuse of an old token can revoke the entire token family per policy.

Example refresh response:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "ROTATED_REFRESH_TOKEN",
  "scope": "profile orders.read"
}
```

Whether the response includes a new refresh token depends on authorization server policy. The client must securely replace the old refresh token when rotation is active and prevent two concurrent tasks from using the same token and triggering replay detection or desynchronization.

Refresh tokens may carry an absolute lifetime, inactivity timeout, usage limit, or revocation conditions. Some providers apply sliding expiration; others mandate re-authentication after a fixed period. Clients must understand provider policy, yet never treat refresh token lifetime as the application session lifetime.

When the application session expires, the application should stop using the refresh token for actions tied to that session and execute cleanup/revocation per design. An independent background job may only continue if it has a dedicated service identity, grant, and policy; never borrow an expired user session to keep running.

## 6. Re-authenticate when needed instead of silently extending sessions

Some actions require authentication close to execution time, such as updating security details, adding payment methods, exporting sensitive data, or approving transactions. An unexpired application session does not mean the initial login is fresh enough for that action.

OIDC provides parameters and claims to help enforce authentication freshness:

- `max_age` in the Authentication Request requires the OP to have authenticated the user within the specified maximum elapsed time.
- `auth_time` in the ID token indicates when the OP authenticated the user.
- `prompt=login` can request the OP to display interactive login, subject to OP capabilities and policy.
- `acr` can represent authentication context/level per agreement between client and OP.
- `amr` can list authentication methods per OP conventions.

Example requesting recent re-authentication:

```text
response_type=code
scope=openid profile
max_age=300
prompt=login
```

This example asks the OP to perform fresh authentication or verify a recent login within 300 seconds per policy. After receiving the ID token, the client verifies `auth_time` and related requirements. Not every OP handles parameters identically; follow OIDC and provider metadata/policies.

Re-authentication at the OP does not automatically override application session policy. Upon completion, the application can create a new session or update `authenticated_at` per policy while preserving an appropriate absolute ceiling. Never push absolute timeout out indefinitely simply because the user re-authenticated multiple times; if a new cycle is warranted, start a new session with clear auditing.

## 7. Terminating application sessions, OP sessions, and tokens

Logout must distinguish separate actions:

1. **Terminate the application session:** invalidate the application's session ID/cookie, clear server-side session state, and block subsequent requests from using that session.
2. **OP/SSO logout:** use RP-Initiated Logout or supported OIDC mechanisms to request the OP end the SSO session.
3. **Revoke tokens/grants:** call the revocation endpoint if the application needs to revoke refresh tokens or access tokens per RFC 7009 and provider policy.
4. **Clean up local tokens:** remove access tokens, refresh tokens, and authentication artifacts from memory/storage when no longer needed.

These steps can be coordinated yet are not equivalent. Clearing the application session cookie does not automatically revoke tokens at the OP. Calling the OP logout endpoint does not guarantee every issued access token immediately becomes invalid. Revoking a refresh token prevents minting new tokens and may affect linked access tokens depending on server policy, yet resource servers must still check token expiration/status.

When an application session expires due to idle or absolute timeout, the application should immediately invalidate the session ID and cookie. If the refresh token tied to that session has no remaining purpose, revoke it per policy and delete it from storage. If the application supports background jobs that must continue after the user leaves, decouple those jobs from the interactive session and grant them separate identities/permissions with explicit lifetimes and auditing.

## 8. Applying to websites, SPAs, mobile, and services

### Websites with backend or BFF

The backend/BFF holds tokens server-side while the browser uses a session cookie. The backend checks idle timeout, absolute timeout, and revocation state on every sensitive request. When refreshing an access token, the backend updates only the token store without resetting the session's activity timestamp. Cookies require `Secure`, `HttpOnly`, appropriate `SameSite`, and session IDs must rotate after login or privilege elevation.

### Browser-based SPAs

SPAs can use Authorization Code Flow with PKCE. Tokens may be managed in memory or via a BFF. If the SPA refreshes tokens in the background, refreshing must never count as user activity. Once idle timeout or absolute timeout is reached, the UI must transition to a re-login state and stop making API calls with stored tokens.

### Mobile/desktop apps

Native apps can store tokens in OS-provided secure storage. Still, a token sitting in secure storage does not mean the UI session remains valid. Applications should track trusted idle/absolute markers, lock the UI upon expiration, and require re-authentication. Background synchronization must follow its own policy and never extend the interactive session.

### Services and background jobs

Machine-to-machine services do not normally have interactive user sessions. Use client credentials or appropriate service identity mechanisms with separate permissions and lifetimes. If a job runs on a user's behalf, define explicit grants, consent, scope, and expiration; never retain a user's refresh token indefinitely just because a scheduler keeps running.

## 9. Common mistakes and checklist

Mistakes to avoid:

- Treating an unexpired access token as proof the application session is still valid.
- Resetting the idle timeout on every successful token refresh or background request.
- Omitting an absolute timeout, letting sessions live forever under continuous activity.
- Substituting refresh token lifetime for application session lifetime.
- Allowing refresh tokens to restore expired sessions without user interaction or re-authentication.
- Treating an active OP SSO session as justification for keeping a local session open.
- Failing to invalidate session IDs/cookies after logout, expiration, or revocation.
- Letting background jobs reuse a user's interactive session after it has expired.
- Checking timeouts only in the UI without server-side enforcement.

Before deploying, confirm:

1. Separate idle timeout and absolute timeout policies exist for the application session.
2. `last_user_activity_at` updates only on valid user actions, never on refresh/polling/health checks.
3. `absolute_expires_at` is never pushed out by refresh tokens or background requests.
4. Access tokens, refresh tokens, application sessions, and OP SSO sessions are managed as distinct lifecycles.
5. Refresh tokens use rotation/expiration/reuse detection aligned with authorization server capabilities.
6. When the application session expires, valid tokens cannot silently recreate the local session.
7. Sensitive actions enforce re-authentication policies checking `auth_time`/`max_age` or required assurance levels.
8. Logout terminates the application session; OP logout and token revocation are handled per separate requirements.
9. Session IDs are protected, rotated when necessary, invalidated server-side, and cookies are properly cleared.
10. Background jobs operate with dedicated identities/permissions and do not extend interactive user sessions.
11. Tests verify valid-token-but-expired-session, refresh succeeding after idle timeout, absolute timeout, logout, refresh token reuse, and concurrent requests.

An application session represents the right to continue using the application for a period governed by the application itself. Unexpired tokens or successful refreshes reflect only authorization status at the authorization server. Keeping the two lifecycles separate lets applications sustain necessary API operations without letting background refreshes keep user sessions open indefinitely.
