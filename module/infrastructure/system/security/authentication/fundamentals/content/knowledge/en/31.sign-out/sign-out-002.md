# Local Logout

**Local logout** is the operation of terminating a login session managed by a single application or relying party (RP). When a user chooses to sign out of the learning platform, the application must invalidate the server-side session, stop accepting the corresponding cookie/session credential, handle any refresh tokens belonging to that session, and clear local authentication state on the client. The goal is to ensure that the current session's credentials can no longer grant access to the application after logout is confirmed.

Local logout has a specific scope: it terminates the session at the current application. It does not automatically sign the user out of the Identity Provider (IdP), other SSO applications, other devices, or all sessions of the account. This is an important point in identity federation systems: an application's cookies and the IdP's SSO cookies typically belong to different domains and lifecycles.

This lesson belongs to the **Sign-out** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners need to understand how to terminate server-side sessions, delete cookies with the correct scope, revoke refresh tokens, handle already-issued access tokens, synchronize multiple tabs/devices, protect logout endpoints against CSRF, and distinguish local logout from RP-Initiated Logout or global logout.

Key point: **deleting cookies in the browser is not enough to guarantee the session has been terminated**. If a session ID or refresh token has been copied, that credential can still be used elsewhere unless the server has revoked the corresponding state. A secure logout process must handle server state, client credentials, and federation scope according to policy.

## 1. What Does Local Logout Solve?

In a web application, a user typically logs in once and sends multiple requests with a session cookie. The server looks up the cookie to identify the session and principal. When the user logs out, the application must render that session invalid.

Conceptual flow:

1. The user proactively selects Logout.
2. The browser sends a logout request to the right application, accompanied by the session credential and appropriate CSRF protection.
3. The server identifies the current session, validates the request, and records the termination request.
4. The server marks the session revoked/terminated and invalidates credentials scoped to that session per policy.
5. The server sends a cookie-deletion response using the same cookie scope that was set.
6. The client clears local authentication state, updates the UI, and notifies the user of the result.
7. The system records an audit event without secrets.

A successful logout response must not merely mean "the browser deleted a string." It must reflect that the server has stopped accepting the session credential.

### 1.1. Local Logout Flow Example

    User
      |
      | Select Logout
      v
    Browser
      |
      | POST /logout + session cookie + CSRF token
      v
    Application / RP
      |
      | Verify request and identify session
      v
    Session Store
      |
      | Revoke current session
      v
    Application / RP
      |
      | (If applicable) ask Authorization Server to revoke refresh token
      | Expired Set-Cookie + logout response
      v
    Browser
      |
      | Clear client-side auth state
      v
    User sees signed-out state

The Authorization Server may be a separate service or part of the same system as the application. If the application uses server-side sessions without refresh tokens, calling an authorization server is unnecessary.

### 1.2. Logout Is a State-Changing Operation

Logout alters session state and can disrupt current access. Therefore, the local logout endpoint must be protected against forged requests. Logout should not occur simply because the browser loads a URL via GET, such as when an attacker embeds a logout link on an external page.

Some federation protocols have their own logout endpoints and parameters. They must follow the protocol specification; an application's local logout endpoint should not be conflated with a federation endpoint.

## 2. Distinguishing Logout Scopes

The word "sign out" can refer to several different actions. The UI and API must clearly define the scope so users know what will happen.

| Scope | Action | What Does Not Automatically Happen |
| --- | --- | --- |
| **Local logout** | Terminates the session at the current application. | Does not delete sessions at the IdP or other applications. |
| **Current browser session** | Terminates the current session in the browser being used. | Does not necessarily terminate sessions on other browsers. |
| **Current device logout** | Revokes sessions/credentials bound to the current device per policy. | Does not necessarily affect other devices. |
| **All application sessions** | Revokes all sessions of the account at one application. | Does not necessarily sign out of the IdP or other services. |
| **Global/IdP logout** | Terminates the session at the IdP and coordinates logout with related RPs if supported by the protocol. | Does not guarantee all downstream systems received the event immediately. |
| **Account disable / incident containment** | Locks the account or performs broader revocation for incident response. | This is not merely a normal logout operation. |

