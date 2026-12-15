# Session hijacking — Hijacking authenticated sessions

## 1. What is session hijacking?

**Session hijacking** is when an attacker obtains or makes unauthorized use of information representing an authenticated session, thereby sending requests under the legitimate user's identity. In many web applications, this information is a **session ID** stored in a cookie. In token-based architectures, it may be an access token, refresh token, or another session credential.

Example: an employee logs into an internal portal using a password and MFA. The server creates a session and sends a `sid` cookie to the browser. If an attacker copies that valid cookie from a malware-infected device, they can send it to the server and be treated as using the employee's session. The attacker may not need to know the password or MFA code.

This topic belongs to the **Threat model** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Studying credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery must also cover the **post-login** phase. Strong authentication helps establish a more trustworthy session; session protection preserves that trust throughout usage.

Distinguish three concepts:

| Concept | What is attacked? | Example |
| --- | --- | --- |
| **Credential theft** | Initial login proof. | Stealing a password or TOTP secret. |
| **Session hijacking** | State/credential representing an authenticated session. | Copying a session ID cookie or bearer access token. |
| **Session fixation** | Forcing the victim to log in using a session ID the attacker already knows. | Attacker pre-sets a session ID; victim logs in without the server rotating the ID. |

Session fixation can lead to session hijacking, but the attack mechanism differs from stealing an existing session. Both must be considered when designing the session lifecycle.

**Security invariant:** only the party legitimately controlling a session may use that session; session IDs/tokens must be unpredictable, protected in transit and at rest, time-limited, revocable, and represent only the exact granted permission scope.

## 2. Why is session hijacking dangerous?

A session is typically a **bearer credential**: whichever party holds the valid value can use it, unless the system adds proof-of-possession for a key or another binding mechanism. Consequently, stealing a session can bypass protections on the login screen:

- An attacker can use a session that already passed MFA without re-entering OTPs.
- Long passwords, phishing-resistant passkeys, or IdP verification flows cannot save a stolen session if the app fails to protect tokens/cookies.
- A privileged session can permit viewing data, changing credentials, creating API keys, adding devices, or executing transactions.
- If a refresh token is exposed, the attacker can sustain access after short-lived access tokens expire, depending on rotation and revocation mechanisms.
- Logging out by merely deleting the browser cookie may not invalidate a previously copied cookie if the server still accepts the session.

**Authentication and session are two distinct stages.** Authentication verifies proof at a point in time; the session maintains state afterward. Both require separate policies and must be linked via verified server-side decisions.

## 3. Assets, adversaries, and trust boundaries

### Assets to protect

- Session IDs, access tokens, refresh tokens, auth cookies, and key material used to prove token possession.
- User accounts, personal info, corporate records, transactions, and sensitive APIs.
- Identity management actions: changing passwords, adding/removing passkeys, toggling MFA, changing emails, linking IdPs, and recovering accounts.
- Server-side session state: owner, tenant, expiration, authentication assurance level, revocation state, and associated privileges.

### Adversaries and capabilities

Attackers can:

1. Eavesdrop on unprotected networks or exploit misconfigured TLS.
2. Exploit XSS, malware, malicious extensions, or compromised devices to read or use session information.
3. Lure users to fake pages or send links that cause the browser to issue unintended requests.
4. Guess, reuse, pre-assign, or replay session IDs/tokens due to weak generation or improper management.
5. Read tokens from URLs, logs, analytics, crash reports, backups, or unsuitable client storage.
6. Abuse sessions expired on the client yet unrevoked on the server, or tokens copied before the user logged out.

Do not assume an attacker always controls the entire device. Threat models must distinguish the ability to **read cookies**, **make same-origin requests**, **read local storage**, **eavesdrop on the network**, and **control the device**, because each capability demands different countermeasures.

### Trust boundary diagram

~~~mermaid
flowchart LR
    U["User"]
    B["Browser / app<br/>client environment"]
    N["Network channel<br/>TLS"]
    W["Web/API server<br/>verifies session"]
    D[("Session store<br/>state and revocation")]
    R["Resources / APIs<br/>checks permissions"]
    X["Attacker<br/>network, XSS, malware,<br/>token leak"]
    U --> B
    B -->|"Cookie / token"| N
    N --> W
    W <--> D
    W -->|"Only after verification"| R
    X -.->|"Steal / use session"| B
    X -.->|"Eavesdrop if weak channel"| N
    X -.->|"Exploit application"| W
