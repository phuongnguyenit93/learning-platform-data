# Logout, Data Clearing, and Account Switching

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, mobile apps often persist sign-in state across app launches, store tokens in protected storage, and maintain offline data to improve user experience. Therefore, signing out must address the local session, tokens, caches, user data, and background tasks simultaneously. Simply navigating the user back to a login screen while leaving old tokens or data intact allows the next user of the device to continue accessing the prior account.

Distinguish three actions: **local logout** ends the session within the app; **OP logout** asks the OpenID Provider to end the user's SSO session; **token revocation** asks the authorization server to invalidate tokens or grants per provider capabilities. These have distinct scopes and do not automatically replace one another. Account switching also requires isolating the old account's data, requests, and tasks before starting a new session.

OAuth 2.0 is an authorization framework; OpenID Connect adds identity authentication. Native apps typically use the Authorization Code Flow with PKCE via the system browser. Access tokens are used to call APIs, ID tokens provide authentication details to the OIDC client, and refresh tokens obtain new access tokens. This lesson applies generally to mobile apps and related services, independent of Java, Spring, or Spring Security.

## 1. Three Scopes to Handle During Logout

Logout can affect multiple components:

| Scope | Managing party | Outcome |
|---|---|---|
| Local session (RP session) | Mobile app and its backend | App stops treating the user as signed in |
| Session at the OP | OpenID Provider | SSO session at the identity provider ends if supported by the provider |
| Token/grant | Authorization server | Tokens or grants are revoked per policy and supported endpoints |
| On-device data | App and operating system | Caches, offline files, account data, and local credentials are cleared |
| Sessions at other services | Each relying party/service | Ended only when a dedicated coordination mechanism exists |

Local logout does not necessarily end the SSO session at the OP. OP logout does not guarantee every app has received a logout event and invalidated its RP session immediately. Deleting tokens from the device also does not invalidate token copies already exfiltrated earlier. Designs must communicate clearly to users which action is taking place.

## 2. Local Logout in Mobile Apps

Local logout is mandatory even when the provider does not support OP logout or token revocation. The app must end local sign-in state, block new requests from using old credentials, and clear data associated with the account.

A typical sequence:

1. Transition app state to `logging_out` to block actions requiring authentication.
2. Pause or cancel requests, background tasks, and sync flows for the current account.
3. Attempt to revoke the refresh token or grant if online and required by policy.
4. Remove access tokens, refresh tokens, ID tokens, and related credentials from memory and local storage.
5. Clear API caches, offline data, temporary files, and sensitive data belonging to the account.
6. Unregister or update push notification registrations tied to the account if required by the backend.
7. Clear local session state and navigate to the signed-out screen.
8. Record a secure audit event without logging tokens.

If the app supports multiple accounts, delete only data belonging to the account signing out; do not accidentally delete data of active accounts.

## 3. Distinguishing Local Logout, OP Logout, and Revocation

| Action | What is terminated? | What may remain? |
|---|---|---|
| Local logout | App's local state and credentials | OP session, server-side grants/tokens, and sessions in other apps |
| RP-Initiated Logout | App asks OP to end its session via the OIDC logout endpoint | Sessions in other RPs may not yet be notified |
| Token revocation | Tokens/grants processed for revocation by the authorization server | JWT access tokens may still be accepted by APIs until `exp` if APIs do not check revocation |
| Logout all sessions | Server-side sessions across the account per provider/app capabilities | Sessions on systems not participating in this mechanism |

The UI should distinguish "Sign out of this app," "Sign out of your account at the provider," and "Sign out of all devices" if the product offers those options. Never claim the user is signed out of all apps when only the local session was cleared.

## 4. Logout State Lifecycle

Apps should model logout as a stateful workflow, preventing the UI from switching to the sign-in screen while stale requests continue writing data into the cache.

~~~text
authenticated
    |
    | user selects sign out
    v
logging_out
    |
    +--> stop new authenticated requests
    +--> cancel/finish in-flight work
    +--> attempt server-side revoke/logout if possible
    +--> clear local credentials and account data
    |
    v
signed_out
    |
    | user starts sign-in
    v