### 2.1. Local Logout Is Not Global Logout

Suppose a user signs in to the corporate IdP, then opens the learning application and the HR management application. Each application may create its own session after receiving the federation result.

When the user logs out of the learning application:

- The session at the learning application must be revoked.
- Cookies of the learning application must be deleted.
- Refresh tokens belonging to that client/session must be handled per policy.
- The session at the HR application may still remain valid.
- The SSO cookie at the IdP may still exist, so a subsequent visit to the learning application may sign in quickly or without prompting for credentials.

This is normal behavior if the product only provides local logout. If the UX requires "signing out of all applications," global logout must be implemented according to the protocol and IdP capabilities.

### 2.2. Current Logout vs. Logout All Devices

A "Logout" button should normally terminate the session currently in use. A "Sign out all devices" feature requires a separate action and may require step-up authentication because it affects multiple sessions and can disrupt work.

The server needs to know which sessions belong to which account, device, or client. All of a user's sessions cannot be inferred simply by deleting the current browser's cookie.

## 3. Invalidating Server-Side Sessions

With server-side sessions, the browser typically holds only an opaque session ID. The server stores a record containing the account, tenant, status, expiration, and authentication metadata. Local logout must modify the record or lookup state so that the old session ID is no longer accepted.

Conceptual record example:

    {
      "session_id_hash": "keyed-hash-of-session-id",
      "subject_id": "usr-57",
      "client_id": "learning-web",
      "tenant_id": "org-7",
      "created_at": "2026-11-22T05:00:00Z",
      "last_seen_at": "2026-11-22T05:10:00Z",
      "absolute_expires_at": "2026-11-22T13:00:00Z",
      "status": "active",
      "revoked_at": null
    }

On logout, the server can transition `status` to `revoked`, set `revoked_at`, or delete the record depending on the design. Keeping a short-lived tombstone can be useful for replay detection, auditing, and cache synchronization; session data need not be kept longer than required.

### 3.1. Do Not Rely Only on Cookie Expiry

A cookie may expire in the browser while the session record remains active. If an attacker copied the session ID earlier, they can send the cookie from another client until the server revokes it or the session expires.

Conversely, the server may revoke a session before the cookie expires. The browser still sends the old cookie, but the server rejects it because the session is no longer active. Thus, server-side invalidation is the decisive step.

### 3.2. Session ID Must Become Useless After Logout

After a session is revoked:

- Every new request using that session ID must be rejected.
- A logged-out session must not be automatically recreated just because the cookie is still present.
- An old session ID must not be accepted as proof of login during temporary cache/store outages.
- Refresh endpoints or auxiliary endpoints must not restore a revoked session.
- The same session ID must not be reused for the next login.

The next login must generate a new session ID using a CSPRNG. Do not "reactivate" an old session to save work.

### 3.3. Distributed Session Stores and Caches

In multi-instance systems, sessions may be stored in Redis, a database, or a session service. Logout must update state so that every node stops accepting the session.

If a node caches active results for too long, that node may continue allowing requests after logout. Required controls:
- Cache TTL aligned with revocation requirements.
- An invalidation/event mechanism so nodes receive revocation status.
- Checking the latest version/status before sensitive actions.
- Handling duplicate/out-of-order events and synchronization failures.
- Clearly defining the maximum acceptable revocation delay.

For administrative sessions or sensitive data, do not depend on long-lived active caches. If the session store is unavailable, policy must prefer rejecting session-required requests rather than treating unchecked sessions as valid.

## 4. Handling Refresh Tokens on Logout

An application may hold a refresh token to obtain new access tokens after an access token expires. If the user logs out, the refresh token for that client/session typically needs to be revoked or invalidated per policy. Otherwise, the client can keep obtaining new tokens even though the UI reported sign-out.

