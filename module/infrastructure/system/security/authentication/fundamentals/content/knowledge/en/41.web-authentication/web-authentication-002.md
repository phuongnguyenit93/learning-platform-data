# Browser session

**Browser session** is the access state that a web application maintains across multiple requests from the same browser after a user or client has authenticated. Rather than requiring the user to resubmit a password or passkey on every request, the application issues a session credential, typically a cookie containing a random session identifier. The browser automatically sends the cookie according to cookie rules; the server uses it to look up the session state and decide whether the request can proceed.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, federation, and account recovery. The browser session is the bridge between a single authentication event and many subsequent web requests. Session design is not just about setting a cookie: it requires managing the lifecycle, origin/site boundaries, preventing session fixation, theft, and CSRF, handling multiple tabs, logout, revocation, and protecting data on shared devices.

Core principle: **a session cookie is a bearer credential**. Anyone holding a valid session cookie may be treated by the server as representing the principal bound to that session. Therefore, identifiers must be generated with sufficient randomness, transmitted over HTTPS, configured with secure cookie attributes, backed by protected server-side state, rotated when trust level changes, and revoked on logout or when an account loses access.

## 1. What is a browser session?

HTTP is fundamentally stateless: each request is independent, and by default the server does not know that a new request came from the same user who sent the previous one. Web applications need a mechanism to maintain state across requests. A browser session is a common way to achieve this.

After successful authentication, the server can create a session record and send the browser a cookie containing a random identifier. On subsequent requests, the browser automatically sends the cookie to the matching host. The server checks the identifier, looks up the session record, verifies its status, and attaches the verified principal to the request context.

High-level flow:

    Browser
       |
       | POST /login + credential + CSRF protection
       v
    Authentication service
       |
       | Verify credential and policy
       v
    Session service / application
       |
       | Create new session record
       | Set-Cookie: opaque session identifier
       v
    Browser
       |
       | GET /account + session cookie
       v
    Application server
       |
       | Resolve session and check active state
       v
    Protected resource

A cookie is neither a password nor a passkey. It is a credential representing an already established session. If the cookie is stolen, an attacker can use the session without knowing the original credential until the session is revoked or expires.

### 1.1. Browser session vs. authentication session

Terms may be used differently across products:
- **Authentication event:** a single instance where a user proves control of a credential.
- **Authentication session:** the context recording the authentication event, timestamp, and assurance level.
- **Application/browser session:** the access state an application maintains for a browser.
- **Identity Provider session:** the SSO state an IdP maintains for a browser.
- **HTTP connection:** a specific network connection; not synonymous with a login session.

A browser can simultaneously hold sessions for multiple applications and an SSO session at an IdP. Logging out of one application does not necessarily end sessions in other applications or at the IdP.

### 1.2. A session cookie is a bearer credential

Because a session identifier acts as a bearer secret, the server cannot tell from a valid cookie alone whether the sender was the user who originally signed in. Cookies must be protected like credentials:
- Never place them in URLs or page content.
- Transmit only over HTTPS.
- Never write them to application logs, analytics, or error reports.
- Restrict direct read access from JavaScript.
- Revoke them upon signs of exposure or when the session is no longer permitted.
- Never reuse an identifier after a session ends.

## 2. Stateful vs. stateless sessions

There are two common ways to organize sessions, and they can be combined within a system.

### 2.1. Stateful session

The browser holds an opaque session ID; the server stores the corresponding record in a database, Redis, or a session service.

The record may contain:
- The session ID or its hash/reference.
- Subject/account ID and tenant.
- Client/application ID.
- Created-at, last-seen, and expiry timestamps.
- Authentication time, method, and assurance context.
- Status (`active`, `revoked`, or `expired`).
- Session version or authorization epoch.
- Minimal necessary device metadata.

Advantages:
- Revoking a specific session is relatively straightforward.
- The server can update state and permissions.
- The browser does not need to store detailed profiles or permissions.
- Easy to manage session inventories and "sign out all sessions."

Costs:
- Requires a session store with appropriate availability and capacity.
- Requests may require a lookup or cache check.
- Replication, invalidation, and consistency across nodes must be handled.

### 2.2. Stateless token-backed session

Some applications store a signed token in a cookie. The server verifies the token without looking up a session record on every request.

Advantages:
- Can reduce lookups to a session store.
- Fits certain distributed architectures.
- The token can carry claims needed to process the request.

Limitations:
- Immediate revocation of an issued token is harder without a denylist, version check, introspection, or state lookup.
- Claims can become stale after role, account, or tenant changes.
- The cookie remains a bearer credential; a signature does not prevent use of a stolen token.
- Cookie payloads can be read if signed without encryption; do not put sensitive data in the token.
- Tokens used for browser sessions must be distinguished from access tokens intended for APIs.