authenticating
    |
    +--> Authorization Code + PKCE
    |
    v
authenticated (new account/session)
~~~

If server-side revocation fails due to networking, the app can still finish local logout to protect the device. However, UI and audit records must distinguish successful local cleanup from server-confirmed token revocation. Never display "tokens revoked" if the app has not received proper confirmation.

## 5. Storing Tokens Safely Before Deletion Is Needed

Logout is effective only when the app knows where credentials are stored. Native apps must store refresh tokens and long-lived credentials in OS-protected storage; avoid storing raw tokens in config files, unencrypted databases, logs, or uncontrolled backups.

Principles:

- Prefer OS-provided secure storage and device key-protection mechanisms.
- On Apple platforms, Keychain is the standard credential store; apply appropriate accessibility classes.
- On Android, use Android Keystore to protect encryption keys; token data is encrypted before saving in app-private storage.
- Avoid keeping tokens in memory longer than needed.
- Never write tokens to the clipboard, notifications, analytics, or crash reports.
- Exclude tokens and secrets from backups/snapshots if required by the threat model.
- Partition keys and data by account/device context when the app supports multiple accounts.

Platform names or secure storage alone do not guarantee safety. Choose appropriate protection settings, enforce access controls, account for rooted/jailbroken devices per the threat model, and plan for lost devices.

## 6. Clearing Access Tokens, ID Tokens, and Refresh Tokens

Tokens serve different purposes, yet all are sensitive data that must be handled during logout:

| Credential | Purpose | Handling during local logout |
|---|---|---|
| Access token | Calling resource servers | Remove from memory/cache and secure storage |
| ID token | Authentication info for the OIDC client | Remove once no longer needed for the logout flow |
| Refresh token | Obtaining new access tokens | Attempt revocation per policy, then remove local copy |
| Client private key/device key | Proving key possession if used | Delete or retain depending on device lifecycle and account binding |
| Session metadata | Linking account, issuer, expiry, device | Clear or transition to `signed_out` state |

Never send an ID token to an API instead of an access token. Never send a refresh token to a resource server. If RP-Initiated Logout requires `id_token_hint`, keep the ID token only long enough to construct the logout request per policy, then delete it upon completion or appropriate expiration.

## 7. Token Revocation at the Authorization Server

OAuth Token Revocation per RFC 7009 allows clients to ask the authorization server to revoke tokens. Providers may expose a revocation endpoint in metadata or implementation docs.

Illustrative example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_VALUE&
token_type_hint=refresh_token&
client_id=mobile-client
~~~

Because native apps are public clients, never embed a static `client_secret` in the binary. Revocation requests must follow the registered client authentication method; public clients may send `client_id` per provider configuration.

A successful response from the revocation endpoint does not necessarily mean the token was previously active rather than already revoked. Per RFC 7009, endpoints commonly return success to avoid leaking token state. Apps must understand provider semantics and avoid over-interpreting the response.

## 8. Why Deleting Local Tokens Is Not Enough

If an access token was copied to another device or leaked in logs, deleting the copy stored in the app only removes the copy on the current device. A stolen token can remain usable until it expires or is rejected by resource servers due to revocation status.

With refresh tokens, the risk is higher because they can mint new access tokens. You must:

- Use refresh token rotation if supported by the authorization server.
- Detect reuse of old refresh tokens per provider policy.
- Revoke the token family/grant when compromise is detected.
- Bound token lifetimes and scopes.
- Provide remote sign-out/revocation for lost devices.
- Design resource servers to check introspection/revocation when warranted by risk.

Self-contained JWT access tokens can still be accepted until `exp` if APIs validate only signatures and claims without checking revocation status. Therefore, local logout, revocation endpoints, token lifetimes, and resource server enforcement should be treated as separate layers.

## 9. RP-Initiated Logout with the OpenID Provider

OpenID Connect RP-Initiated Logout enables the app to ask the OP to end the login session. The app must use `end_session_endpoint` from trusted OP metadata or verified configuration—never construct URLs from untrusted data.

Parameters may include:

- `id_token_hint`: the ID token issued to the RP, if required or supported by the provider.
- `post_logout_redirect_uri`: a URI pre-registered with the OP.
- `state`: a random value binding the return response to the logout transaction.
- `client_id`: may be used per profile/provider when `id_token_hint` is omitted or per configuration.

Native apps typically open the logout endpoint in the system browser or an external user-agent per platform capabilities. Never use an embedded WebView to collect credentials or manipulate OP cookies directly.

After the OP ends the session, the browser may navigate to the registered URI. The app must verify `state` and accept callbacks only for the matching transaction. Never accept arbitrary post-logout redirect URLs from deep links or user input.

## 10. Local Logout Might Not Log Out the OP

If the app deletes only local tokens and state, SSO cookies in the system browser may remain intact. When the user signs in again, the OP may recognize the browser session and issue an authorization response without prompting for a password, if policy allows.

This does not mean local logout failed: the app ended its own session. However, if the goal is choosing a different account or ending SSO, add account selection or OP logout via supported mechanisms.

Never wipe all system browser cookies in an attempt to force OP logout. The browser may be shared across multiple apps; clearing cookies globally disrupts other apps and is not a standard OIDC logout mechanism. Use the OP's logout endpoint when terminating the OP session is required.

## 11. Account Switching on the Same Device

Account switching is the process of ending or locking the current account context, then authenticating a different account. It must not merely swap a display name or overwrite a user ID in memory.

A safe sequence:

1. Mark the current account as `switching` and block sensitive actions.
2. Cancel in-flight requests and jobs running under the old account.
3. Perform local logout for the old account, or keep its session if the product safely supports multiple concurrent accounts.
4. Clear caches and sensitive data of the old account from shared areas.
5. Partition secure storage, databases, files, and caches by account ID.
6. Initiate a fresh Authorization Code + PKCE flow via the system browser.
7. Request account selection if the user needs to choose a different identity.
8. Verify issuer/subject, map the internal account, and establish the new account context.
9. Load the new account's data only after the new context is established.

If the app supports only one account, complete cleanup before writing new credentials. If it supports multiple accounts, give each account its own namespace and data access boundaries; the UI must clearly show the user which account is active.

## 12. Asking the OP to Pick Another Account

OIDC defines `prompt` to control user interaction at the OP. When supported by the provider, `prompt=select_account` asks the OP to let the user pick an account. `prompt=login` requests re-authentication; they serve different purposes.

- Use `select_account` when the user wants to select another identity.
- Use `login` when policy requires re-authentication.
- Use `max_age` when the client needs to cap authentication freshness and subsequently check `auth_time`.
- Never use `prompt=none` when user interaction is needed to pick an account; the request may fail if the OP needs UI.

Exact behavior still depends on the provider and browser session. Apps must handle cases where the OP lacks support or returns an interaction error, without assuming the parameter always triggers an account picker.

## 13. Isolating Data Across Accounts

Apps supporting multiple accounts must prevent account A's data from surfacing in account B. Isolation must cover all data types:

- API response caches.
- Databases and offline records.
- Downloaded files, avatars, thumbnails, and documents.
- Search indexes and recent items.
- Drafts, form states, and internal clipboard contents.
- Push notification registrations and notification inboxes.
- Background upload/download queues.
- Analytics contexts and crash metadata.
- Temporary files or generated exports.

Cache keys should include the account/tenant context or reside in separate storage partitions. Never use just the endpoint as a cache key. When switching accounts, cancel or isolate in-flight requests so late responses from the old account never overwrite the new account's data.

## 14. Background Requests, Offline Queues, and Race Conditions

A request can start before logout yet return its response after a new account has signed in. If the app does not tag requests with a session generation/account context, stale responses can enter the new account's cache.

Mitigations:

- Tag every request/job with the account ID and session generation at creation time.
- On logout or switch, increment the generation or invalidate the old context.
- Cancel cancellable requests and discard late responses from old contexts.
- Never drain account A's offline queue using account B's token.
- Partition queues by account; inform the user whether unsynced actions will be canceled or retained.
- Re-check authorization on the server when the job actually runs.
- Prevent notifications or deep links from an old account from opening screens under the new account.

