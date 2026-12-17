# SSO via Provider Sessions and Browser Limitations

Single Sign-On (SSO) allows users to log in once at an identity provider (OpenID Provider, OP) and then access multiple applications (Relying Parties, RPs) without re-entering credentials at each application. In OpenID Connect (OIDC), this experience typically relies on the login session maintained by the OP in the browser. When a second application redirects the browser to the OP, the OP can recognize the existing session and complete the authorization request without asking the user to log in again.

SSO does not mean every application shares one session or cookie. Each RP still maintains its own application session and must independently verify the OIDC result before creating a session. Browser-based SSO mechanisms are also impacted by cookie policies, tracking prevention, storage partitioning, and iframe restrictions across different browsers. Modern designs should favor top-level navigation to the OP with Authorization Code Flow + PKCE, while providing fallback handling when the OP session is no longer available.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 for authorization from OIDC for authentication, and covers authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## 1. SSO based on the OpenID Provider session

In an OIDC architecture, the OP is the system that authenticates users and issues ID tokens. An RP is an application seeking to authenticate users. When a user logs into the OP, the OP may create a server-side OP login session and maintain it using a cookie on the OP domain.

For example, an organization has two applications:

- `planner.example.test` is a task management application.
- `expenses.example.test` is an expense management application.
- `login.example.test` is the shared OpenID Provider.

The user logs into Planner. Later, upon opening Expenses, the application redirects the browser to `login.example.test` for OIDC. Because the browser holds an OP session, the OP can recognize the user and proceed with issuing an authorization response without prompting for a password again, depending on authentication, consent, and transaction assurance policies.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant P as Planner RP
    participant OP as OpenID Provider
    participant E as Expenses RP
    U->>B: Open Planner
    B->>P: Request protected page
    P-->>B: Redirect to OP for login
    B->>OP: Authorization request
    OP->>U: Authenticate user initially
    OP-->>B: Authorization response
    B->>P: Callback with code/state
    P->>OP: Exchange code and verify OIDC
    P-->>B: Create Planner session
    U->>B: Open Expenses
    B->>E: Request protected page
    E-->>B: Redirect to OP
    B->>OP: New authorization request
    Note over B,OP: OP session cookie is sent in OP's top-level context
    OP-->>B: Authorization response without re-entering password if policy allows
    B->>E: Callback with code/state
    E->>OP: Exchange code and verify OIDC
    E-->>B: Create separate Expenses session