Never call a JWT in a cookie secure simply because it is signed. You must check issuer, audience, expiry, type, algorithm, cookie protections, and revocation policy.

### 2.3. Choosing a model by requirements

| Requirement | Stateful session | Stateless token-backed |
| --- | --- | --- |
| Immediate single-session revocation | Favorable if all nodes observe updated state. | Requires an added state/revocation mechanism. |
| Multi-node/multi-region | Requires distributed store/cache. | Easier offline verification, harder state updates. |
| Frequent permission changes | Can update session or version. | Requires a new token or state check. |
| Cookie size | Needs only a small identifier. | Token can grow large due to claims. |
| Auditing and session management | Centralized record available. | Requires an extra registry to manage individual sessions. |

No single choice fits every application. The decision should depend on revocation requirements, latency, availability, token payload data, and how authorization is checked.

## 3. Session identifiers and secure generation

A session identifier must be unpredictable and contain no meaningful information such as email, account ID, username, or timestamp.

### 3.1. Entropy and random generation

Use the platform's cryptographically secure random number generator (CSPRNG). The identifier must have enough entropy to make guessing infeasible. Avoid:
- Sequential IDs or incrementing numbers.
- UUIDs generated with a weak random generator.
- Hashes of email, account ID, or time.
- Values derived from IP/user-agent.
- Structured identifiers that reveal account or tenant information.

Illustrative example of a random session ID:

    session_id = CSPRNG.generate(32 bytes)
    cookie_value = base64url_without_padding(session_id)

This is pseudocode. Use your runtime's official CSPRNG API and standard encoding; never roll your own random algorithm.

### 3.2. Storing session IDs securely

If the session store is read, storing raw session IDs could allow anyone with database read access to hijack sessions. Store a keyed hash or verifier/reference of the identifier to mitigate this risk:
- The browser keeps the secret session ID.
- The server computes a keyed hash using a protected key.
- The session store looks up records by the hashed value.
- The hash key has a rotation and migration procedure.
- Do not use an unkeyed hash of low-entropy values as a protection mechanism.

Never log raw cookies in logs or traces. Audits only need a session reference designed for correlation, not the bearer value.

### 3.3. Never use fingerprints as a session secret

IP address, user-agent, timezone, screen size, or browser fingerprint can change and can be spoofed. They do not replace session ID entropy. Certain signals can serve as risk signals, but never treat a fingerprint as absolute proof of identity.

## 4. Cookie attributes and scope

Browsers decide whether to send cookies based on domain, path, scheme, SameSite, expiry, and other rules. Misconfiguration can send cookies to unintended hosts or omit them in valid flows.

### 4.1. Secure

The `Secure` attribute instructs the browser to send the cookie only over secure connections per browser rules. Session cookies should have `Secure` set, and the application must use HTTPS end-to-end. HSTS can help browsers automatically upgrade connections for domains covered by the policy.

`Secure` does not protect cookies from XSS or endpoint malware. It protects cookie transmission over insecure channels.

### 4.2. HttpOnly

`HttpOnly` prevents ordinary JavaScript from reading the cookie via `document.cookie`. This reduces the likelihood of XSS directly stealing the session cookie.

However, XSS can still issue same-origin requests with page privileges, leveraging the session via cookies automatically attached by the browser. `HttpOnly` does not replace XSS prevention, CSP, output encoding, and script controls.

### 4.3. SameSite

`SameSite` controls in which cross-site contexts the browser sends a cookie:
- **Strict:** restricts sending cookies on navigation requests originating from other sites; offers stronger CSRF protection, but can disrupt external links or SSO flows.
- **Lax:** generally permits cookies on certain safe top-level navigations from other sites while restricting many cross-site subrequests.
- **None:** permits sending cookies cross-site per browser policy and requires `Secure`.

`SameSite` is helpful, but it is not a complete CSRF defense. You must understand the difference between site and origin, redirects during login flows, and real browser behavior. For OIDC/SAML callbacks, `SameSite` choices must be tested against the response mode and architecture; never broadly enable `None` just to make a flow work.

### 4.4. Domain and host-only cookies

If the `Domain` attribute is omitted, the cookie is typically host-only and sent only to the host that set it. If a broad `Domain` is set, the cookie can be sent to matching subdomains.

Prefer host-only cookies for sensitive sessions. Do not share session cookies across all subdomains without a clear architectural need and trust design. A weak or taken-over subdomain increases risk when a cookie is scoped to the parent domain.

### 4.5. Path

