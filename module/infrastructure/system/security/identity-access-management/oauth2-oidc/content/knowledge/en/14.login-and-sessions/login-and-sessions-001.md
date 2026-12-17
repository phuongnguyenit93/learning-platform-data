# Provider Login Sessions vs. Application Sessions

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, a login using OpenID Connect (OIDC) typically creates or uses two sessions across two different trust domains: the **login session at the OpenID Provider (OP)** and the **session at the application (Relying Party, RP)**. The two sessions can work together to provide a Single Sign-On (SSO) experience, but they have separate lifecycles, cookies, states, and security responsibilities.

The session at the OP indicates that the user has authenticated with the identity provider and that the OP may continue using that session for other clients. The session at the RP indicates that the application has accepted the authentication result and allows the user to use the application according to internal policy. The fact that the OP still has a session does not mean every application still has a session; the fact that the RP still has a session also does not mean the OP still maintains a valid SSO session.

OAuth 2.0 is an authorization framework; OIDC adds an identity authentication layer. Authorization Code Flow, ID tokens, and OIDC mechanisms help the RP verify the login event. Afterward, the RP typically creates its own application session to manage requests, permissions, timeouts, and logout. The content applies to web, SPA, mobile, and services in general, independent of Java or Spring Security.

## 1. Two sessions in one login experience

When a user opens an application, the RP may not yet have a login session. The application redirects the browser to the OP with an OIDC Authentication Request. The OP authenticates the user or uses an existing SSO session, then returns an authorization response to the callback. The RP exchanges the code for tokens, verifies the ID token, and creates an application session.

There are two separate states:

- **OP session:** a session managed by the identity provider, typically tied to a cookie on the OP domain. It enables the OP to recognize an authenticated browser or device.
- **RP session:** a session managed by the application, typically tied to a cookie on the application domain or session state on the device. It enables the application to recognize that the user is logged in and enforce internal permissions.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant RP as Application (RP)
    participant OP as Identity Provider (OP)
    U->>RP: Open application
    RP->>U: Redirect to OP with OIDC request
    U->>OP: Send request
    OP->>OP: Check OP session
    alt No OP session or re-authentication required
        OP->>U: Display authentication/MFA
        U->>OP: Complete authentication
        OP->>OP: Create or update OP session
    else OP session still suitable
        OP->>OP: Reuse SSO session
    end
    OP->>U: Redirect callback with authorization code
    U->>RP: Callback
    RP->>OP: Exchange code with PKCE verifier
    OP->>RP: Token response and ID token
    RP->>RP: Verify ID token and policy
    RP->>RP: Create new RP session
    RP->>U: Set application session cookie
~~~

SSO can save the user from re-entering credentials when moving from application A to application B. However, each RP still needs to verify the response itself and create its own session. The OP does not automatically create internal sessions at every application.

## 2. Comparing OP sessions and RP sessions

| Criterion | OP session | RP session |
|---|---|---|
| Managing party | OpenID Provider | Relying Party application |
| Purpose | Maintain authentication state at the identity provider | Maintain login state and permissions within the application |
| Scope | OP domain and policy | RP domain, application, and policy |
| Cookie/state | Cookie or session mechanism managed by the OP | Session cookie, token, or session state managed by the RP |
| Contents | User, authentication method, timestamp, assurance, OP state | Internal user ID, permissions, expiration, device state, and application policy |
| Expiration | Per OP session policy | Per idle timeout, absolute timeout, and RP policy |
| Logout | Terminates session at the OP | Terminates session at the application |
| Decision authority | OP decides whether SSO is allowed or re-authentication is needed | RP decides whether to allow access to its own resources |

The two sessions can have different lifetimes. An RP can proactively terminate the application session even while the OP session remains active. When the user reopens the application, the RP can redirect to the OP and perform SSO again without requiring a password. Conversely, the OP session can expire while the RP session remains active; the RP must enforce its own policy and can require re-authentication when necessary.

