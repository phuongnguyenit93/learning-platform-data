# Session cookie

A **session cookie** is a browser cookie used to carry a session identifier or a credential referencing a login session. In the standard model, the cookie does not contain the entire user profile or access permissions; it carries a random, unpredictable value used by the server to look up server-side session state. When the browser sends the cookie on a request, the application resolves the corresponding session, checks its status, and enforces authentication and authorization policies.

Session cookies bridge otherwise independent HTTP requests. However, because browsers automatically send cookies based on domain, path, and `SameSite` rules, a session cookie is also a **bearer credential**: anyone who obtains a valid value can potentially use that session. Therefore, cookies must be protected in transit, storage, scope, lifecycle, and server-side handling.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module covers identity authentication from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity federation, and account recovery, while modeling trust boundaries and preventing phishing, replay, and login abuse. Within the **Web Authentication** chapter, this lesson focuses on session cookies and how to design them securely.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish HTTP cookies, session cookies, session IDs, server-side sessions, and access tokens.
2. Describe how browsers accept `Set-Cookie`, store cookies, and send `Cookie` headers on subsequent requests.
3. Properly configure `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`, and `Expires`.
4. Design high-entropy session IDs without identity data and rotate them at the right times.
5. Prevent session fixation, session hijacking, cookie theft, CSRF, XSS, and cookie tossing.
6. Design idle timeouts, absolute timeouts, single-session logout, and all-session logout.
7. Understand the differences between host-only cookies and domain cookies, as well as the security limits of `Path`.
8. Structure session stores, caches, and revocation mechanisms in multi-instance environments.
9. Explain interactions among `SameSite`, SSO/OIDC, and cross-site authentication flows.
10. Build checklists and test suites for session cookies.

## 2. Distinguishing cookies, sessions, and session cookies

These terms are often used interchangeably, though they are not identical:

- **HTTP cookie:** a name/value pair set by the server via the `Set-Cookie` header; the browser stores it and returns it on matching requests.
- **Session:** a user's interaction state with an application over a period of time. State may include subject, authentication timestamp, assurance level, temporary permissions, CSRF token, and workflow data.
- **Session ID:** a random identifier, typically an opaque string, used to look up a session in storage.
- **Session cookie:** a browser cookie carrying a session ID or session-reference credential. In cookie terminology, a "session cookie" often means one without `Expires`/`Max-Age`, which browsers treat as tied to the browser session. In practice, persistent authentication cookies are also colloquially called "session cookies," so clarify which meaning applies.
- **Access token:** a credential issued for a resource server to authorize requests per audience/scope/expiry. It is not automatically a session cookie.
- **Refresh token:** a credential used to obtain new access tokens at an authorization server; generally should not be placed in a browser cookie unless the architecture and protections are specifically engineered for it.

In a server-side session model, the browser holds only the session ID. The server holds the state and can invalidate the session immediately by marking the record revoked or deleting it. Cookies should not contain passwords, phone numbers, emails, roles, personal data, or sensitive attributes merely because they are "encrypted" or "signed."

### 2.1. Request model

1. The user authenticates successfully via password, MFA, passkey, or another supported mechanism.
2. The server creates a new session and generates a random session ID.
3. The server returns a `Set-Cookie` header instructing the browser to store the cookie.
4. The browser automatically includes the cookie on requests matching cookie policy.
5. The server reads the session ID, retrieves the session, checks expiry, revoked status, and security constraints.
6. The server attaches the verified principal to the request context and proceeds to authorization.
7. On logout or expiration, the server invalidates the session; the browser receives a header clearing the cookie.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Web Application
    participant S as Session Store
    U->>B: Log in
    B->>A: POST /login with credentials
    A->>A: Verify credentials and MFA
    A->>S: Create new session, generate session ID
    S-->>A: Session saved
    A-->>B: Set-Cookie: __Host-sid=...; Secure; HttpOnly; SameSite=Lax
    B->>A: GET /account + Cookie: __Host-sid=...
    A->>S: Look up session ID
    S-->>A: Session active
    A->>A: Establish principal, check permissions
    A-->>B: Return authorized resource
    U->>B: Choose logout
    B->>A: POST /logout + cookie + CSRF token
    A->>S: Revoke session
    A-->>B: Set-Cookie delete __Host-sid
~~~

Cookies merely help the browser transport credentials across requests. They do not prove by themselves that the sender is the account owner; the server must still check session state and authorization on every request.

