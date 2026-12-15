# Session Establishment — Establishing an Authenticated Session

A user enters the right password, completes MFA, or succeeds with a passkey. What happens **immediately afterward** so subsequent HTTP requests are recognized as coming from the same user? The server must perform **session establishment**: converting a verified authentication event into a usable, secure login state bound to the right principal and controlled throughout its lifetime.

This step is notoriously prone to bugs even when password checking or cryptographic signatures are implemented properly. For example, if the application reuses a session ID known to an attacker before login, the attacker can hijack the session (*session fixation*). If the server issues a login cookie before verifying MFA, someone who has not finished authentication can invoke high-assurance APIs. If the authentication result belongs to account A yet the session is assigned `userId` B sent by the client, the application recognizes the wrong principal.

Within the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, this lesson places **Session establishment** inside the broader authentication flow: credentials, passwords, MFA, passkeys, certificates, OIDC, tokens, sessions, and account recovery. The goal is modeling trust boundaries, preventing phishing, replay, and login abuse, and designing secure authentication flows from evidence verification through an active, usable session.

## 1. What is an authenticated session and when is it established?

An **authenticated session** is a time-bounded association between a sequence of requests and an authenticated **principal**. A session typically uses an unpredictable ID or a mechanism carrying session proof; server-side, it binds to the account, tenant, authentication timestamp, assurance level, and revocation state.

Distinguish commonly confused artifacts:

| Artifact | Role | Key takeaway |
| --- | --- | --- |
| **Credential** | Evidence or means to verify a principal | Passwords, passkeys, certificates, and OTPs are not session IDs |
| **Authentication transaction** | In-progress login transaction | Holds challenge, MFA state, CSRF/state/nonce; may not yet create an authenticated session |
| **Authentication event** | Point-in-time verification outcome | Must verify exact subject, transaction, RP/issuer, and assurance level |
| **Authenticated session** | Persistent login state across multiple requests | Created only after all auth conditions pass, bound to a trusted subject |
| **Session cookie** | Transport mechanism carrying the session ID between browser and server | Cookie carries a secret ID; it does not prove the session is still valid on its own |
| **Access token** | Credential to invoke APIs with specific scopes/permissions/lifetime | Can be a bearer token; not synonymous with a traditional web session |
| **OIDC ID token** | Message informing the client of an authentication outcome from an IdP | Never use an ID token in place of an access token to call APIs |

**Session establishment differs from credential authentication.** The verifier answers "is this evidence valid for the principal under evaluation?". The session management component answers "from now on, which requests count as coming from that principal, for how long, and how can recognition be terminated?". These two decisions must connect without allowing the client to swap identities.

### Security invariants to preserve

1. **Exact principal:** `subjectId`/`tenantId` on the session comes from server-verified authentication results, never from form fields, query strings, headers, or unverified JWTs.
2. **Sufficient authentication level:** a session receives only privileges matching completed steps; a session awaiting MFA must never count as a full login session.
3. **Fresh, unpredictable ID:** a new session ID is generated via CSPRNG upon transitioning from unauthenticated to authenticated, with high entropy, never inheriting an ID known to another party.
4. **Lifetime and status bounds:** every use evaluates validity, idle timeout, maximum lifetime, account status, and policy-based revocation.
5. **Channel and storage protection:** session IDs never appear in URLs, logs, or unprotected channels; cookies and session stores enforce appropriate protections.
6. **Independent authorization:** being logged in does not grant access to every resource or action.

## 2. Trust boundaries and participating actors

Consider a web application with a login server and a shared session store:

