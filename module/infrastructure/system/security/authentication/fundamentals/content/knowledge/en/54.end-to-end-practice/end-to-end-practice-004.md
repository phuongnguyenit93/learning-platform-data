# Session Design

A **session** is the mechanism that maintains authentication context across multiple independent requests. After a user signs in successfully, the system must recognize subsequent requests belonging to the same session, determine whether the session is still valid or expired, enforce appropriate permissions, and allow the user to terminate or revoke sessions when needed.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, sessions connect credential verification outcomes to post-login actions. A secure session design must protect identity, authentication assurance level, trust boundaries, and revocation state. It needs to behave consistently when users change passwords, enable MFA, lose a device, sign in across multiple browsers, switch service regions, or request logout.

A session ID is typically a random, unpredictable value returned by the browser in a cookie. That value is a bearer credential: anyone who obtains a valid session ID may be able to use the session. Protecting sessions is therefore just as critical as protecting passwords or access tokens. A session must never contain passwords, MFA seeds, or unnecessary secrets; it should hold only the identifier and minimal context required for access decisions.

## 1. Distinguishing Identity, Authentication, Session, and Authorization

These four concepts are related but do not replace one another:

- **Identity:** the principal recognized by the system, e.g., user `user-482` or workload `billing-worker`.
- **Authentication:** the process of verifying proof to establish the principal. Passwords, passkeys, certificates, and MFA may participate in this process.
- **Session:** time-bounded context allowing the system to associate post-authentication requests with the authentication outcome and related state.
- **Authorization:** deciding which actions on which resources a principal is permitted to perform at a given time.

A successful login does not mean the user is allowed to perform every action throughout the session's lifetime. Permissions can change; accounts can be locked; roles can be revoked; a session may require re-authentication before sensitive operations. Every request must be evaluated against current policy and appropriate context.

### 1.1. A Session Is Not Equivalent to a Cookie

A cookie is a browser mechanism for storing and sending data by domain/path and configured attributes. A session is the concept of authentication state or application context.

One cookie may hold an opaque session ID pointing to server-side state. Another cookie may hold a signed self-contained token. Conversely, a session may be identified by headers or native app mechanisms. You must therefore evaluate the contents, privileges, and lifecycle of the authentication data rather than merely looking at cookie names.

### 1.2. Session vs. Access Token and Refresh Token

| Component | Role | Characteristics |
|---|---|---|
| Session ID | Reference to an application session | Usually opaque, random, sent in a cookie or header |
| Access token | Carries access rights to an API/resource server | Has scope/audience/expiry; may be JWT or opaque token |
| Refresh token | Requests a new access token | Typically longer-lived than access token; requires rotation/reuse detection |
| ID token | Assertion of authentication outcome in OIDC | For the client to recognize the login event; not an access token |
| Cookie | Browser storage and transport mechanism | Has domain, path, `Secure`, `HttpOnly`, `SameSite` attributes |

An application may use a server-side session to maintain login state and short-lived access tokens to call APIs. This is a hybrid architecture. It must clearly define which component owns timeout, logout, revocation, and re-authentication.

## 2. Choosing a Session Model

No single model fits every application. Choose based on client type, number of services, revocation requirements, operational capability, and risk level.

### 2.1. Server-Side Session (Opaque Session)

The application generates a random session ID, sends it to the client, and stores session state in a server-side data store. Every request carries the session ID; the application looks up state and decides whether to accept it.

**Advantages:**

- Revoking a session takes effect once state is updated and verification points see the change.
- Can store login state, assurance level, authentication time, device, and policy version.
- Client holds only an opaque identifier and never needs to decode session data.
- Well-suited for web applications using browser cookies.

**Costs and Risks:**

- Requires an available, scalable session store.
- Each request may require querying a cache or database.
- Consistency must be handled when multiple instances update or revoke sessions concurrently.
- If the session store is exposed, still-valid session IDs could be abused without additional layers of defense.

### 2.2. Self-Contained Token

A token like a JWT contains signed claims that verifiers can validate via signature and claims without querying a session store on every request.

**Advantages:**

- Distributed verification can reduce dependence on a central state store.
- Tokens can be used across multiple services per defined audience and scope.
- Verifiers can check signatures using distributed public keys.

**Costs and Risks:**

- Immediate revocation is harder if verifiers do not check external state.
- Claims in a JWS are typically readable; signing is not encryption.
- Permission or account status changes may not immediately reflect in issued tokens.
- Requires managing signing keys, JWKS, expirations, issuer, audience, and algorithms.
- Stolen bearer tokens can be used until expiration or interception by a revocation mechanism.

A JWT is not a session store. Do not stuff entire user profiles or sensitive data into tokens simply to avoid database queries.

### 2.3. Hybrid Architecture