~~~

The server decides whether a session is valid and authorized to access resources. Clients may store cookies/tokens, but must never self-declare `authenticated=true`, switch session owners, or grant roles. Every resource request must be checked server-side.

## 4. Common paths to session hijacking

| Path | How it happens | Impact | Primary controls |
| --- | --- | --- | --- |
| **Network eavesdropping (sidejacking)** | Cookies/tokens travel over HTTP or weak TLS, allowing transit observation. | Attacker copies bearer credentials. | Full HTTPS, HSTS, secure TLS configs, no mixed content. |
| **XSS** | Malicious script runs in the app's origin, reading client-accessible data or making requests as the user. | Steals tokens from storage or acts within the active session. | Output encoding, input handling, CSP, reduce third-party scripts, HttpOnly cookies. |
| **Malware/malicious extensions** | Software on the device reads cookies, browser profiles, memory, or controls requests. | Can steal and use valid sessions. | Endpoint protection, shorten lifetimes, revoke sessions, re-auth for sensitive actions. |
| **Session fixation** | Victim is forced to use a session ID the attacker already knows. | Attacker uses that ID after the victim logs in. | Generate new ID upon login/privilege elevation; reject arbitrary client-chosen session IDs. |
| **Weak/predictable session IDs** | Short, sequential IDs or ones generated by an insecure PRNG. | Guessing other users' sessions. | CSPRNG, sufficient entropy, no inferable identity data embedded. |
| **Token leakage** | Tokens appear in URLs, logs, Referer, analytics, crash reports, or repos. | Anyone receiving the token can use it. | Keep tokens out of URLs, filter logs, protect secrets, restrict referrers and telemetry. |
| **CSRF** | Browser automatically attaches cookies to the target site when the user opens an attacker-controlled page. | Executes actions under the victim's session even without knowing the cookie. | CSRF tokens, proper SameSite, Origin/Referer checks, and intent verification. |
| **Refresh token theft** | Refresh token is stolen from storage or device. | Attacker exchanges tokens to maintain access. | Rotation, reuse detection, token family revocation, secure storage. |
| **Logout without revocation** | Server keeps accepting an ID cleared from the browser. | Copied sessions keep working. | Server-side revocation or appropriate blocklist/session state. |

**CSRF and session hijacking are not synonymous.** In CSRF, the attacker usually does not need to know the cookie value: the victim's browser automatically sends cookies per browser rules. CSRF abuses an existing session to perform actions; hijacking in the narrow sense is capturing the ability to use the session. Both risks can coexist and require distinct controls.

## 5. Session fixation and secure session IDs

A session ID is a random identifier the server uses to look up session state. It must be generated by a **cryptographically secure random number generator (CSPRNG)**, have sufficient entropy, and contain no guessable data like user ID, timestamp, sequence number, or email.

For instance, a secure session ID must look like a meaningless random value; never construct it by concatenating `userId + currentTime` or hashing predictable inputs.

### Basic session lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Credential verified
    Authenticated --> Rotated: Login / privilege elevation
    Rotated --> Active: New session ID issued
    Active --> Reauthenticated: Re-authentication
    Reauthenticated --> Active: Extended per policy
    Active --> Expired: Idle/absolute TTL reached
    Active --> Revoked: Logout / incident / admin revocation
    Expired --> [*]
    Revoked --> [*]
~~~

Key rules:

- Issue a new session ID after successful login; never keep a pre-login anonymous ID as the authenticated ID.
- Rotate IDs on privilege changes or after sensitive events per policy to reduce session fixation risk.
- Invalidate or mark the old ID invalid server-side; swapping the client cookie alone is insufficient.
- Do not let clients supply arbitrary session IDs or reuse revoked IDs.
- On logout, revoke the session server-side and clear the client cookie; do both.

Session IDs must be treated as **bearer secrets**. Never write raw values to logs, place them in URLs, or display them in support UIs. If tracing is needed, use an internal reference code incapable of authenticating.