## 3. An ID token is not an application session

An ID token is an authentication assertion issued by the OP to the client. It contains claims such as issuer, subject, audience, expiration, and may include auth_time, acr, or amr. The RP verifies the token to know which subject the OP authenticated.

An ID token does not automatically create a session cookie, nor is it a session that can be used in place of application state. The RP typically uses the ID token verification result to create an internal session with its own identifier. The session cookie then references the server-side session state or an appropriate session management mechanism.

An access token serves a different purpose: it grants permission to call a resource server according to audience, scope, and policy. A refresh token is used to request new tokens under the authorization server's conditions. These three token types should not be confused with an RP session cookie or record.

| Component | Role | Should not be used to |
|---|---|---|
| ID token | Prove the authentication event to the OIDC client | Call APIs instead of an access token or act as a session cookie |
| Access token | Access protected resources | Confirm a browser login session |
| Refresh token | Request new tokens per the granted authorization | Be used as an access token or session cookie |
| OP session | Maintain authentication state at the OP | Replace the RP's session policy |
| RP session | Maintain login state in the application | Prove that the OP session is still valid |

## 4. Lifecycle of an RP session

After verifying the ID token, the RP needs to create an application session according to policy. A typical lifecycle:

~~~text
anonymous
   |
   | OIDC authentication succeeds
   v
authenticated
   |
   | valid request, session still active
   v
active
   |
   +---- idle timeout --------> expired
   |
   +---- absolute timeout ----> expired
   |
   +---- logout --------------> terminated
   |
   +---- account disabled ----> invalidated
   |
   +---- security event ------> revoked/invalidated
~~~

An RP session should have clear attributes:

- **Session identifier:** an unpredictable random value, containing no personal information or permissions in readable form.
- **User reference:** verified internal account identifier.
- **Created time:** time the session was created.
- **Last activity:** time of most recent activity to enforce idle timeout.
- **Absolute expiry:** maximum expiration time from creation, not extended indefinitely just because requests occur.
- **Authentication context:** verified issuer, subject, auth_time, and assurance if required by policy.
- **Session status:** active, expired, terminated, or revoked.
- **Device/client context:** device information to the extent needed for user session management.
- **Security version:** version or security change marker to invalidate older sessions when needed.

Not every application needs to store all of these fields. Store only data needed for policy and operations, protect personal data, and limit retention time.

## 5. Generating a secure session identifier

A session identifier is a bearer credential: anyone holding a valid value may be treated by the application as holding the corresponding session. Therefore, it must be generated using a cryptographically secure pseudo-random number generator (CSPRNG), have sufficient entropy, be unpredictable, and be transmitted over a secure channel.

Principles:

- Generate a new session ID after successful login.
- Do not use user ID, email, timestamp, or sequential numbers as a session ID.
- Do not put the session ID in URLs, query strings, logs, analytics, or referrers.
- Use HTTPS for all flows carrying session cookies.
- Do not accept a session ID chosen by the user prior to login.
- Invalidate the old session ID after rotation; do not keep two IDs with the same privileges active simultaneously without a clear reason.
- Restrict cookie scope to the required host/path.

A random session ID can still be stolen via XSS, malware, a lost device, or exposed logs. Therefore, combine cookie protection, XSS defenses, access control, timeouts, and revocation capability.

## 6. Session fixation and session rotation

Session fixation occurs when an attacker causes a victim to use a session identifier that the attacker already knows or controls before the victim logs in. If the application keeps that same identifier after authentication, the attacker can use the same ID to hijack the logged-in session.

Primary defenses:

1. Do not allow clients to choose arbitrary session IDs.
2. Issue a new session mechanism after successful authentication.
3. Rotate the session ID after privilege escalation or completing step-up authentication if required by policy.
4. Invalidate the old session ID and any server-side copies.
5. Do not pass session IDs via URLs or insecure messages.