A common pattern has the browser holding an opaque session cookie; the backend stores the session; and the backend calls APIs with short-lived access tokens or internal tokens. A Backend-for-Frontend (BFF) can retain tokens server-side and issue only a session cookie to the browser.

This pattern keeps long-lived access tokens out of JavaScript, but the BFF becomes a critical component to protect, scale, and test. CSRF defenses for cookie-authenticated operations, origin checks, and session cookie protections are mandatory.

### 2.4. Model Selection Table

| Need | Commonly Suitable Model | What to Control |
|---|---|---|
| Traditional web app | Opaque server-side session | Cookies, CSRF, session store, fixation |
| SPA with dedicated backend | BFF and opaque session | Cookies, CSRF, tokens kept server-side |
| API for multiple clients | OAuth access token | Audience, scope, expiry, sender constraint/revocation |
| Internal microservices | Workload identity and short-lived tokens | Service-to-service auth, audience, key rotation |
| Fast session revocation needed | Server-side state or token introspection | Revocation propagation latency |
| Offline verification needed | Short-lived self-contained token | Permission limits, key lifecycle, and token theft risk |

Decisions must be recorded in architecture docs and runbooks. Individual teams should not pick token or session storage mechanisms ad hoc without shared rules.

## 3. Session Data Model

A session should store enough information to make access decisions and manage lifecycle without duplicating the entire identity profile.

A record may include:

| Field | Purpose |
|---|---|
| `session_id_hash` | Session identifier stored as hash/HMAC value |
| `subject_id` | User or workload owning the session |
| `created_at` | Session creation timestamp |
| `authenticated_at` | Timestamp of most recent qualifying authentication |
| `last_seen_at` | Timestamp of most recent activity |
| `idle_expires_at` | Idle expiration deadline |
| `absolute_expires_at` | Absolute expiration deadline |
| `auth_methods` | Methods used, e.g., passkey and MFA |
| `assurance_level` | Verified assurance level |
| `auth_time` | Authentication time per protocol semantics |
| `device_label` | Application-managed device label, not proof of identity |
| `session_version` | Version or epoch to detect stale state |
| `status` | `active`, `revoked`, `expired`, or internal equivalent |
| `revoked_at` | Revocation timestamp if applicable |
| `revocation_reason` | Normalized reason without secrets |

There is no need to store full User-Agent or IP as trusted identity attributes. Minimized metadata may be stored for anomaly detection per privacy policy. User-Agents are easily spoofed; IPs can change across mobile networks, VPNs, or proxies.

### 3.1. Session IDs Must Be Unpredictable

Session IDs must be generated using a CSPRNG with sufficient entropy (typically at least 128 bits, with many systems choosing 256 bits) and carry no predictable user info, email, permissions, or creation timestamp.

Illustrative opaque structure:

~~~text
s_7xQw...random-value...
~~~

This is only illustrative; never use example strings as real session IDs. Never construct session IDs from database sequences, timestamps, usernames, or hashes of public data.

You may store a hash or HMAC of the session ID in the session store to reduce impact if the database is read unauthorizedly. When doing so, ensure efficient lookups and proper HMAC key management. Regardless of storage format, the session ID sent to the client must remain secret and never be logged.

### 3.2. Sessions Are Not Credential Storage

Do not store passwords, TOTP seeds, private keys, recovery codes, or client secrets in sessions. If temporary authentication state is needed for a transaction, use a separate state record with a short TTL, restricted purpose, and single-use consumption.

Do not put unnecessary personal data into sessions. Keep a stable subject ID and look up current attributes when evaluating permissions.

## 4. Session Lifecycle

A session should be modeled as a state machine so every state transition has explicit preconditions.

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PendingAuth: Start login
    PendingAuth --> Authenticated: Full verification
    PendingAuth --> Anonymous: Cancel or failure
    Authenticated --> StepUpRequired: Action needs higher assurance
    StepUpRequired --> Authenticated: Additional verification succeeded
    StepUpRequired --> Revoked: Failed or denied
    Authenticated --> Expired: Idle or absolute timeout
    Authenticated --> Revoked: Logout / account locked / incident
    Expired --> [*]
    Revoked --> [*]
~~~

Internal states may be more granular, but never confuse a pending state with authenticated. Transition to authenticated only after all mandatory verification steps finish.

### 4.1. Creating a Session After Authentication

A secure sign-in flow typically follows:

1. Receive login request and create a transaction/challenge with TTL.
2. Verify credentials per policy: password, passkey, certificate, or allowed method.
3. Perform MFA or step-up if required.
4. Establish subject and assurance level of this authentication.
5. Generate a new session ID using a CSPRNG.
6. Persist session state with expirations, authentication methods, assurance, and policy version.
7. Deliver cookie/session handle over TLS with security attributes.
8. Destroy consumed login transaction and invalidated challenges.
9. Record audit event containing no session ID or credential.