`Path` limits which paths the browser sends the cookie to under cookie rules. `Path` is not a strong security boundary between applications on the same host; apps sharing an origin can still face shared risks. Do not rely on `Path` to isolate untrusted applications.

### 4.6. Max-Age and Expires

`Max-Age` or `Expires` sets the cookie lifetime in the browser. Cookies without an explicit expiry are often called session cookies, but browsers can restore sessions across restarts or session restore features. Therefore, never rely on closing the browser window to end a server session.

The server must enforce idle and absolute expiration independently of cookie expiry. On logout, send an expired cookie with the exact same name and scope originally set.

### 4.7. Cookie prefixes

Prefixes enable browsers to enforce additional constraints:
- Cookies with the `__Host-` prefix require `Secure`, `Path=/`, and no `Domain`.
- Cookies with the `__Secure-` prefix must be set with `Secure`.

Example of a host-only session cookie configuration:

    Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

Exact configuration depends on flows and browser support. Do not set session cookies on a broad `Domain` unless necessary.

## 5. Browser session lifecycle

Sessions need well-defined states and transitions. Creating a session is not a one-off event; the system must handle authentication, renewal, idle timeout, absolute timeout, logout, revocation, and account lifecycle.

### 5.1. Creating a session after authentication

After successful authentication:
1. Check the authentication result and policy.
2. Generate a new session identifier using a CSPRNG.
3. Save the session record with subject, tenant, client, and required metadata.
4. Attach authentication time, method, and assurance context.
5. Set the cookie with secure attributes.
6. Record an audit event containing no secrets.

Never take a client-supplied pre-login session ID and reuse it as an authenticated session.

### 5.2. Session fixation and session rotation

Session fixation happens when an attacker forces a victim to use a session identifier known or controlled by the attacker. After the victim logs in, the attacker reuses that identifier to gain access.

Prevention:
- Generate a new session ID after a successful login.
- Rotate the session upon privilege elevation or trust level changes.
- Do not accept session IDs supplied in URL parameters.
- Do not allow clients to pick their own identifiers.
- Invalidate the old identifier after rotation.
- Test that pre-auth and post-auth session IDs differ.

Session rotation is also appropriate after sensitive re-authentication, password changes, adding authenticators, or privilege elevation per policy. Do not keep an old session ID merely to avoid forcing a page reload.

### 5.3. Idle timeout

Idle timeout limits the duration without qualifying activity before the session ends. Define clearly what counts as activity:
- Requests with valid authentication.
- Verified user actions.
- Background polling or heartbeats.
- Automated requests triggered by the browser/service worker.

If every background request resets the idle timer, a session can stay alive indefinitely even when the user is no longer present. Define clear activity semantics and avoid letting background tabs keep sessions alive forever.

### 5.4. Absolute timeout

Absolute timeout caps total session duration from creation or original authentication, even under continuous activity. It forces fresh authentication after a maximum interval.

You can combine:
- A shorter idle timeout.
- A longer but finite absolute timeout.
- Separate authentication freshness requirements for sensitive actions.
- Step-up when context or risk changes.

Sliding expiration must not extend a session indefinitely if policy mandates an absolute lifetime.

### 5.5. Session renewal

A new cookie/session may be issued near expiration or after re-authentication. Renewal must prevent race conditions and ensure the old session does not branch unintentionally. If multiple tabs renew simultaneously, the server should handle it idempotently or use versioning to prevent an older response from overwriting newer session state.

## 6. Browser sessions and authentication assurance

An active session does not mean every request has the same assurance level. Authentication time, method, and context can grow stale; a sensitive action requires fresh authentication.

A session record may reference:
- `auth_time`: time of authentication.
- `amr`: methods used according to the issuer's vocabulary.
- `acr`: authentication context class per profile.
- Credential reference or authentication transaction ID.
- User verification or phishing-resistant properties when recorded by policy.
- Session creation time and last re-authentication time.

Do not infer assurance levels solely from string names in `amr`/`acr`. Use a mutually agreed mapping with the issuer and internal policy.

Examples:
- Viewing a profile page may require only an active session.
- Changing a recovery email may require re-authentication with a previously registered authenticator.
- Creating an API key or granting an admin role may require phishing-resistant step-up and separate approval.
- Financial transactions may require transaction confirmation bound to transaction details.

A session should never be treated as eternally fresh proof merely because the browser still sends the cookie.

## 7. CSRF and browser sessions

Cookies are automatically sent by browsers according to cookie rules. This creates Cross-Site Request Forgery (CSRF) risk: an attacker can cause an authenticated browser to send an unintended request to the application.

### 7.1. CSRF example