Rotation must be performed atomically so concurrent requests cannot continue using the old session. For distributed applications, nodes must share invalidation state or use a centralized session store so the old session is not accepted on another node.

## 7. Session cookies and protective attributes

For web applications, a cookie typically carries a random session identifier. Cookies should be configured according to the principle of least privilege.

| Attribute | Role |
|---|---|
| Secure | Send the cookie only over HTTPS |
| HttpOnly | Prevent JavaScript from reading the cookie |
| SameSite | Reduce the cookie being sent in certain cross-site contexts |
| Path | Restrict the path that receives the cookie |
| Domain | Restrict the host receiving the cookie; avoid unnecessarily broad scope |
| Max-Age / Expires | Limit how long the cookie persists in the browser |

Illustrative cookie example:

~~~http
Set-Cookie: __Host-app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The `__Host-` prefix has specific browser requirements, including Secure, Path=/, and omitting Domain. This helps restrict the cookie to the issuing host.

SameSite should be chosen based on how the application handles callbacks and navigation. SameSite=Lax is often suitable for many top-level navigation flows, though it is not a standalone CSRF solution. Some cross-site POST flows or special integrations may require a different configuration; if SameSite=None is used, the cookie must have Secure and the application needs corresponding CSRF protection.

HttpOnly reduces the ability of JavaScript to read the cookie, but does not stop XSS code from making requests on the user's behalf within the current origin. Secure protects transport over the network, not cookies on an already compromised device. Cookie flags must accompany CSP, output encoding, CSRF defenses, and server-side session management.

## 8. Idle timeout and absolute timeout

An RP should have at least two time limits:

- **Idle timeout:** terminates the session if the user is inactive for a period of time.
- **Absolute timeout:** terminates the session after a maximum duration from creation, even if the user remains active.

Illustrative policy example:

~~~text
Idle timeout:       20 minutes
Absolute timeout:    8 hours
Sensitive action:    requires authentication within the last 5 minutes
~~~

These are only examples, not values suitable for every application. Policy must balance risk, user experience, data sensitivity, shared devices, and regulatory requirements.

Do not extend the absolute timeout indefinitely by refreshing the cookie on every request. For sensitive operations, the RP can require re-authentication using OIDC prompt=login or an appropriate max_age, then verify auth_time in the ID token. An active RP session does not mean the authentication event at the OP is still sufficiently recent.

## 9. OP sessions, SSO, and re-authentication

When a user logs into application A, the OP may create an SSO session. Later, the user opens application B, which trusts the same OP. RP B sends an Authentication Request; if the OP session is still suitable and policy allows, the OP can return a response without requiring the user to re-enter credentials.

However, the OP may require re-authentication if:

- The OP session has expired or been terminated.
- Policy requires fresh authentication or MFA.
- The client sends prompt=login.
- The client sends max_age and the previous authentication time exceeds the limit.
- The account or device triggers a risk event.
- The user selects a different account or consent is required.

prompt=none requests the OP to process without UI; if interaction is needed, the OP may return login_required or interaction_required. The client must handle these errors and transition the user to an appropriate interactive flow. Silent authentication is not guaranteed to succeed, especially when browsers restrict third-party cookies.

## 10. Binding sessions to verified identity

The RP needs to tie the internal session to a verified OIDC identity, typically based on issuer and subject. Do not rely on email alone as the user identification key.

A session record may store:

~~~text
session_id: opaque-random-value
internal_user_id: user-482
issuer: https://identity.example.com
subject: 00u8a91
authenticated_at: 2026-12-04T09:30:00Z
acr: urn:example:assurance:standard
status: active
~~~

The fields above are illustrative only. The RP should retain claims needed for policy and can store references instead of the entire ID token. Do not store raw tokens in the session if unnecessary; if storing them is required, apply encryption, access control, and clear expiration.