### 4.1. Refresh Token Rotation and Token Families

With rotation, the authorization server issues a new refresh token on each use and marks the old token consumed. Tokens may belong to a family/session. On local logout:
- Revoke the current refresh token or token family bound to the session/client according to system semantics.
- Mark the grant/session inactive if required by policy.
- Delete the refresh token from client storage.
- Do not revoke tokens belonging to other clients or other sessions unless required by the logout scope.
- Handle retries and races between an in-flight refresh and logout.

If a refresh request and logout occur nearly simultaneously, the server needs clear ordering rules. A refresh started before logout might receive its response after logout; the client must check generation/session state before storing the new token. The server should also ensure that a revoked refresh token cannot spawn a new branch.

### 4.2. OAuth Token Revocation

OAuth Token Revocation (RFC 7009) defines an endpoint for a client to ask the authorization server to revoke a token. Specific endpoints and semantics depend on the provider and token type. The authorization server may revoke the submitted token and related tokens per policy; the client must understand supported behavior.

A successful revocation response does not mean every resource server immediately stops accepting every issued access token. That depends on token type, how resource servers verify tokens, and which state/revocation mechanisms are deployed.

### 4.3. Issued Access Tokens May Still Be Valid

This distinction must be clear:

- **Opaque access tokens** can be checked via introspection; inactive status can be enforced according to cache policy.
- **JWT access tokens** verified offline by resource servers may continue to be accepted until `exp` unless the API checks a denylist, token version, session state, or another revocation mechanism.
- **Sender-constrained tokens** reduce the ability to use a stolen token elsewhere, but do not replace logout/revocation.
- **Short-lived access tokens** limit the lifetime window of old permissions, but do not provide immediate revocation.

If logout is required to block access nearly immediately, the token/resource-server design must include an appropriate state-checking mechanism. Do not claim "logout revoked all tokens immediately" if only cookies and refresh tokens were cleared.

## 5. Deleting Authentication Cookies Properly

The server typically sets session cookies using `Set-Cookie`. On logout, the server sends back the same cookie name with an empty or expired value, preserving the attributes that define the cookie's scope.

Initial cookie example:

    HTTP/1.1 200 OK
    Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

Logout response:

    HTTP/1.1 204 No Content
    Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
    Cache-Control: no-store

### 5.1. Cookie Scope on Deletion Must Match

Browsers identify cookies by name and scope attributes such as `Domain`/`Path`. If the original cookie was set with a specific `Domain` or `Path`, the deletion response must match that scope. Sending an empty cookie at a different `Path` may create a separate cookie instead of deleting the old one.

For the `__Host-` cookie prefix, the cookie must have `Secure`, `Path=/`, and no `Domain`. Preserve those conditions when deleting. Do not use JavaScript to try to delete `HttpOnly` cookies; browsers only allow the server to control such cookies via response headers.

### 5.2. Cookie Expiry and Server Expiry Are Separate Concerns

- `Max-Age=0` or a past `Expires` tells the browser to delete the cookie.
- Server-side session revocation makes the session credential no longer accepted.
- Both operations must be coordinated, but neither replaces the other.

If the browser fails to receive the cookie-deletion response due to network loss, the server-side session must still be revoked if the logout request was processed. If the server could not process the request, the client may clear local state to prevent accidental reuse, but must distinguish "revoked server-side" from "cleared local data."

## 6. Clearing Client-Side Authentication State

An application may store authentication state in cookies, memory, `sessionStorage`, IndexedDB, native secure storage, or service workers. Logout must clear the exact data owned by the application.

### 6.1. Browser Applications

Actions that may be required:
- Delete access/refresh tokens if the application stores them client-side.
- Clear principal details, roles, or cached authorization state from memory.
- Delete temporary session-related data from `sessionStorage`/IndexedDB if present.
- Stop polling, background refresh, and tasks using the old session.
- Transition the UI to the anonymous state.
- Synchronize other tabs within the same application.
- Navigate to a public page or a safe login page.