A user signs in to a portal and holds a session cookie. An attacker lures the user to an external site containing a form or request targeting an endpoint that changes email, adds a user, or transfers funds. If the browser sends the cookie and the server does not verify request intent, the action may execute under the victim's session.

### 7.2. CSRF defenses

Depending on architecture, combine:
- A CSRF token bound to the session or request.
- Appropriate `SameSite` cookies.
- `Origin` and/or `Referer` validation per policy.
- Using `GET` strictly for non-state-changing operations.
- Verifying content type and HTTP method per the API contract.
- Step-up/transaction confirmation for high-consequence actions.
- Never relying solely on CORS to defend against CSRF.

Example form using a server-generated token:

    <form method="post" action="/account/email">
      <input type="hidden" name="csrf_token" value="SERVER_GENERATED_TOKEN">
      <input name="email" type="email">
      <button type="submit">Update email</button>
    </form>

A CSRF token is not a session credential. Never put it in a URL because URLs can appear in browser history, logs, and `Referer` headers.

### 7.3. Origin, site, and CORS

An origin consists of scheme, host, and port. A site is a different concept based on scheme and registrable domain under browser rules. Two subdomains can be same-site while being cross-origin.

CORS controls whether JavaScript from another origin is allowed to read a response by policy; it does not automatically block the browser from sending all cross-site requests. Therefore, CORS does not replace CSRF tokens or request intent checks.

### 7.4. Login CSRF

CSRF can also occur during the login flow. An attacker can force a victim's browser to log in to an account controlled by the attacker; the victim might then upload data or link information to the wrong account. Use state/correlation and appropriate CSRF protection for login transactions, not just post-login endpoints.

## 8. XSS and session hijacking

Cross-Site Scripting (XSS) allows an attacker to execute scripts in the application's origin. If the application uses `HttpOnly` cookies, scripts usually cannot read the cookie directly, but they can still send requests with cookies automatically attached.

### 8.1. HttpOnly does not block all XSS impact

XSS can:
- Read page data the user is authorized to view.
- Perform actions under the current session.
- Alter page content to trick users into entering credentials.
- Exfiltrate data if CSP/network policy allows.
- Change email, authenticators, or permissions if authorization/step-up is weak.

XSS defense requires context-aware output encoding, safe templating, input handling, Content Security Policy, Trusted Types where appropriate, dependency hygiene, and testing. Never rely on `HttpOnly` as the sole control.

### 8.2. Session hijacking

Session hijacking is using another person's session credential. Exposure vectors include:
- XSS or malicious browser extensions.
- Malware on the endpoint.
- Logs, crash reports, or analytics recording cookies.
- Insecure HTTP or misconfigured TLS termination.
- Backup/debug tooling accessing the session store.
- Phishing proxies stealing post-authentication sessions.
- Shared devices left logged in.

Mitigations include endpoint protection, TLS/HSTS, cookie flags, redaction, session rotation, reasonably short lifetimes, risk monitoring, re-authentication, and rapid revocation.

### 8.3. Binding to IP or user-agent

IP and user-agent can help detect anomalies, but they are not absolute bindings. Users switch between Wi-Fi and mobile networks or pass through NAT, VPNs, or proxies; user-agents can also be spoofed. Immediately terminating sessions on IP change can cause false positives and denial of service.

Use these signals as part of risk assessment. For tokens requiring stronger replay resistance, consider appropriate sender-constrained mechanisms rather than brittle custom fingerprint bindings.

## 9. BFF, SPA, and where tokens live in the browser

How an application stores tokens directly impacts session risk.

### 9.1. Backend for Frontend (BFF)

With a BFF:
- The browser holds an opaque BFF session cookie.
- The BFF stores access/refresh tokens server-side.
- The browser calls the BFF using the session cookie.
- The BFF calls downstream APIs with appropriately scoped and audience-bound tokens.
- The BFF enforces CSRF protection and authorization at the browser boundary.

This model reduces direct management of bearer tokens in JavaScript. However, the BFF still must protect cookies, prevent CSRF/XSS, manage sessions, and control downstream tokens.

### 9.2. SPAs holding tokens client-side

An SPA may use Authorization Code Flow with PKCE and hold access tokens in memory. Storage options must be evaluated:
- `localStorage` persists across sessions and is readable by same-origin JavaScript.
- `sessionStorage` is generally tied to a tab/session context, yet remains readable by same-origin JavaScript.
- In-memory storage reduces persistence, but tokens can still be stolen or abused while XSS runs.
- `HttpOnly` cookies reduce direct JavaScript reading, though browsers send them automatically and thus require CSRF protection.