If users log in through multiple issuers, each external identity must be verified and mapped to an internal account per policy. Do not automatically merge accounts based on matching email addresses. When subject or issuer changes, the application must handle it through a verified identity linking/recovery workflow.

## 11. Access tokens and refresh tokens do not directly govern RP sessions

A common design mistake is treating a non-expired access token as the sole proof that the user is still logged into the application. An access token is issued for a resource server and has its own audience, scope, and lifetime. An RP session is application state; the two can have different lifecycles.

Examples:

- The RP session is still valid, but the access token has expired. The backend can use a valid refresh token to obtain a new access token if the grant and policy allow.
- The access token is still valid, but the user has logged out of the RP. The RP must reject requests based on the terminated session, even if the token has not yet expired.
- The OP session has expired, but the RP session remains active. The RP enforces its own timeout and re-authentication policy.
- The refresh token is revoked, while the RP session remains active. The application needs to handle the inability to refresh tokens and decide whether to terminate the session or require re-login.

Do not use a refresh token as a session cookie. A refresh token is a credential for the token endpoint; store and protect it strictly. Do not send refresh tokens to resource servers.

## 12. RP logout and OP logout

There are multiple types of logout:

| Action | What terminates? | What may remain? |
|---|---|---|
| RP local logout | Session at the current application | OP session and sessions at other RPs |
| OP logout | SSO session at the provider per OP-supported mechanisms | RP sessions at applications if they have not received a logout event |
| RP-initiated logout | RP asks the OP to terminate the OIDC session via a published endpoint | Sessions at other RPs may need separate notification |
| Federated logout | Coordinates terminating multiple RP/OP sessions | May not be instantaneously synchronous or supported by every RP |

Local logout typically needs to delete or invalidate the server-side session, clear the session cookie using the matching path/domain, and record the logout event. Clearing the cookie in the browser without invalidating the server-side session can allow a stolen copy of the cookie to continue working.

RP-Initiated Logout allows the RP to redirect the user to the OP logout endpoint per OIDC RP-Initiated Logout. The RP needs to use the endpoint obtained from trusted metadata, handle registered post_logout_redirect_uri values, and validate the state parameter if used. Do not redirect after logout to arbitrary user-supplied URLs.

## 13. Front-channel and back-channel logout

OIDC provides mechanisms to coordinate logout between OP and RPs:

- **Front-channel logout:** the OP notifies RPs via the browser or user agent. This mechanism depends on the browser, cookies, and cross-site content loading; it can be restricted by browser privacy policies.
- **Back-channel logout:** the OP sends a Logout Token to an RP endpoint over a server-to-server channel. The RP verifies the Logout Token and invalidates the associated sessions.

Back-channel logout is generally more reliable for delivering events to the server when the browser is not open, but requires implementing an endpoint, verifying tokens, and handling duplicate events safely.

A Logout Token must be verified according to OIDC Back-Channel Logout rules, including signature, issuer, audience, timestamps, event claim, and appropriate session/subject identifiers. The RP needs to use `sid` or `sub` according to the specified semantics to determine which sessions to terminate. Never terminate all sessions of all users merely because an unverified logout notification was received.

~~~mermaid
sequenceDiagram
    participant U as User Agent
    participant RP as Application
    participant OP as OpenID Provider
    U->>RP: Logout request
    RP->>RP: End RP session and clear cookie
    RP->>U: Redirect to OP logout (if needed)
    U->>OP: RP-Initiated Logout
    OP->>OP: End OP session per policy
    OP-->>RP: Back-channel Logout Token (if supported)
    RP->>RP: Verify token and invalidate matching sessions
    OP->>U: Redirect to registered post-logout page
~~~

Not every provider or RP supports the same mechanism. Applications must check metadata, provider documentation, and actual behavior; never assume local logout automatically logs out the entire SSO ecosystem.

## 14. Session revocation and handling security events

The RP must be able to invalidate sessions on security events:

- The user changes their password or MFA method.
- The account is locked, disabled, or suspected of compromise.
- An administrator requests session termination.
- A device is lost or revoked.
- Anomalous activity or a policy violation occurs.
- The user chooses "Sign out of all devices".

A common approach is maintaining a server-side session list with active/revoked status. On logout all, the RP can increment a session version or mark all sessions belonging to the user as revoked. Subsequent requests must check this status in a manner consistent with system latency and scale requirements.

Revoking an access token or refresh token at the authorization server is a separate action from invalidating the RP session. A self-contained JWT token may continue to be accepted by a resource server until expiration if the resource server does not check revocation, introspection, or a denylist. Therefore, the design should combine short token lifetimes, refresh token rotation, introspection, or an appropriate revocation mechanism.

## 15. CSRF, XSS, and protecting session-based requests

Cookies are automatically sent by the browser with matching requests, so applications using session cookies need CSRF protection. SameSite is a risk-reduction layer, not a complete replacement for CSRF defenses.

Measures:

- Use CSRF tokens for state-changing operations according to the application model.
- Check Origin/Referer when appropriate and reliable.
- Do not use GET for data-modifying operations.
- Configure SameSite appropriately for navigation and callback flows.
- Protect logout, email change, password change, account linking, and permission change endpoints.
- Rotate the session ID after authentication and privilege level changes.

XSS can execute requests within the application's origin even when cookies have HttpOnly. Therefore, apply output encoding, CSP, script controls, dependency hygiene, and input validation. HttpOnly protects against reading the cookie; it does not make the application immune to XSS.

For OIDC callbacks, `state` must be checked to bind the response to the initiated transaction. PKCE binds the code to the verifier; `nonce` binds the ID token to the Authentication Request. These mechanisms protect the login transaction, while CSRF tokens and session policies remain necessary for other application endpoints.

## 16. Multi-device sessions and user session management

One account can have multiple RP sessions: work laptop, personal phone, and a browser on a shared device. The application should manage each session independently and provide a UI for users to view or terminate sessions no longer in use.

Displayed information should be limited to what is necessary:

- General device or browser type.
- Login timestamp and most recent activity.
- Approximate location if there is a legitimate basis and users are informed.
- Session status and login method at a safe level of detail.
- Options to terminate the current session or other sessions.

Do not display session IDs, tokens, or sensitive identifying data. Do not treat IP addresses or user-agents as definitive proof of device identity; they can change or be spoofed.

When a user chooses to terminate a session on another device, the backend must invalidate the session server-side. Deleting a UI entry or a cookie on the current device does not terminate the session on the remote device.

## 17. Application to Web Backend, SPA, Mobile, and Services

### Web backend

The backend typically holds the RP session server-side and sends an opaque cookie to the browser. After the OIDC callback, the backend verifies the ID token, maps the subject to an internal user, creates a new session, and rotates the cookie. Tokens can be held by the backend in a protected store if it needs to call APIs on the user's behalf.

Cookies require Secure, HttpOnly, and an appropriate SameSite setting. The backend enforces idle/absolute timeouts, CSRF protection, logout, and session revocation.

### SPA

An SPA can use Authorization Code + PKCE. If the application stores tokens in JavaScript, XSS can steal those tokens. The Backend-for-Frontend (BFF) pattern can keep tokens server-side and use protected session cookies for the browser. When using cookies, CSRF defenses and session management are still required.

Do not treat an in-memory frontend variable as the single source of truth for session state. The backend/API must check session and permissions for every sensitive action.

### Mobile

Mobile apps can store login state in the operating system's secure storage and use the system browser for OIDC. The application needs to manage refresh tokens, device lock, session lifetimes, logout, and secure callbacks. When a device is lost, the backend must be able to revoke the associated sessions/tokens.

Do not assume closing the app means logging out. The app's state may be preserved by the OS or restarted; the session lifecycle must be explicitly defined.

### Services

