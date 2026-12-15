# Session Identifier — Authentication Session Identifier

## 1. What Is a Session Identifier?

A **session identifier** (commonly called a *session ID*) is a system-generated value used to identify a specific interactive session between a client and a server. After a user successfully authenticates, the server can generate a session ID and send it to the browser in a cookie. On subsequent requests, the browser sends the cookie back; the server uses the session ID to look up the session state and determine the principal, authentication level, expiration, and related attributes.

For example, an employee logs into an administration portal using a passkey. The server verifies the WebAuthn evidence, then creates a random session ID and stores a session record bound to the employee's account. The browser receives a cookie containing this ID. When the employee opens a profile page or calls an API, the server checks the cookie, queries the session store, and applies the corresponding permissions.

In the **Session** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the session identifier bridges authentication via credentials, passwords, MFA, passkeys, certificates, and federated identity with the maintained login state. Learners must understand how to generate, transmit, store, rotate, and revoke session identifiers to protect trust boundaries and prevent session fixation, replay, session hijacking, and login abuse.

**A session ID is a bearer credential in many designs.** Anyone holding a valid value can use the corresponding session unless the system adds additional binding mechanisms. Therefore, a session ID must be protected like an authentication secret, not treated as an ordinary identifier to display or share.

### Distinguishing Session IDs from Other Identifiers

| Value | What Is It Used For? | Is It an Authentication Secret? |
| --- | --- | --- |
| **User ID** | Identifies an account within the system. | Usually not; knowing a user ID must not prove that a user is logged in. |
| **Session ID** | Looks up a specific session created by the server. | Yes, if a holder can use it to continue the session. |
| **Access token** | Presents API access rights within granted scope/lifetime. | Usually yes; bearer access tokens must be protected like credentials. |
| **Refresh token** | Requests a new access token according to policy. | Yes; often more sensitive than an access token because it can extend access. |
| **OIDC ID token** | Carries authentication information for the relying party. | Sensitive token; not synonymous with an application's session ID. |
| **Request ID / correlation ID** | Links logs and traces of a single request. | No; must not be used as proof of login. |
| **CSRF token** | Proves a state-changing request matches the session/transaction. | May need protection, but does not replace a session ID or user authentication. |

An application may use an opaque session ID, an access token, or a self-contained token to maintain login state. However, **session identifiers** must be distinguished from **authentication evidence submitted in requests** and from **account identifiers**. Never use a predictable user ID, email, or request ID as a session ID.

## 2. How Does a Session ID Work?

In the *server-side session* model, the cookie holds a random ID while session state is stored on the server:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Application / Auth server
    participant S as Session store
    U->>B: Submit credential (password/MFA/passkey)
    B->>A: Login request over TLS
    A->>A: Verify credential and policy
    A->>S: Create new session bound to principal
    S-->>A: Random session ID + state
    A-->>B: Set-Cookie: session ID
    B-->>U: Display logged-in application
    B->>A: Subsequent request + cookie
    A->>S: Look up and validate session
    S-->>A: Principal, expiry, assurance, status
    A->>A: Check authorization for request
    A-->>B: Return result if valid
~~~

Basic flow:

1. The client sends credentials to the authentication endpoint over a protected channel.
2. The server verifies credentials, MFA, or federation results according to policy.
3. The server generates a new session ID using a cryptographic random number generator.
4. The server stores a session record bound to the principal and required attributes.
5. The server sends the session ID to the client, typically via a secure cookie.
6. The client sends the cookie in appropriate requests; the server looks up and checks session status.
7. The server checks authorization on the specific resource and action before returning data.

A session ID should not contain a name, email, role, or personal data. It is an **opaque reference**: the client does not need to know its internal meaning; the server manages the state.

### A Conceptual Session Record

