# Distinguishing Token Revocation, Logout, and Local Session Deletion

In OAuth 2.0 and OpenID Connect (OIDC), three operations are often grouped together as "signing out," yet they actually have distinct scopes:

- **Token revocation** asks the authorization server to invalidate an access token or refresh token according to provider capabilities.
- **Logout at the OpenID Provider (OP)** terminates the SSO login session at the identity provider per OIDC protocols and OP policy.
- **Local session deletion** terminates the user's session at the application itself, clearing cookies/sessions or credentials stored by that application.

These three operations do not automatically replace one another. Deleting an application cookie does not revoke already-issued refresh tokens. Revoking a refresh token does not necessarily invalidate already-issued JWT access tokens immediately. Ending the SSO session at the OP also does not automatically clear session data across all logged-in applications. A complete logout flow must clarify at which scope the user wants to end their session and coordinate the right components.

In module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, distinguishing these three actions enables clear logout design, lost-device handling, consent revocation, and preventing sessions from remaining active after a user believes they have signed out. This content applies to web, SPA, mobile, and service architectures, independent of Java, Spring, or Spring Security.

## Three Actions with Different Scopes

| Action | Primary Executing Component | Affected Target | What Cannot Be Assumed |
|---|---|---|---|
| Revoke token | Authorization server via revocation endpoint or admin API | Specific token, related tokens, or grant per provider policy | Cannot assume every access token is immediately blocked across all APIs |
| Logout at OP | OpenID Provider via RP-Initiated Logout or supported logout mechanism | User's SSO login session at the OP | Cannot assume all logged-in apps delete their sessions or all tokens are revoked |
| Local session deletion | Application/client | Session cookies, server-side session, login state, and local application credentials | Cannot assume OP sessions or tokens copied elsewhere are invalidated |

Example: a user logs into `calendar.example.test` via an OP. The application creates its own session cookie while its backend holds a refresh token. When the user chooses "Sign out of this app", the backend can destroy its session, clear the cookie, and send the refresh token to the revocation endpoint. If the product also offers "Sign out of SSO account", the application can redirect the browser to the OP's end-session endpoint. The two options serve different purposes and have different impacts.

## Token Revocation: Invalidating Credentials at the Authorization Server

OAuth 2.0 defines token revocation in RFC 7009. The client sends the token to revoke to the published or reliably configured revocation endpoint. Typically, the request uses HTTP POST over TLS with the `token` parameter and optionally `token_type_hint`.

~~~http
POST /revoke HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<refresh-token>&token_type_hint=refresh_token
~~~

Confidential clients authenticate at the endpoint using their registered method if required by the provider. Public clients lack a trustworthy shared secret; they use client identification according to provider-supported rules. Never send tokens in URLs, query strings, shell history, or logs.

### Revoking Refresh Tokens

Revoking a refresh token prevents the client from using that token to obtain new access tokens. Providers may revoke the single token, the token family created by rotation, or other tokens under the same grant. RFC 7009 allows the authorization server to revoke other tokens based on the same authorization grant; exact scope depends on implementation.

Once the request is processed, the client must stop using the refresh token, delete local copies, and halt background tasks relying on that grant. If the token was copied prior to revocation, deleting the application's copy does not remove the attacker's copy; the state at the authorization server determines whether the token remains accepted.

### Revoking Access Tokens

Some providers support revoking access tokens directly or revoking related tokens when a grant is revoked. Verify this capability in provider documentation.

Impact on APIs depends on how resource servers verify access tokens:

- For opaque tokens checked via introspection, resource servers can receive `active=false` on the next check after revocation state updates.
- If introspection is cached, tokens may continue to be accepted until the cache expires or is invalidated.
- For self-contained JWTs verified locally using only signatures and time claims, APIs may continue accepting tokens until `exp` unless a denylist, grant status check, or another revocation mechanism exists.

Consequently, HTTP 200 from the revocation endpoint means the revocation request was processed per protocol; it does not prove every resource server immediately stopped accepting the token. RFC 7009 allows returning success even when a token is invalid or already revoked to avoid disclosing token state.

## Logout at the OpenID Provider: Ending the SSO Session

OIDC RP-Initiated Logout lets a Relying Party (RP), i.e., an OIDC application, ask the OP to end the user's login session. OPs typically publish `end_session_endpoint` in OpenID Provider Configuration Metadata when supported.