Never promote a client-supplied anonymous session to authenticated while keeping the same ID. Generate a new ID to prevent session fixation.

### 4.2. Extending Sessions

Idle time may be updated upon valid activity. However, do not extend indefinitely just because the browser sends background requests or heartbeats. Define what qualifies as user activity and enforce an independent absolute timeout.

If periodically rotating session IDs, handle concurrent requests and older cookies in flight. Any grace period must be short, bounded, and must never let an old session continue once fully revoked.

### 4.3. Expiration and Revocation

A session can end because:

- User logs out.
- Idle timeout or absolute timeout triggers.
- Administrator locks the account.
- Password or credential changes per policy.
- MFA/passkey is revoked or a device is lost.
- Risk or suspicious activity is detected.
- User chooses to sign out of all devices.
- Application or tenant is disabled.

Upon revocation, update server-side state and make changes visible to verification points within committed bounds. Clearing client cookies is good UX but insufficient to invalidate stolen cookie copies.

## 5. Preventing Session Fixation and Session Hijacking

Session fixation occurs when an attacker tricks a victim into using a session ID known or controlled by the attacker. Once the victim signs in, that session becomes authenticated, and the attacker can reuse the known ID to gain access.

### 5.1. Rotating IDs at Trust Boundaries

Generate a new session ID after critical events:

- Successful login.
- Completing MFA or step-up that raises assurance level.
- Transitioning from anonymous to authenticated.
- Privilege elevation or switching to an admin role.
- Completing an account recovery flow.
- Changing credentials or trusted devices if policy requires.

When rotating IDs, invalidate the old ID and migrate necessary data to the new session atomically. Never leave both old and new IDs holding equivalent privileges indefinitely.

### 5.2. Preventing Session Hijacking

Session hijacking occurs when an attacker obtains a session handle and uses it to impersonate the user. Key mitigations:

- Transmit cookies/session handles only over HTTPS.
- Set `Secure`, `HttpOnly`, and appropriate `SameSite`.
- Never place session IDs in URLs, query strings, referrers, or logs.
- Bound session TTL and scope.
- Rotate session IDs at critical boundaries.
- Revoke rapidly on leak detection or device loss.
- Protect browsers from XSS using output encoding, CSP, and reduced script surface.
- Enforce CSRF checks on state-changing operations.
- Do not rely on IP or User-Agent as the sole authentication check.

`HttpOnly` prevents JavaScript from reading cookies directly in supporting browsers, but does not prevent XSS code from issuing requests under the user's privileges. XSS prevention and controls on sensitive actions remain essential.

## 6. Designing Browser Session Cookies

Cookies are a common mechanism for browsers to send session handles automatically. Cookie attributes govern scope and transmission rules.

### 6.1. Key Attributes

| Attribute | Effect | Recommendation |
|---|---|---|
| `Secure` | Sends cookie only over secure connections per browser rules | Enable for production session cookies |
| `HttpOnly` | Prevents JavaScript from reading the cookie | Enable for cookies holding session handles |
| `SameSite` | Restricts cookie transmission in certain cross-site contexts | Use `Lax` or `Strict` per flow; `None` requires `Secure` |
| `Path` | Limits path scope for sending cookie | Typically `/` for app-wide sessions |
| `Domain` | Expands cookie to domain/subdomains | Omit unless sharing is explicitly required |
| `Max-Age` / `Expires` | Browser-side lifetime | Match policy; server must still enforce expiration |

For session cookies, prefer host-only cookies by omitting `Domain`. The `__Host-` prefix adds binding in supporting browsers: requires `Secure`, `Path=/`, and no `Domain`. Example:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The value in the example is a placeholder. Never put real values in documentation, tickets, or logs.

### 6.2. Choosing SameSite by Journey

- `Strict` restricts cookies more tightly in cross-site navigation, yet can disrupt flows returning from external links or identity providers.
- `Lax` is usually a balanced choice for typical web apps and allows certain safe top-level navigations.
- `None` allows sending in cross-site contexts and must pair with `Secure`; use only when flows genuinely need it.

OIDC or SAML flows may return to the app via cross-site redirects or POSTs. Transaction-binding cookies may need different settings than the main session cookie. Do not weaken `SameSite` on the entire session cookie just to make callbacks work; check the protocol, use state/nonce/PKCE, and use a dedicated short-lived transaction cookie if needed.

### 6.3. Domain and Subdomains

A cookie with `Domain=example.com` can be sent to many subdomains under browser rules. If one subdomain is compromised or hosts a lower-trust app, broadened cookie scope creates risk. Use host-only cookies where possible; separate apps with differing trust levels onto appropriate domains.