```

In this flow, the OP does not transfer Planner's session cookie to Expenses. The OP only uses its own session to decide whether re-authentication interaction is required. Each RP receives an authorization response targeted at its `client_id`, verifies the ID token, and establishes its own local session.

## 2. Distinguishing OP sessions, RP sessions, and tokens

SSO works well when each component's role is clearly understood:

| Component | Owner | Purpose | Shared across RPs? |
|---|---|---|---|
| OP session | OpenID Provider | Maintains login state at the identity system and enables SSO. | The browser can send the OP cookie when navigating to the same OP; RPs cannot read or directly use this cookie. |
| RP session | Individual application | Maintains login state and permissions within a specific application. | No. Each RP creates, manages, and terminates its own session. |
| ID token | Issued by OP for one OIDC client | Delivers authentication results to the specific client with matching audience. | Do not reuse an ID token from one RP to log into another RP. |
| Access token | Issued by Authorization Server for a resource | Authorizes calling APIs/resources with matching audience and scopes. | Not shared by default; must match target audience/resource and policy. |
| Refresh token | Issued by Authorization Server for client/grant | Requests new access tokens within the granted authorization. | Never shared across clients or user sessions. |

An active OP session does not guarantee an RP session is active. Conversely, an RP session may remain alive after the OP session expires or the user logs out of the OP, unless a coordinated logout mechanism exists and the RP processes that signal. An access token may also remain valid until expiration even after the user closes a browser session.

## 3. What happens when the user opens a second application?

When a user visits a second RP, that RP typically initiates an Authorization Code Flow with fresh parameters:

- The second RP's `client_id`.
- The registered `redirect_uri` for the second RP.
- Required `scope`, usually containing `openid`.
- A random `state` for the new transaction.
- A fresh PKCE `code_challenge`, usually using `S256`.
- A fresh `nonce` if the client uses nonce in OIDC requests.

The browser navigates to the OP's authorization endpoint at top-level. In that context, the OP is the website being opened directly, so the OP session cookie is normally treated as a first-party cookie. If the cookie is still valid and OP policy permits, the OP can proceed without requiring the user to re-enter credentials.

The OP may still require interaction when:

- The OP session has expired or been cleared.
- The user has never logged in on that browser profile or device.
- Policy requires MFA, re-authentication, or a higher assurance level.
- The authorization request includes `prompt=login` or a `max_age` making the prior authentication too old.
- The user needs to consent to new permissions or the OP requires re-confirming consent.
- An administrator, risk engine, or access policy mandates additional verification steps.

Therefore, SSO is the ability to reuse an OP session according to policy, not a guarantee to bypass every login or consent prompt.

## 4. Top-level navigation vs. third-party context

Browsers distinguish between a website opened directly and a website embedded inside another page. This distinction affects cookies and storage.

- **Top-level navigation:** the user or application navigates the entire tab to the OP. The OP becomes the primary website in the tab.
- **Third-party context:** the OP is embedded in an iframe or called as a third-party resource inside another RP's page.

Many legacy SSO mechanisms tried to check the OP session using hidden iframes. When the OP sits inside an iframe on an RP's domain, the OP cookie may be treated as a third-party cookie. The browser may block cookies, partition storage, or restrict access. When that happens, the iframe cannot see the OP session even if the user is logged into the OP in a top-level tab.

This creates an important difference:

| Interaction style | OP cookie context | Operational reliability |
|---|---|---|
| Redirect tab to OP | OP is the top-level site | Generally more suitable for interactive login and SSO flows. |
| Open popup to OP | OP may run in its own top-level browsing context; behavior depends on browser and popup policy | Usable, though requires handling popup blocking, callbacks, and safe window closing. |
| Embed OP in hidden iframe | OP is in a third-party context | Can fail when third-party cookies are blocked or storage is partitioned. |
| Call OP endpoints from cross-site JavaScript | Subject to CORS, credentialed cookies, and third-party storage policies | Should not replace standard authorization flows. |

Accordingly, new login experiences should not be built on the assumption that a hidden iframe can always read OP cookies. Design flows that can navigate the browser to the OP at top-level when verification or an authorization response is needed.

## 5. How does third-party cookie blocking affect SSO?

Modern browsers strengthen privacy by blocking, restricting, or partitioning third-party cookies. Exact behavior varies by browser, version, privacy mode, user settings, and enterprise policies.

When third-party cookies are blocked, the following features may fail to work as expected:

- Silent authentication via iframes using `prompt=none`.
- Checking OP session state via iframes per OIDC Session Management.
- Some iframe-based front-channel logout implementations.
- Embedded widgets or apps needing to read OP cookies from an RP context.
- Cross-site tracking or user correlation mechanisms relying on shared cookies.

This does not eliminate SSO via top-level navigation. When the browser navigates directly to the OP, the OP can generally use its own domain's first-party cookies. The user may experience a full-page redirect, yet still avoid re-entering a password if the OP session is valid.

### Storage partitioning

Some browsers partition cookies or storage by top-level site. When the same OP is embedded in two different RPs, data inside the iframe can be isolated into two independent partitions. This prevents one RP from using the OP's third-party state to track users across another RP, while also preventing legacy silent SSO mechanisms from sharing state as before.

Cookies with the `Partitioned` attribute (CHIPS) are designed for certain third-party cookie use cases needing separate state per top-level site. Because each RP gets its own partition, partitioned cookies do not automatically establish a shared SSO session across all RPs. CHIPS should not be treated as a way to restore global cookie sharing.

### Storage Access API and browser exceptions

Some browser platforms provide mechanisms allowing embedded documents to request third-party storage access. These mechanisms may require user interaction, specific conditions, or browser-specific support. They should not be treated as a universal foundation for SSO or assumed to be granted by every user. If a product depends on this mechanism, include top-level navigation fallback and test across all supported browsers.

## 6. `prompt=none` and silent authentication

OIDC supports the `prompt=none` parameter to instruct the OP not to display interactive UI. If the OP can complete the request using the existing session and consent, it returns a normal authorization response. If interaction is needed, the OP returns an appropriate error, typically `login_required`, `interaction_required`, `consent_required`, or another spec/provider-defined error.

`prompt=none` is not a separate grant type and does not guarantee silent login. It simply instructs the OP to process without showing UI. If the browser blocks OP cookies in an iframe, the OP may fail to recognize an active session and return `login_required`.

### Proper handling flow

1. The RP checks its local session.
2. If no RP session exists, the RP may attempt non-interactive authentication when aligned with UX and policy.
3. The RP sends an authorization request with `prompt=none`, `state`, PKCE, and required OIDC parameters.
4. If the OP returns success, the RP verifies the callback and tokens as a normal transaction.
5. If the OP returns `login_required` or `interaction_required`, the RP switches to an interactive top-level flow so the user can log in or complete MFA/consent.
6. If the user cancels or authentication still fails, the RP displays an appropriate state rather than looping silent requests.

Do not create continuous iframe retry loops when `prompt=none` fails. An error loop can run infinitely, spike OP load, and leave the user experience hung. Limit retries, distinguish interaction errors from configuration errors, and provide a clear login button.

## 7. Limitations of iframes and OIDC Session Management

OIDC Session Management 1.0 describes how an RP can monitor OP session state via `check_session_iframe` and cross-iframe messaging. Some implementations use hidden iframes to poll session state or detect session changes.

These mechanisms may depend on the OP accessing cookies or state within a third-party context. When browsers block third-party cookies or partition storage, the iframe may not receive state as originally designed. Outcomes can include:

- The RP fails to detect that the user logged out at the OP.
- The RP misinterprets a session state change as an error or triggers unnecessary re-login prompts.
- Silent re-authentication fails even though the user holds a valid top-level OP session.
- Behavior diverges across Chrome, Safari, Firefox, embedded browsers, and private browsing modes.

Iframe session checks should not be treated as the single source of truth for login state. RP sessions must be managed independently. For applications needing reliable logout coordination, consider server-to-server mechanisms such as OIDC Back-Channel Logout when supported by both OP and RP, while retaining local session timeouts and revocation.

## 8. Logout and browser limitations

Logging out of the OP and logging out of an RP are two different operations.

- **RP local logout:** the RP invalidates its local session, clears its own cookies, and handles tokens per policy.
- **OP logout:** the user is navigated to the OP to end the login session at the provider.
- **Front-Channel Logout:** the OP notifies RPs via the user's browser, typically through iframes or front-channel navigation. This mechanism is affected by cookie and iframe restrictions.
- **Back-Channel Logout:** the OP sends a logout token directly to an RP endpoint over a server-to-server channel. This does not depend on the browser sending third-party cookies, but the RP must verify the logout token and locate the right sessions to terminate.

Top-level navigation to the end-session endpoint is generally less reliant on third-party cookies than iframes, yet it only ends the OP session per provider capability. Do not assume all RP sessions or access tokens at all APIs are immediately invalidated. Each RP must handle local sessions, back-channel logout, or appropriate revocation mechanisms.

If the OP supports RP-Initiated Logout, the RP must use the registered endpoint and post-logout redirect URI. Parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state` must be handled per specification/provider. Do not redirect users to arbitrary client-supplied logout URLs.