| Component | What is trusted? | What is NOT trusted? |
| --- | --- | --- |
| Browser or mobile client | Can send requests, store and present credentials or cookies | Client-set `userId`, `role`, `mfaPassed`, session ID, or headers are never authentication proof |
| Authenticator / IdP | Can produce protocol-defined evidence | Must verify exact issuer, RP, challenge, audience, and policy before trusting results |
| Authentication verifier | Validates evidence and closes the transaction | Must never assign users by unverified email or unbound parameters |
| Session manager | Issues IDs, binds principal, tracks state and revocation | Must never mint high-privilege sessions before the auth verifier reports success |
| Session store | Maps session ID → session metadata | Requires access control, consistency, TTL, encryption, and tamper protection |
| API/gateway | Reads and validates session/token, enforces permissions | Must never trust principal headers sent directly by the client |

Trust flows across boundaries: **client → verifier → session manager → session store → API**. When proxies or gateways sit in front, clearly define which component validates cookies/tokens and which merely receives identity over an authenticated internal link. If an app reads `X-Authenticated-User` from a proxy, the proxy must strip any identically named client-supplied headers, and only the trusted service may forward it to the backend.

## 3. Server-side session establishment workflow

A typical workflow has six stages:

1. **Start login transaction.** The server creates short-lived transaction state (challenge, CSRF guard, `state`/`nonce`, or expected account info if needed), bound to the client or auth flow. This state does not represent an authenticated session.
2. **Receive and verify evidence.** Passwords are checked by the verifier, passkeys via WebAuthn, or federated results via OIDC/SAML. The server checks cryptographic material, lifetime, freshness, context, and anti-abuse policy.
3. **Complete mandatory factors.** When MFA is required, verify all factors and confirm they belong to the **same account and same transaction**. Issue a full session only afterward; while waiting, allow only minimal access needed to finish login.
4. **Check subject status.** Confirm the account exists and is active, belongs to the right tenant, is not locked/deleted, and is eligible for a session. With IdP federation, map verified identity onto a stable internal account.
5. **Issue a fresh session.** Generate an unpredictable session ID, persist the record server-side, invalidate the pre-auth session ID per policy, set lifetime and assurance level. Deliver the cookie over HTTPS with appropriate protective attributes.
6. **Process subsequent requests.** Each subsequent request looks up or verifies the session, checks expiration/status, builds the authenticated principal, and enforces API authorization.

```mermaid
sequenceDiagram
    participant B as Browser
    participant V as Auth verifier
    participant M as Session manager
    participant S as Session store
    participant A as Business API
    B->>V: Start login
    V-->>B: Short-lived transaction/challenge
    B->>V: Evidence + MFA if required
    V->>V: Verify subject, transaction, policy
    alt Fully authenticated and account eligible
        V->>M: VerifiedPrincipal + auth context
        M->>S: Create new session ID and record with TTL
        S-->>M: Write succeeded
        M-->>B: Protected Set-Cookie with opaque ID only
        B->>A: Request with cookie
        A->>S: Lookup ID, check status and lifetime
        S-->>A: Subject, tenant, auth context
        A->>A: Authorize resource and action
        A-->>B: Result if permitted
    else Missing factors or verification failed
        V-->>B: Continue restricted flow or reject
    end
```

The diagram depicts server-side sessions with cookies. In architectures using self-contained tokens, session-store lookups may be replaced or supplemented by token verification and policy status checks; the goal of binding principal and permissions remains identical.

## 4. Session IDs and cookies: the most common source of security bugs

### 4.1. What should a session ID look like?

A session ID should be an **opaque** string containing no email, sequential user number, role, or guessable timestamp. Generate IDs via CSPRNG with high entropy, such as 256 random bits; never derive them from timestamps or hashes of `userId`. There is zero security benefit in exposing internal structure to the client.

`session_id` is a **bearer credential**: anyone holding a valid ID can usually exercise the session while active. Protect it as a secret: keep it out of logs, analytics, URLs, error messages, or query parameters; lock down the session store, and consider storing a hash of the ID to limit database-leak impact depending on architecture.

### 4.2. Browser cookie configuration

Example session-setting header (illustrative values only):