Service-to-service communication typically does not have an end-user RP session. Client credentials represent a workload and should be governed by separate credential/token policies. If a service performs actions on behalf of a user, maintain delegated user context and distinguish user sessions from workload sessions.

Do not use end-user session cookies to authenticate workloads. Do not apply browser logout flows to client credentials; instead manage credentials, token lifetimes, rotation, and revocation according to the service identity lifecycle.

## 18. Comprehensive example: OP still has a session while the app logged out

An employee logs into an internal portal. The OP authenticates them and creates an OP session. The internal portal verifies the ID token and creates an RP session with its own cookie. Later, the user selects "Log out of portal".

The internal portal invalidates the RP session on the server, clears the cookie, and displays a logged-out page. The OP session remains because the application only performed a local logout. When the user opens the portal again, the RP initiates an OIDC Authentication Request. The OP recognizes that the browser still has an SSO session and may return an authorization response without requiring the password again, if policy allows.

If the user chooses to log out of SSO entirely and the provider supports RP-Initiated Logout, the RP can redirect to the OP logout endpoint. The OP terminates the SSO session and may send back-channel logout notifications to registered RPs. Each RP must verify the Logout Token and terminate the exact corresponding sessions.

This example shows that local logout, OP logout, and federated logout have different scopes. The UI notice must clearly state whether the user logged out of the current application or out of the SSO provider / all linked applications.

## 19. Session design and operations checklist

Before deploying OIDC login to production, confirm:

- [ ] Clearly separate OP sessions and RP sessions; each has its own policy and lifecycle.
- [ ] Verify the ID token before creating an RP session.
- [ ] Generate session IDs with a CSPRNG, unpredictable and free of user data.
- [ ] Rotate session IDs after login and privilege escalation; invalidate old IDs.
- [ ] Cookies have Secure, HttpOnly, SameSite, and appropriate host/path scoping.
- [ ] Enforce idle timeout and absolute timeout; do not extend indefinitely.
- [ ] Enforce a re-authentication policy for sensitive actions, using max_age/auth_time where appropriate.
- [ ] Do not confuse ID tokens, access tokens, or refresh tokens with RP session cookies.
- [ ] Local logout invalidates the server-side session and clears the cookie.
- [ ] If OP/federated logout is supported, validate logout endpoints and Logout Tokens per standard.
- [ ] Support terminating sessions on other devices and logging out everywhere.
- [ ] Handle token revocation and RP session invalidation as separate yet coordinated actions.
- [ ] Provide CSRF protection for cookie-based requests and XSS defenses.
- [ ] Do not write session IDs, cookies, or tokens to logs, URLs, or analytics.
- [ ] Monitor login, logout, timeout, session rotation, and revocation events.

## 20. Key takeaways

- The OP session belongs to the identity provider; the RP session belongs to the application. The two sessions can exist or expire independently.
- SSO reuses the OP session to reduce re-logins; each RP still verifies the response and creates its own application session.
- The ID token proves identity to the client, the access token calls resource servers, and the refresh token requests new tokens; none of them automatically replaces an RP session.
- An RP session needs a random session ID, clear timeouts, server-side state, and revocation capability.
- Rotate the session ID after login to prevent session fixation.
- Secure, HttpOnly, and SameSite cookie flags are distinct layers of defense; CSRF and XSS defenses are still required.
- Local logout does not automatically terminate the OP session or sessions at other RPs.
- Front-channel and back-channel logout have different operational conditions; RPs must verify the Logout Token before terminating sessions.
- Token revocation and RP session invalidation are separate operations that must be coordinated.
- User sessions and workload/service-to-service identities must be managed separately.

When designing OIDC login, clearly define who owns each session, which cookie represents which session, what conditions expire a session, and how a logout or revocation event propagates to related components. Clearly separating OP sessions and RP sessions allows an application to support SSO while independently controlling access rights, lifetimes, and session termination.