Do not store long-lived bearer tokens in `localStorage` when a safer architecture exists. With a BFF, the browser typically holds only an `HttpOnly` cookie; OAuth tokens remain server-side. JavaScript cannot read `HttpOnly` cookies and does not need to try to do so to log out.

### 6.2. Mobile and Desktop Applications

Native apps must delete app-owned credentials/tokens from the OS secure storage within the session scope:
- Keychain/Keystore or equivalent secure storage.
- Token caches and refresh state.
- App-private cookie jars, if any.
- In-memory credentials and background tasks.
- Local account selection/session state.

Do not delete all user data or credentials belonging to other apps. If an app supports multiple accounts, logging out one account must preserve the remaining accounts according to UX and policy.

### 6.3. CLIs and Workloads

CLIs may store tokens in an OS credential store or configuration file. Logout must delete/revoke credentials for the corresponding profile and prevent commands from continuing to use old caches. For workloads/service accounts, the corresponding operation is typically rotating/revoking credentials or disabling the identity per operational procedures; it should not be called user logout if there is no interactive session.

### 6.4. Do Not Confuse Browser Cache with Session

Clearing the browser cache does not guarantee the server session is revoked. Conversely, logout does not necessarily require deleting every image, CSS file, or public asset from cache. For sensitive data, use response caching policies such as `Cache-Control: no-store` appropriately and avoid caching responses containing personal data on shared devices.

The `Clear-Site-Data` header can clear multiple types of origin data in supported browsers, though its scope can be broad and affect other applications sharing the origin. Use it only when the impact is understood; it does not replace server-side session invalidation.

## 7. Protecting the Logout Endpoint Against CSRF

Cookies are automatically attached by browsers according to cookie rules. An attacker can cause a browser to send a request to an application where the user is signed in. If a logout endpoint accepts GET without origin verification, an attacker can trigger an unwanted logout (logout CSRF).

Logout CSRF does not typically grant privileges directly to the attacker, but it can cause disruption, break flows, and assist certain account-confusion scenarios. The logout endpoint still requires secure design.

### 7.1. Use POST and CSRF Protection

For standard local logout:
- Use POST or a state-changing method per API contract.
- Verify a session-bound CSRF token when the architecture uses cookies.
- Validate `Origin`/`Referer` according to policy and trusted proxies.
- Set an appropriate `SameSite` attribute on session cookies.
- Do not mutate state simply when the browser loads a GET link.
- Do not rely solely on CORS for CSRF protection.

Form example:

    <form method="post" action="/logout">
      <input type="hidden" name="csrf_token" value="SERVER_GENERATED_TOKEN">
      <button type="submit">Sign out</button>
    </form>

CSRF tokens must be bound to the session or protected according to the chosen pattern. Do not place tokens in URLs because URLs can appear in logs, history, and `Referer`.

### 7.2. GET May Appear in Federation Protocols

Some protocols or RP-Initiated Logout endpoints use browser GET redirects to the OP's endpoint. That does not mean the application's local logout endpoint should use GET to revoke sessions without protection. Distinguish between federation protocols, CSRF/state validation, and local session operations.

## 8. Logout in OpenID Connect and SSO

OIDC provides logout mechanisms for RPs and OPs to coordinate session termination. RP local logout and logout at the OP are two distinct scopes.

### 8.1. Local RP Logout

An RP application can:
1. Revoke the local session.
2. Delete RP cookies.
3. Clear local tokens/caches.
4. Redirect the user to a logged-out page.

If the IdP still holds an SSO session, the next time the user visits the RP they may be re-authenticated without entering a password, depending on `prompt`, `max_age`, and policy. This is not a bug if the product only promises local logout.

### 8.2. RP-Initiated Logout