~~~text
SessionRecord
  session_id_verifier: <hash of random ID>
  principal_id:        user-1024
  tenant_id:           org-27
  authenticated_at:    <timestamp>
  last_seen_at:        <timestamp>
  idle_expires_at:     <timestamp>
  absolute_expires_at: <timestamp>
  assurance_level:     <achieved authentication level>
  auth_methods:        [passkey]
  status:              active | revoked | expired
  created_from:        <minimized metadata>
~~~

This is a reference model. Device info, policy version, or step-up info can be added if genuinely needed. Do not store raw credentials, passwords, OTPs, private keys, or other tokens in the session record without a clear reason and explicit protections.

## 3. Session IDs Must Be Unpredictable

If a session ID is sequential or follows an easily deducible structure, an attacker can guess another user's ID. Session IDs must be generated from a **cryptographically secure pseudorandom number generator (CSPRNG)** with sufficiently high entropy and without depending on predictable data.

A practical guideline is to use at least **128 random bits** for a new session ID in modern systems, then encode the representation using Base64url or an equivalent safe encoding. Specific figures should be evaluated alongside ID length, guessability, attempt rate, and rate-limiting controls; never use ordinary non-cryptographic random generators for credentials.

Conceptual example:

~~~text
session_id = base64url(CSPRNG(16 bytes))
~~~

16 random bytes correspond to 128 bits of entropy before encoding. The encoded value is just a representation; encoding does not add entropy.

### Insecure Ways to Generate IDs

~~~text
Do not use:
  session_id = user_id
  session_id = user_id + timestamp
  session_id = sequential_counter
  session_id = MD5(email + current_time)
  session_id = random() from a non-cryptographically secure library
~~~

Hashing predictable data does not turn it into a strong secret. If the input is an email, user ID, or timestamp, an attacker can deduce or brute-force the possibilities. Use a CSPRNG from the platform or a maintained cryptographic library.

### Collisions and Uniqueness

With high-entropy IDs, collision probability is negligible, yet the system should still enforce a uniqueness constraint in the store and handle insert collisions by regenerating the ID. Never silently overwrite an existing session on ID collision. Lookup keys must be designed to avoid collisions across tenants or namespaces.

## 4. Session IDs Should Not Contain Meaningful Data

A session ID should be an opaque, random value that does not disclose:

- User ID, email, name, or personal information.
- Roles, permission groups, tenant, or authentication assurance level.
- Login time, expiration, or location.
- Password hashes, API keys, access tokens, or other credential data.

If the client needs to know a display name or UI state, the server can return those attributes via an API after verifying the session and permissions. Do not embed data into the ID for the client to decode or make authorization decisions on its own.

A JWT can contain claims and a signature, but that is a self-contained token model distinct from an opaque session ID. A signed JWT is still not encrypted by default; its payload is usually readable. Never place secrets or sensitive data in a JWT merely because it is signed.

## 5. Transmitting Session IDs: Cookies, Headers, and URLs

### Cookies Are a Common Choice for Web