`Path` is not a strong security boundary between apps on the same host. Do not use `Path` instead of domain isolation or access control.

## 7. CSRF Defense for Cookie-Based Sessions

Browsers automatically attach matching cookies to requests. This creates Cross-Site Request Forgery (CSRF) risk: an external site can cause the browser to send unintended requests to a logged-in application.

### 7.1. Principles

- Do not use GET for state-changing operations.
- Use CSRF tokens for data-modifying requests.
- Validate `Origin` or `Referer` when appropriate.
- Use `SameSite` as an additional defense layer.
- Validate Fetch Metadata such as `Sec-Fetch-Site` where platform supports it.
- Do not allow broad credentialed CORS for arbitrary origins.
- Require step-up or transaction confirmation for high-risk actions.

### 7.2. Synchronizer Token

With server-side sessions, the app can generate a random CSRF token bound to the session and stored on the server. The token is delivered to valid forms or responses, and the client sends it back in a hidden field or custom header. The server compares it with session state.

A CSRF token is not a session ID and must not substitute for a session handle. It must be session-bound, high-entropy, absent from URLs, and checked on every state-changing endpoint.

### 7.3. Double-Submit Cookie

A double-submit design places a CSRF token in a cookie and requires the client to send the same value in a header or body. The server compares both values. Use a signed or session-bound variant to avoid weaknesses when an attacker can set cookies from a subdomain or exploit cookie injection.

Never treat enabling `SameSite` alone as sufficient CSRF protection. Inspect login flows, identity-linking callbacks, and all state-changing endpoints.

## 8. XSS Defense and Protecting Session Data

XSS lets untrusted scripts run inside the application's origin. Even with `HttpOnly` cookies, scripts can issue requests using the victim's session and read returned data.

Combine these mitigations:

- Context-aware output encoding for HTML, attributes, JavaScript, and URLs.
- Avoid passing user input to dangerous DOM APIs.
- Enforce an appropriate Content Security Policy restricting inline scripts and script sources.
- Control third-party scripts and dependencies.
- Do not store access tokens or session handles in `localStorage` when safer architectural options exist.
- Minimize sensitive data in responses and browser caches.
- Require step-up for especially sensitive actions.

CSRF and XSS are distinct risk classes. CSRF exploits automatic browser credential sending; XSS runs code in the trusted origin and interacts directly with the application. Defenses must address both.

## 9. Idle Timeout, Absolute Timeout, and Reauthentication

A session should not last indefinitely. Timeouts must balance usability, risk, and action sensitivity.

### 9.1. Idle Timeout

Idle timeout ends a session after a period without valid activity. Typically updated on accepted requests considered active by policy.

Do not let background requests, polling, or heartbeats extend sessions indefinitely. Distinguish user activity from automated application traffic.

### 9.2. Absolute Timeout

Absolute timeout caps total session lifetime from authentication time, even if the user remains continuously active. Once reached, require re-authentication.

Absolute timeout bounds how long a stolen session can survive without the attacker stealing credentials again. It must never reset simply because idle timeout is extended.

### 9.3. Reauthentication and Freshness

Certain actions require recent authentication or higher assurance, such as:

- Changing passwords or recovery emails.
- Adding/removing passkeys, MFA, or trusted devices.
- Viewing or modifying payment data.
- Creating API keys or granting admin privileges.
- Performing sensitive actions on customer data.
- Recovering accounts or changing recovery methods.

Store `auth_time`, authentication methods, and assurance level in the session. Before sensitive actions, compare authentication recency against policy requirements and trigger step-up if needed. Never check only whether the session is active.

### 9.4. Example Timeout Policies

Values below are illustrative; organizations must evaluate based on risk, device, environment, and business needs.

| Session Type | Illustrative Idle Timeout | Illustrative Absolute Timeout | Additional Controls |
|---|---:|---:|---|
| Regular user | 30 minutes | 12 hours | MFA per policy; reauth for sensitive actions |
| Admin account | 10 minutes | 4 hours | Phishing-resistant MFA; step-up and audit |
| Shared kiosk session | 5 minutes | 30 minutes | Wipe local data and terminate session explicitly |
| Workload/service | Per credential/token TTL | Per re-issuance cycle | Workload identity, scope, and rotation |

Do not copy example figures into production without risk analysis and UX testing.

## 10. Logout and Session Revocation

Logout must ensure the session is no longer accepted server-side and clear client state.

### 10.1. Local Logout

A server-side logout flow may include:

1. Authenticate logout request and validate CSRF if cookies are used.
2. Mark the session revoked or delete the record per design.
3. Revoke associated refresh tokens or credentials if present.
4. Clear cookies via `Set-Cookie` matching name, `Path`, and `Domain`.
5. Destroy client-side state and clear sensitive cached data.
6. Write an audit event with subject, redacted session reference, timestamp, and reason.