The RP can redirect the browser to this endpoint. A request typically includes:

- **id_token_hint**: a previously issued ID token for the RP, helping the OP identify the associated session or user. This parameter is recommended in RP-Initiated Logout when available.
- **post_logout_redirect_uri**: the URI to which the OP can redirect the browser after logout; this URI must be registered and accepted by the OP.
- **state**: a random value allowing the RP to correlate the post-logout callback with the pending transaction.

Illustrative example:

~~~text
GET /logout?
    id_token_hint=<previous-id-token>&
    post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Flogged-out&
    state=<random-state>
~~~

This is a structural example, not a universal endpoint across all providers. RPs must obtain `end_session_endpoint` from trusted metadata or verified configuration, follow the GET/POST methods supported by the OP, and verify `post_logout_redirect_uri` is registered. Never pass access tokens or refresh tokens in logout URLs.

Logout at the OP aims to terminate the SSO session at the OP. That may require re-authentication on the next login, but does not mean the OP has revoked all access tokens, refresh tokens, or grants of the RP. Token revocation must be performed separately if the application wants to terminate API access.

### SSO Logout Can Affect Multiple Applications

A user may sign in once at the OP and access multiple RPs. When one RP requests logout at the OP, the OP handles the SSO session per its policy. Other RPs can be notified via Front-Channel Logout or Back-Channel Logout if both the OP and RPs support and configure them.

- **Front-Channel Logout** uses the browser to deliver logout notifications to RPs, typically via iframes or redirects. Third-party cookies, browser policies, and tab states can impact reliability.
- **Back-Channel Logout** allows the OP to send a Logout Token directly to a registered RP endpoint. The RP verifies the Logout Token and ends the corresponding session, typically based on `sid` or `sub`.

These mechanisms are application session termination notifications. They do not replace the revocation endpoint and do not guarantee resource servers reject all issued access tokens. RPs must validate Logout Tokens per specification—checking issuer, audience, logout event, and relevant claims—before deleting sessions.

## Local Session Deletion: Ending Login at the Application

Each application can maintain its own session after completing OAuth/OIDC. In web apps with backends, the browser usually holds a session cookie while the backend stores session state and possibly access/refresh tokens. Deleting the local session means the application destroys session state and ensures old cookies are no longer accepted.

Basic procedure:

1. Identify the current session from the cookie or session identifier.
2. Invalidate the server-side session or mark it invalid.
3. Clear the cookie using a cookie with matching name, Path, and Domain; preserve `Secure`, `HttpOnly`, and `SameSite` attributes as designed.
4. Clear token caches or local credentials tied to that session per policy.
5. Clear UI state and navigate to a logged-out page.
6. If the user chose SSO logout or token revocation, execute those additional steps.

Deleting only the browser cookie without invalidating the server-side session allows copied cookies to remain usable. Conversely, deleting only the server-side session without clearing the cookie leaves the browser continuing to send an old cookie even though the server rejects it. Handle both sides.

For applications using JWTs as session credentials, removing a token from memory or cookies only removes the client's copy. If the JWT remains valid and APIs verify independently, a stolen copy can still be used. When immediate blocking is required, server-side mechanisms such as denylists, session versions, introspection, or revocation state are necessary.

## Distinguishing Local Logout from SSO Logout

| User Choice | Minimum Action | Impact |
|---|---|---|
| "Sign out of this app" | Destroy local session, delete local cookies and credentials per policy | Current application no longer considers the browser/device logged in |
| "Sign out of SSO account" | Destroy local session and initiate RP-Initiated Logout at the OP if supported | Requests terminating the OP session; may affect SSO experience of other RPs |
| "Disconnect application" | Destroy session, revoke refresh token/grant per provider capability, delete managed credentials and data per policy | Application loses ongoing background access within the scope revoked by the provider |
| "Sign out of all devices" | Use OP or application admin/session management features, revoke related grants/tokens, and terminate sessions across devices | Scope depends on provider capabilities and how the application tracks sessions |

The UI must use accurate labels. If a button only clears the application session, do not message that all SSO sessions or tokens were revoked. If the OP does not support global logout or grant revocation, clearly explain the actual limits.

## Coordination Order in a Logout Flow