OIDC RP-Initiated Logout allows the RP to redirect the browser to the OP's logout endpoint, typically published in discovery metadata. The RP can send parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state` per the specification and OP configuration.

Key considerations:
- The RP must end the local session per policy, without relying entirely on a successful redirect.
- `post_logout_redirect_uri` must be strictly registered/validated to prevent open redirects.
- `state` helps correlate the returning result with the logout transaction.
- Do not log ID token hints or sensitive tokens.
- The OP may not support every feature or may have profile-specific behavior; follow agreed-upon implementation documentation.

### 8.3. Front-Channel and Back-Channel Logout

- **Front-channel logout:** The OP uses the browser/front channel to notify related RPs. Browser privacy controls, iframe restrictions, or inactive clients can affect delivery.
- **Back-channel logout:** The OP sends a Logout Token to the RP's endpoint over a back channel. The RP verifies the token, issuer, audience, logout event, and session/subject identifiers per specification before revoking the session.

The RP must not trust a logout message merely because it arrives at the endpoint. Back-channel Logout Tokens must be cryptographically verified and claim-checked per OIDC Back-Channel Logout. Sessions to revoke must be mapped accurately; do not delete all sessions for an account if the message targets only one session and the protocol provides a session identifier.

### 8.4. Do Not Assume All Applications Are Logged Out

Global logout depends on IdP and RP support, federation configuration, delivery timing, and application availability. An offline RP or one without logout support may miss the notification. For systems requiring immediate revocation, add account/session revocation or state checks at resource servers.

## 9. Handling Multiple Tabs and In-Flight Requests

A user may have multiple tabs of the same application open. After logging out in tab A, tab B should not continue displaying signed-in state or sending requests as if the session were still active.

### 9.1. Multi-Tab Synchronization

Applications can use `BroadcastChannel`, `storage` events, or a UI synchronization mechanism to notify same-origin tabs of logout. Messages should contain only a simple event, never session IDs or tokens.

Pseudocode example:

    // Tab that logged out
    const channel = new BroadcastChannel("app-auth-events");
    channel.postMessage({ type: "LOCAL_LOGOUT" });

    // Other tabs
    channel.onmessage = (event) => {
      if (event.data?.type === "LOCAL_LOGOUT") {
        clearInMemoryAuthState();
        stopBackgroundRefresh();
        showSignedOutView();
      }
    };

This is UI and client-task synchronization. Server-side session revocation remains the authoritative source; even if another tab misses the message, it must receive `401`/unauthorized when sending requests with the revoked session.

### 9.2. Requests In Flight at Logout Time

Logout does not necessarily abort a request that has already passed authorization and begun executing. Define clear semantics:
- Requests starting after revocation must be rejected.
- Requests authorized prior to revocation may complete depending on transaction boundaries.
- For sensitive operations, session/account state can be re-checked right before commit.
- Background jobs created before logout need an explicit policy on whether to continue or cancel.
- Do not let a late refresh response overwrite the client's logged-out state.

If strict guarantees are needed, bind requests/jobs to a session version or authorization decision ID and re-check before critical side effects.

### 9.3. Race Between Refresh and Logout

A common scenario:
1. Tab A sends a refresh request.
2. Tab B performs logout and revokes the refresh token/session.
3. The refresh response from step 1 arrives after logout.
4. The client accidentally stores the new access/refresh tokens and restores signed-in state.

Mitigation:
- Use an auth-state generation/version on the client; logout increments the generation.
- The refresh request captures the generation when started; the response is stored only if the generation still matches.
- The server serializes refresh/revoke per token family/session and ensures a revoked token cannot create a new branch afterward.
- Stop refresh timers and abort cancelable requests.
- Check session state before accepting a refresh response.

## 10. Logout Failures and Resilience

Not every logout request succeeds. Networks can drop, session stores can fail, or the authorization server can become unresponsive. The UI must accurately communicate what occurred.