Merely clearing browser cookies does not revoke stolen copies of the cookie. Server-side state must change.

### 10.2. Signing Out One Device vs. All Devices

Each device/browser should have its own session. Account management UI can display device labels, last active time, and approximate location if privacy policy permits. Users can revoke one session or all sessions.

Never use User-Agent as a unique identifier since it can collide or be spoofed. Use internal session IDs and bounded metadata.

### 10.3. Logout in SSO

Logging out of one application does not necessarily terminate sessions at the Identity Provider or other applications. In SSO environments, distinguish:

- **Local logout:** terminates the session at the current application.
- **IdP logout:** terminates the session at the identity provider.
- **Single Logout (SLO):** coordinates session termination across participating parties per protocol and support.

Do not assume SLO always completes immediately or that all clients participate. UI should accurately describe logout scope. Applications must verify logout callbacks, prevent CSRF, and ensure the local session is revoked even if an external IdP is temporarily unavailable.

### 10.4. Already Issued Access Tokens

Session logout does not automatically invalidate already issued access tokens. If APIs validate JWTs offline, tokens may remain accepted until expiration unless additional revocation mechanisms exist.

Options include short token lifetimes, introspection, `jti` denylists, account/session versions, or sender-constrained tokens. Choose based on acceptable revocation latency and operational cost.

## 11. Refresh Tokens and Persistent Sessions

Refresh tokens typically live longer and can mint new access tokens, requiring strong protection.

### 11.1. Rotation

With refresh token rotation, each time the current token is used to get a new one, the authorization server issues a new token and invalidates the old one. If the old token is reused, it may indicate the token was copied.

Store token family relationships and enforce reuse detection per protocol. Upon detecting reuse, revoke the whole family and require re-authentication. Consuming the old token and issuing the new one must be atomic so two concurrent requests cannot both succeed outside policy.

### 11.2. Binding to Client or Device

Where supported, sender-constrained tokens such as mTLS or DPoP reduce the risk of stolen tokens being used from another client. This does not eliminate all risk: an attacker compromising both token and binding key can still use them; protect private keys and verify proofs properly.

### 11.3. Storing Tokens on the Client

- Browser: consider BFF to keep tokens server-side; use `HttpOnly` cookies for sessions plus CSRF defense.
- Pure SPA: if tokens must be kept client-side, assess XSS risks, lifetimes, scopes, and protections; avoid treating `localStorage` as secure storage.
- Native mobile: use platform-provided secure storage and protect device keys; never embed shared client secrets.
- Service-to-service: prefer workload identities and short-lived tokens, avoiding shared static secrets.

## 12. Managing Multiple Sessions and Devices

A user can be signed in concurrently on a laptop, phone, and another browser. Designs need policies for session counts, revocation capability, and anomalous behavior.

### 12.1. Separating Sessions per Device

Each login creates a separate session with an internal session reference. User-assigned device labels, creation time, last activity, and authentication method may be stored. Do not store excessive device fingerprints or treat them as absolute proof of identity.

### 12.2. Limiting Session Count

If capping concurrent sessions, explicitly define what happens on overflow:

- Reject the new session.
- Revoke the oldest session.
- Prompt the user to choose which session to end.
- Apply different limits for privileged vs. regular accounts.

Session creation and old session revocation require transactions or synchronization so concurrent logins do not exceed the cap.

### 12.3. Revoking on Security Events

The following events may require revoking one or more sessions:

- User changes or resets password.
- MFA or passkey is removed.
- Device is lost or stolen.
- Administrator disables the account.
- Credential stuffing or session hijacking is detected.
- Significant privilege changes occur.
- Account is recovered after an incident.

Not every profile change requires logging out all devices. Policy must distinguish non-sensitive edits from changes reducing trust in credentials or identity.

## 13. Sessions in Distributed Architectures

When running across multiple instances or regions, session state must be shared and revoked consistently.

### 13.1. Shared Session Store

Databases, distributed caches, or dedicated session services may be used. Determine:

- Record TTL and synchronization with idle/absolute timeouts.
- Replication and failover capabilities.
- Consistency guarantees needed for `revoked` state.
- Handling of stale caches and invalidation.
- Access permissions across services.
- Encryption at rest and access auditing.
- Restoring backups without reactivating revoked sessions.

Cache TTL must not be the sole arbiter of session validity. Applications must check expirations and statuses in authoritative data.

### 13.2. Revocation Latency

If one region uses a stale cache, a session revoked in another region may keep working. Set propagation time targets, emit invalidation events, use versions/epochs, or query authoritative sources for sensitive actions.

For high-risk actions, if up-to-date revocation status cannot be verified, temporarily deny or require re-authentication. Never silently accept stale caches indefinitely.

### 13.3. Session Version or Security Epoch

