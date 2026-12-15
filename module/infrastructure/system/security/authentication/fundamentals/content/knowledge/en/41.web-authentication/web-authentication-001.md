# Web login

> **Chapter:** Web Authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Designing a secure web login flow from the moment a user opens the page, submits credentials, authenticates, and establishes a session through logout or account recovery.

## 1. What is web login?

**Web login** is the process by which a web application verifies a user's identity and establishes an authenticated state so that subsequent requests are processed under that user's permissions. The process typically begins in the browser, passes through the frontend and backend, may integrate an identity provider (IdP), MFA, or passkeys, and then creates a session or token for subsequent access.

For example, an employee opens an internal management portal, enters their username and password, completes MFA, and is redirected to their workspace page. The browser receives a session cookie. Subsequent requests send this cookie; the server looks up the session, identifies the principal, and checks permissions on each resource.

A screen with two username/password fields is not a complete login design. The system must also protect credentials in transit and at rest, verify the proper origin, prevent request forgery, defend against password guessing, manage sessions, and handle MFA, logout, and recovery. If any single link is weak, an attacker can compromise the account even if passwords are well hashed.

### Learning outcomes

After this lesson, learners can:

- Describe the steps of web login and the trust boundaries between the browser, frontend, backend, and IdP.
- Distinguish authentication using passwords, passkeys, and OIDC federated login.
- Choose a session cookie or token model appropriate for the web architecture.
- Protect sessions using cookie attributes, rotation, timeouts, and revocation.
- Prevent CSRF, login CSRF, session fixation, open redirects, and credential leakage.
- Design MFA, rate limiting, login notifications, and recovery.
- Test login, logout flows, and common security vulnerabilities.

## 2. Components in a login flow

A web application may consist of:

| Component | Role |
|---|---|
| Browser | Renders the form, runs the frontend, and stores cookies according to policy |
| Login page | Collects username, password, or initiates passkey/federation |
| Web frontend | Sends requests and displays results; should not hold shared secrets |
| Backend/authentication service | Verifies credentials, MFA, risk, and account status |
| Identity provider (IdP) | Authenticates users and issues federated login results |
| Session store | Stores server-side session state when using session cookies |
| Authorization layer | Decides whether a principal is allowed to perform an action on a resource |
| Audit/monitoring | Records login events, errors, and security changes without exposing secrets |

Not every application has a separate frontend and backend. A server-rendered application may handle forms and sessions in the same backend; an SPA may use a backend-for-frontend (BFF); an application may redirect to an IdP via OpenID Connect. Regardless of architecture, the browser and all intermediate components must be treated as security boundaries requiring control.

## 3. Basic password-based login flow

Common flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant W as Web application
    participant A as Authentication service
    participant S as Session store
    U->>B: Open login page over HTTPS
    B->>W: GET /login
    W-->>B: Form + CSRF token
    U->>B: Enter username/password
    B->>W: POST /login + form + CSRF token
    W->>A: Check credentials and policy
    A->>A: Verify password hash / MFA / risk
    A->>S: Create new session ID
    S-->>A: Session active
    A-->>W: Principal + session
    W-->>B: Set-Cookie session; safe redirect
    B->>W: Subsequent request + session cookie
    W->>S: Look up session and check status
    S-->>W: Principal and session context
    W-->>B: Protected page
~~~

Key steps:

1. The browser accesses the login page over HTTPS and receives the form.
2. The server generates a CSRF token or equivalent protection for the login action.
3. The user submits credentials via POST over HTTPS.
4. The server normalizes the identifier per policy, looks up the account, and verifies the password hash.
5. If the account requires MFA or step-up, the server completes the challenge before creating a full session.
6. After successful authentication, the server generates a new session ID, binds it to the principal, and issues a protected cookie.
7. Subsequent requests have their session verified prior to authorization.
8. The server logs an audit event and sends notifications according to policy.

Do not create an authenticated session merely because the user loaded the login page or entered a username. Any pre-authentication session, if present, must be upgraded by replacing the session ID after successful authentication.

## 4. Login page and credential form

The login page is a critical attack surface because it receives sensitive data and is generally trusted by users.

### Secure form