## 3. Cookie lifecycle in HTTP

### 3.1. Server sets the cookie

The server returns one or more `Set-Cookie` headers. Example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Here, `__Host-sid` is the cookie name and `RANDOM_OPAQUE_VALUE` is the random session ID. Because the cookie has no `Expires` or `Max-Age`, the browser treats it as a session cookie. The server must still enforce server-side session expiry; closing the browser window does not replace server-side timeouts.

### 3.2. Browser sends the cookie

When a request satisfies cookie-sending rules, the browser sends:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=RANDOM_OPAQUE_VALUE
~~~

Browsers do not send back `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Expires`, or `Max-Age` attributes in the `Cookie` header. Those are storage/transmission directives, not data returned to the application as part of the value.

A single request can carry multiple cookies inside one `Cookie` header. Never assume only one cookie exists or that cookie ordering is fixed. If multiple cookies share the same name across different `Path`/`Domain` scopes, parsers and frameworks may pick different values; designs should avoid duplicate cookie names across overlapping scopes.

### 3.3. Session cookies and browser restarts

Cookies without `Expires`/`Max-Age` are usually treated as browser session cookies. However, browsers can restore sessions after restarts or via tab restoration, so "closing the browser" cannot serve as the sole security boundary. Session validity decisions must live on the server, governed by idle timeouts, absolute timeouts, revocation status, and account policies.

## 4. Critical security attributes