One design stores `session_version` or `security_epoch` at the account level. Sessions are created with the current version. To revoke all sessions, increment the epoch. Verification points compare session version with the current version.

This avoids updating every individual record yet still requires consistent version distribution. If epoch caches go stale, revocation slows down. Combine cache TTL, invalidation events, or direct checks for critical actions.

### 13.4. Preventing Stale State from Overwriting Revocation

A common race condition: request A reads an active session; request B revokes it; then request A writes back the old session record as active. The result is session resurrection.

Solutions include versioned conditional updates, transactions, compare-and-set, tombstones, or monotonic state machines that cannot transition back from revoked. Every update must check current state before writing.

## 14. Preventing Race Conditions and Handling Concurrent Requests

A browser can send multiple near-simultaneous requests: API calls, refreshes, heartbeats, and logout. Requests may hit different instances and finish out of order.

### 14.1. Concurrent Refresh

If two requests use the same refresh token concurrently, the system must ensure only one consumes it successfully. Use transactions or compare-and-swap to mark the token consumed and issue a new token. The other request must be handled per reuse-detection policy without spawning two valid token family branches.

### 14.2. Logout Concurrent with Business Requests

When logout occurs, an in-flight request may have already passed the session check prior to revocation. For sensitive actions, check session status near commit time or bind the transaction to the session version. Explicitly define the linearization point: when the session is considered revoked relative to in-flight operations.

Committed transactions cannot always be rolled back. Place permission checks close to side effects and emit audits for important actions.

### 14.3. Extending and Updating `last_seen`

Concurrent updates to `last_seen_at` can overwrite newer values with older ones if using stale clocks or records. Use max updates or atomic logic. Never allow delayed requests to extend a session past `absolute_expires_at`.

### 14.4. Clocks and Time

Use synchronized time sources and consistent UTC comparisons. Avoid relying on client clocks. Define bounded clock skew for tokens and sessions without overextending validity windows. Store creation, idle, and absolute expiries clearly; validate expirations server-side.

## 15. Linking Sessions with OIDC, SAML, and External IdPs

With federation, IdP authentication results must bind to the browser transaction and application session.

### 15.1. OIDC Authorization Code Flow

A typical flow:

1. App creates a transaction and stores `state`, `nonce`, and PKCE verifier with short expiry.
2. Browser redirects to the authorization endpoint.
3. IdP authenticates the user and returns an authorization code to the registered redirect URI.
4. App validates `state` and exchanges the code using the PKCE verifier.
5. App validates the ID token: signature, issuer, audience, expiry, `nonce`, and required claims.
6. App generates a new session ID, storing subject and auth context.
7. Transaction is marked consumed and deleted.

`state` prevents CSRF/binds response to transaction; `nonce` binds the ID token to the authentication request; PKCE protects the authorization code. They do not replace session IDs and must never be reused indefinitely.

### 15.2. Mapping Authentication Time and Assurance Level

Applications must define which claims convey authentication time, method, and assurance level. Do not infer that every ID token proves MFA or phishing resistance. If the IdP provides insufficient evidence, apply conservative policy and step-up where necessary.

### 15.3. SAML and Callbacks

SAML assertions may arrive via browser POST binding. Verify signature, issuer, audience, recipient, destination, validity period, `InResponseTo`, and replay status per protocol configuration. Once valid, create a new application session and mark the request/response consumed.

Do not keep raw assertions longer than needed or log them. Transaction cookies may require specific `SameSite` settings for cross-site callbacks; test with the exact browsers and bindings in use.

### 15.4. IdP Session vs. Application Session

The IdP session and application session are two separate states. A user may log out of an application while retaining an active session at the IdP, allowing subsequent visits to sign back in without credential prompts. If business requirements demand global logout, implement the proper logout protocol and handle callback failures.

## 16. Account Recovery and Credential Changes

Existing sessions must be reviewed whenever account recovery or credential change occurs. If a user loses an MFA device, recovery may alter trust in the account.

After successful recovery, policy may require:

- Revoking sessions on the lost device.
- Revoking old refresh tokens and authenticators.
- Incrementing security epoch to end old sessions.
- Requiring fresh login with the new factor.
- Temporarily restricting certain sensitive operations.
- Notifying verified contact channels.
- Logging audit events with evidence and approver.

Password changes need not always end all sessions in every product, yet the policy must be explicit. For suspected account takeover or support-driven password resets, revoking all sessions is typically safer.

## 17. Example Server-Side Cookie and Session Configuration

The example below illustrates required security attributes. Specific property names and APIs depend on framework and version.

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: "__Host-session"
        secure: true
        http-only: true
        same-site: "lax"
        path: "/"
      timeout: 30m
~~~

This configuration only illustrates framework-level cookie and idle timeout settings. Applications still require absolute timeout, session store, CSRF defense, rotation on login, and server-side revocation.