- Use HTTPS for the entire page and all requests containing credentials.
- Use POST for submitting passwords; never place passwords in the URL or query string.
- Use a CSRF token for state-changing actions and evaluate login CSRF separately.
- Use appropriate inputs such as `autocomplete="username"` and `autocomplete="current-password"` to support password managers.
- Do not block pasting or invent custom rules that break password managers.
- Do not log passwords, OTPs, or recovery codes to logs, analytics, or error reporting.
- Avoid loading unnecessary third-party scripts on the login page.
- Use Content Security Policy (CSP), output encoding, and dependency hygiene to reduce XSS risk.
- Display user-friendly errors without revealing whether an account exists.

Illustrative form example:

~~~html
<form method="post" action="/login">
  <input type="hidden" name="csrf_token" value="SERVER_GENERATED_TOKEN">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username" required>
  <label for="password">Password</label>
  <input id="password" name="password"
         type="password" autocomplete="current-password" required>
  <button type="submit">Sign in</button>
</form>
~~~

This is only the UI structure. The backend must still verify the CSRF token, credentials, account status, rate limits, and session policy. Never use hidden fields to trust a role, user ID, or tenant sent by the browser.

### Error messages

Avoid overly distinct responses such as "email does not exist" versus "wrong password." A generic message can be used: "Invalid login credentials or you cannot sign in at this time." Detailed support information can be displayed after the user proves control of the account.

Do not make responses so vague that users do not know how to recover their accounts. Balance anti-account-enumeration with usability: provide general recovery guidance, official help links, and appropriate security notifications.

## 5. Protecting passwords on the server side

Passwords must be transmitted over TLS and stored as password verifiers using a dedicated password hashing scheme. Do not store passwords with reversible encryption and do not use a fast general-purpose hash like plain SHA-256 for password storage.

### Storing passwords

- Use Argon2id or a password hashing scheme recommended by current platform/standards guidance; bcrypt or PBKDF2 may be needed for legacy/compatible systems with appropriate parameters.
- Each password must have its own unique random salt.
- Choose memory/time/cost parameters suited to server capacity and review them periodically.
- A pepper protected separately in a secret manager/HSM may be used if supported by the architecture.
- Do not log passwords, sensitive request bodies, or verifiers.
- Check new passwords against a blocklist of common/breached passwords.

### Verification

The server retrieves the verifier from the account record and calls a secure verify function. Do not write naive string comparisons for hashes if the library provides a constant-time verify function. If the account does not exist, an equivalent-timing code path can be executed at an appropriate level to reduce account enumeration.

### Password policy

Prefer sufficiently long, unique passwords, allowing password managers and pasting. Do not force mechanical character substitutions or arbitrary periodic password changes when there is no evidence of compromise or specific policy requirement. When a password is compromised, rotate the password and evaluate related sessions, refresh tokens, MFA, and recovery methods.

## 6. Session cookies after login

In server-side web applications, a common model is for the server to create a session record while the browser holds a random session identifier in a cookie. A cookie is a bearer credential: anyone who obtains a valid value can attempt to use the session.

Example:

~~~http
Set-Cookie: __Host-session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Attributes:

- **Secure:** the browser sends the cookie only over HTTPS.
- **HttpOnly:** JavaScript cannot read the cookie directly.
- **SameSite:** restricts certain cross-site requests; Lax/Strict/None must be chosen according to actual flows.
- **Path=/:** the cookie applies to the entire host.
- **__Host- prefix:** requires Secure, Path=/, and no Domain attribute, helping scope the cookie to the creating host.
- **Omit Domain:** reduces the risk of the cookie being shared with other subdomains.

Do not rely on browser-side cookie expiry in place of server-side session checks. The server must check status, idle timeout, absolute timeout, and revocation.

### Session ID

- Generate using a CSPRNG with sufficient entropy, containing no user ID or predictable data.
- Do not accept or pass session IDs in the URL.
- Do not store the session ID in localStorage if a server-side cookie model meets requirements.
- Do not log cookie/session ID values.
- Issue the cookie only over HTTPS responses.

## 7. Session fixation and rotation

Session fixation occurs when an attacker causes a victim to use a session identifier that the attacker already knows or controls. If the application keeps that same session ID after login, the attacker can use the same ID to hijack the authenticated session.

### Defenses