| Attribute | Effect | Recommendation |
| --- | --- | --- |
| `Secure` | Browser transmits cookie only over secure HTTPS connections (dev exceptions vary by browser). | Enable on auth cookies; enforce site-wide HTTPS and HSTS. |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie`. | Enable on session cookies to reduce direct XSS cookie exfiltration. |
| `SameSite` | Governs cookie transmission in same-site/cross-site contexts. | Pick `Lax` or `Strict` per flow; use `None; Secure` only when cross-site is truly needed. |
| `Path` | Limits request paths to which the browser sends the cookie. | Typically `/`; do not treat `Path` as a security boundary. |
| `Domain` | Extends cookie scope to matching host and subdomains. | Omit for host-only cookies unless subdomain sharing is required. |
| `Max-Age` | Maximum lifetime in seconds. | Use for persistent cookies; server must still enforce session expiry. |
| `Expires` | Expiration timestamp as an HTTP-date. | Can be used for compatibility; `Max-Age` normally takes precedence when both appear. |

### 4.1. Secure

`Secure` stops browsers from transmitting cookies over plain HTTP connections. If any part of an application still accepts HTTP, cookies can leak over the network when `Secure` is omitted or misconfigured. Enforce HTTPS across the whole app, redirect HTTP to HTTPS, and deploy HSTS to reduce downgrade risk.

`Secure` does not encrypt cookies elsewhere: cookies still need protection in logs, browser profiles, extensions, backups, and server-side session stores.

### 4.2. HttpOnly

`HttpOnly` blocks JavaScript from reading cookie values via `document.cookie`. This closes one direct exfiltration channel during XSS. However, `HttpOnly` **does not stop malicious scripts from sending requests on the user's behalf**: the browser still attaches cookies automatically to matching same-origin requests. Thus, `HttpOnly` does not replace XSS defenses, CSRF tokens, authorization checks, or sensitive-action verification.

### 4.3. SameSite

`SameSite` reduces CSRF by restricting cookies on cross-site requests:

- **Strict:** sent only in same-site contexts per browser rules. Offers tighter protection, though it can drop sessions when users arrive from external links.
- **Lax:** allows certain safe top-level navigations from external sites, typically fitting standard web login cookies. A practical common default, yet does not replace CSRF tokens.
- **None:** permits transmission in cross-site contexts; browsers require `Secure`. Use only when flows genuinely require it, such as certain embedded apps or cross-site login integrations.

Same-site is not same-origin. Two subdomains can have different origins yet belong to the same site under browser rules. This matters when an application spans subdomains. Never rely solely on `SameSite` if subdomains carry differing trust levels.

### 4.4. Domain and host-only cookies

Omitting `Domain` produces a host-only cookie: only the host that set the cookie receives it back. Setting `Domain=example.test` allows delivery to matching subdomains like `app.example.test` and `admin.example.test`.

Sharing cookies across all subdomains expands the trust boundary. A compromised, misconfigured, or low-trust subdomain increases cookie injection, cookie tossing, or cookie-scope abuse risks. For sensitive session cookies, prefer host-only cookies unless explicitly required by the architecture.

A leading dot in `Domain=.example.test` no longer carries the legacy distinction once assumed; modern browsers follow standard domain-cookie matching rules. Consult current specs and target browsers instead of relying on leading dots for isolation.

### 4.5. Path is not a security boundary

`Path=/admin` is simply a browser rule for selecting request paths on cookie transmission. It does not replace server-side authorization, does not shield cookies from scripts sharing the origin, and should not isolate two sensitive applications. When isolation is needed, use separate hosts, separate origins, distinct cookie names, and clear server-side policies.

### 4.6. __Host- and __Secure- prefixes

Browsers supporting cookie prefixes enforce stricter constraints when accepting cookies:

- Cookies prefixed with `__Secure-` must be set within a secure context and include the `Secure` attribute.
- Cookies prefixed with `__Host-` must include `Secure`, `Path=/`, and no `Domain` attribute—pinning the cookie strictly to the issuing host.

Session cookie example:

~~~http
Set-Cookie: __Host-sid=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

With the `__Host-` prefix, never include `Domain=example.test`. Prefixes are an added browser-enforced safeguard, not a substitute for server-side validation or browser compatibility testing.

## 5. Designing session IDs

A session ID is a bearer secret. Anyone possessing a valid session ID can attempt to use that session. Therefore, IDs must be unpredictable, carry no business meaning, and leak no data.

### 5.1. Requirements

- Generate using a cryptographically secure random number generator (CSPRNG)—never timestamps, counters, weakly configured UUIDs, or standard PRNGs.
- High entropy; a practical target is at least 128 bits of randomness, with 256 bits offering a wider safety margin.
- Encode using URL-safe/Base64url strings or a suitable representation.
- Contain no username, email, role, tenant, login timestamp, or personal data.
- Never reuse IDs across users, environments, or separate sessions.
- Never log raw IDs to application logs, analytics, URLs, referrers, or crash reports.
- Maintain clear expiry and server-side state.

Illustrative example: generate 32 random bytes from a CSPRNG and encode with unpadded Base64url. This is illustrative; vetted framework/session libraries are typically safer than custom implementations.

### 5.2. Storing fingerprints instead of raw session IDs

In the server-side session store, store a hash/fingerprint of the session ID rather than the raw value. When the browser presents an ID, the server computes the fingerprint and looks up the record. Because the ID has high entropy, a secure hash prevents storing raw bearer secrets directly in the database. If using keyed HMAC, manage and rotate keys properly.

A session record may hold:

| Field | Purpose |
| --- | --- |
| `session_id_hash` | Fingerprint for looking up the session. |
| `subject_id` | Authenticated account. |
| `created_at` | Session creation timestamp. |
| `last_seen_at` | Timestamp of most recent activity. |
| `absolute_expires_at` | Hard expiration deadline. |
| `revoked_at` | Revocation timestamp, if applicable. |
| `auth_time` | Most recent authentication timestamp. |
| `assurance_level` | Achieved assurance level if used by the system. |
| `csrf_secret` | Secret for generating/verifying CSRF tokens if using synchronizer pattern. |
| `device_label` | Normalized display label; not proof of device identity. |

Store only necessary data. Roles, account status, admin privileges, or memberships can change; avoid relying indefinitely on stale copies cached in the session for actions requiring current permissions. Consider fresh lookups or permission versioning for sensitive actions.

## 6. Creating, rotating, and destroying sessions

### 6.1. Creating a session after authentication

After verifying credentials successfully, the server creates a new session and issues the cookie. Never accept a client-chosen session ID or one passed in query parameters. Never upgrade a pre-authentication session ID into an authenticated session without rotating it.

For example, a browser holds an anonymous session for a shopping cart. Once the user signs in, the server must generate a new session ID, bind the authenticated state to the new ID, and invalidate/discard the old ID. Keeping the same ID lets an attacker plant a known ID for the victim to use and wait for it to become authenticated—this is session fixation.

### 6.2. When should session IDs rotate?

Rotate IDs upon major trust-boundary transitions:

- Successful login.
- Completing MFA or step-up authentication.
- Permission changes or role elevation.
- Changes to passwords, passkeys, or critical credentials.
- Account recovery.
- Changes in assurance level or high-risk administrative actions.

Rotation must execute safely: generate the new ID, update the record, and invalidate the old ID in an atomic operation or consistent protocol. Avoid windows where both old and new IDs needlessly share elevated privileges. If in-flight concurrent requests require a grace window, keep the overlap extremely brief and test replay behavior.

### 6.3. Destroying sessions

Logout requires two coordinated actions:

1. **Server-side:** mark the session revoked or delete the record; subsequent requests carrying the old cookie must be rejected.
2. **Browser-side:** send `Set-Cookie` to clear the cookie using the exact matching name and scope.

Example:

~~~http
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

To clear a standard cookie, name/path/domain must match the original cookie. For `__Host-sid`, omit `Domain`. Clearing only the browser cookie is insufficient: an attacker holding a copy can still replay the session unless the server revokes it.

## 7. Session timeouts and lifecycle management

Sessions require at least two time limits:

- **Idle timeout:** expires after a period without valid activity.
- **Absolute timeout:** expires after a maximum total duration since creation or authentication, regardless of ongoing activity.

Illustrative example: standard sessions might use a 30-minute idle timeout and a 12-hour absolute timeout; administrative or high-risk sessions may be shorter. These are examples only, not mandatory numbers for every system. Select values based on threat model, data sensitivity, environment, UX, and compliance needs.

Rolling expiry can extend `last_seen_at` or the idle deadline on qualifying activity, but must never exceed the absolute timeout. Avoid extending sessions for background requests, prefetches, or polling that do not prove user presence.

The server must check expiration on each relevant request. Relying on browser session cookies disappearing when the browser closes is unreliable; browsers restore sessions, and attackers may have copied the cookie earlier.

### 7.1. Risk levels and re-authentication

Not every action tolerates the same authentication age. For example:

- Viewing course materials: a normal active session may suffice.
- Changing recovery email or password: requires re-authentication or step-up.
- Granting roles, exporting sensitive data, or editing grades: requires higher assurance and potentially recent re-authentication.
- Modifying passkeys/MFA or recovery factors: requires verifying existing credentials and notifying via a verified channel.

Never treat an existing cookie as proof that the user just authenticated. Store `auth_time`/assurance and check authentication freshness when actions demand it.

## 8. CSRF and session cookies

Cross-Site Request Forgery (CSRF) occurs when a browser automatically sends credentials—such as session cookies—on requests to an application where the user did not intend to perform that action. Attackers do not need to read the response; forcing the browser to submit the request on the victim's behalf suffices.

### 8.1. Defensive layers

- Use `SameSite=Lax` or `Strict` suited to flows; this is defense in depth, not a standalone fix.
- Use CSRF tokens for state-changing actions. Synchronizer tokens should be session-bound and unpredictable.
- Check `Origin` and, where appropriate, `Referer` on state-changing requests.
- Never mutate state over `GET`/`HEAD`. `GET` must be safe and side-effect-free.
- Restrict CORS to specific origins for cross-origin APIs; never pair `Access-Control-Allow-Origin: *` with credentials.
- For sensitive actions, verify intent and require re-authentication/step-up when needed.

### 8.2. Synchronizer token pattern

The server generates a session-bound CSRF token, delivers it securely to pages/forms, and requires the client to return it in a hidden field or custom header. The server compares it against the session-stored token. Never put CSRF tokens in URLs, as URLs leak into history, logs, and `Referer` headers.

Request example:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.test
Cookie: __Host-sid=RANDOM_OPAQUE_VALUE
Content-Type: application/json
X-CSRF-Token: UNPREDICTABLE_SESSION_BOUND_TOKEN

{"email":"new-address@example.test"}
~~~

A CSRF token is not a session ID and does not replace authentication. For the double-submit cookie pattern, defend against cookie injection and bind tokens using signatures/session context rather than merely comparing two attacker-controllable values.

### 8.3. SameSite does not replace CSRF tokens

Certain cross-site flows or subdomains may still qualify as same-site. Browsers may alter defaults across versions or policies. Therefore, for sensitive actions, combine `SameSite`, CSRF tokens, `Origin` checks, and authorization. CORS only determines whether JavaScript can read cross-origin responses; it is not a general CSRF defense.

## 9. XSS, session hijacking, and cookie theft

### 9.1. XSS

If an application has XSS, an attacker can run scripts inside the trusted origin. `HttpOnly` prevents scripts from reading the session cookie directly, yet scripts can still call same-origin APIs with the browser automatically attaching cookies. Thus, prevent XSS with context-aware output encoding, controlled sanitization, Content Security Policy (CSP), dependency hygiene, and avoiding dangerous DOM sinks.

Never place session IDs in HTML, global JavaScript variables, URLs, `localStorage`, or `sessionStorage` merely for app convenience. In web apps, `HttpOnly` cookies combined with server-side sessions/BFF generally reduce direct exposure of auth tokens to JavaScript.

### 9.2. Session hijacking / replay

If an attacker obtains a session cookie via malware, malicious extensions, logs, shared machines, or TLS flaws, they can replay it from another device. Mitigations include:

- HTTPS, HSTS, `Secure`, `HttpOnly`, and narrow cookie scope.
- High-entropy session IDs absent from URLs/logs.
- Idle/absolute timeouts, rotation after auth/step-up, and rapid revocation.
- Anomaly detection on appropriate signals with step-up when warranted.
- Multi-device session management letting users inspect and revoke sessions.
- Never relying on IP or `User-Agent` as the sole strong proof; both can change, be shared, or be spoofed.
- Restricting session privileges by current tenant, scope, and policy.

Hard-binding sessions to IP causes false positives when users switch networks or sit behind carrier NAT. Treat device/risk signals as risk indicators, never as replacements for credentials or authorization.

### 9.3. Session fixation

An attacker pre-fixes a session ID that the victim subsequently uses. When the victim signs in, that ID gets promoted to an authenticated session. Defenses: accept only server-generated IDs, rotate IDs after login/MFA/step-up, and destroy pre-auth IDs. Never accept session IDs from URLs or user-supplied parameters.

### 9.4. Cookie tossing and subdomain compromise

If a cookie is scoped to a broad domain, an untrusted subdomain can set a cookie with the same name or cause parsers to receive duplicate names. This can trigger session confusion or cookie tossing. Use host-only cookies, the `__Host-` prefix, distinct cookie names, avoid broad `Domain` attributes, and verify how your framework parses duplicate cookies. Never allow untrusted subdomains to set authentication cookies for the parent domain.

## 10. Session stores and deployment architecture

For server-side sessions, records can live in a database, Redis, or a dedicated session service. In multi-instance environments, all instances must observe sufficiently consistent session state to meet security SLAs.

### 10.1. Requirements for session stores

- Protect access via network isolation, authentication, least privilege, and encryption at rest where appropriate.
- Align TTLs with expiry, while still checking `absolute_expires_at` and revoked status.
- Support revocation by session, user, device, grant, or entire account.
- Implement cache invalidation when sessions are revoked or permissions change.
- Guard against races among refreshes, logouts, session rotations, and concurrent requests.
- Enforce proper backup/retention policies; retain session records no longer than needed.
- Never log raw session IDs or tokens.
- Clearly separate dev/staging/prod environments and session namespaces.

Load-balancer sticky sessions can simplify initial deployment, yet do not solve everything: failovers shift requests to other nodes, logouts must still reach the right instance, and scaling alters topology. A shared session store is generally easier to manage; design availability and consistency accordingly.

### 10.2. Cookie-based stateless sessions

Some frameworks store session state inside signed or encrypted cookies instead of keeping full server-side records. Signatures protect integrity; encryption protects confidentiality. However:

- The cookie remains a bearer credential susceptible to replay.
- Browser cookie size limits can break oversized payloads.
- Immediate revocation is harder without server state; usually requires short lifetimes, version checks, or denylists.
- Key rotation, key separation, and downgrade resistance must be designed.
- Never stuff sensitive data or long-lived privileges into a cookie merely because it is signed/encrypted.

For administrative access or sensitive data, server-side sessions generally deliver clearer revocation and auditing.

### 10.3. Session cookies and BFF

In a Backend-for-Frontend (BFF), the browser holds only an `HttpOnly` session cookie; the BFF stores OAuth access/refresh tokens server-side. The browser calls the BFF with the cookie; the BFF calls APIs with access tokens. This limits OAuth token exposure in JavaScript, yet does not eliminate CSRF/XSS: XSS can still invoke BFF endpoints within the browser, and cookies still need CSRF protection.

## 11. SSO, OIDC, and SameSite

SSO logins route the browser between relying parties (RPs) and an OpenID Provider (OP). Some flows rely on OP cookies or transaction-correlation cookies in cross-site contexts. When cookies carry `SameSite=Strict` or `Lax`, browsers may withhold them on certain cross-site requests, affecting callbacks or embedded flows depending on response modes and browsers.

Certain integrations require `SameSite=None; Secure` cookies, though only when genuinely required and with clear awareness of third-party cookie blocking. Browsers may block or partition third-party cookies; never design authentication assuming third-party cookies are always available.

Prefer Authorization Code Flow with PKCE, checking `state`, `nonce`, issuer, and redirect URI per OIDC/OAuth policy. Transaction/`nonce` cookies should be narrowly scoped, short-lived, and bound to browser transactions. To remain compatible with browser privacy controls, prefer top-level redirects and proper same-site/BFF models rather than relaxing cookies globally.

## 12. Logout, revocation, and multi-device logout

Logout must make old session cookies unacceptable to the server. Clearing the browser cookie stops the browser from sending the credential in future requests, yet a stolen copy remains usable unless the server revokes the session.

Distinguish these scopes:

- **Current tab/browser logout:** clears the cookie and revokes the current session.
- **Current device logout:** revokes all sessions associated with that device as defined by the app.
- **All-device logout:** revokes all sessions belonging to the account.
- **SSO logout:** coordinates with the OP/RPs per OIDC protocol; not synonymous with clearing local cookies.
- **Password reset/credential compromise:** may require revoking all sessions and refresh token families.

Never claim "logged out everywhere" if the app only cleared cookies on the current host. Across multi-subdomain systems, services, and IdPs, define logout boundaries explicitly.

## 13. Configuration examples and pseudocode

### 13.1. Recommended headers for a standard session cookie

~~~http
Set-Cookie: __Host-sid=BASE64URL_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

This illustrates an HTTPS application on a dedicated host. Enable `includeSubDomains` only when every subdomain operates over HTTPS and impact has been assessed. `SameSite=Lax` may need tuning for SSO flows; never switch to `None` solely to "make login work" without assessing cross-site risks.

### 13.2. Session creation pseudocode

~~~text
onSuccessfulAuthentication(user, authContext):
    oldSession = findPreAuthSessionFromRequest()

    newId = CSPRNG(32 bytes)
    newSession = {
        idFingerprint: hash(newId),
        subjectId: user.id,
        createdAt: now(),
        lastSeenAt: now(),
        absoluteExpiresAt: now() + policy.absoluteLifetime,
        authTime: authContext.authTime,
        assuranceLevel: authContext.assuranceLevel,
        revokedAt: null
    }

    atomically:
        save(newSession)
        revoke(oldSession) if oldSession exists

    setCookie(
        name="__Host-sid",
        value=base64url(newId),
        path="/",
        secure=true,
        httpOnly=true,
        sameSite="Lax"
    )
~~~

This pseudocode illustrates logic only. Use vetted session middleware/frameworks, secure cookie serializers, and atomic store operations. Never roll your own CSPRNG or cookie parser.

### 13.3. Request authentication pseudocode

~~~text
authenticateRequest(request):
    rawId = readCookie(request, "__Host-sid")
    if rawId is missing:
        rejectUnauthenticated()

    fingerprint = hash(rawId)
    session = sessionStore.find(fingerprint)

    if session is missing or session.revokedAt is not null:
        rejectUnauthenticated()

    if now() >= session.absoluteExpiresAt:
        revoke(session)
        rejectUnauthenticated()

    if now() - session.lastSeenAt > policy.idleTimeout:
        revoke(session)
        rejectUnauthenticated()

    if accountIsDisabled(session.subjectId):
        revoke(session)
        rejectUnauthenticated()

    updateLastSeenSafely(session)
    return principalFromCurrentAccountState(session.subjectId)
~~~

Requests must still undergo authorization after authentication. Never pull roles from client-controlled cookies. For sensitive actions, check `auth_time`/assurance and current account status.

### 13.4. Logout pseudocode

~~~text
logout(currentSession):
    atomicallyRevoke(currentSession.idFingerprint)
    clearCookie(
        name="__Host-sid",
        path="/",
        secure=true,
        httpOnly=true,
        sameSite="Lax",
        maxAge=0
    )
    return loggedOut
~~~

If a session-store cache is used, publish an invalidation signal and ensure all instances observe revocation within SLA. In-flight requests need consistent policy: new mutations must be rejected, while already-committed actions prior to logout follow transaction/audit semantics.

## 14. Lab exercise: designing session cookies for StudyHub

**Context:** StudyHub is a learning platform featuring a web app, Course API, instructor console, and admin console. Browsers sign in via password or passkey; some accounts require MFA. Users can open multiple tabs and sign in across devices. The admin console can edit grades and assign roles. The application runs multiple instances behind a load balancer.

Design session cookies meeting these requirements:

1. Session cookies contain no PII, roles, or OAuth tokens.
2. Cookies use `Secure`, `HttpOnly`, appropriate `SameSite`, and host-only scope.
3. Session IDs are generated via CSPRNG and rotated after login/MFA/step-up.
4. Server-side session store supports expiry, revocation, and multi-device management.
5. CSRF is prevented on every state-changing request.
6. XSS mitigation does not rely solely on `HttpOnly`.
7. Logout revokes the server-side session and clears cookies with matching scope.
8. Grade edits and role assignments check current permissions and authentication freshness.
9. Session cookies are not sent to out-of-scope hosts.
10. Session store/cache propagation outages have safe fallbacks and monitoring.

### 14.1. Design decisions to document

- Cookie name, prefix, `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`/`Expires`.
- Entropy and session ID generation method.
- How fingerprints and session records are stored.
- Idle timeout, absolute timeout, and re-authentication policy.
- When session IDs rotate and how old IDs are invalidated atomically.
- CSRF token strategy and `Origin` validation.
- How a single session, a single device, and an entire account are revoked.
- How session store/cache state is shared across instances.
- Coordination with SSO/OIDC if present.
- Allowed log/audit fields and data strictly excluded from logs.

### 14.2. Acceptance test suite

| Case | Expected result |
| --- | --- |
| Successful login | Server creates new session, cookie carries proper flags, and pre-auth ID is revoked. |
| Cookie missing `Secure` | Security test flags misconfiguration. |
| Cookie missing `HttpOnly` | Security test flags misconfiguration for session cookie. |
| `SameSite=None` without `Secure` | Browsers reject per current rules; config rejected by tests. |
| Cookie has unnecessarily broad `Domain` | Config tests detect improper scope. |
| `__Host-` cookie specifies `Domain` | Browser rejects cookie; config tests fail. |
| Predictable or repeated session ID | Entropy/uniqueness tests catch design flaw. |
| Session ID appears in URL or logs | Security tests fail; pipeline must redact. |
| Login with pre-auth session ID | Session ID rotated and old ID rejected. |
| MFA/step-up completed | Session ID rotated or assurance updated securely per policy. |
| CSRF request missing token | State-changing request rejected. |
| Wrong CSRF token or bound to another session | Request rejected. |
| `GET` endpoint modifies data | API tests flag safe-method policy violation. |
| XSS attempts to read `document.cookie` | Cannot read `HttpOnly` cookie; tests still confirm separate XSS mitigation is needed. |
| XSS calls same-origin API | Does not assume `HttpOnly` blocks it; CSP/output encoding and authorization limit impact. |
| Idle timeout elapsed | Old cookie rejected even though browser still sends it. |
| Absolute timeout elapsed | Session rejected despite continuous user activity. |
| Local logout | Cookie cleared and server-side session revoked. |
| Replay cookie after logout | Request rejected. |
| Single-device logout | That device's session revoked; other devices remain active per policy. |
| All-device logout | Every session for the account revoked. |
| Session store cache remains active after revocation | Invalidation/TTL meets SLA; no prolonged unauthorized access. |
| Concurrent session rotation requests | Only one valid new session state persists; no duplicate privileged sessions. |
| Duplicate cookie names across `Path`s | App does not pick wrong credential; config avoids overlapping scopes. |
| Untrusted subdomain sets cookie | Host-only/`__Host-` and parser prevent session confusion. |
| Browser restores session after restart | Server-side expiry remains enforced. |
| Cross-site SSO callback | Transaction cookie properly configured and `state`/`nonce` verified. |
| Authorization server/session store outage | Sensitive actions do not fail-open; errors logged and monitored. |

### 14.3. Self-assessment questions

1. How does a cookie differ from a session and a session ID?
2. Why is a session cookie considered a bearer credential?
3. How do `Set-Cookie` and `Cookie` headers differ?
4. Why does `HttpOnly` not stop XSS from sending requests on the user's behalf?
5. `SameSite=Lax` reduces CSRF, so why does it not replace CSRF tokens?
6. Why is omitting `Domain` usually safer for session cookies?
7. Why is `Path` not a security boundary?
8. When does session fixation occur and why must IDs rotate after login?
9. How does idle timeout differ from absolute timeout?
10. Why is closing the browser not proof that a session was revoked?
11. What limitation do signed stateless cookies have when immediate logout is needed?
12. How does server-side logout differ from deleting a cookie in the browser?

**Completion criteria:** Learners can trace the request lifecycle, explain cookie flags and browser transmission scopes, design secure session IDs and lifecycles, mitigate CSRF/fixation/hijacking, organize server-side session stores, and prove via tests that old cookies are rejected after logout/expiry.

## 15. Operations, auditing, and monitoring

Track these metrics:
- Active sessions per user, device, client, and tenant.
- Rates of session creation on login, rotation, and revocation.
- Sessions expired by idle vs. absolute timeout.
- Time from revocation until all instances reject the old cookie.
- Rate of requests rejected for missing, expired, or revoked sessions or CSRF failures.
- Session rotation conflicts and session store errors.
- Misconfigured cookie flags detected by environment.
- Failed, pending, and retried logout rates.
- Anomalous sessions triggering step-up or revocation.

Audit events may store subject reference, session fingerprint/reference, client, device label, timestamp, `auth_time`, assurance level, outcome, and reason code. Never log raw session IDs, cookie headers, access tokens, refresh tokens, passwords, or CSRF secrets. Restrict audit access, enforce retention, and alert on anomalous queries.

Define an SLA for session revocation propagation across instances. Measure actual time from server-side revocation commit to rejection of requests bearing the old cookie. If cache invalidation lags, assess the risk per API type and choose appropriate TTLs or fail-closed policies. Never rely solely on a "logout succeeded" log line from the receiving web node.

## 16. Common design pitfalls

- **Deleting only the browser cookie:** the server session stays active and copied cookies can be replayed.
- **Missing `Secure`:** cookies can be sent over unencrypted connections.
- **Missing `HttpOnly`:** scripts can directly read session cookies under XSS.
- **Unnecessary `SameSite=None`:** widens cross-site cookie exposure.
- **Broad `Domain`:** expands the set of subdomains able to receive/set cookies.
- **Relying on `Path` to isolate apps:** `Path` is not a security boundary.
- **Keeping the same session ID after login:** invites session fixation.
- **No absolute timeout:** background activity can extend sessions indefinitely.
- **Putting PII/roles in cookies:** increases exposure and stale authorization risk.
- **Omitting CSRF checks:** browsers automatically attach cookies to attacker-triggered requests.
- **Assuming `HttpOnly` stops all XSS:** scripts can still invoke same-origin endpoints.
- **Ignoring duplicate cookie names:** parser ambiguity can cause session confusion.
- **Failing to sync revocation across instances:** logout may not take immediate effect system-wide.
- **Treating browser close as logout:** browsers can restore sessions and the server has not revoked them.
- **Skipping post-authentication authorization:** a valid session does not imply permission for every action.

## 17. References and further reading

- **RFC 6265 — HTTP State Management Mechanism:** foundational HTTP cookie specification.
- **RFC 6265bis / HTTPbis cookie specification:** updated cookie rules implemented by browsers; check the active specification version.
- **OWASP Session Management Cheat Sheet:** session ID design, rotation, expiry, and logout.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** CSRF token strategies, `SameSite`, and `Origin` validation.
- **OWASP Cross Site Scripting Prevention Cheat Sheet:** context-aware XSS prevention.
- **MDN — HTTP cookies:** `Set-Cookie` behavior, cookie attributes, and browser compatibility.
- **OpenID Connect specifications:** transaction cookies, SSO, and OP/RP logout.

When applying these to products, consult current framework/browser documentation and standards, as cookie behavior evolves with browser privacy policies. Designs must be tested on supported browsers rather than relying solely on one local browser.

**Conclusion:** A session cookie is a browser-managed automatic credential that usually references server-side session state. Secure designs require narrow cookie scope, `Secure`, `HttpOnly`, appropriate `SameSite`, random session IDs, timely rotation, CSRF/XSS defenses, timeouts, and server-side revocation. Cookie flags protect transport and browser behavior; server-side session validation and authorization determine whether each request is permitted.