```http
Set-Cookie: __Host-sid=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

| Attribute | Meaning | Guidance |
| --- | --- | --- |
| `Secure` | Browser sends cookie only over HTTPS (under applicable rules) | Mandatory for login cookies in production HTTPS |
| `HttpOnly` | Blocks standard JavaScript from reading the cookie | Reduces direct cookie theft via XSS; **does not block all XSS impact** |
| `SameSite=Lax` | Restricts sending cookies in certain cross-site requests | Helps mitigate CSRF, though does not replace all CSRF controls |
| `SameSite=Strict` | Stronger cross-site restriction | Fits some products; watch external inbound navigation |
| `SameSite=None; Secure` | Allows cross-site sending when app model demands | Raises need for CSRF controls and browser constraints; requires `Secure` |
| `Path=/` | Scopes cookie path to host root | Required for `__Host-` prefix |
| Omit `Domain` with `__Host-` | Restricts cookie strictly to the issuing host | Cuts subdomain risk; `__Host-` requires `Secure`, `Path=/`, and no `Domain` |
| `Max-Age`/`Expires` | Controls browser cookie persistence | **Does not replace** server-side TTL and revocation policy |

Cookies can outlive or expire before the server-side session. The server is always authoritative on whether a session remains active. On logout, send a clearing cookie with matching name, `Path`, and scope, while **invalidating the session server-side**. Clearing cookies client-side alone is never enough.

**CSRF:** because browsers attach cookies automatically, state-changing APIs need proper CSRF defenses, such as CSRF tokens and `Origin`/`Referer` checks per architecture. `SameSite` is an extra layer; never use `GET` requests for sensitive state changes. Login flows also require **login CSRF** protection so victims aren't forced into attacker-chosen accounts.

**TLS:** `Secure` cookies do not replace consistent HTTPS enforcement, trusted proxy setup, proper HSTS, and backend link protection. Avoid accidentally writing session IDs into gateway access logs or traces.

### 4.3. Preventing session fixation via ID rotation

Suppose an attacker causes a victim's browser to hold session ID `S0` before login. If after authentication the server merely flips `authenticated=true` on record `S0`, the attacker who already knows `S0` can hijack the victim's session.

Solution: **rotate the session ID across authentication boundaries**. If a pre-login session holds a shopping cart or CSRF token, carry over only explicitly permitted data, never self-asserted principal/role attributes. Destroy or invalidate `S0`, mint a fresh ID `S1`, and bind the authenticated subject. Also consider rotating IDs upon privilege escalation or completing step-up.

```text
Before login:     S0 → anonymous; zero personal access
Login succeeds:   verify credential (+ MFA) → issue S1
After login:      S1 → subject=user_42; tenant=org_a; auth_time=t
                  S0 → invalid / cannot become an authenticated session