1. Generate a new session ID after successful authentication.
2. Rotate again upon privilege elevation or completing a critical step-up.
3. Invalidate the old session ID on the server.
4. Do not accept a client-supplied session ID as an authenticated session.
5. Do not put session IDs in URLs, referrers, or logs.
6. Verify that framework session middleware rotates at the right times.

Changing only the cookie in the browser without invalidating the old session on the server is insufficient. Conversely, deleting the old session before creating the new one may cause lockouts if the update flow fails; handle rotation atomically and test it thoroughly.

## 8. Idle timeout, absolute timeout, and concurrent sessions

Sessions need lifetimes aligned with risk level and user experience.

- **Idle timeout:** expires after a period without qualifying activity.
- **Absolute timeout:** limits total lifetime, even if the session remains active.
- **Reauthentication:** requires fresh authentication before sensitive actions or after a set duration.
- **Concurrent session policy:** decides whether multiple simultaneous devices/sessions are allowed and how users manage them.

Do not extend the idle timeout merely because of a background request, polling, or an idle open tab if doing so keeps the session alive indefinitely. Sensitive actions such as changing a recovery email, adding a passkey, viewing sensitive data, or administrative operations may require step-up authentication.

### Session revocation

The server should support:

- Logging out a single session.
- Logging out all sessions for an account.
- Revoking sessions after a password change due to compromise or recovery.
- Revoking when an admin locks or offboards an account.
- Revoking upon detecting session theft or high risk.
- Viewing the list of active sessions/devices and allowing users to revoke unrecognized devices.

If sessions are stored server-side, revocation can take effect immediately when every request checks current state. If using self-contained tokens, account for caching, expiry, denylists, or introspection.

## 9. CSRF and login CSRF

Cross-Site Request Forgery (CSRF) exploits the browser's automatic inclusion of cookies on requests to websites where the user is logged in. An attacker can cause the browser to send a state-changing request unintentionally on the user's behalf.

### CSRF defenses

- Use a CSRF token bound to the session/form for state-changing requests.
- Validate Origin or Referer per an appropriate policy.
- Configure SameSite cookies as an additional defense layer.
- Do not use GET for state-changing actions.
- Do not treat CORS as a substitute for CSRF tokens.
- Require reauthentication/step-up for sensitive actions.

### Login CSRF

Login CSRF occurs when an attacker causes the victim's browser to log in to an account controlled by the attacker. The victim may then upload data, save information, or perform actions that the attacker can later access inside that account.

Defenses:

- Protect the POST login endpoint with a CSRF token or an appropriate anti-login-CSRF mechanism.
- Bind the login flow to browser/session state created when rendering the login page.
- For OIDC, verify `state` and `nonce` per the protocol.
- After login, clearly display the currently signed-in account, especially on shared browsers.
- Avoid auto-logging users in via account credentials embedded in untrusted links.

SameSite cookies are helpful, but should not be the sole defense, especially when the application has cross-site flows, subdomains, or federated callbacks.

## 10. XSS, cookie theft, and browser protection

HttpOnly prevents JavaScript from reading cookies directly, but it does not make an application immune to XSS. Malicious scripts running in the same origin can still send requests using the user's cookies and read any data the browser allows.

Controls:

- Context-aware output encoding and safe templating.
- CSP with nonces/hashes and strict policies.
- Restrict third-party scripts on login and sensitive pages.
- Control dependencies, tag managers, and the script supply chain.
- Never render untrusted HTML directly.
- Use CSRF protection for state-changing requests.
- Protect endpoints and browser extensions under endpoint policy.

### Keep credentials out of telemetry

Never record cookies, Authorization headers, passwords, OTPs, recovery codes, or tokens in console logs, analytics, traces, crash reports, or error monitoring. Configure redaction at the frontend, gateway, backend, and observability providers.

## 11. MFA and step-up in web login

MFA adds one or more verification factors beyond a password. After a valid password, the system may require:

- TOTP from an authenticator app.
- Push approval with context/number matching.
- A security key or passkey.
- An organization-managed certificate or factor.
- A recovery code inside a controlled recovery flow.

### Do not create a full session too early

If the password is correct but MFA is not yet completed, the system should only create a limited challenge state. That challenge state must not be able to access protected resources or perform sensitive actions. Once MFA succeeds, the server creates/rotates the full session and records the authentication context.

### Step-up authentication

Already signed-in users may need stronger authentication for:

- Changing a password, recovery email, or recovery phone number.
- Adding/removing a passkey, authenticator, or API credential.
- Viewing or exporting sensitive data.
- High-value transactions or administrative actions.
- Modifying permissions and inviting new users.

Step-up must be bound to the specific action and current session. Do not accept an old or unrelated MFA challenge to authorize a new action.

## 12. Passkeys in web login

Passkeys use WebAuthn/FIDO to authenticate with public-key credentials. The browser and authenticator produce a signature over a server-issued challenge bound to the RP ID/origin. The private key is never sent to the website.

### High-level flow

1. The browser asks the server to generate a random challenge.
2. The server returns the challenge and appropriate WebAuthn request options.
3. The browser invokes the WebAuthn API and the authenticator verifies user presence/verification as configured.
4. The authenticator signs the challenge and context.
5. The browser sends the assertion to the server.
6. The server verifies the challenge, origin, RP ID hash, signature, credential ID, and state.
7. The server creates/rotates a new session upon successful authentication.

### Benefits and limitations

- Passkeys are more phishing-resistant than passwords because credentials are bound to the RP ID/origin.
- They reduce credential stuffing because reusable passwords are not used.
- Ecosystem passkey syncing or hardware security keys can be supported.
- Lost devices, deleted credentials, synced passkeys, and recovery must still be managed.
- Passkeys do not prevent malware from compromising a device, post-login session theft, or recovery abuse.

Do not build custom WebAuthn protocol logic. Use vetted libraries and platform guidance; thoroughly check challenge, origin, RP ID, user verification, and credential ownership.

## 13. Federated login with OpenID Connect

A web app can redirect users to an Identity Provider to sign in instead of collecting passwords directly. OpenID Connect (OIDC) adds an identity authentication layer on top of OAuth 2.0.

### Authorization Code Flow with PKCE

For web apps, a common flow is:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant R as Relying Party / Web App
    participant I as OpenID Provider
    B->>R: GET protected page
    R-->>B: Redirect to OP + state + nonce + PKCE challenge
    B->>I: Authorization request
    I->>B: Login / MFA / consent
    I-->>B: Redirect to callback + authorization code + state
    B->>R: Callback
    R->>R: Verify state
    R->>I: Exchange code + PKCE verifier over back channel
    I-->>R: ID token + access token (as requested)
    R->>R: Verify ID token, nonce, issuer, audience, signature
    R-->>B: Create new session cookie
~~~

Key checks:

- Use Authorization Code Flow and PKCE according to the appropriate profile.
- Generate and verify `state` to prevent callback CSRF.
- Generate and verify `nonce` in the ID token.
- Allow only exact registered redirect URIs.
- Verify signature, issuer, audience, expiration, and required claims.
- Exchange the authorization code over the back channel using the PKCE verifier.
- Do not use an ID token in place of an access token to call APIs.
- Do not pass tokens in URLs outside protocol-allowed codes/response modes.

### After callback

The web app creates a new internal session rather than reusing the raw authorization code or ID token as a session ID. Bind subjects by issuer and stable subject identifier; do not automatically merge accounts based solely on email.

## 14. Post-login redirects and open redirects

Applications commonly redirect users back to the page they intended to open before login. If the return URL parameter is not validated, an attacker can abuse the legitimate website to redirect victims to a phishing site.

Dangerous example:

~~~text
/login?returnUrl=https://attacker.example/phishing
~~~

Controls:

- Allow only internal relative paths or an explicit origin allowlist.
- Canonicalize/normalize URLs before checking.
- Reject unknown schemes, protocol-relative URLs, and disallowed hosts.
- Do not trust a client-supplied return URL just because it is encoded.
- For OIDC, redirect URIs must match exact registered values.
- After login, consider using route IDs or server-side state instead of arbitrary URLs.

## 15. Rate limiting, brute force, and account enumeration

Login endpoints are frequent targets for credential stuffing, password spraying, brute force, and bot abuse.

### Controls

- Rate limit across multiple signals: account identifier, IP/network, device/session, ASN, or risk signals.
- Use progressive delays and additional challenges as risk rises.
- Detect password spraying across multiple accounts.
- Use breached-password detection and MFA.
- Do not rely solely on IP because NAT/VPN can place many users behind a shared source.
- Avoid permanent account lockouts solely due to repeated failed attempts; attackers can abuse lockouts for denial of service.
- Rate limit MFA/recovery attempts separately from password login.
- Monitor for credential stuffing and anomalous automation.