## 9. SSO on mobile and desktop native apps

Native applications should use the system browser or an external user-agent per RFC 8252 for OAuth authorization requests. This allows applications to leverage existing browser login sessions or OS-managed authentication sessions.

Embedded WebViews typically maintain isolated cookie jars or different storage behavior than the system browser. Consequently, users may have to log in again inside the WebView despite being logged into the browser, and WebViews expose an attack surface where the app controls rendered content. Do not use embedded user-agents to simulate SSO.

Key points to note:

- Use Authorization Code + PKCE for native public clients.
- Open the system user-agent; do not embed OP login pages inside an app-controlled WebView.
- Use redirect URIs compliant with RFC 8252, such as claimed HTTPS, private-use URI schemes, or loopback for desktop.
- Do not embed client secrets into mobile/desktop binaries.
- Do not assume all browsers or OSes share the same cookie jar; test across all supported platforms.
- If the OS provides a shared authentication session, explain the behavior to users and still verify OIDC responses normally.

## 10. SSO does not replace verification and policy at the RP

Even when the OP already has a login session, each RP must still process the authorization response as a fresh OIDC transaction:

1. Verify `state` and correlate the callback to the pending request.
2. Exchange the authorization code using the PKCE verifier; confidential clients authenticate using their registered method.
3. Verify the ID token signature, `iss`, `aud`, expiration, `nonce`, and required claims.
4. Bind identity by `(iss, sub)`; do not rely solely on email or display name.
5. Check account status, tenant, access policy, and required authentication assurance level.
6. Create a new session ID for the RP; never use the OP cookie as an application cookie.
7. When calling APIs, use an access token with the right audience/resource and let the Resource Server verify scopes/permissions.