```

Never trust client-chosen session IDs. APIs or frameworks must control issuance and rotation; if a cookie references a missing store entry, treat it as invalid rather than auto-creating a privileged principal.

## 5. Session data example and Java pseudocode

A session store might hold this minimal structure:

| Field | Purpose |
| --- | --- |
| `sessionIdHash` or lookup key | Identifies session from random ID, curbing secret exposure if store leaks |
| `subjectId`, `tenantId` | Properly scoped, verified internal principal |
| `createdAt`, `authenticatedAt` | Supports lifecycle tracking and re-authentication decisions |
| `lastActivityAt`, `idleExpiresAt`, `absoluteExpiresAt` | Enforces idle timeout and maximum lifetime |
| `amr`/`acr` or internal assurance level | Records verifier-confirmed auth methods/strength |
| `authVersion`/`revokedAt` | Supports invalidation when account or auth factors change |
| `deviceLabel`, risk metadata if needed | Helps users manage sessions and spot anomalies; minimize collection |

Exact schemas vary by application. Protect the session store from unauthorized modification; if using distributed caches, replicas must respect TTL and revocation policies.

The pseudocode below illustrates control order, **not copy-paste production Spring Security code**. Password, MFA, OIDC, or WebAuthn verification belongs in dedicated components.

```java
SessionIssueResult completeLogin(
    String loginTransactionId,
    AuthenticationEvidence evidence,
    AnonymousSession previousSession
) {
    // Verifier checks evidence, challenge, anti-replay, exact subject,
    // exact tenant/issuer, and consumes transaction once when valid.
    VerifiedAuth result = authVerifier.verifyAndConsume(
        loginTransactionId, evidence
    );
    if (result == null) throw new AuthenticationFailed();

    if (result.requiresMoreFactors()) {
        // Permit only MFA continuation endpoints with restricted state.
        return continueRestrictedAuthenticationFlow(result);
    }

    Account account = accounts.findActive(
        result.tenantId(), result.subjectId()
    );
    if (account == null || !policy.canEstablishSession(account, result)) {
        throw new AuthenticationFailed();
    }

    String newId = secureRandomOpaqueSessionId(); // CSPRNG, high entropy.
    SessionRecord session = SessionRecord.create(
        newId,
        account.subjectId(),
        account.tenantId(),
        result.authenticatedAt(),
        result.authenticationMethods(),
        policy.idleTimeout(),
        policy.absoluteLifetime(),
        account.authVersion()
    );

    // Persist before issuing cookie; if storage fails, establish no session.
    sessionStore.insertWithTtl(session);
    if (previousSession != null) {
        sessionStore.invalidate(previousSession.id());
    }
    audit.recordWithoutSecrets("SESSION_ESTABLISHED", session.metadata());

    return issueSecureHttpOnlyHostCookie(newId); // HTTPS, Path=/, SameSite.
}