### Preventing account enumeration

For nonexistent accounts, wrong passwords, or restricted states, public responses should be relatively consistent in content and timing. Do not reveal whether an email is registered through noticeably different messages.

However, once a user is authenticated or provides appropriate recovery proof, more detailed guidance can be provided to assist them. Do not completely sacrifice recoverability just to keep messages generic.

## 16. Logout and session revocation

Logout must render the session unacceptable on the server. Deleting only the cookie in the browser is insufficient if the session record remains active.

### Logout flow

1. The browser sends a POST logout request with CSRF protection.
2. The server identifies the current session.
3. The server invalidates the session record and associated tokens per policy.
4. The server sends `Set-Cookie` to clear the cookie with the same name/path/domain attributes.
5. The browser navigates to a public or login page.
6. The server records an audit event without session secrets.

Logout should be a POST or protected state-changing action; do not use a GET link that an external page could trigger automatically.

### Logout at the IdP and RP

Logging out of a web app (Relying Party) does not necessarily log out of the Identity Provider. Conversely, logging out of the IdP does not automatically end sessions in every federated application. If single logout is required, implement it per protocol and check session status at each RP.

## 17. Password reset and account recovery from the login page

The "Forgot password" link is part of the authentication boundary. Attackers can abuse recovery to take over accounts or enumerate identities.

### Secure recovery

- Do not disclose whether an account exists in public responses.
- Send instructions to a previously verified channel.
- Recovery tokens should be random, single-use, short-lived, and stored as verifiers where appropriate.
- Tokens must only grant specific reset capability, never automatically establish a full session.
- After reset, invalidate used tokens and handle existing sessions per policy.
- Send notifications for recovery requests and credential changes.
- Require additional verification when changing recovery methods or enrolling new MFA.
- Never send passwords, OTPs, seeds, or recovery codes in email.

If a user just reset their password, the system may require logging in again and completing MFA. Do not automatically log users in using a recovery link containing a long-lived bearer token.

## 18. Protecting the login page and application configuration

Additional defensive layers:

- Site-wide HTTPS and HSTS once properly ready for deployment.
- Secure, HttpOnly, SameSite cookies with appropriate scope.
- CSP, output encoding, and dependency protections.
- `Cache-Control: no-store` for sensitive responses where appropriate.
- Prevent clickjacking on the login page using an appropriate frame policy.
- Limit third-party scripts and analytics on credential flows.
- Never expose debug mode or stack traces with authentication details.
- Configure reverse proxies not to log Authorization/Cookie headers.
- Synchronize clocks for accurate token/challenge checks.
- Separate privileges across the authentication service, session store, and application backend.

Do not use User-Agent, IP, geolocation, or browser fingerprints as the sole proof of authentication. They can serve as risk signals, but they can be inaccurate, spoofed, or privacy-invasive.

## 19. Practical scenario: designing login for an employee portal

**Context:** A company has an employee web portal. Users sign in with the corporate IdP; some internal apps still support password login during a transition period. The portal must protect HR data and administrative actions.

### Recommended design

1. Prefer OIDC Authorization Code Flow with PKCE and the corporate IdP.
2. Verify issuer, audience, signature, `state`, `nonce`, and redirect URI.
3. Issue host-only, Secure, HttpOnly, appropriately scoped SameSite session cookies.
4. Rotate the session ID after login and step-up.
5. Require phishing-resistant MFA for admins and sensitive actions.
6. Enforce authorization by role, tenant, and resource on the backend.
7. Apply idle/absolute timeouts based on data classification.
8. Provide a session list and a button to revoke unrecognized devices.
9. Logout invalidates the RP session; handle IdP logout based on SSO requirements.
10. Recovery sends notifications to a verified channel and revokes related sessions.

### What if the IdP is unavailable?

Do not automatically bypass authentication or use a shared fallback admin account. Use a separately managed break-glass procedure with individual credentials, short lifetimes, approvals, and auditing. If no valid mechanism exists, deny protected actions until authentication is operational.

### What if an employee loses their MFA device?

Follow recovery at the defined assurance level, verify via a verified channel, revoke the old authenticator and suspicious sessions, enroll the new factor, and send notifications. The helpdesk must never reset MFA based solely on easily guessed details or unverified phone calls.