No storage location completely eliminates XSS risk. Avoid storing long-lived refresh tokens in `localStorage` when safer architectural alternatives exist. Apply appropriate token lifetimes and sender constraints while hardening the origin.

### 9.3. Do not confuse browser sessions with API tokens

Session cookies meant for a web application and access tokens meant for a resource server can differ in audience, lifetime, and revocation behavior. Never send session cookies to APIs outside the trust boundary, never use ID Tokens as access tokens, and never put refresh tokens in URLs.

## 10. Browser sessions in SSO and federation

In SSO, the browser may hold both an IdP cookie and separate cookies for each relying party (RP). When a user visits an RP, the browser redirects to the IdP; if the IdP session is still active, the IdP may authenticate the user without prompting for credentials again.

### 10.1. Two session layers

- **IdP session:** proves the browser still has a logged-in session at the Identity Provider.
- **RP/application session:** application-specific state created after the RP verifies an assertion/token.

Both sessions may have different lifetimes, cookie scopes, logout behaviors, and assurance levels. An RP should never treat an IdP cookie as its own; the browser sends each cookie only to its matching domain/path.

### 10.2. Re-authentication and max_age

An RP can request fresh authentication using OIDC parameters/policies such as `prompt` or `max_age` when needed. The RP must verify `auth_time` and context per profile. An active IdP session does not imply the user just re-authenticated for a sensitive action.

### 10.3. Third-party cookie restrictions

Some front-channel or iframe-based SSO flows depend on third-party cookies and may be restricted by browsers. Modern designs should avoid unnecessary reliance on cross-site cookies, test against target browsers, and use top-level redirect flows or appropriate back-channel mechanisms.

`SameSite=None` requires `Secure` and can still be blocked by browser privacy policies in certain contexts. Do not assume all browsers handle third-party cookies identically.

### 10.4. What is the scope of logout?

Logging out of an RP typically revokes the application session and clears the RP cookie. The IdP session may remain active. Global logout requires federation mechanisms like RP-Initiated Logout, front-channel, or back-channel logout depending on IdP/RP support. Never claim the user is logged out of every application when only local cookies were cleared.

## 11. Multiple tabs, windows, and browser profiles

A user can open multiple tabs of the same application. Tabs generally share cookies for the same host/path, whereas JavaScript state and some storage contexts can differ.

### 11.1. Syncing UI across tabs

`BroadcastChannel` or storage events can broadcast logout, session renewal, or account switching. Send only event metadata—never send session IDs, access tokens, refresh tokens, or CSRF secrets over the channel.

Example:

    const channel = new BroadcastChannel("auth-events");

    // Tab performing logout
    channel.postMessage({ type: "SESSION_ENDED" });

    // Other tabs
    channel.onmessage = (event) => {
      if (event.data?.type === "SESSION_ENDED") {
        clearInMemoryUserState();
        stopBackgroundRefresh();
        showSignedOutPage();
      }
    };

This is solely UI synchronization. Server-side session revocation remains the source of truth; any tab that misses the message must still be rejected when sending requests with an invalidated session.

### 11.2. Race conditions between refresh and logout

One tab might refresh the session at the exact moment another tab logs out. A late refresh response could write new state back to the client after logout.

Requirements:
- Maintain a client-side auth-state generation/version.
- Logout increments the generation and stops background refreshes.
- Accept refresh responses only if the generation still matches.
- Server serializes refresh and revocation per session/token family.
- A revoked session must not be resurrected by stale responses or retries.
- Handle repeated requests idempotently.

### 11.3. Browser profiles and shared devices

Private/incognito windows, separate browser profiles, or separate devices have isolated cookie jars. Logging out in one profile does not remove cookies in another. For shared devices, instruct users to log out of applications, close profiles per policy, and avoid saving credentials on public machines.

Never treat "closing the tab" as proof that the session has ended.

## 12. Logout and browser session revocation

Secure logout must make the session credential unacceptable to the server while cleaning up client state.

Typical procedure:
1. The browser sends a logout request using a state-changing method with CSRF protection.
2. The server identifies the current session.
3. The server persistently records the revoked/terminated state.
4. The server stops accepting the old session ID across all nodes.
5. Revoke associated refresh tokens/grants per policy if applicable.
6. Send an expired `Set-Cookie` with the exact matching name and scope.
7. The client clears application-managed memory/storage state and halts refreshes.
8. Record an audit entry without secrets.

Deleting the cookie without revoking the server session is insufficient. If an attacker copied the cookie, they can still use it from another browser.

### 12.1. Partial logout failures

If the server revoked the session but the browser did not receive the response, the cookie may persist, yet the server must reject it. If the server failed to process the request, the client can clear local state to prevent accidental reuse, though the UI should not claim the server session was revoked.