### 10.1. Server Revoked, Browser Missed the Response

If the server recorded the revocation successfully but the response was lost, the cookie may remain in the browser. Subsequent requests still send the old cookie, which the server must reject. When the user reloads, the application can receive `401` and clear the leftover cookie.

This is why server-side invalidation must be independent of whether the browser receives `Set-Cookie`.

### 10.2. Client Cleared State, Server Did Not Confirm

If the server fails to process the logout request, the client can clear tokens from local memory and transition the UI to the logged-out state to prevent continued use. However, if the session ID was copied, it may still work elsewhere.

The application should:
- Clearly indicate when server-side revocation has not been confirmed.
- Allow retrying when connectivity recovers.
- Optionally send the revocation request via a safe/idempotent retry channel.
- Not claim all sessions were terminated when only local state was cleared.
- For high risk, provide a contact path or another authenticated session management option.

### 10.3. Logout Must Be Idempotent

Users may click Logout multiple times, browsers may retry requests, or proxies may resend after a timeout. Calling logout repeatedly on a revoked session should yield a safe, consistent result; it must not create a new session or alter another account.

The server can return the same success state when a session is already revoked, provided it does not leak sensitive details. Revoking a refresh token should also handle already-inactive tokens per authorization server semantics.

## 11. Protecting Data After Logout

After logout, the application must prevent private data from the previous session from remaining visible or accessible on shared devices.

- Do not cache sensitive responses in browsers/proxies unnecessarily; use `Cache-Control: no-store` appropriately.
- Clear principal details and account data from UI state.
- Prevent re-accessing protected pages via back/forward cache by design and re-check authorization when pages/requests are restored.
- Do not treat hiding buttons or redirecting to the login page as security controls.
- Enforce server-side API checks on every request, including requests originating from old tabs.
- For native apps, clear sensitive session data from the appropriate storage areas.
- Do not delete user-retained data such as offline documents if product policy allows and the data is protected; distinguish public data from private data.

Pages restored from the browser's back-forward cache can display content rendered before logout. Applications should handle page-restore events and verify the session before continuing operations; the server must still protect APIs and new responses.

## 12. Logout Auditing and Notifications

Logout is a useful security event, especially when tied to lost devices, account takeovers, or bulk session revocations.

Audit events can record:
- Event ID and timestamp.
- Subject/account and tenant ID.
- Application/client ID.
- Hashed session reference or internal non-secret ID.
- Logout scope: current session, all app sessions, or federation logout.
- Results of server-side revocation and refresh-token handling.
- Initiating source: user action, admin action, or incident response.
- Correlation/request ID and policy version if applicable.

Do not log session cookies, raw session IDs, access tokens, refresh tokens, ID tokens, or CSRF tokens.

Notifications can be appropriate for logout from an unfamiliar device, logout all devices, or admin revocation. Normal logouts on the same device do not necessarily need emails; avoid excessive notifications that cause users to ignore genuine alerts.

## 13. Local Logout API and Pseudocode

An illustrative API:

    POST /logout
    Cookie: __Host-session=RANDOM_OPAQUE_VALUE
    X-CSRF-Token: SERVER_GENERATED_TOKEN
    Content-Type: application/json

    {}

Response:

    HTTP/1.1 204 No Content
    Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
    Cache-Control: no-store

Server-side pseudocode:

    localLogout(request):
        require request.method == "POST"
        session = resolveSessionFromCookie(request)
        require validCsrf(request, session)

        if session is absent:
            clearSessionCookieInResponse()
            return noContent()

        with atomicTransaction:
            current = loadSessionForUpdate(session.id)

            if current.status == "active":
                markSessionRevoked(current.id, nowUtc())
                revokeRefreshCredentialBoundTo(current.id)
                stopOrInvalidateSessionBoundJobs(current.id)
                writeAuditEvent(
                    type = "local_logout",
                    subject = current.subjectId,
                    client = current.clientId,
                    sessionRef = safeReference(current.id)
                )

        clearSessionCookieInResponse()
        return noContent()