### 17.1. Pseudocode for Login and Session Rotation

~~~java
LoginResult authenticate(LoginRequest request) {
    AuthenticationResult auth = authenticator.verify(request);

    if (!auth.isSuccessful()) {
        audit.record("login_failed", auth.safeContext());
        throw new AuthenticationException();
    }

    // Do not reuse the pre-login session ID.
    sessionStore.revoke(request.preAuthSessionId());

    String newSessionId = secureRandomSessionId();
    SessionRecord session = new SessionRecord(
        newSessionId,
        auth.subjectId(),
        auth.authenticatedAt(),
        auth.methods(),
        auth.assuranceLevel(),
        idleExpiry(),
        absoluteExpiry(),
        "ACTIVE"
    );

    sessionStore.create(session);
    audit.record("login_succeeded", session.safeAuditContext());

    return LoginResult.withCookie(newSessionId);
}
~~~

This is flow-descriptive pseudocode, not compilable framework API code. `secureRandomSessionId()` must use a CSPRNG; `safeAuditContext()` must contain no session ID or secret. Creating the new session and invalidating the previous one must occur safely before sending the cookie.

### 17.2. Pseudocode for Per-Request Verification

~~~java
SessionContext resolveSession(String presentedSessionId) {
    if (presentedSessionId == null || presentedSessionId.isBlank()) {
        throw new UnauthenticatedException();
    }

    SessionRecord session = sessionStore.findByPresentedId(presentedSessionId);

    if (session == null || !session.isActive()) {
        throw new UnauthenticatedException();
    }

    Instant now = clock.instant();

    if (!now.isBefore(session.idleExpiresAt())
            || !now.isBefore(session.absoluteExpiresAt())) {
        sessionStore.expireIfCurrent(session.id(), session.version());
        throw new UnauthenticatedException();
    }

    if (!accountState.isEnabled(session.subjectId())
            || !sessionVersion.isCurrent(session)) {
        sessionStore.revokeIfCurrent(session.id(), session.version());
        throw new UnauthenticatedException();
    }

    return SessionContext.from(session);
}
~~~

In real implementations, handle concurrent queries, revocation status, clock, session store failures, and idle timeout updates. Never treat an error reading session state as proof of a valid session.

### 17.3. Pseudocode for Logout

~~~java
void logout(String presentedSessionId, CsrfContext csrf) {
    csrf.requireValid();

    SessionRecord session = sessionStore.findByPresentedId(presentedSessionId);

    if (session != null) {
        sessionStore.revokeIfCurrent(session.id(), session.version());
        refreshTokenStore.revokeFamily(session.refreshTokenFamilyId());
        audit.record("logout", session.safeAuditContext());
    }

    response.clearCookie("__Host-session", "/", true, true);
}
~~~

Logout must handle expired or missing sessions cleanly. Clearing cookies must use the exact name and path/domain attributes originally issued. Pseudocode must be adapted to actual frameworks, CSRF protocols, and refresh token management.

## 18. End-to-End Test Plan

A session test plan must cover success flows, denial flows, security events, and multi-request interactions.

| Group | Scenario | Expected Result |
|---|---|---|
| Login | Valid credentials and right MFA | New session and secure cookie created |
| Login | Right password but wrong MFA | No authenticated session created |
| Fixation | Client sends pre-login session ID | ID is replaced after authentication |
| Session ID | Missing, malformed, or nonexistent ID | Rejected without disclosing details |
| Cookie | HTTP or missing `Secure` in production | No insecure session cookie issued |
| CSRF | State-changing request missing token | Rejected |
| CSRF | Disallowed Origin | Rejected per policy |
| XSS/logging | Request with sensitive data triggers error | No session ID or token logged |
| Idle timeout | No valid activity past threshold | Session expires |
| Absolute timeout | Continuous user activity past max lifetime | Re-authentication required |
| Step-up | Privileged action with stale `auth_time` | Additional authentication required |
| Logout | Logout then replay old cookie | Session rejected |
| Revocation | Admin locks account | Related sessions revoked within SLA |
| Multi-device | Revoke one device | That device's session rejected; others per policy |
| Refresh | Two requests use same refresh token concurrently | Only one valid consumption; reuse detected |
| Distributed | Revoke on one instance, request hits another | Revocation state propagates within bounds |
| Race | Stale request writes session after logout | Session is not resurrected |
| Recovery | User resets credentials | Old sessions and authenticators handled per policy |
| SSO | OIDC/SAML callback with wrong state or nonce | No session created |
| Backup | Restore older session store | Revoked sessions are not reactivated |

### 18.1. Testing Concurrent Requests

Use a test harness to dispatch concurrent refreshes, logouts, `last_seen` updates, and business requests. Verify final state does not depend on thread completion order.