A session cookie can be configured as follows:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute | Meaning |
| --- | --- |
| **Secure** | Sends the cookie only over HTTPS. |
| **HttpOnly** | Ordinary JavaScript cannot read the cookie value via `document.cookie`. |
| **SameSite** | Restricts certain cross-site requests from automatically sending the cookie; choose Lax, Strict, or None depending on actual flows. |
| **Path=/** | Applies the cookie across the entire application by path. |
| **__Host- prefix** | On supporting browsers, requires Secure, Path=/, and no Domain. |

Avoid setting cookies on a parent domain unless sharing across subdomains is necessary. A weak subdomain can introduce cookie injection risks or broaden the cookie's scope. Path and Domain are cookie routing attributes, not reliable authorization boundaries.

### Do Not Place Session IDs in URLs

Avoid formats such as:

~~~text
https://app.example.org/dashboard?sessionid=<secret>
https://app.example.org/path/<session-id>/profile
~~~

URLs can appear in browser history, access logs, proxy logs, analytics, screenshots, `Referer` headers, and tracking systems. If a session ID is in a URL, link recipients or third parties can obtain the credential.

### For Non-Cookie APIs

Some clients send tokens in the `Authorization` header. When using bearer tokens, protect the token as a secret: transmit only over TLS, never log it, never place it in URLs, and limit scope/lifetime. Do not send a session ID in a custom header and assume the header alone prevents CSRF; if the browser automatically sends cookies, CSRF still must be addressed by the architecture.

## 6. Session Fixation and ID Rotation

**Session fixation** occurs when an attacker forces a victim to use a session ID already known to the attacker. If the server keeps that same ID after the victim logs in, the attacker can reuse the ID to access the authenticated session.

An example vulnerability:

1. The user visits the application and receives a pre-login session ID.
2. The attacker knows or controls that ID.
3. The user logs in; the server upgrades the status of that same old ID to authenticated.
4. The attacker sends the known ID and uses the victim's session.

### Primary Countermeasure: Regenerate Session ID

- Generate a new ID after successful login.
- Invalidate the pre-login anonymous ID.
- Rotate the ID upon privilege elevation or completing step-up according to policy.
- Do not allow clients to pick arbitrary session IDs.
- Destroy or revoke the old ID on the server; do not merely replace the cookie in the browser.

~~~mermaid
flowchart LR
    A["Anonymous session: S0"] --> B["Verify credential"]
    B --> C["Create new session: S1"]
    C --> D["Revoke S0"]
    D --> E["Cookie contains only S1"]
    E --> F["Subsequent requests use S1"]
~~~

ID rotation must handle in-flight requests and multiple tabs consistently. A very brief transition grace window may exist in some architectures to avoid dropping legitimate requests, but the old ID must never continue representing the authenticated session indefinitely.

## 7. Session Lifecycle: Idle Timeout, Absolute Timeout, and Logout

Even an unpredictable session ID is dangerous if it lives forever. A session requires a lifecycle policy:

- **Idle timeout:** expires after a period with no activity counted as valid.
- **Absolute timeout:** expires after a maximum total duration since session creation, regardless of continuous activity.
- **Reauthentication interval:** maximum time since the most recent strong authentication before requiring step-up for sensitive actions.
- **Revocation:** revoked status due to logout, suspected compromise, admin action, or disabled account.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Session ID issued
    Active --> Active: Valid request / update idle time
    Active --> Rotated: Re-login / step-up
    Rotated --> Active: New ID used
    Active --> Expired: Idle or absolute TTL
    Active --> Revoked: Logout / incident / admin
    Expired --> [*]
    Revoked --> [*]
~~~

Lifetimes must be based on sensitivity and usage patterns. System administration sessions or financial services may require shorter idle timeouts and more frequent step-up than a low-sensitivity content-reading application.

### Proper Logout

Logout should:

1. Revoke or delete the session state on the server.
2. Delete the client-side cookie with matching Path/Domain and required attributes.
3. If refresh tokens or related tokens exist, handle revocation according to policy.
4. Record an audit event without storing the raw session ID.

Merely deleting the cookie in the browser does not invalidate a stolen copy of the session ID. The server must reject revoked IDs.

## 8. Server-Side Session Stores and Distributed Deployments

In multi-instance systems, all servers must make consistent decisions about the same session ID. Several options exist:

| Architecture | How It Works | Trade-offs |
| --- | --- | --- |
| **In-memory per instance** | Sessions exist only in one process's memory. | Simple, but lost on restart; requests to other instances will not recognize the session. |
| **Sticky session** | Load balancer pins a client to one instance. | Can reduce shared lookups, but depends on routing and complicates failover; does not replace revocation management. |
| **Shared session store** | Shared Redis/database or dedicated session service stores state. | Multiple instances query the same source; requires protection, scaling, and availability control. |
| **Stateless signed token** | Client holds a signed token; server checks signature/claims. | Reduces lookups, but early revocation and state changes are more complex. |

With a server-side session store, records can be looked up by session ID or by a hash of the session ID. If storing a hash, the server hashes the received ID before looking up the record; this can reduce impact if the database is read, but does not replace database access control, encryption, backups, and key management.

### Cache and Revocation

If session status is cached across multiple instances, logout/revocation may be delayed. The system needs:

- Cache TTL bounded according to revocation requirements.
- Event invalidation with retry and reconciliation.
- Online check mechanisms for sensitive actions when rapid enforcement is required.
- Telemetry measuring the time from revocation commit until every verifier rejects the ID.
- Policy-driven handling of session store errors; never automatically treat a session as valid when required status checks cannot be performed.

Sticky sessions do not solve this problem. If an instance holds a session in RAM and has not received the revocation command, requests may still be accepted.

## 9. Opaque Session IDs vs. JWTs: Design Choices

| Criterion | Opaque session ID | JWT / self-contained token |
| --- | --- | --- |
| Client-side data | A meaningless random ID. | Token containing readable claims, signed (or encrypted if using JWE). |
| Verification | Query session store or verifier. | Verify signature, issuer, audience, expiry, and claims. |
| Early revocation | Usually easier since server holds session state. | Harder if APIs only verify signature and `exp`; requires denylist, introspection, versioning, or short TTL. |
| Permission/state updates | Can update server-side record. | Old claims persist until expiry or supplemental state checks. |
| Scalability | Requires session store or cache. | Can reduce lookups, but requires key management and revocation handling. |
| Risk | Stolen ID remains a bearer credential. | Stolen token can also be used; payload is not secret by default. |

No single option fits every system. Opaque session IDs suit scenarios needing server-side state and fast revocation. JWTs can be useful in distributed architectures, provided the trade-offs around revocation, stale claims, key management, and audience are well understood.

**Do not arbitrarily use an OIDC ID token in place of an access token or session ID.** An ID token is for the RP to verify the login event; an access token is for resource servers according to scope/audience. An application can create its own session after verifying the OIDC flow.

## 10. Session Assurance and Step-Up Authentication

A session record can store the **authentication assurance level** or metadata about the method used, such as:

- Most recent authentication timestamp.
- Method: password, TOTP, passkey, client certificate, or federation.
- Assurance level per internal policy.
- Successful step-up timestamp.
- Session scope or tenant.

Do not merely store a client-sent `mfa=true` flag. The server must tie the assurance level to verified authentication results. With OIDC, claims such as `amr`, `acr`, and `auth_time` must only be used according to semantics agreed upon with the issuer and after verifying the token.

### When Is Step-Up Needed?

- Adding/removing a passkey or MFA method.
- Changing recovery email/phone.
- Creating a new API key or certificate.
- Transferring funds, exporting sensitive data, or changing admin privileges.
- Logging in from a high-risk context.

If the current session does not meet requirements, the server can require step-up. While pending, the session must not be elevated; the client only receives an appropriate pending status. After step-up succeeds, the server can rotate the session ID to bind the new state.

## 11. Session Identifiers and CSRF

With session cookies, browsers automatically attach cookies on matching requests. This creates the risk of **Cross-Site Request Forgery (CSRF)**: an external site causes the victim's browser to send a state-changing request to the logged-in application.

CSRF does not require the attacker to know the session ID. The browser sends the cookie automatically while the attacker tries to make the victim perform an unintended action.

Countermeasures:

- CSRF tokens bound to the session/transaction and verified on the server.
- Appropriate SameSite setting, usually Lax/Strict when application flows allow; None only when cross-site is genuinely required and must be Secure.
- Origin/Referer checking against a list of trusted origins.
- Never use GET for state-changing operations.
- Reauthentication/step-up for sensitive operations.

**HttpOnly does not prevent CSRF.** This attribute prevents ordinary JavaScript from reading the cookie, yet the browser still sends the cookie automatically. SameSite is an additional layer, not a complete replacement for CSRF protection.

## 12. Session Hijacking and Session Fixation

### Session Hijacking

An attacker obtains a valid session ID/cookie/token and uses it to send requests under the victim's session. Exposure sources may include:

- XSS or malware on the device.
- Cookies transmitted over an insecure channel.
- Tokens appearing in URLs, logs, analytics, or crash reports.
- Unprotected backups, extensions, or client storage.
- Compromised servers/proxies.

### Session Fixation

An attacker knows a session ID beforehand and tricks the victim into logging in using that same ID. If the server does not regenerate the ID after login, the attacker can reuse the ID.

### Controls by Root Cause

| Threat | Protection Layer |
| --- | --- |
| Predictable session ID | CSPRNG and high entropy. |
| Session fixation | Regenerate ID after login/privilege elevation; revoke old ID. |
| Network theft | Full TLS, Secure cookie, HSTS. |
| XSS reading cookies | HttpOnly, output encoding, CSP, script management. |
| CSRF | CSRF token, SameSite, Origin/Referer, and step-up. |
| Token leak | Keep tokens out of URLs/logs; protect storage and telemetry. |
| Post-logout session abuse | Server-side revocation and cache invalidation. |

Controls complement one another; no single cookie attribute addresses all session hijacking paths.

## 13. Binding Sessions to Devices and Token Binding

Some systems seek to reduce the risk of copied session IDs by binding tokens to a key or device. Examples:

- **mTLS-bound tokens:** tokens are tied to a client certificate; the resource server verifies the TLS connection and corresponding certificate.
- **DPoP:** the client creates a signed proof for the request using a private key; the server verifies the proof, method, URI, time, and proof identifier.
- **Device-bound credentials:** the private key is held in hardware or a protected area of the device, where supported by the platform.

These mechanisms reduce the value of merely copying a bearer token, though they do not protect if an attacker compromises the private key, runtime, or an unlocked device. IP address, user agent, and browser fingerprint are only **risk signals**, not absolute proof of device identity.

Do not enforce rigid bindings to IP or user agent without evaluating mobile users, VPNs, proxies, and network changes. Improper bindings can lock out legitimate users while failing to stop an attacker on the same device/network.

## 14. Handling Sessions When Credentials Change or Account Incidents Occur

A session was created from an earlier authentication event. When credentials or account status change, the system must decide which sessions remain valid:

- **Password change:** consider revoking other sessions or requiring re-login, especially after credential exposure incidents.
- **Adding/removing MFA or passkey:** notify the account owner; consider revoking old sessions if the operation occurred in an unusual context.
- **Certificate/API key revocation:** do not assume issued sessions/tokens automatically become invalid; handle according to the credential-session relationship in the architecture.
- **Account locked/disabled:** the verifier must reject the session or check account status per policy.
- **Account recovery:** issue a new session after the recovery workflow succeeds; consider revoking old sessions and related tokens.
- **Suspected session hijacking:** revoke the specific session or all account sessions, require reauthentication, and audit credential changes.

A session can outlive the credential used to create it if the system does not link their states. Therefore, define separate **credential revocation policies** and **session revocation policies**, specifying when a credential-layer event forces session revocation.

## 15. Pseudocode: Creating, Validating, and Revoking Session IDs

The pseudocode below illustrates server-side session logic. This is not production code:

~~~text
createAuthenticatedSession(principal, assurance):
    rawId = CSPRNG(16 bytes or more)
    verifier = secureSessionIdVerifier(rawId)

    record = {
        principalId: principal.id,
        tenantId: principal.tenantId,
        assurance: assurance,
        authenticatedAt: trustedClock.now(),
        lastSeenAt: trustedClock.now(),
        idleExpiresAt: calculateIdleExpiry(),
        absoluteExpiresAt: calculateAbsoluteExpiry(),
        status: "active"
    }

    sessionStore.insertUnique(verifier, record)
    return rawId

authenticateRequest(request):
    rawId = readSessionCookie(request)
    if rawId is missing:
        return unauthenticated()

    verifier = secureSessionIdVerifier(rawId)
    record = sessionStore.lookup(verifier)
    if record is missing or record.status != "active":
        return unauthenticated()

    if now >= record.idleExpiresAt or now >= record.absoluteExpiresAt:
        sessionStore.expireAtomically(verifier)
        return unauthenticated()

    if not accountIsActive(record.principalId):
        sessionStore.revokeAtomically(verifier)
        return unauthenticated()

    if policy.requiresStepUp(request, record.assurance, record.authenticatedAt):
        return stepUpRequired()

    if not authorizationAllows(record.principalId, request.resource, request.action):
        return forbidden()

    sessionStore.updateActivitySafely(verifier)
    return authenticatedPrincipal(record.principalId)

logout(request):
    rawId = readSessionCookie(request)
    if rawId exists:
        sessionStore.revokeAtomically(secureSessionIdVerifier(rawId))
    clearCookieWithMatchingAttributes()
    return success()
~~~

In real implementations:

- Use the framework's CSPRNG and cookie APIs; do not write custom ID generators.
- Protect the session store, backups, and read permissions; consider storing a verifier/hash instead of the raw ID.
- Check expiration using a trusted clock and handle concurrent idle-time updates.
- Rotate IDs on login or privilege elevation; the new ID must be stored and issued safely.
- Never log raw IDs; use a separate correlation ID for investigations.
- If using JWTs/stateless tokens, apply appropriate signature/claim validation and revocation mechanisms rather than assuming a session store exists.

## 16. Real-World Scenario: User Logged In From Multiple Devices

An employee uses a corporate laptop and a personal phone to access an internal portal. On each login, the server generates a distinct session ID:

| Session | Device | Status | Permissions |
| --- | --- | --- | --- |
| `S-A` | Corporate laptop | Active | Read and update records. |
| `S-B` | Phone | Active | Read records, cannot export data. |
| `S-C` | Lost old laptop | Revoked | No access permitted. |

Sessions must be separated so the user can revoke one device without necessarily signing out of all devices. However, if the account is compromised or a severe incident occurs, an administrator can revoke all sessions per policy.

### Design Decisions

1. **Generate a separate ID per login:** do not share one session ID across all devices.
2. **Bind session to principal and assurance:** the server knows which session authenticated via passkey and which requires step-up.
3. **Allow viewing and revoking devices:** show minimized labels/metadata and last activity timestamp; never display the session ID.
4. **Limit session count if needed:** prevent unbounded session creation; do not rely on this limit as the sole defense against attacks.
5. **Server-side revocation:** when the user chooses to sign out the old device, record `S-C` transitions to revoked and all verifiers must enforce it.
6. **Check permissions per request:** the phone session must not automatically inherit laptop permissions just because it belongs to the same principal.

### What If the Session Store Is Unavailable?

If the application requires querying the session store for verification, when the store is unavailable the server cannot be sure whether a session is still active or revoked. For sensitive resources, do not fail open by accepting cookies without checking. Return a temporary error, alert operations, and restore service. For low-sensitivity data, fallback decisions must still be defined upfront in the risk policy, not improvised during an incident.

## 17. Testing and Observing Session Identifiers

Key tests:

| Scenario | Expected Result |
| --- | --- |
| Consecutively generated session IDs | No sequential patterns or predictable relationships. |
| Login with an existing anonymous ID | Server issues a new ID and revokes the pre-login ID. |
| Client sends a self-chosen ID | Server rejects IDs not issued by the server. |
| Session ID appearing in URL | Tests must detect it; design eliminates this transport method. |
| Cookie sent over HTTP | Secure cookie is not sent; application enforces HTTPS. |
| JavaScript reading an HttpOnly cookie | Cannot read the value via standard APIs. |
| Session exceeds idle/absolute TTL | Request is rejected and reauthentication is required. |
| Logout followed by reusing old cookie | Server rejects the revoked session. |
| Two instances receive the same session | Both apply the authoritative state without creating different principals. |
| Valid session, disabled account | Request is rejected per policy. |
| Low-assurance session calling a sensitive action | Requires step-up; does not auto-elevate privileges. |
| Cache has not yet received revoke event | TTL/reconciliation bounds how long stale state is accepted. |
| Session ID written to logs | Pipeline/logging tests must detect and eliminate it. |

### Logs and Metrics

Events that can be logged:

- Session created, rotated, expired, revoked.
- Login successes/failures and authentication method at the necessary metadata level.
- Sessions rejected due to expiration, revocation, or disabled accounts.
- Step-up requested/completed/failed.
- Current device logout or all-session revocation.

Do not log raw session IDs, cookies, access tokens, or refresh tokens. Use a request ID or non-authenticating audit reference code.

Useful metrics:

- Active sessions per principal/tenant and device in aggregate.
- Rate of sessions expiring by idle vs. absolute timeout.
- Time from revocation commit until all instances reject the ID.
- Number of requests using revoked/expired sessions.
- Step-up success/failure rate and user impact.
- Confirmed or suspected session fixation/hijacking incidents.

IP, location, and user agent should be minimized and used as risk signals, not as the sole identifier of a session.

## 18. Session Identifier Design Checklist

- [ ] Session IDs are generated by a CSPRNG, with high entropy and unpredictability.
- [ ] IDs are opaque and contain no user ID, email, role, or sensitive data.
- [ ] Session IDs are treated as bearer credentials and excluded from logs/URLs/analytics.
- [ ] Web cookies use Secure, HttpOnly, SameSite, and appropriate Domain/Path scope.
- [ ] Entire flow uses HTTPS/TLS; authentication cookies are never sent over HTTP.
- [ ] IDs are regenerated after login and privilege elevation; session fixation is prevented.
- [ ] Idle timeout, absolute timeout, and risk-based step-up intervals exist.
- [ ] Logout/revocation is enforced server-side; client cookies are deleted properly.
- [ ] Shared session store/cache has clear consistency, TTL, and invalidation mechanisms.
- [ ] Policies define how disabled accounts or revoked credentials affect sessions.
- [ ] APIs validate sessions and check authorization on each resource/action.
- [ ] CSRF protection is present when browsers send cookies automatically.
- [ ] Capability exists to view/revoke sessions per device and respond to incidents.
- [ ] Tests cover replay, fixation, hijacking, timeouts, cache lag, and session store failures.

## 19. Self-Check Questions

**Question 1.** Why shouldn't a session ID be a user ID or email?

**Hint:** User IDs/emails are usually non-secret and predictable; a session ID is a bearer credential that must be random, unpredictable, and non-identifying.

**Question 2.** Why must the server generate a new session ID after login?

**Hint:** To prevent session fixation: an attacker cannot continue using a previously known anonymous ID after the victim authenticates.

**Question 3.** Does HttpOnly prevent CSRF?

**Hint:** No. The browser still sends the cookie automatically; CSRF tokens, SameSite, and appropriate Origin/Referer checks are required.

**Question 4.** Why must logout revoke the session on the server?

**Hint:** A stolen copy of the cookie can still be used if the server continues accepting the session ID.

**Question 5.** How do opaque session IDs and JWTs differ regarding revocation?

**Hint:** Opaque IDs typically check server-side state, making revocation easier; self-contained JWTs can remain valid until `exp` without a denylist, introspection, or supplemental state mechanisms.

**Question 6.** If the session store fails, why shouldn't cookies be accepted by default?

**Hint:** The server cannot verify active/revoked/expired status; failing open could allow revoked sessions to continue accessing resources.

## 20. Key Takeaways

**A session identifier is a server-issued random value used to identify an authenticated session; in a bearer model, anyone holding a valid ID can use the session.** Therefore, the ID must be unpredictable, opaque, transmitted over TLS, stored in protected cookies, kept out of URLs/logs, rotated after login/privilege elevation, and revocable server-side. Sessions require idle/absolute timeouts, per-request authorization checks, CSRF protection, and state synchronization in distributed systems. Credentials verify the user at login time; the session ID maintains trust state afterward and must be protected as its own credential.