Exact ordering depends on goals and architecture, though the application must ensure the local session cannot continue being used while waiting on the OP. A common sequence when a user requests SSO logout and background access termination:

1. Mark the local session as terminating and block new business requests.
2. Destroy the server-side session and delete local cookies.
3. If API access must be terminated, call the revocation endpoint with the refresh token or appropriate token per provider capabilities.
4. Halt background tasks, delete tokens from local caches/storage, and handle data per policy.
5. If the user requested SSO logout, redirect the browser to the OP's `end_session_endpoint` with valid parameters.
6. Verify `state` on the post-logout callback if redirecting back to the application.
7. Display accurate results matching what was executed; do not claim tokens are blocked instantly if resource servers lack verification mechanisms.

~~~mermaid
flowchart TD
    A[User selects logout] --> B[Block new requests]
    B --> C[Destroy local session and delete cookie]
    C --> D{Token revocation requested?}
    D -- Yes --> E[Call revocation endpoint]
    D -- No --> F[Stop tasks and clear local credentials]
    E --> F
    F --> G{SSO logout requested?}
    G -- Yes --> H[Redirect to OP end-session endpoint]
    G -- No --> I[Display logout status]
    H --> I
~~~

If the application must redirect to the OP before completing the logout UI, still invalidate the local session before redirecting. If calling the revocation endpoint fails due to network errors, record an unconfirmed state, keep the local session terminated, and provide retry or administrative handling; never restore the session merely because revocation failed.

## Differences by Application Type

| Application Type | Local Session Deletion | Logout at OP | Token Revocation |
|---|---|---|---|
| Web with backend/BFF | Destroy server-side session, delete browser cookie | Redirect browser to `end_session_endpoint` if user chooses SSO logout | Backend sends refresh/access tokens to revocation endpoint per policy |
| SPA | Clear app state, in-memory tokens, and managed session data | Open logout flow via browser if OP supports it | Call via secure backend if client auth is needed; avoid secrets in SPA |
| Mobile | Delete credentials in secure storage and app session | May open system browser to end OP session; browser SSO may still persist for other apps if OP does not global-logout | Send token to endpoint over TLS before deleting local copy if possible; handle offline/lost devices |
| Service-to-service | Stop jobs, clear token caches and workload sessions if any | Usually no user SSO session; RP-Initiated Logout does not apply to pure workloads | Revoke grants/tokens or disable workload credentials per policy |

In SPAs, clearing tokens from JavaScript memory does not remove copies captured by extensions, logs, or compromised systems. On mobile, removing tokens from Keychain/Keystore stops the app from using its local copy, but does not revoke tokens already extracted earlier. For services, "logout" typically means stopping workloads or revoking identities/credentials rather than ending a user's SSO session.

## Securing Logout Endpoints and Preventing Logout CSRF

Logout endpoints also need protection. If an application performs logout via an unprotected GET request, an external site can force the user's browser to send a request and unintentionally terminate their session (logout CSRF). For local web application logout actions, use POST with CSRF protection matching the cookie/session model.

Principles:

- Validate CSRF tokens or equivalent mechanisms on state-changing logout requests.
- Do not use arbitrary GET requests to destroy local sessions.
- Validate `state` of RP-Initiated Logout transactions when receiving callbacks.
- Allow only registered `post_logout_redirect_uri` values; never accept arbitrary URLs to prevent open redirects.
- Never include access tokens or refresh tokens in logout URLs.
- Do not trust Front-Channel/Back-Channel logout requests without verifying them per the respective specifications.
- Minimize details in responses to avoid leaking session or token state.

RP-Initiated Logout is a navigation flow to the OP; it does not eliminate the need to protect the application's local logout endpoint. Both endpoints have distinct purposes and trust models.

## Logout Tokens in Back-Channel Logout

When an OP supports Back-Channel Logout, the OP sends a Logout Token to the RP's back-channel logout URI. A Logout Token is a specialized JWT under OIDC Back-Channel Logout—not an access token for calling APIs and not a token revocation request.

The RP must verify the signature, issuer, audience, expiration, and required claims/events of the Logout Token. Next, the RP identifies the session to terminate via `sid` or `subject` per specification. RPs must process Logout Tokens idempotently so duplicate deliveries do not cause errors or delete unintended sessions.