## 20. Testing web login

Test in an authorized environment using test accounts and synthetic credentials:

| Test case | Expected result |
|---|---|
| Login with valid credentials | New session created with the right principal |
| Wrong password or nonexistent account | Public response does not facilitate enumeration |
| Login POST missing/wrong CSRF token | Rejected |
| Login CSRF from another site | Cannot log browser into attacker's account |
| Pre-login session ID reused | Rotated and old session invalidated |
| Cookie missing Secure/HttpOnly or wrong scope | Configuration tests detect issue |
| Session idle timeout elapsed | Request requires re-login |
| Session exceeds absolute timeout | Expires despite background requests |
| Logout | Server-side session invalidated |
| Logout via GET or CSRF | Cannot arbitrarily log out user via cross-site request |
| Cookie deleted in browser while session exists | Server policy and session expiry still govern state |
| Expired token or wrong audience | Rejected |
| OIDC state mismatch | Callback rejected |
| OIDC nonce mismatch | ID token rejected |
| Redirect URI mismatch | IdP rejects or callback does not process |
| Return URL pointing to external domain | Blocked |
| Incomplete MFA | Only limited challenge session exists, no full access |
| Unsolicited MFA push | Not approved; reporting mechanism available |
| Passkey assertion with wrong origin/challenge | Rejected |
| Used/expired password reset token | Cannot be reused |
| Repeated recovery requests | Rate limited and notifications controlled |
| Brute force/password spraying | Detected, delayed/challenged, and account protected |
| XSS on login page | CSP/output encoding and script controls reduce impact |
| Token/cookie appears in logs | Redaction prevents secret leakage |
| IdP/session store unavailable | Protected actions do not fail-open |

### Operational metrics

- Login success/failure rates by safe reason code.
- MFA challenge and step-up rates.
- Number of revoked sessions and time-to-effect for revocation.
- Rate of logins hit by rate limits or automation detection.
- Detections of login CSRF, session fixation, and open redirects.
- Time from reported credential compromise to session revocation.
- Recovery completion rate and unrecognized recovery reports.
- Secrets detected in logs, traces, or analytics.

## 21. Web login design checklist

- [ ] All pages and requests handling credentials run over HTTPS.
- [ ] Forms use POST, CSRF protection, and support password managers.
- [ ] Passwords are hashed with a dedicated password hashing scheme.
- [ ] Login responses limit account enumeration and offer recovery guidance.
- [ ] Rate limiting protects against brute force, stuffing, and password spraying.
- [ ] MFA/passkeys are integrated per policy; incomplete challenges grant no full access.
- [ ] Session IDs are random and rotated after login/step-up.
- [ ] Cookies have Secure, HttpOnly, SameSite, and appropriate scope.
- [ ] Idle timeout, absolute timeout, and reauthentication for sensitive actions are enforced.
- [ ] Logout invalidates server-side sessions and has CSRF protection.
- [ ] Protections exist against CSRF, login CSRF, XSS, clickjacking, and open redirects.
- [ ] OIDC uses the appropriate flow, PKCE, state, nonce, and exact redirect URIs.
- [ ] ID tokens are not used in place of access tokens.
- [ ] Credentials/tokens are not stored in URLs, localStorage, or logs unless explicitly evaluated.
- [ ] Recovery uses verified channels, single-use tokens, and notifications.
- [ ] Users can view/revoke active sessions and devices.
- [ ] Authorization is checked on the backend per action/resource/tenant.
- [ ] Auditing and monitoring exist without logging secrets.
- [ ] Login, MFA, callbacks, timeouts, logout, recovery, and failure modes are tested.

## Key takeaways

Web login is an end-to-end process: collecting credentials securely, verifying identity, completing MFA/passkeys or OIDC, creating a new session, protecting cookies, and checking authorization on every request. Rotate session IDs after login, use Secure/HttpOnly/SameSite cookies, defend against CSRF and login CSRF, control redirects, enforce rate limits, and keep secrets out of URLs and logs.

Logout and recovery must invalidate server-side state, send notifications through verified channels, and support session/credential revocation. A login screen is only secure when the entire lifecycle from browser to backend, IdP, and session store is designed and tested as a single trust boundary.