Logout should be idempotent so retries are safe. Do not let an in-flight refresh response recreate the session after logout.

### 12.2. Back button and cached pages

Browsers may restore page content from memory or the back-forward cache after logout. Old pages might still display previously rendered data, but APIs must reject new requests using the revoked session. For sensitive data:
- Use an appropriate `Cache-Control` header, typically `no-store` for sensitive responses.
- Handle page restore events and check session validity before continuing actions.
- Clear private data from UI state.
- Do not treat redirecting to login as an authorization control.

## 13. Managing multiple sessions and account lifecycle

An account may have simultaneous sessions across phones, laptops, tablets, browser profiles, and apps. Users need a way to inspect and terminate sessions; organizations need incident revocation capabilities.

### 13.1. Session inventory

Display items may include:
- Human-readable device or browser label.
- Creation time and last activity timestamp.
- Coarse network location if purposeful.
- Application/client.
- Most recent authentication method.
- Active/revoked status.
- Option to log out a specific session or all sessions.

Never display raw session IDs, cookies, or tokens. Device labels and IPs are approximate metadata, not definitive proof of physical user location.

### 13.2. Account disablement and credential changes

When an account is disabled, a password is reset due to compromise, or an authenticator is revoked, policy must specify which sessions are impacted:
- Revoke all sessions.
- Revoke sessions for a specific client.
- Force re-authentication.
- Increment the authz/session version.
- Revoke refresh tokens and grants.
- Check issued access tokens and limit validity windows.

Do not assume password changes always terminate every browser session automatically. Behavior depends on the application and must be explicitly defined.

### 13.3. Privilege elevation

When a user is granted admin rights or switches tenants, the current session may hold stale state/claims. Session rotation, re-authentication, and fresh authorization checks may be required. Never retain stale privileges or grant new ones by modifying client-side state.

## 14. Browser privacy and session data

Session metadata can reveal user activity, devices, network addresses, working hours, and account relationships. Collect only necessary data.

Principles:
- Never place PII or secrets in session IDs.
- Never store raw cookies in logs, traces, analytics, or crash reports.
- Limit retention of session metadata.
- Enforce access control on session inventories.
- Mask IP/device data when full granularity is unnecessary.
- Isolate tenants and environments.
- Audit admin viewing/revocation of sessions.
- Purge session records and metadata once no longer needed per retention policy.
- Do not use browser fingerprinting to track users outside declared security purposes.

Cookies are sensitive data even when they hold only random identifiers. Logging cookies in telemetry can create copies of bearer credentials that outlive the original session.

## 15. Threat model for browser sessions

| Threat | How it happens | Impact | Control |
| --- | --- | --- | --- |
| **Session fixation** | Attacker forces victim to use a known session ID before login. | Attacker continues using the session after victim authenticates. | Issue new ID after login/privilege change; revoke old ID. |
| **Session theft** | Cookie stolen via XSS, malware, logs, or endpoint. | Attacker accesses as legitimate principal. | `Secure`, `HttpOnly`, TLS, redaction, endpoint protection, and revocation. |
| **CSRF** | Browser automatically sends cookie on attacker-triggered request. | Performs unintended actions on victim's behalf. | CSRF token, `SameSite`, `Origin` check, safe methods. |
| **XSS session abuse** | Script running in origin uses session automatically. | Reads data or performs actions under session. | Output encoding, CSP, dependency hygiene, step-up. |
| **Cookie scope too broad** | Domain cookie shared with untrusted subdomains. | Weak subdomain increases risk of exposure/session abuse. | Host-only cookies, `__Host-` prefix, and subdomain inventory. |
| **Weak session ID** | Predictable or structured identifier. | Attacker hijacks session via guessing. | CSPRNG, high entropy, and rate limiting. |
| **Stale session** | Account disabled/revoked while session stays active. | Continued access after losing rights. | Server-side revocation, version checks, and cache invalidation. |
| **Idle timeout bypass** | Background polling continuously resets idle timer. | Session stays alive unintentionally. | Define user activity and absolute timeout. |
| **Refresh/logout race** | Refresh response arrives after logout. | Client restores terminated state. | Generation/version, serialization, and idempotency. |
| **SSO scope confusion** | RP logout leaves IdP session active. | User thinks they logged out system-wide. | Clarify scope and support federated logout when needed. |
| **Back-button exposure** | Browser restores pages rendered before logout. | Another user sees stale data. | Appropriate `no-store`, page restore handling, and API checks. |
| **Session logging** | Cookies written to logs or telemetry. | Logs become a credential store. | Pre-storage redaction, audit tests, and access control. |