SSO only reduces how often the user must authenticate interactively. It does not make an RP trust tokens meant for another application, grant business permissions automatically, or bypass MFA, consent, or step-up policies.

## 11. OIDC parameters affecting the SSO experience

| Parameter | Effect | Notes |
|---|---|---|
| `prompt=none` | Requests no UI display; may succeed if session/consent qualify. | If interaction is needed, handle errors like `login_required`; avoid infinite loops. |
| `prompt=login` | Instructs the OP to perform interactive authentication per policy. | Used when re-authentication is required; do not assume password-only, as OP may use MFA/passkeys. |
| `prompt=consent` | Instructs the OP to show consent UI per OIDC/provider. | Can interrupt SSO; use only when truly needed. |
| `max_age` | Requires user authentication to be no older than the specified duration. | OP may require re-authentication and return `auth_time`. |
| `login_hint` | Hints the user account to the OP. | Hint only, not proof of identity or permissions. |
| `id_token_hint` | Sends a prior ID token to assist the OP in identifying the session/context for logout or requests per spec. | Must protect the token and use strictly per endpoint rules. |

These parameters do not replace `state`, PKCE, or ID token verification. The OP still enforces its own policies and may require interaction even when the RP asks for silent SSO.

## 12. Recommended architecture for resilient SSO

For web applications:

- Use a trusted OP with separate issuer, client registration, and redirect URIs for each RP.
- Use Authorization Code Flow + PKCE; favor top-level redirects when login or re-authentication is required.
- Maintain separate RP sessions with `Secure`, `HttpOnly`, appropriate `SameSite` cookies, and clear timeouts.
- Do not depend on hidden iframes or third-party cookies for SSO to function.
- Use `prompt=none` only as an optional optimization with an interactive fallback.
- Use Back-Channel Logout when coordinated session termination is needed and supported by the provider.
- Protect refresh tokens, apply rotation or sender constraints where supported, and never equate token lifetime with RP session lifetime.
- Monitor `login_required`, `interaction_required`, callback, logout, and browser-specific discrepancies without logging tokens or cookies.

For native applications:

- Use the system browser and PKCE.
- Use registered callback URIs per RFC 8252.
- Accept that SSO depends on the browser profile or OS authentication session.
- Never use embedded WebViews to share or extract OP cookies.

For machine-to-machine services, there is no browser SSO. Use Client Credentials or workload identity and manage service tokens according to workload identity.

## 13. Browser testing matrix