AuthenticatedPrincipal authenticateRequest(String presentedSessionId) {
    SessionRecord session = sessionStore.lookup(presentedSessionId);
    if (session == null || session.revoked() || session.isExpired(now())) {
        throw new Unauthorized();
    }
    Account account = accounts.findActive(
        session.tenantId(), session.subjectId()
    );
    if (account == null || account.authVersion() != session.authVersion()) {
        throw new Unauthorized();
    }
    return new AuthenticatedPrincipal(session.subjectId(), session.tenantId());
}
```

**Implementation notes:** `sessionStore.insertWithTtl`, `invalidate`, and cookie issuance must handle failures/races so old sessions cannot be escalated mid-transition. `authenticatedAt` must come from a trusted verification result. When sensitive operations require re-authentication, policy must evaluate actual timestamp and assurance level rather than treating any existing session as sufficient. APIs must still enforce resource authorization after constructing the principal.

With **Spring Security**, use the framework's session management, session fixation protection, security context persistence, and CSRF protection properly configured. Never manually populate `SecurityContext` from a form parameter as if login succeeded, and never disable built-in protections merely to make login work.

## 6. Sessions with MFA, passkeys, and federated login

### 6.1. Multi-step login: pending state is not a complete session

In password + TOTP flows, the password may pass while MFA remains incomplete. The server should maintain a **pending-MFA transaction** with a short TTL and an ultra-narrow endpoint set such as `POST /mfa/verify`. Preferably issue no full authenticated session until MFA succeeds. If a temporary cookie is used, it must represent **pre-authenticated state only**, granting zero access to personal data APIs or security settings.

TOTP codes must be checked against the exact subject and transaction with attempt limits; depending on policy, record accepted timesteps to prevent replay. Upon success, **replace the pre-auth ID** with a fresh full-assurance session rather than flipping a client-controlled flag.

Passkeys/WebAuthn deliver strong authentication when the verifier checks challenge, signature against registered public key, origin, RP ID, and UP/UV flags per policy. Whether a passkey satisfies a given assurance tier depends on policy and actual verified flags, not merely a "logged in with passkey" label. Regardless of method, map verified output to an internal subject before issuing a session.

### 6.2. OIDC: from callback to internal session

Web apps logging in via an identity provider typically use **Authorization Code Flow** with PKCE where appropriate:

1. The app initiates a transaction with `state` preventing CSRF/callback injection and PKCE; creates `nonce` when required by the OpenID Connect flow.
2. The user authenticates at the IdP and the browser returns to the callback; the app checks `state` and transaction binding before exchanging the authorization code over a protected channel.
3. The app verifies the ID token or equivalent auth result: signature, `iss`, `aud`, lifetime, `nonce` when applicable, and additional constraints. Never use unverified `email` as a sole account-linking key; use `(iss, sub)` as the IdP identity foundation.
4. Map to the internal subject in the right tenant, verify the account is active, and inspect `auth_time`/`acr`/`amr` if policy requires a specific assurance level or freshness.
5. **Create a fresh app session** and protective cookie; never treat redirects or URL parameters as sufficient proof to open a session. Never use an ID token as an API access token.

Every time the app establishes a session, ensure the callback truly belongs to a login transaction **initiated by that same client**; otherwise attackers can exploit login CSRF or **account mix-up**. With multiple IdPs, verify the expected issuer and matching callback endpoint explicitly.

### 6.3. Re-authentication (step-up) inside an active session

A session valid for viewing a profile is not necessarily sufficient to add a passkey, change a recovery email, or delete an account. The app can demand stronger authentication close to the action. After step-up, update assurance level and `authenticatedAt` **from the newly verified authentication event**, optionally rotate the ID to guard privilege boundaries, and check authorization for the sensitive action.

Never accept `mfaPassed=true` from the client, and never let session A's step-up result attach to session B. Step-up transactions must bind to subject, session, action if needed, and expiration.

## 7. Session cookies vs. tokens across architectures

| Architecture | Per-request proof | Strengths | Special considerations |
| --- | --- | --- | --- |
| **Server-side session** | Cookie holding opaque session ID; server queries store | Direct revocation/state changes | Store availability, caches/replicas, cookie CSRF |
| **Self-contained access token** | Bearer JWT or signed token; API validates claims | Fits distributed APIs, cuts session lookups in some cases | Revoking before `exp` needs extra mechanisms; check `iss`, `aud`, `exp`, signature |
| **Opaque access token** | Bearer token introspected or looked up at AS | Supports centralized validity control | Latency, caching, and introspection availability |
| **Backend for Frontend (BFF)** | Browser holds session cookie with BFF; BFF manages API tokens | Keeps access tokens out of client JavaScript | Protect cookies/CSRF, BFF, and internal token store |

**An access token is not automatically a web session.** An unexpired JWT can keep working at APIs after logout if APIs check only signature and `exp`. To cut access early, design a suitable revocation strategy: short lifetimes, account/session status checks, `jti` denylists, introspection, or checked auth versions. Refresh tokens require secure storage, expiration, revocation, and rotation/reuse detection per policy.

**Do not store long-lived access tokens in `localStorage` merely for easy JavaScript access.** Storage choices must weigh XSS/CSRF threat models, client type, refresh mechanics, and storage trust. For web apps, `HttpOnly` cookies or BFF patterns are often preferred; for mobile, use OS-backed secure key storage where suitable.

## 8. Session lifecycle after establishment

Sessions must be managed from creation through termination. Secure establishment without secure teardown still leaves accounts vulnerable to hijacking.

```mermaid
stateDiagram-v2
    [*] --> PRE_AUTH: Start login
    PRE_AUTH --> AUTHENTICATED: Evidence passes + issue fresh ID
    PRE_AUTH --> ABANDONED: Expired / canceled
    AUTHENTICATED --> REAUTH_REQUIRED: Sensitive step or high risk
    REAUTH_REQUIRED --> AUTHENTICATED: Step-up passes, update assurance
    AUTHENTICATED --> REVOKED: Logout / admin lock / security event
    REAUTH_REQUIRED --> REVOKED: Risk detected
    AUTHENTICATED --> EXPIRED: Idle / absolute timeout
    REAUTH_REQUIRED --> EXPIRED: Timed out
    REVOKED --> [*]
    EXPIRED --> [*]
    ABANDONED --> [*]