## 16. Session middleware architecture and pseudocode

Session middleware must enforce checks before attaching a principal to the request context.

    resolveBrowserSession(request):
        cookie = readExpectedSessionCookie(request)
        require cookie exists
        require cookie.length <= MAX_SESSION_COOKIE_LENGTH

        sessionReference = keyedHash(cookie.value)
        session = sessionStore.lookup(sessionReference)

        require session exists
        require session.status == "active"
        require nowUtc() < session.idleExpiresAt
        require nowUtc() < session.absoluteExpiresAt
        require accountIsAllowed(session.subjectId)
        require session.clientId == expectedApplication

        if session.version != currentSessionVersion(session.subjectId):
            rejectAndClearCookie()

        updateLastSeenAccordingToActivityPolicy(session)
        return verifiedPrincipal(session)

    authorizeBrowserRequest(principal, request):
        require csrfValidWhenCookieAuthChangesState(request)
        require originAllowedWhenRequired(request)
        require endpointPolicyAllows(principal, request)
        require resourceBelongsToAllowedTenant(principal, request.resource)
        return allow

This is illustrative pseudocode. Real implementations must handle encoding, duplicate cookie names, proxy behavior, clock sources, cache consistency, races, and error handling. Never return session store internals to the client.

### 16.1. Error handling

- Missing or malformed cookie: treat as anonymous.
- Nonexistent, revoked, or expired session: reject and clear cookie if appropriate.
- Session store timeout: apply fail-closed or an approved fallback for that resource; never treat a lookup failure as a valid session.
- Account disabled: reject the session and trigger revocation per policy.
- CSRF failure: reject state-changing request and log a reason code.
- Internal error: do not leak session identifiers or account details in responses.

### 16.2. Cookie responses

Example response setting a cookie:

    HTTP/1.1 200 OK
    Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
    Cache-Control: no-store

Example response clearing a cookie:

    HTTP/1.1 204 No Content
    Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
    Cache-Control: no-store

When clearing a cookie, the name and `Domain`/`Path` scope must match the original cookie. With the `__Host-` prefix, omit `Domain` and retain `Path=/` and `Secure`.

## 17. Testing browser sessions

Tests must cover both browser behavior and server-side session state.

| Test case | Expected result |
| --- | --- |
| Successful login | Server generates a new session ID, cookie has proper flags. |
| Pre-login session ID resent after login | Old identifier is rejected; session was rotated. |
| Missing or tampered cookie | Protected request rejected. |
| Cookie over HTTP | Browser does not send `Secure` cookie; HTTP redirected/blocked per policy. |
| JavaScript reads `document.cookie` | Cannot read `HttpOnly` cookie. |
| Cross-site form POST | CSRF token/Origin/SameSite controls block unauthorized request. |
| `SameSite` policy in OIDC callback | Login flow works with tested response mode without opening a CSRF gap. |
| Idle timeout elapsed | Session rejected even if cookie remains in browser. |
| Absolute timeout elapsed | Session rejected despite background activity. |
| Logout in tab A, request from tab B | Server rejects revoked session. |
| Refresh response arrives after logout | Client does not restore session/token state. |
| Account disabled | Old session revoked or rejected per policy. |
| Role/tenant change | Old permissions are not retained past the consistency window. |
| Untrusted subdomain | Does not receive the main app's host-only session cookie. |
| Browser restore/back button | APIs still protect data; sensitive pages do not continue acting with old session. |
| Session store unavailable | Policy-compliant fallback; no unintended fail-open. |
| Log/trace collection | Contains no raw cookies or session secrets. |
| Multiple browser profiles | Logging out one profile is not misrepresented as logging out all profiles. |

Test across target browsers and different privacy configurations. Cookie/`SameSite` behavior can vary across browser versions, enterprise policies, and third-party cookie restrictions.

## 18. Practical scenario: session still active after user logs out

**Context:** Student Minh signs in to a learning portal on a laptop. Minh has two tabs open. In the first tab, Minh clicks Logout; the UI navigates back to the login page. The second tab still shows the previously opened profile page. A background request from the second tab sends the old cookie to the API.

**Analysis:**

1. If the application only cleared the cookie in the response without revoking the server-side session, any copied cookie can still be used.
2. If the server revoked it, new requests from the second tab must be rejected even though the tab holds stale UI state.
3. Rendered pages may persist in memory or back-forward cache; stale rendered content does not prove the session is still active.
4. If a refresh request was in flight, its late response could accidentally save new state on the client.
5. Local logout does not necessarily terminate an IdP SSO session.

**Proper design:**