The pseudocode only illustrates the principle. In practice, you must handle cases where the session store and authorization server live in separate services. Do not hold database transactions open during long network calls; an outbox/event or saga with explicit state can be used to guarantee revocation and retries. Do not let a refresh-token revocation failure revert an already-revoked local session back to active.

### 13.1. Operation Order and Consistency

A design typically prioritizes:
1. Validate the logout request and identify the session.
2. Persistently record the local session as revoked.
3. Stop accepting new requests using that session.
4. Issue the refresh token/grant revocation request per client/session.
5. Clear cookies and client state.
6. Audit the outcome of each step and retry incomplete downstream steps.

If the token revocation service is temporarily unavailable, the local session must still be invalidated. The system must record a pending/retry status for the downstream revocation step and ensure the refresh endpoint does not issue new tokens for a logged-out session.

## 14. Threat Model for Local Logout

| Threat | How It Happens | Impact | Control |
| --- | --- | --- | --- |
| **Cookie-only logout** | Client deletes cookie only while server keeps session active. | Copied session ID remains usable. | Server-side revocation and cookie deletion. |
| **Refresh token survives logout** | Refresh token remains active after UI reports logout. | Client/attacker can request new access tokens. | Revoke token/family and clear local storage. |
| **Logout CSRF** | External site forces browser to send logout request. | User is logged out unexpectedly. | POST, CSRF token, Origin check, SameSite. |
| **Local/global confusion** | UI promises system-wide logout but revokes only RP session. | User thinks IdP and other apps are logged out. | Display accurate scope, use federation logout when supported. |
| **Refresh/logout race** | Refresh response arrives after logout and saves token again. | Client accidentally signs back in. | Generation/version, server-side serialization, and revocation. |
| **Stale session cache** | Another node keeps treating session as active after revocation. | Post-logout requests still accepted. | Cache invalidation, TTL, and state check. |
| **Back-button data exposure** | Browser restores page rendered prior to logout. | Next user sees old data on shared device. | Appropriate `no-store`, page restore handling, API authorization. |
| **Open redirect after logout** | Redirect URL controlled by client. | Redirects to phishing page or leaks info. | Allowlist post-logout redirect URIs and state validation. |
| **Partial logout failure** | Server revocation fails while client reports full success. | Copied session may continue working. | Explicit outcome status, retries, and audit. |
| **Overbroad revocation** | Logging out one app revokes another client's tokens/sessions. | Disrupts SSO or unrelated services. | Scope revocation strictly to client, session, and requested scope. |

## 15. Practical Scenario: User Logs Out but Automatically Signs Back In

**Context:** Learner An signs in to the platform via the corporate IdP. The application creates its own session cookie. An selects Logout; the application deletes the local cookie and redirects to the login page. When An clicks Login again, the browser redirects to the IdP and immediately returns to the application without asking for a password.

**Analysis:**

1. The application's local session may have been properly revoked.
2. The SSO cookie at the IdP is still valid.
3. When the RP initiates a new OIDC/SAML login, the IdP recognizes the browser still has a session and may return an authentication result per policy.
4. Seeing an immediate re-login, the user might think logout failed.
5. This is the difference between local logout and IdP/global logout, not necessarily a session invalidation bug.

**UX and Technical Design:**

- Explicitly state "You have signed out of this application" if only local logout occurred.
- If IdP sign-out is also needed, redirect via RP-Initiated Logout or a supported federation mechanism.
- Do not promise all RPs are logged out if the IdP lacks coordination or an RP failed to receive the notification.
- When fresh authentication is required for the next login, use appropriate parameters/policies such as `prompt=login` or `max_age` per OIDC and agreement with the OP; do not use them as a substitute for session revocation.
- Test across browsers with multiple RPs, multiple tabs, and varying cookie policies.