For write operations, enforce idempotency and sync state tracking to prevent duplicate submissions when signing out mid-operation. Never automatically migrate pending actions from an old account to a new account.

## 15. Clearing Caches, Files, and Offline Data

Local logout or account switching should clean up data against a clear inventory. Do not delete only access tokens while forgetting databases, files, and downloaded images.

Classification example:

| Data type | Typical action needed |
|---|---|
| Tokens and credentials | Remove from memory and secure storage; revoke per policy |
| API caches | Clear by account or namespace |
| Offline databases | Delete, lock, or encrypt per account |
| Downloaded files | Delete account files if the user chooses to clear data |
| Thumbnail/image caches | Clear by account or cache key |
| Search/recent history | Clear or retain per explicit choice |
| Unsynced drafts | Prompt the user or apply published policy |
| Notification inbox | Clear or switch to the right account context |
| App logs/analytics | Exclude tokens; delete personal data per retention policy |

Some data is managed by the OS, backups, or file providers. Apps must understand the scope of data they control and avoid claiming every copy is erased if backups or server-side copies still exist.

## 16. "Clear App Data" vs. "Delete Account"

These actions carry different meanings:

- **Clear local data:** removes data stored on the device by the app.
- **Sign out:** ends the app session and handles credentials per policy.
- **Unlink device:** detaches the device from an account or tenant.
- **Delete account:** requests deletion of the account and server-side data per the service's workflow.
- **Revoke access:** revokes grants/tokens or client permissions.

A "Clear Data" button must state its scope clearly: device-only or server-side account data as well. Never use a clear-local-data action to imply the account has been deleted. If account deletion is supported, provide requester verification, clear notice of consequences, processing timelines, and retention exceptions per policy.

## 17. Push Notifications and Registered Devices

An OS push token is typically tied to an app installation or device, though the backend may map it to a user/account. On logout or account switch, the app must update this mapping.

- Disassociate the push token from the old account if required by policy.
- Re-register or update the account context after signing into the new account.
- Avoid sending sensitive content in notification previews if others might view the device.
- Clear local notifications belonging to the old account per policy.
- Verify deep links and notification actions require the right account before opening content.
- Avoid race conditions between logout and push registration refreshes.

It is not always necessary to delete the OS push token on logout if the token represents the app installation; what matters is that the backend stops routing the old account's notifications to an inappropriate context.

## 18. Logging Out When Offline

If the device has no network connectivity, the app must still be able to end the local session immediately. The app may be unable to reach the revocation endpoint or OP logout endpoint; consequently, server-side tokens/grants may remain active.

Appropriate behavior:

1. Immediately block operations requiring credentials inside the app.
2. Delete local credentials and data per policy.
3. Record that server-side revocation has not been confirmed.
4. Once online, perform remaining feasible revocation tasks only if the app retained a securely stored credential and policy permits.
5. If credentials were wiped completely, rely on token lifetimes, server-side session management, or remote revocation from another device/administrator.
6. Never tell the user tokens were revoked without confirmation.

One design option is storing a short-lived protected revocation task to send when back online, noting that such a task must retain enough credential material to revoke. Without that requirement, delete credentials immediately and rely on access-token expiry plus remote revocation. Document the decision in the security design.

## 19. Lost, Sold, or Transferred Devices

When a device is lost or transferred, users or administrators need a way to revoke sessions from another device or an admin portal.

Handling steps may include:

- Identify the device record and associated account.
- Terminate RP sessions on the server side.
- Revoke refresh tokens/grants or token families if supported by the provider.
- Mark the device revoked so the app/backend rejects new activity.
- Rotate credentials or keys if exposure is possible.
- Remotely wipe data if supported by device management platforms and permitted by policy.
- Review audit logs and anomalous requests.
- Require re-login on remaining devices if risk affects the entire account.

Remote wipe is not guaranteed to succeed, especially when a device is offline. Server-side revocation and bounded token lifetimes remain essential. Never rely solely on remote data wipe.

## 20. Protecting Data and Credentials During Logout

Logout is error-prone because many components change state together. Avoid:

- Logging tokens while debugging logout.
- Placing `id_token_hint` or tokens in unredacted URL logs.
- Deleting credentials before constructing the revocation request that needs that token.
- Retaining tokens in background worker memory after the UI has signed out.
- Using the new account context to finish the old account's requests.
- Deleting another account's data during a switch.
- Believing deleting an app database equals secure erasure of every physical copy.
- Leaving notifications or widget caches populated with old account data.

For logout flows involving server calls, order operations carefully: keep the credential in protected storage just long enough to send the revocation/logout request while blocking its use for business APIs; upon completion or timeout, delete the credential and clear data. If the call fails, follow the defined offline policy.

## 21. Combined Example: Switching from a Work Account to a Personal Account

A user signs into a mobile app with a work account. The app stores the refresh token in secure storage, caches the work calendar, and registers push notifications for the work account.

The user selects "Switch Account." The app enters `switching`, stops new requests, and cancels sync jobs for the work account. The app attempts to revoke the refresh token per policy, then deletes the work account's tokens, caches, offline files, and notification context. If OP logout is required, the app opens `end_session_endpoint` in the system browser and verifies `state` upon return.

The app initiates a new Authorization Code + PKCE flow, asking the OP to pick another account if supported. After the callback, the app verifies the ID token, maps issuer/subject, and establishes the personal account. New caches and push registrations are created in a separate namespace. A late response from a work request is discarded because the session generation changed.

If revocation fails due to network loss, the app still completes the local switch while noting server-side revocation is unconfirmed and enforcing policies on remaining valid tokens. The UI does not claim that all work sessions across other apps have ended.

## 22. Logout, Data Clearing, and Account Switching Checklist

Before shipping logout/account switching to production, confirm:

- [ ] Local logout, OP logout, token revocation, unlink device, and delete account are clearly distinguished.
- [ ] The app blocks new requests as soon as logout/switching begins.
- [ ] Access tokens, ID tokens, and refresh tokens are handled according to their roles.
- [ ] Tokens are stored in OS-protected storage; no static secrets embedded in the app.
- [ ] A workflow exists to revoke refresh tokens/grants when supported by the provider.
- [ ] UI distinguishes successful local cleanup from confirmed server-side revocation.
- [ ] RP-Initiated Logout uses a trusted endpoint, registered redirect URI, and verified `state`.
- [ ] Account selection uses an appropriate `prompt` when supported by the provider; do not assume the OP session was cleared.
- [ ] Caches, databases, files, thumbnails, drafts, and offline queues are partitioned by account.
- [ ] Stale requests/jobs cannot write responses into a new account.
- [ ] Push notifications and deep links are bound to the proper account context.
- [ ] Offline local logout is supported and revocation limits are clearly stated.
- [ ] Remote revocation exists for lost or compromised devices.
- [ ] Clear local data is not confused with server-side account deletion.
- [ ] Secure erasure is not claimed if backups or copies exist outside app control.
- [ ] Tests cover multiple accounts, late responses, app kill mid-logout, offline logout, token rotation, and revocation failures.

## 23. Key Takeaways

- Local logout ends the local session; OP logout ends the SSO session at the provider where supported; token revocation handles tokens/grants at the authorization server.
- Deleting tokens on a device does not revoke copies of tokens that were already stolen.
- Access tokens, ID tokens, and refresh tokens have distinct roles; refresh tokens require special protection.
- Native apps should use Authorization Code + PKCE via the system browser and contain no shared client secrets.
- Account switching must isolate tokens, caches, databases, files, background requests, queues, and notifications per account.
- Late responses from an old account must never write into a new account's data.
- When offline, the app can complete local logout but cannot assert that the server revoked tokens.
- Clearing local data does not equate to deleting the server-side account or securely erasing all copies.
- Lost devices require remote revocation and activity review; remote wipe is only an additional layer.
- UI must accurately state the scope of logout and revocation status.

When designing mobile logout, treat it as an ordered security transition: stop using old credentials, end required sessions, revoke tokens when possible, clear account-scoped data, and prevent old tasks from affecting a new session. Clear boundary definitions allow users to switch accounts safely without leaving the previous account's data or permissions lingering unintentionally.