| Scenario | Expected outcome to verify |
|---|---|
| Same browser profile, RP A logged in, open RP B | Top-level authorization to OP can reuse the OP session without re-prompting credentials if policy allows. |
| Third-party cookies blocked | Silent iframe may fail; top-level redirect fallback still works. |
| Storage partitioning enabled | Do not assume OP iframes share state across RPs. |
| Private/incognito browser | Do not assume an existing OP session; user may need to log in again. |
| Different browser profile | OP session is not shared; re-authentication is normal behavior. |
| OP cookie expired or cleared | OP requires interactive login. |
| Authorization request with `prompt=none` but no session | RP receives appropriate error, switches to interactive flow, and avoids infinite loops. |
| RP session expired while OP session active | RP initiates a new OIDC request and can achieve SSO. |
| OP logout while RP still has a session | Verify Back-Channel/Front-Channel Logout or timeout; do not assume the RP immediately knows. |
| Front-channel logout in a browser blocking third-party cookies | Verify iframe limitations and ensure alternative session handling exists. |
| Mobile app using system browser | Verify authentication session reuse and accurate callback routing back to the app. |
| Mobile app using embedded WebView | Do not rely on this behavior for SSO; verify the app uses an external user-agent per design. |

Testing must include the actual browsers and privacy modes supported by the product. Do not test on a single browser version on a developer machine and assume identical cookie behavior everywhere.

## 14. Common design mistakes

- **Assuming one OP cookie creates a shared session for all apps:** each RP still maintains its own session and must verify OIDC independently.
- **Relying on third-party cookies in hidden iframes:** browsers may block or partition cookies, breaking silent SSO and session checks.
- **Treating `prompt=none` as a guarantee of silent login:** the OP may return `login_required` or `interaction_required`.
- **Looping iframes upon receiving `login_required`:** creates infinite loops and unnecessary load; transition to top-level interaction.
- **Using RP A's ID token to log into RP B:** ID tokens have client-specific audiences; RP B must run its own transaction.
- **Sharing session cookies across subdomains/applications:** expands blast radius when one app is compromised; share only with explicit design and clear trust boundaries.
- **Assuming OP logout automatically destroys all RP sessions:** requires coordinated logout mechanisms and per-RP handling.
- **Using embedded WebViews to inherit cookies:** WebViews may isolate cookies and introduce security risks; native apps should use the system browser.
- **Using CHIPS to restore cross-RP SSO:** partitioned cookies are isolated per top-level site, not global SSO cookies.
- **Believing SSO equals authorization:** the RP must still verify account status, tenant, business permissions, and API access tokens.

## 15. Takeaways

OIDC SSO usually relies on the login session maintained by the OpenID Provider in the browser. When a second RP redirects the browser to the OP at top-level, the OP can reuse that session and issue a new authorization response; each RP still verifies the ID token and creates its own session. Third-party cookie blocking and storage partitioning primarily impact silent SSO, iframe session checks, and certain front-channel logout implementations. Do not rely on hidden iframes or third-party cookies as hard dependencies; use Authorization Code + PKCE over top-level navigation and provide interactive fallback when `prompt=none` returns `login_required` or `interaction_required`. OP sessions, RP sessions, ID tokens, access tokens, and refresh tokens have distinct purposes and lifecycles. Native apps should use the system browser per RFC 8252; machine-to-machine services use workload authentication rather than browser SSO.

## Standards and references

- OpenID Connect Core 1.0 — Authentication Request, `prompt`, `max_age`, and ID Token.
- OpenID Connect Session Management 1.0 — `check_session_iframe` and session state management.
- OpenID Connect Front-Channel Logout 1.0 — browser-based logout coordination.
- OpenID Connect Back-Channel Logout 1.0 — server-to-server logout coordination.
- OpenID Connect RP-Initiated Logout 1.0 — requesting logout at the OpenID Provider.
- RFC 8252 — *OAuth 2.0 for Native Apps*, external user-agent usage.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- W3C — *Storage Access API* and browser documentation regarding third-party storage access.