A Logout Token only notifies the RP that a session/subject needs to be logged out there. It does not automatically revoke refresh tokens or invalidate access tokens across all resource servers. If policy requires blocking APIs, the RP or administrative system must additionally coordinate with the authorization server and resource servers.

## Common Mistakes

- Calling cookie deletion "revoking the token" while the token remains valid at the authorization server.
- Calling the revocation endpoint without destroying the local session, letting the user keep accessing the app via the session cookie.
- Redirecting to OP logout and assuming refresh tokens or access tokens have been revoked.
- Assuming revoking a refresh token makes client-held JWT access tokens immediately rejected by APIs.
- Failing to distinguish logging out of a single RP from SSO logout affecting multiple RPs.
- Mixing up ID tokens, access tokens, and refresh tokens in logout parameters.
- Failing to verify `state` or allowing unregistered post-logout redirect URIs.
- Using unprotected GET requests to destroy local sessions, creating logout CSRF risk.
- Deleting only cookies without invalidating the server-side session.
- Deleting only the server-side session without clearing browser cookies.
- Treating Front-Channel/Back-Channel Logout as a replacement for revocation.
- Reporting "signed out of all devices" when the provider only supports logging out the current session.
- Having no fallback plan when a device is offline and cannot send a revocation request.

## Example: User Loses Their Phone

A user reports losing a phone signed into a mobile application:

1. The user or administrator opens the device management page from another device.
2. The system identifies sessions/grants bound to the lost device via `sid`, subject, client, or registered device identifier.
3. The application marks the lost device's session invalid and halts new requests where possible.
4. The backend requests that the OP revoke the corresponding refresh tokens/grants per provider capability.
5. Resource servers receive revocation status via introspection, denylists, events, or administrative controls; if verifying JWTs purely offline, old access tokens may remain valid until `exp`.
6. The OP SSO session is terminated if requested by the user and supported by the provider.
7. If the phone reconnects later, the app clears local credentials and prevents the old session from resuming.
8. Audits record device, actor, timestamp, and operation scope without storing tokens.

This example shows that deleting sessions, revoking tokens, and logging out of the OP address different layers. For lost devices, prioritize server-side permission invalidation because you cannot rely on the user deleting tokens on a device that is already lost.

## Design Checklist

- [ ] Clearly distinguish local logout, OP logout, token revocation, and consent disconnection in UX/API.
- [ ] Destroy server-side sessions and clear cookies with matching attributes.
- [ ] Block new requests as soon as a session is marked terminating.
- [ ] Use the provider-published revocation endpoint when tokens must be revoked.
- [ ] Identify which refresh tokens, access tokens, and token families are affected.
- [ ] Verify whether resource servers have introspection, denylists, events, or state mechanisms to block revoked access tokens.
- [ ] Use `end_session_endpoint` and RP-Initiated Logout when terminating the OP session is needed.
- [ ] Validate `id_token_hint`, `post_logout_redirect_uri`, and `state` per specification.
- [ ] Configure Front-Channel/Back-Channel Logout if synchronizing sessions across multiple RPs is needed.
- [ ] Verify Logout Tokens before terminating notified sessions.
- [ ] Protect logout endpoints against CSRF and open redirects.
- [ ] Define clear behavior when devices are offline or the revocation endpoint is temporarily unavailable.
- [ ] Never claim global logout or instant revocation beyond provider capabilities.
- [ ] Record audits without tokens, secrets, or unnecessary sensitive data.

## Self-Check

1. How do token revocation, OP logout, and local session deletion differ in components and affected targets?
2. Why does deleting a cookie not invalidate an already-issued refresh token?
3. Why does revoking a refresh token not guarantee JWT access tokens are immediately rejected?
4. What roles do `end_session_endpoint`, `id_token_hint`, `post_logout_redirect_uri`, and `state` play in RP-Initiated Logout?
5. How do Front-Channel Logout and Back-Channel Logout notify RPs of session termination?
6. Why can local logout via GET introduce logout CSRF?
7. When a device is lost, why must server-side revocation be prioritized over only deleting tokens on the device?
8. How should pure workload service-to-service integrations handle logout and credential revocation when no user SSO session exists?

Learners master this lesson when they can choose the right action for each goal, describe the limits of each action, coordinate client–OP–resource server interactions, and communicate accurately to users what has been terminated or revoked.