Key invariants:

- Revoked sessions can never return to active.
- Consumed refresh tokens cannot be used a second time.
- Absolute expiry must never be extended by late requests.
- Logout is reflected at every verification point within SLA.
- An old session ID is rejected after rotation.
- An OIDC/SAML transaction cannot be reused.

### 18.2. Real Browser Testing

Cookie behavior varies across browsers, versions, and navigation contexts. Test:

- HTTPS and redirects.
- `SameSite` in normal login flows.
- OIDC/SAML callbacks via redirect or POST.
- Host-only cookies and subdomains.
- Cookie clearing on logout.
- Long-lived tabs, browser restarts, and session expiry.
- Browser back/forward cache and sensitive response data.
- Multiple tabs concurrently refreshing or logging out.

Do not test only with basic HTTP clients since they may not emulate browser cookie policies.

## 19. Common Design Mistakes

**Keeping the same session ID after login.** This opens the door to session fixation. Rotate IDs at trust boundaries.

**Only deleting the cookie on logout.** Stolen copies of the cookie remain usable if the server has not revoked the session.

**Using only idle timeout.** Continuously active sessions can survive indefinitely. Enforce absolute timeout.

**Using only absolute timeout.** Users may leave an idle session open for too long. Enforce an appropriate idle timeout.

**Relying on SameSite instead of all CSRF defenses.** Some flows require cross-site cookies and browser behavior varies. Use CSRF tokens, origin checks, and transaction-scoped cookies.

**Assuming HttpOnly stops XSS.** `HttpOnly` restricts reading cookies; malicious scripts can still issue same-origin requests. Prevent XSS.

**Storing access tokens in localStorage without assessing XSS.** Same-origin scripts can read it. Consider BFF or client-appropriate storage.

**Using long-lived JWTs to avoid a session store.** Tokens are hard to revoke immediately and claims go stale. Limit lifetimes, scopes, and add revocation mechanisms when needed.

**Caching active state for too long.** Revoked sessions stay accepted on other instances. Set invalidation SLAs and check authoritative state for sensitive actions.

**Using IP or User-Agent as session keys.** These values change and are easily spoofed. They are only supplemental risk signals.

**Ignoring race conditions.** Concurrent refreshes or stale requests can resurrect revoked state. Use transactions, versions, and conditional updates.

**Equating app logout with IdP logout.** SSO involves multiple independent sessions. Define scope and implement appropriate logout protocols.

## 20. Session Design Checklist

Before putting an authentication flow into production, confirm:

- [ ] Chosen opaque session, self-contained token, or hybrid architecture with documented rationale.
- [ ] Session ID generated by CSPRNG with sufficient entropy, no identifying info, and never logged.
- [ ] Session created only after full verification; ID rotated on login and trust-level changes.
- [ ] Session cookie has `Secure`, `HttpOnly`, appropriate `SameSite`, and minimal `Path`/`Domain`.
- [ ] CSRF defense covers all cookie-authenticated state-changing requests.
- [ ] XSS defenses exist and `HttpOnly` is not relied upon alone.
- [ ] Idle timeout, absolute timeout, and reauthentication/step-up rules exist.
- [ ] Logout revokes server-side state and clears cookies with matching attributes.
- [ ] Per-device session policy exists with ability to revoke one or all sessions.
- [ ] Password, MFA, passkey changes, account recovery, and account lock have explicit revocation rules.
- [ ] Refresh tokens have rotation, reuse detection, and concurrency handling.
- [ ] JWTs have appropriate lifetime, audience, issuer, algorithm, and revocation mechanism.
- [ ] Session store has least privilege, TTL, backups, and safe restore behavior.
- [ ] Revocation propagates across instances within committed limits.
- [ ] Version/epoch or equivalent prevents stale sessions from resurrecting.
- [ ] OIDC/SAML callbacks verify state, nonce, PKCE, or corresponding protocol bindings.
- [ ] Browser, concurrency, failover, logout, and recovery tests exist.
- [ ] Audit events capture sufficient investigative detail without session IDs, tokens, or secrets.

## 21. Conclusion

Session design is designing the lifecycle of post-authentication access. The system must know whom a session belongs to, how it was created, its assurance level, when it expires, and how to terminate it across all verification points.

A solid design uses unpredictable session IDs, rotates at trust boundaries, protects cookies and defends against CSRF/XSS, enforces idle and absolute timeouts, demands step-up for sensitive actions, and revokes server-side. When distributed, handle stale caches, race conditions, and revocation events so old sessions cannot return to life. With SSO and tokens, distinguish application sessions, IdP sessions, access tokens, and refresh tokens. Only when these pieces have clear responsibilities and lifecycles can a system sustain seamless login experiences while keeping identity and access under control.