**Exercise:** If a user wants to stay signed in at the IdP while leaving the learning application on a shared machine, what should be chosen? Local logout may be suitable if the RP session is revoked and sensitive data is no longer visible. If it is necessary to ensure another user cannot continue using SSO into other applications on the same browser, an IdP logout or clearing the browser profile per device policy is required; local logout alone does not cover that scope.

## 16. Local Logout Implementation Checklist

- [ ] Clearly define scope: current app, browser, device, all app sessions, or IdP/global logout.
- [ ] Use a CSRF-protected state-changing endpoint; do not log out via standard GET.
- [ ] Identify the session from a trusted server credential and revoke it server-side.
- [ ] Ensure old session IDs are rejected across all nodes, caches, and APIs.
- [ ] Generate a new session ID on re-login; do not reactivate old sessions.
- [ ] Revoke refresh tokens/token families/grants for the right client and scope per policy.
- [ ] Understand the limitations of issued access tokens, especially offline-verified JWTs.
- [ ] Delete cookies using the exact name and `Domain`/`Path` scope; preserve prefix attributes.
- [ ] Clear tokens/state in memory and app-managed storage; stop background refreshes.
- [ ] Synchronize logout across tabs without broadcasting secrets.
- [ ] Handle races between refresh and logout, late callbacks, and in-flight requests.
- [ ] Configure appropriate TTLs/cache invalidation for distributed session revocation.
- [ ] Define behavior when the session store or token revocation service is unavailable.
- [ ] Make logout idempotent so retries are safe.
- [ ] Do not claim global logout when only local sessions were revoked.
- [ ] Test post-logout redirects, CSRF, back/forward cache, and data on shared devices.
- [ ] Audit scope and outcome without logging cookies/tokens/CSRF secrets.
- [ ] Test current-session logout, all-session logout, SSO re-login, multi-tab, multi-node, and partial failures.

## 17. Self-Check Questions

**1. What is local logout?**  
It is terminating the session managed by the current application, invalidating that session's credentials, and clearing local authentication state within the application's scope.

**2. Is deleting cookies enough for a secure logout?**  
No. A copied session ID can continue to be used if the server has not revoked the session record.

**3. Does local logout sign out of the IdP?**  
Not by default. The SSO cookie/session at the IdP may remain active and the user may be signed back in automatically.

**4. Do refresh tokens need to be handled on logout?**  
Yes, if the application uses refresh tokens tied to that session/client. They must be revoked or invalidated per policy and deleted from client storage.

**5. Do issued JWT access tokens always become invalid immediately on logout?**  
No. Resource servers verifying JWTs offline can keep accepting them until expiry unless a denylist, introspection, version/session check, or equivalent mechanism exists.

**6. Why does a local logout endpoint need CSRF protection?**  
Because browsers automatically attach cookies and an external site can try to force the browser to send a logout request, causing disruption or account confusion.

**7. Which attributes must match when deleting a cookie?**  
The same name and cookie scope, especially `Domain`/`Path`. With the `__Host-` prefix, `Secure`, `Path=/`, and no `Domain` must be maintained.

**8. How should multiple tabs become aware of logout?**  
A secret-free event can be broadcast to update the UI; server-side revocation remains the authoritative source and all subsequent requests must be rejected.

**9. What if a refresh response arrives after logout?**  
The client must check the auth-state generation/session state before saving tokens; the server must serialize refresh and revocation so revoked tokens cannot create new sessions.

**10. When is global logout needed?**  
When termination of the IdP session or related RPs is also required. Federation mechanisms such as RP-Initiated, front-channel, or back-channel logout must be used, along with understanding delivery limitations.

**Remember:** Local logout is complete only when the application terminates the server-side session and handles credentials belonging to that session while clearing client cookies and state. Protect the logout endpoint, revoke refresh tokens by scope, understand that access tokens may remain valid, handle multi-tab/races/caches, and clearly distinguish local logout from global SSO logout.