```

### Expiration policies

- **Idle timeout:** session expires after a period without valid user activity. Avoid extending lifetime via background polling requests that do not reflect real activity if contrary to policy.
- **Absolute timeout:** caps total session duration regardless of activity, forcing re-authentication upon expiry.
- **Reauthentication timeout:** sensitive actions require sufficiently fresh authentication evidence, often shorter than the overall session lifetime.
- **Remember me / trusted devices:** a distinct policy requiring revocation controls, scope limits, and risk awareness if a device is lost or shared.

No single timeout pair suits every application. Banking, admin portals, and forums carry different risk profiles. Specific limits should reflect data sensitivity, roles, devices, risk detection, and hijack impact.

### Logout and revocation

Logout must invalidate the session server-side (and associated refresh tokens if policy requires) before relying on clearing browser cookies. Consider **log out all devices**, per-device/session revocation, and automatic revocation on account deletion, lockout, or critical credential changes.

Never assume deleting a cookie makes issued API access tokens vanish. Explicitly design token revocation latency and guards for sensitive requests post-logout. If the session store or status checker goes unreachable, sensitive APIs should apply appropriate **fail-closed** policies rather than blindly accepting unverified sessions.

### Multiple sessions and permission changes

A user may log in concurrently on multiple browsers. Policy must define session caps, device-list visibility, and which sessions require re-authentication or revocation when passwords, roles, or tenants change. If roles are cached in sessions, prevent stale role data from granting access after an admin revokes it. Evaluate current permissions at enforcement points or use invalidation with an explicitly accepted delay.

## 9. Common mistakes in session establishment

| Design flaw | Exploit scenario | Primary mitigation |
| --- | --- | --- |
| **Session fixation** | Attacker knows ID pre-login and keeps using it after victim signs in | Issue fresh ID on auth state change; invalidate old ID |
| **MFA authentication bypass** | Full session issued after password before OTP completes | Separate pending-MFA transactions from full sessions; restrict pre-auth endpoints |
| **Wrong subject/tenant mapping** | A's credentials mint a session for request-supplied `userId` B | Take subject and tenant from trusted verifier, validate account |
| **Exposed session ID** | ID appears in URLs, logs, or is read by XSS JS | Opaque IDs, `Secure`/`HttpOnly` cookies, no secret logging, XSS defense |
| **Login CSRF/account mix-up** | Victim forced into a session for an attacker-chosen account | Protect login transactions, `state`/`nonce`/PKCE, check issuer and subject |
| **Callback/challenge replay** | An auth outcome is replayed to open a second session | Short-lived, single-use challenges/transactions, verify bindings and TTL |
| **Cookie CSRF** | Foreign site triggers sensitive actions from logged-in browser | CSRF tokens, `Origin` checks, sensible `SameSite`, no state change via GET |
| **Token valid after logout** | APIs keep accepting unexpired JWTs | Proper TTL/revocation policy, introspection, or status checks |
| **Improper header trust** | Client injects `X-User-ID` past a reverse proxy | Strip client headers, authenticate proxy → backend link, validate principal |
| **Distributed cache lag** | One replica revokes, another serves stale cache | Shared store/invalidation, bounded cache TTLs, test races and revocation lag |

**Phishing** prior to session establishment can still hand an attacker a legitimate auth event if a user enters passwords/OTPs on a fake page. Passkeys/WebAuthn reduce phishing via RP/origin binding. Regardless of method, session establishment must validate context and bind to the exact principal; no cookie attribute can fix broken authentication earlier in the flow.

## 10. Testing session establishment designs

Test cases should verify both happy paths and invalid state transitions.

| Scenario | Expected outcome |
| --- | --- |
| Login with valid credentials, MFA complete | **Fresh ID** issued, bound to exact subject/tenant, protected cookie |
| Anonymous session `S0` exists pre-login | Post-login only `S1` holds privileges; `S0` is never promoted |
| Valid password, wrong or missing MFA | No full session; restricted auth state only |
| Replaying spent OTP/challenge/callback | Replay rejected per protocol and policy |
| A's credential sent with `userId=B` in body | No session created for B |
| OIDC callback with bad `state`, wrong issuer, or ID token wrong audience | No session issued |
| Valid OIDC token from another tenant | Never mapped into active login without valid linkage |
| Cookie missing `Secure`/`HttpOnly` or overly broad scope | Configuration tests flag violation |
| API access after idle/absolute timeout | Unauthenticated; must log in again |
| Revoked session with cookie still presented | API rejects, never silently restores session |
| Account locked/deleted after session creation | API honors account status and cuts access per policy |
| Session A's step-up submitted with session B | Does not elevate B's assurance |
| Session store write fails during login | No authenticated session cookie issued |
| Concurrent login/logout/revocation across replicas | Stale sessions never unexpectedly regain validity |
| Security testing for XSS or CSRF | `HttpOnly` cookie unreadable via normal JS; sensitive actions have CSRF/XSS defenses |

### Practical exercise

A Java application receives `POST /login` and runs:

```java
// Intentionally flawed example, DO NOT use in production.
HttpSession session = request.getSession();
if (passwordVerifier.matches(username, password)) {
    session.setAttribute("userId", request.getParameter("userId"));
    session.setAttribute("loggedIn", true);
}
// UI prompts for OTP afterward, yet APIs only check loggedIn.
```

The app uses a session cookie without `Secure`, allows sessions to persist 30 days with no idle timeout, and logout clears only the client cookie. Find at least five defects and fix the flow.

**Solution guidance:**

1. Never grant a privileged session immediately after password when MFA is mandatory; maintain only a short-lived pending-OTP transaction bound to the exact account with attempt limits.
2. Never use `userId` from form parameters; obtain subject from the verifier and validate tenant/account after all factors complete.
3. Rotate session ID after authentication (and privilege elevation where appropriate), invalidating the pre-auth ID to stop session fixation.
4. Issue cookies over HTTPS with `Secure`, `HttpOnly`, narrow host/path scope, sensible `SameSite`, and CSRF protection.
5. Enforce idle/absolute timeouts, check account and session status at APIs, and authorize each operation.
6. Logout must revoke the session server-side and enforce policies on issued refresh/access tokens before clearing client cookies.
7. Test races, MFA replay, login CSRF, stale-session requests, and session-store unavailability.

## 11. Self-check questions

1. **Why is password verification alone insufficient to consider a session safely established?** Because mandatory factors, exact subject, account status, and issuing a fresh protected session ID are still required.
2. **When does session fixation happen?** When a session ID known to an attacker beforehand remains the privileged session ID after the victim authenticates. The primary fix is rotating the ID and invalidating the old one across authentication boundaries.
3. **Are `HttpOnly` and `SameSite` cookies enough to stop all attacks?** No. `HttpOnly` does not stop every XSS impact; `SameSite` does not replace full CSRF defenses, authentication, and authorization.
4. **Why must OIDC callbacks bind to a transaction initiated by the app?** To prevent injecting someone else's login result, login CSRF, replay, and provider or account confusion.
5. **Does logging out immediately invalidate issued JWT access tokens?** Not by default; dedicated lifetime and revocation policies are required.
6. **Can account A's session complete step-up for account B?** No. Step-up results must bind strictly to the exact principal, session, and action.

**Key takeaway:** **Session establishment** bridges a trusted authentication outcome and subsequent requests. A sound design **waits for complete evidence, binds the right subject/tenant, mints a fresh unpredictable session ID, protects cookies/channels, enforces lifetimes, and ensures every API checks session status and access permissions**. Defenses against phishing, replay, session fixation, CSRF, and session revocation must form one cohesive chain from login to logout.