- Server revokes the session before returning the logout result.
- All nodes check the latest session state according to the consistency policy.
- Cookie is cleared with matching `Path`/`Domain` and flags.
- Broadcast a logout event so tabs clear UI state and stop background refreshes.
- Refresh responses check generation/session version before saving.
- APIs reject new requests using revoked sessions.
- Responses with sensitive data use an appropriate cache policy and handle page restores.
- The UI clearly states whether logout applies only to the current application or across the entire IdP/SSO.

**Question:** If the second tab still shows Minh's name after logout, does that mean an attacker still has access? You cannot conclude solely from the UI. You must check server-side session state and test a new protected request. Previously rendered content may remain in the browser; the API must reject requests using a revoked session.

## 19. Browser session design checklist

- [ ] Clearly distinguish browser sessions, authentication events, IdP sessions, and HTTP connections.
- [ ] Treat session cookies as bearer credentials and protect them as secrets.
- [ ] Generate session IDs via CSPRNG with high entropy; embed no PII or sequential IDs.
- [ ] Store session state or verifiers securely; never log raw cookies.
- [ ] Use HTTPS, `Secure`, `HttpOnly`, and `SameSite` matched to the flow.
- [ ] Prefer host-only cookies; consider the `__Host-` prefix for session cookies.
- [ ] Do not rely on `Path` as a security boundary or a broad `Domain` unnecessarily.
- [ ] Enforce idle and absolute timeouts on the server.
- [ ] Rotate session IDs after login, privilege elevation, and major trust changes.
- [ ] Invalidate the old session ID upon rotation.
- [ ] Define authentication freshness and step-up for sensitive actions.
- [ ] Protect state-changing requests against CSRF; never use GET to modify state.
- [ ] Understand `SameSite`, site/origin, and CORS; never treat CORS as a CSRF defense.
- [ ] Prevent XSS using output encoding, CSP, and dependency controls; `HttpOnly` alone is insufficient.
- [ ] Select BFF or SPA token storage by threat model; avoid storing long-lived refresh tokens in `localStorage`.
- [ ] Distinguish session cookies from access tokens, ID Tokens, and refresh tokens.
- [ ] Handle multi-tab, refresh/logout races, and browser profile scoping properly.
- [ ] Revoke server-side sessions on logout, account disablement, or compromise.
- [ ] Define the impact of password resets, authenticator revocations, and role/tenant changes on sessions.
- [ ] Control cache/back-forward restore and sensitive data on shared devices.
- [ ] Support session inventories, revoke-current/all sessions, and proper auditing.
- [ ] Test cookie flags, fixation, theft, CSRF, XSS, timeouts, SSO, races, and store outages.

## 20. Self-check questions

**1. What is a browser session?**  
It is the access state an application maintains across multiple requests from the same browser after authentication, typically referenced by a session cookie.

**2. Why is a session cookie a bearer credential?**  
Because servers normally accept the cookie as proof of session possession; anyone obtaining a valid cookie can use that session.

**3. How do stateful and stateless sessions differ?**  
Stateful sessions store session records on the server and use an opaque ID cookie; stateless sessions can verify signed tokens without a per-request record lookup, but revocation and claim updates are harder.

**4. Why must session IDs be rotated after login?**  
To prevent session fixation, where an attacker knows the identifier before authentication and attempts to reuse it after the victim signs in.

**5. Does HttpOnly completely block XSS?**  
No. It restricts JavaScript from reading the cookie, but XSS can still issue same-origin requests and perform actions under the active session.

**6. Does SameSite replace CSRF tokens?**  
No. `SameSite` is one defensive layer; it must be combined with request tokens, `Origin`/`Referer` checks, and safe HTTP method design depending on the architecture.

**7. How do idle timeout and absolute timeout differ?**  
Idle timeout is based on periods without qualifying activity; absolute timeout caps the total age of a session even if requests continue.

**8. Does logout need to revoke the session on the server?**  
Yes. Clearing only the cookie in the browser does not invalidate a copied cookie.

**9. Does logging out of an application end the IdP SSO session?**  
Not by default. RPs and the IdP typically maintain separate sessions; federated logout is required to terminate a broader scope.

**10. What if an old tab still displays data after logout?**  
Rendered content may remain in memory or cache. The server must still reject new requests using the revoked session, and the application should handle page restores to avoid data exposure.

**Key takeaway:** A browser session maintains access state after a single authentication event, typically via a cookie containing a random identifier. Protect cookies, rotate sessions on trust changes, enforce idle/absolute timeouts, defend against CSRF and XSS, manage multiple tabs/SSO, and revoke server-side on logout or loss of account access. A cookie remaining in the browser does not mean the session is valid; server state and authorization policy determine whether a request is accepted.