## 6. Protecting web session cookies

For cookie-based web apps, a common configuration:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Significance of attributes:

| Attribute | Effect | Notes |
| --- | --- | --- |
| **Secure** | Only sends cookie over HTTPS. | TLS must cover all auth flows and protected resources. |
| **HttpOnly** | Blocks ordinary JavaScript from reading the cookie via `document.cookie`. | Reduces XSS cookie value theft; XSS can still send same-origin requests and act within the session. |
| **SameSite=Lax/Strict/None** | Controls when cookies are sent in cross-site contexts. | `None` requires `Secure`; choose based on actual SSO flows and integrations. SameSite does not replace all CSRF protection. |
| **Path=/** | Cookie applies across the entire app path. | Do not rely on Path as a strong security boundary. |
| **__Host- prefix** | Supporting browsers enforce Secure, Path=/, and no Domain attribute. | Mitigates certain subdomain cookie-injection attacks; check compatibility and setup. |

Avoid scoping session cookies to an overly broad domain unnecessarily. Weak subdomains can expand the attack surface if cookies are shared domain-wide. For cross-site OIDC/SAML redirects, check SameSite compatibility and configure temporary cookies appropriately; never disable global protections just to make one callback work.

### Cookies and CSRF

Browsers attach cookies automatically to matching requests. Thus, state-changing endpoints like changing email, transferring funds, adding passkeys, or removing MFA need CSRF protection in cookie-based architectures:

- Use server-verified CSRF tokens bound to the session/transaction.
- Check Origin (and Referer where appropriate) against a trusted allowlist.
- Use appropriate SameSite as a defense-in-depth layer.
- Avoid GET for state-changing actions; do not rely on hidden UI buttons.
- Require re-authentication/step-up for sensitive actions.

**HttpOnly does not prevent CSRF.** It restricts JavaScript from reading cookie values, while browsers still attach cookies automatically per cookie rules. **SameSite also does not solve XSS**: scripts running in the same origin can still act within the session.

## 7. XSS, browser tokens, and mobile apps

### 7.1. XSS and token storage

If an app stores access or refresh tokens in `localStorage`, any script executing in that origin can read them. XSS caused by output encoding flaws, third-party dependencies, or injected scripts can steal and exfiltrate tokens.

Core principles:

- Avoid storing long-lived bearer tokens in `localStorage` or `sessionStorage` when a safer architecture exists.
- For web apps with a backend, the **Backend for Frontend (BFF)** pattern keeps tokens server-side and issues only protected session cookies to the browser.
- Even with HttpOnly cookies, still prevent XSS because malicious scripts can perform actions within the session and read data the page can access.
- Apply context-aware output encoding, input validation, Content Security Policy (CSP), minimize inline scripts, and govern third-party scripts/libraries.
- Keep tokens out of query strings, unsafely handled fragments, logs, analytics, redirect URLs, or error messages.
- Set an appropriate Referrer-Policy and avoid pages with tokens in URLs linking out to third parties.

No single storage choice fits every application. Evaluate SPA/BFF architecture, CSRF defenses, SSO requirements, backend deployment, and data sensitivity.

### 7.2. Mobile apps

Mobile apps should store credentials/tokens in platform secure storage such as **Keychain** or **Android Keystore** per device capabilities, never plaintext in files, logs, or unprotected shared preferences. Account for backups/restores, root/jailbreak, debug screens, clipboards, deep links, and push notifications.

Using secure storage does not eliminate all risks: malware can control an unlocked device, tokens can leak via logs, or apps can mishandle deep links. TTLs, rotation, revocation, and server-side authorization checks are still required.

## 8. Protecting access tokens and refresh tokens

Access tokens and refresh tokens carry different sensitivity levels:

| Type | Purpose | If stolen |
| --- | --- | --- |
| **Access token** | Call APIs within granted scope and lifetime. | Attacker can call APIs as permitted by the bearer token. |
| **Refresh token** | Obtain new access tokens. | Can maintain longer-term access or mint fresh token chains. |
| **OIDC ID token** | Contains authentication claims for the RP. | Can be abused if mishandled by RP; should not replace access tokens for API calls. |
| **Session cookie** | Represents an application session. | Can allow direct session usage if accepted by the server. |

Common countermeasures:

1. Limit access token lifetimes per risk and requirements; do not treat short TTLs as sufficient if tokens can be refreshed indefinitely.
2. Protect refresh tokens more strictly than access tokens, scope client/audience/scope tightly, and store appropriately.
3. Use **refresh token rotation**: on each successful refresh, invalidate the old token and issue a new one.
4. Detect **reuse** of previously rotated tokens; revoke the entire token family or related session per policy.
5. Maintain revocation endpoints/mechanisms and incident response workflows; do not merely delete tokens from the client.
6. Where suitable, consider **sender-constrained tokens** such as OAuth mTLS or DPoP to bind tokens to a sender key.

### Sender-constrained tokens

Bearer tokens can be used by whoever copies them. Sender-constrained tokens add proof that the request was signed or sent by the holder of the associated key. Examples:

- **mTLS-bound access tokens:** tokens bound to a client certificate; APIs verify the TLS connection and matching certificate.
- **DPoP:** clients send a signed proof per request; servers verify the key, HTTP method/URI, timestamp, proof ID, and specification bindings.

These mechanisms lower the value of merely copying a token string, but **cannot save a compromised private key** or fully controlled device. They also do not replace checking issuer, audience, expiration, scope, and resource permissions.

## 9. Session timeouts, rotation, and revocation

A session should have at least two lifetime concepts:

- **Idle timeout:** expires after a period without valid activity.
- **Absolute timeout:** expires after a maximum total duration from creation, even with ongoing activity.

Lifetimes depend on sensitivity, device, application type, and operational needs. A public reading site and a financial admin portal do not share the same TTL.

### When should session IDs be rotated?

- After successful login.
- After privilege elevation or completing step-up authentication.
- After credential changes or sensitive operations when policy requires.
- When anomalies require transitioning to a fresh session after re-authentication.

When rotating, the server must **invalidate the old ID** and handle in-flight requests consistently. Never leave both old and new IDs alive indefinitely just to avoid client errors.

### Session revocation

The server must support revoking by:

- A specific session (log out current device).
- All sessions for an account (suspected takeover, password change, or user request).
- A token group/refresh-token family (refresh token reuse detected).
- Disabled accounts or employees leaving the organization.

With self-contained JWT access tokens, deleting cookies or client records does not invalidate the JWT before `exp` if APIs only verify signatures and expiration. Early revocation may require short TTLs, introspection, denylists, checked version/session claims, or architecture-appropriate mechanisms. Each choice carries latency, scalability, and availability trade-offs.

**Logout must take effect server-side.** Clearing browser cookies stops that device from sending the session, yet stolen copies remain usable until revoked.

## 10. Detecting and responding to signs of session hijacking

No single signal conclusively proves a session was hijacked. Combine signals:

- Unusual changes in IP/ASN or location within a short span.
- Significant changes in user agent, device, or client context.
- Two activities that cannot plausibly occur concurrently under the service model.
- Unusual data/endpoint access patterns, rate spikes, or privilege changes.
- Refresh token reuse, requests from multiple sources using the same session, or token use after logout.
- Sensitive actions immediately following an anomalous login or MFA change.

IP, location, and device fingerprints are **risk signals**, not absolute proof of identity. Users switch networks, use VPNs, roam, or use multiple devices. Hard-binding sessions to IP/user-agent risks locking out legitimate users while failing to stop attackers sharing the same network/device.

### Given credible indicators

1. Assess confidence and scope of potentially affected sessions/tokens.
2. Revoke affected sessions or token families; if scope is uncertain, consider revoking all sessions for the account.
3. Require re-login and step-up using a still-trusted credential; if original credentials are suspected exposed, rotate/revoke them too.
4. Inspect recent changes: added passkeys, email updates, MFA toggles, API key creation, IdP links, recovery changes.
5. Notify the account owner via an appropriate channel and let them view/sign out devices.
6. Preserve forensic trails without storing raw tokens/session IDs; remediate compromised devices if evidenced.

**Not every session anomaly requires a password reset.** If only a session cookie leaked while original credentials remain safe, revoking sessions and re-authenticating may suffice. If phishing/credential theft is indicated or an attacker altered auth methods, broaden response to match incident scope.

## 11. Pseudocode: server-side session verification and revocation

The example below illustrates session cookie validation logic; this is **pseudocode**, not a replacement for battle-tested session middleware/libraries.

~~~text
authorizeRequest(request):
    sessionId = readSessionCookie(request)
    if sessionId is missing:
        return unauthenticated()

    session = sessionStore.lookupBySecureHash(sessionId)
    if session is missing:
        return unauthenticated()

    if session.revoked or session.absoluteExpired or session.idleExpired:
        return unauthenticated()

    if not session.account.active:
        revokeSessionAtomically(session.id)
        return unauthenticated()

    if riskSignalsRequireStepUp(request, session):
        return stepUpRequired()

    if not permissionPolicy.allows(
        session.accountId,
        request.resource,
        request.action
    ):
        return forbidden()

    updateLastActivitySafely(session)
    return continueRequestAs(session.account)

logout(sessionId):
    sessionStore.revokeAtomically(sessionId)
    clearCookieWithSameAttributes()
    auditWithoutRawSessionId("session_revoked")
    return success()
~~~

Storing hashed session IDs server-side can reduce impact if the session store is read without authorization, depending on design and ID entropy. Lookups must use safe mechanisms with consistent TTL/state management. With high-entropy opaque random IDs, hashing does not replace database protection, yet serves as a helpful mitigation layer.

For self-contained JWTs, handling differs: APIs verify signatures, issuer, audience, expiration, and revocation/introspection status if architecture demands. You cannot assume `sessionStore.lookupBySecureHash` applies to every JWT.

## 12. Real-world scenario: cookie stolen via XSS

An employee logs into the admin portal with a passkey. The app issues a session cookie with `Secure` and `SameSite=Lax`, but omits `HttpOnly`. An XSS flaw in a reporting page lets untrusted script execute in the same origin and read `document.cookie`. The attacker exfiltrates the cookie to their server and uses it to call APIs.

### Attack chain analysis

| Step | What happens | Control points to break the chain |
| --- | --- | --- |
| 1. XSS appears | User data renders unsafely as HTML/script. | Output encoding, proper sanitizer, CSP, dependency control. |
| 2. Script executes same-origin | Browser grants the app's origin privileges to the script. | Prevent XSS; reduce third-party scripts and page privileges. |
| 3. Script reads cookie | Cookie lacks HttpOnly so JavaScript can read it. | HttpOnly blocks direct cookie value reading. |
| 4. Attacker uses cookie | Server accepts valid bearer session ID. | TTL, anomaly detection, server-side revocation, step-up for sensitive actions. |
| 5. Attacker accesses data | API only checks session without resource-level authorization. | Per-API authorization, tenant/resource scoping, audit. |

**If the cookie had HttpOnly**, step 3 could be blocked: ordinary JavaScript cannot read the cookie value. Still, XSS can send same-origin requests and read responses accessible to the page, so steps 4/5 can still occur as **session riding**. HttpOnly is a mitigation layer, not a substitute for fixing XSS.

### Mitigation design

- Patch XSS where data enters the DOM; encode per context and avoid unsafe HTML rendering APIs.
- Enable an appropriate CSP, minimize inline scripts, and restrict script sources; consider Trusted Types where supported.
- Set cookies with `Secure; HttpOnly; SameSite`; use the `__Host-` prefix if compatible.
- Use reasonable session TTLs and rapid incident revocation; do not grant sessions overly broad permissions.
- Require re-authentication for adding credentials, changing recovery channels, exporting data, or sensitive transactions.
- Monitor anomalous requests and support per-device sign-out/revocation.

**Lesson:** passkeys prevent phishing at login, but do not protect applications from XSS or post-login cookie theft. Control layers address different points across the lifecycle.

## 13. Testing the session hijacking threat model

Before release, verify these scenarios:

| Test | Expected result |
| --- | --- |
| Guess session ID or submit sequential IDs | Valid sessions are unpredictable; invalid IDs rejected. |
| Pre-set session ID before login then log in | Server issues a new ID and invalidates the old ID. |
| Send cookie over HTTP | Secure cookie is not transmitted; HTTP redirected/blocked per policy. |
| JavaScript reads HttpOnly cookie | Cannot retrieve cookie value via normal JavaScript APIs. |
| XSS script sends same-origin requests | Verify CSP/XSS defenses and confirm sensitive actions require step-up/CSRF; HttpOnly is not treated as sufficient. |
| State-changing request from untrusted origin | CSRF token/Origin/SameSite blocks request per policy. |
| Logout then replay old cookie | Server rejects revoked session. |
| Use session past idle/absolute timeout | Rejected and re-authentication required. |
| Use old refresh token after rotation | Reuse detected and token family handled per policy. |
| JWT with invalid signature, issuer, audience, or expired | API rejects; never decodes payload and trusts it. |
| Valid session accessing another tenant/resource | API rejects due to authorization. |
| Simulate legitimate IP/UA changes | No hard lockout on a single signal; composite risk evaluation. |

Testing must include **positive cases**: legitimate users switching networks, opening multiple tabs, using SSO, refreshing tokens properly, and logging out. Anti-hijacking controls that break sessions constantly can lower real-world security if users work around or disable them.

## 14. Session design review checklist

- [ ] Session IDs/tokens are generated by cryptographic randomness or secure issuance protocols, unpredictable and free of sensitive data.
- [ ] Session IDs rotate after login and appropriate privilege elevations; session fixation is mitigated.
- [ ] Web cookies use HTTPS, Secure, HttpOnly, SameSite, and appropriate Domain/Path scope.
- [ ] All flows use TLS; HSTS enabled and mixed content avoided.
- [ ] Tokens do not appear in URLs, logs, analytics, crash reports, or unsuitable client stores.
- [ ] XSS is mitigated via encoding, CSP, and script/dependency management; HttpOnly is not treated as complete XSS protection.
- [ ] Cookie-based endpoints enforce CSRF protection; sensitive actions require re-authentication/step-up.
- [ ] Idle timeouts, absolute timeouts, rotation, and server-side revocation are implemented.
- [ ] Refresh tokens are protected, with rotation/reuse detection and revocation tested.
- [ ] APIs verify sessions/tokens and issuer/audience/lifetime/signature as appropriate, then check per-resource permissions.
- [ ] Users/admins can view/revoke sessions per device and respond to suspected takeovers.
- [ ] Logs support investigation without containing raw session IDs, cookies, access tokens, refresh tokens, or secret keys.

## 15. Self-check questions

**Question 1.** A user logged in with a passkey and MFA. Why can an attacker who steals their session cookie still access the account?

**Hint:** The cookie represents the authenticated session; the server may accept the bearer credential without repeating passkey/MFA on every request.

**Question 2.** Does HttpOnly completely prevent XSS?

**Hint:** No. It blocks JavaScript from reading the cookie, yet same-origin scripts can still make requests with cookies automatically sent by the browser.

**Question 3.** Why is CSRF not necessarily session hijacking?

**Hint:** CSRF exploits the browser automatically sending the victim's cookies; the attacker does not necessarily know or possess the cookie value.

**Question 4.** Why is clearing browser cookies insufficient for secure logout?

**Hint:** Stolen copies of the cookie remain usable if the server has not revoked the session.

**Question 5.** If a user's IP changes between two requests, should the session be revoked immediately?

**Hint:** IP is a risk signal, not absolute proof. Combine multiple signals and suitable policies to avoid false lockouts.

**Question 6.** How does refresh token rotation help when a token is copied?

**Hint:** Old tokens are invalidated after use; if reuse of an old token is detected, the server can spot potential copying and revoke the token family.

## 16. Takeaways

**Session hijacking is capturing the ability to use an authenticated session.** It can occur via network eavesdropping, XSS, malware, session fixation, token leakage, or weak logout/revocation management. To reduce risk, systems must protect session IDs and tokens during generation, transit, storage, and use; rotate after login/privilege elevation; enforce reasonable lifetimes; revoke server-side; defend against XSS/CSRF; authorize every API; and maintain detection and incident response workflows. MFA and passkeys protect the login step, while session protection sustains trust thereafter.
