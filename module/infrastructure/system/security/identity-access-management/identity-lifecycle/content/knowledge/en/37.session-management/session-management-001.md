# What is a Session in Session Management and the IAM Identity Lifecycle?

## 1. What is a Session?

A **session (working session or login session)** is a **context maintained over a period of time** so that a system can recognize a sequence of requests or interactions coming from an authenticated subject, while applying the appropriate security conditions and state. In a web application, a session typically begins after a user logs in successfully; the browser holds a **session cookie** and sends it on subsequent requests so the server can look up the session.

For example, Lan logs in to the Finance Portal using SSO and MFA at 09:00. Afterwards, Lan opens reports, navigates between pages, and downloads data without having to re-enter a password on every click. The application uses the established session to identify **which session Lan is using** and continues to **check which actions Lan is authorized to perform on which resources**.

**A session is not permanent access.** The fact that a session is still valid for authentication **does not automatically mean** the user is still allowed to view documents, approve invoices, or administer the system. When permissions change, an account is locked, a time limit expires, or an employee becomes a Leaver, the system must apply **authorization updates and/or session termination** according to policy.

This lesson belongs to the **Session management** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, focusing on **Joiner–Mover–Leaver (JML)**: identity verification, account creation, entitlement provisioning, access review, and revocation when relationships or roles change. The content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

### Learning Objectives

After this lesson, the reader can:

1. Explain session, session ID, session state, and the session lifecycle.
2. Distinguish between an **application session**, **IdP session**, **cookie**, **JWT access token**, **refresh token**, and **TLS session**.
3. Describe **server-side stateful** and **client-side/stateless** models along with their revocation limitations.
4. Design cookies, timeouts, rotation, logout, and protections against session fixation, hijacking, CSRF, and XSS.
5. Understand **MFA/step-up, reauthentication, concurrent sessions**, and context-based risk evaluation.
6. Connect sessions with **IdP/SSO/OIDC, SCIM, RBAC/ABAC, and PAM/JIT**.
7. Analyze the impact of **Joiner, Mover, Leaver, and Rejoiner** events on still-living sessions and tokens.
8. Design auditing, observation of effective permissions, testing, incident response, and session reconciliation.

## 2. Why are Sessions Needed?

HTTP is inherently request/response-oriented; each request does not automatically carry the full history of the user having logged in during previous requests. Sessions allow an application to bind consecutive interactions to a **verified login context**.

~~~mermaid
sequenceDiagram
    participant U as Lan's Browser
    participant APP as Finance Portal
    participant STORE as Session Store
    U->>APP: Log in / complete SSO
    APP->>APP: Validate result and create session
    APP->>STORE: Save session state bound to random ID
    APP-->>U: Set-Cookie: session ID
    U->>APP: GET /reports + Cookie
    APP->>STORE: Lookup session / check timeout
    STORE-->>APP: Lan, auth context, expiry
    APP->>APP: Check permission to read specific report
    APP-->>U: Authorized data or 403
~~~

This is the **server-side session model**, not the only way to maintain a session. Some systems use self-contained tokens or a BFF (Backend for Frontend) architecture, yet still must solve similar problems regarding **lifetime, identity, permissions, and access termination**.

### What do Sessions Help With?

- Reducing the number of times users must enter credentials.
- Binding requests to an **identity, authentication assurance level, and session context**.
- Supporting idle timeouts, logout, and concurrent device limits.
- Recording login history, IP/device risk, or security events according to policy.
- Allowing part of authorization to depend on **session assurance**, such as requiring step-up before a sensitive operation.
- Providing a control point to **terminate the session** when an account is locked, suspected of compromise, or becomes a Leaver.

### What Should Sessions Not Do?

Do not use a session as the sole source of permissions indefinitely. If roles and permissions are copied into the session at login and never updated, the user may continue holding stale permissions after a Mover event or an access review Revoke.

## 3. Core Session Terminology

| Term | Meaning | Example |
|---|---|---|
| **Session** | Maintained interaction context across requests | Lan's session on Finance Portal |
| **Session ID** | Unpredictable identifier used to look up a session | Random value in a cookie |
| **Session cookie** | Browser mechanism for sending a session ID or protected token | `__Host-session` |
| **Session state** | Server/payload data indicating subject, validity, and assurance | `subjectId`, `createdAt`, `expiry` |
| **Authentication context** | Information about the authentication event/assurance level | `auth_time`, MFA satisfied |
| **Session store** | Storage for stateful sessions | Redis or database |
| **Idle timeout** | Session expires if there is no valid activity within a window | 15 minutes (illustrative) |
| **Absolute timeout** | Maximum limit from creation or authentication, regardless of activity | 8 hours (illustrative) |
| **Reauthentication** | Re-authenticating when required | Logging in again after expiration |
| **Step-up authentication** | Raising assurance for a risky action | Security key before export |
| **Session revocation** | Invalidating a session before expiration | Server invalidates the session ID |
| **Federated session** | Session relationship involving an IdP and SSO applications | IdP remains logged in while RP has logged out |
| **Token session** | Informal term for token/token-based sessions | OAuth refresh/token family |
| **TLS session** | Cryptographic context of a TLS connection | TLS resumption; not a web login |

The terms **session** and **token** are sometimes used interchangeably in products, but during design you must explicitly specify the **issuer, holder, lifetime, verification point, and revocation mechanism**.

## 4. Sessions Differ from Authentication and Authorization

Three distinct questions:

| Layer | Question | Example |
|---|---|---|
| **Authentication** | How is the subject currently proving who they are? | Lan authenticates with a passkey |
| **Session management** | How is the authentication context safely maintained across requests? | Session cookie, TTL, revocation |
| **Authorization** | Is Lan allowed to perform this action on this resource right now? | `report.export` of tenant A |
| **Access governance** | Should Lan continue holding this entitlement? | Access review after a Mover event |
| **Identity lifecycle** | Is Lan's employment relationship still valid? | HRIS ACTIVE/LEAVER |
| **Audit** | Who accessed what, using which session, and with what outcome? | `eventId` and session correlation |

**A valid session is not enough to Permit an action.** For instance, Lan is validly authenticated but does not have the **payment.approve** permission; the API must return **403 Forbidden** or the corresponding deny decision, rather than permitting because a session exists.

**MFA does not grant permissions on its own.** MFA can raise session assurance, but the user must still hold a valid entitlement and scope.

## 5. Common Types of Sessions

| Type | Holder / Location | Mechanism | Notes |
|---|---|---|---|
| **Application local session** | A web app / Relying Party | Cookie + server store or signed/encrypted payload | Logging out of the app does not necessarily end the IdP session |
| **IdP/SSO session** | Identity Provider | IdP cookies and login context | May allow SSO to multiple apps |
| **OAuth authorization server session** | Authorization server | Login/consent/account context | Not identical to an access token |
| **Mobile app session** | Mobile app / backend | Access/refresh tokens, device binding | Token storage needs OS-level protection |
| **API access context** | API / resource server | Bearer token or sender-constrained token | Has audience/scope/expiry |
| **Privileged PAM session** | PAM / broker / target | JIT grant and session record | TTL, step-up, command audit, kill session |
| **Remote desktop/SSH session** | Remote system | Connection/auth context | Invalidating IdP login does not automatically disconnect all sessions |
| **TLS session** | Network TLS peers | Session resumption / cryptographic state | Different from an application session |
| **Workload-to-workload context** | Service / machine identities | mTLS, service token | Not tied to browser cookies by default |

### One Person Can Have Multiple Sessions

Lan may be simultaneously logged in to:

- Finance Portal on a laptop.
- CRM on a phone.
- IdP SSO in a browser.
- Admin CLI via PAM.
- A SaaS application with an independent local session.

**Deleting a single cookie does not prove all of these sessions have been terminated.** You must know the issuance boundaries, verification points, and logout/revocation capabilities of each party.

## 6. Components Inside a Session State

A stateful session may contain metadata such as:

~~~json
{
  "sessionIdHash": "sha256:example-not-a-real-hash",
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v2",
  "targetApplication": "finance-portal",
  "createdAt": "2026-11-23T09:00:00+07:00",
  "authenticatedAt": "2026-11-23T09:00:00+07:00",
  "lastActivityAt": "2026-11-23T09:12:00+07:00",
  "absoluteExpiresAt": "2026-11-23T17:00:00+07:00",
  "idleTimeoutSeconds": 900,
  "assuranceLevel": "MFA",
  "deviceRef": "managed-device-718",
  "state": "ACTIVE",
  "authzVersion": 18
}
~~~

This is an **illustrative schema**, not an OIDC or framework session standard. The **sessionIdHash** here is only a dummy value; in a real product, the session identifier must be protected with sufficient randomness, raw IDs must not be logged, and lookup must be designed appropriately.

### Information That Should Be Included When Needed

- Persistent identity: `subjectId`, `tenantId`, and `relationshipId`.
- Authentication time/assurance level, `auth_time` as defined by the system.
- Creation time, last activity, absolute expiry, status.
- Session generation or authorization version to block stale state.
- Device/risk metadata from a verified source.
- Mapping to the IdP session or federated logout reference when supported.
- Audit correlation ID containing no credentials.

### Information That Should Not Be Placed in a Session

- User passwords, private keys, recovery codes, or unnecessary internal secrets.
- Full HR/PII profiles not serving access control.
- Lists of admin permissions treated as immutable for months.
- Raw tokens in audit logs or sensitive values returned arbitrarily to the client.

## 7. Session Lifecycle: Create–Use–Refresh–Revoke–Expire

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Authenticated: Login / IdP response validated
    Authenticated --> Active: Session created, cookie issued
    Active --> Active: Authorized activity and safe activity update
    Active --> StepUpRequired: Sensitive action / risk
    StepUpRequired --> Active: Successful reauthentication / MFA
    StepUpRequired --> Revoked: Failed security policy / incident
    Active --> IdleExpired: Inactivity timeout
    Active --> AbsoluteExpired: Maximum session lifetime
    Active --> Revoked: Logout / admin revoke / Leaver
    Active --> Suspended: Account/policy state changed
    Suspended --> Active: Validated recovery per policy
    Suspended --> Revoked: Not eligible
    IdleExpired --> [*]
    AbsoluteExpired --> [*]
    Revoked --> [*]
~~~

**This state machine is a reference model**; not every system is required to have `Suspended` or `StepUpRequired`. What matters is **not confusing a created session with one that is currently eligible for use**.

### Some State Transition Events

- User logs in successfully.
- User logs out, IdP sends a logout event, or admin revokes.
- Idle timeout / absolute timeout.
- User changes password or adds/removes an authenticator when required by policy.
- MFA risk increases or the device is no longer compliant.
- Account is locked/suspended or HRIS emits Mover/Leaver.
- PAM privileged grant expires.
- Detection of session hijacking, token replay, or anomalous concurrent sessions.

JML events must have **proper precedence**, for example preventing a "refresh session" job from restoring a session already revoked by a Leaver event.

## 8. Server-Side Session (Stateful)

In a **stateful session**, the browser holds only an **opaque session ID** while the server holds the session state.

~~~mermaid
flowchart LR
    B[Browser: Secure Cookie] --> APP[Application]
    APP --> STORE[(Shared Session Store)]
    STORE --> APP
    APP --> ID[Identity Lifecycle / Policy]
    APP --> API[Protected Action]
    ID --> API
~~~

### Strengths

- Can **invalidate the session ID directly** in the session store.
- Sensitive session payload does not need to reside in the browser.
- Supports idle timeout, absolute expiry, device tracking, and centralized session control.
- Can bind the session to the current identity/authorization version.

### Limitations

- Requires a store with appropriate reliability/availability.
- Session lookup must be protected against cache poisoning, session ID enumeration, and privilege escalation.
- Multiple instances need a shared store or reliable synchronization mechanism; do not rely on an in-memory local store if a load balancer can route requests across instances.
- Deleting a session in app A **does not automatically delete sessions in app B or the IdP**.
- If the store does not reflect out-of-band tokens/credentials, residual access may still remain.

### A Session ID is a Bearer Secret

If an attacker obtains a live session ID and the application lacks additional protections, the attacker can impersonate the user. **Knowing the password is not required** to use a stolen session ID. Therefore, the session ID must have sufficient randomness, travel only over TLS, never leak via URLs/logs, and be rotated/invalidated promptly.

## 9. Stateless or Client-Carried Sessions

Some applications use a **signed/encrypted cookie** or a **self-contained JWT** to represent a session instead of querying a server store on every request.

Example logical token claims:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "person-2046",
  "aud": "finance-portal",
  "iat": 1795399200,
  "exp": 1795402800,
  "sid": "session-reference-illustrative",
  "amr": ["mfa"],
  "sessionVersion": 12
}
~~~

This is an **illustrative payload**, not a signed token. Timestamp values are for example only.

### Strengths

- Signature and claims can be verified without querying a session store on every request.
- Fits certain distributed architectures.
- Reduces backend store accesses when local verification is permitted.

### Security Limitations

1. **A JWT with a valid signature can still carry stale roles** after Mover/Leaver.
2. **No immediate revocation by default** while the token is unexpired and the API only verifies signature/`exp`.
3. A signed token **does not mean the payload is encrypted**; the client can read claims.
4. Tokens must be checked for **issuer, audience, signature, time, algorithm, token type, and policy**.
5. Cookie-based sessions may still require **CSRF protection** even when the payload is a JWT.
6. A leaked token can be replayed if not sender-constrained or protected by additional controls.
7. `sessionVersion` or a denylist is only effective when the resource server **checks a fresh state source**.

**Being stateless in signature verification does not mean stateless in revocation safety.** When rapid access cutoff is required, you may need to add **server-side state, revocation lists, introspection, short TTLs, or runtime policy checks**.

## 10. Session ID: Randomness, Secrecy, and Rotation

A secure session ID should:

- Be generated using a **cryptographically secure random number generator (CSPRNG)**.
- Have **sufficiently high entropy** to resist guessing/brute force per policy.
- Not embed `userId`, email, role, or predictable timestamps directly as security values.
- Not appear in query strings, unprotected URL fragments, or referrers.
- Not be written to logs/tracing/audit in raw form.
- Have **lifetime, rotation, and revocation** enforced on the server.
- Not be accepted by the application with a value forced by an attacker when transitioning from anonymous to authenticated.

### Why Not Use `userId` as the Session ID?

Others can know or guess a `userId`; it is a **subject identifier**, not a random bearer secret. Using `userId` as a session token allows unauthorized access if the backend trusts that value directly.

### Why Not Put the Session ID in the URL?

URLs can be recorded in browser history, analytics, reverse proxy logs, access logs, or leaked via the `Referer` header. This is an easy channel for session ID leakage; the standard approach is a **Secure/HttpOnly cookie** or a governed token transport mechanism.

### Rotation on Trust-Level Changes

The system should **regenerate the session identifier** upon login, after authentication/step-up, or after significant privilege changes per policy. You should not continue using an anonymous session identifier that an attacker might have planted prior to user login.

## 11. Session Cookies and Security Attributes

Example response issuing a session cookie:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: __Host-session=opaque-random-example; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"status":"authenticated"}
~~~

This is an **illustrative** example; the cookie value is not a real session ID.

| Attribute | Effect | Notes |
|---|---|---|
| **Secure** | Cookie is sent only over HTTPS according to browser rules | Does not replace HSTS/TLS policy |
| **HttpOnly** | JavaScript on the page cannot directly read the cookie | Does not prevent XSS from performing actions on behalf of the user |
| **SameSite=Lax** | Restricts certain cross-site cookie transmissions | Does not replace CSRF tokens |
| **SameSite=Strict** | Stricter; may impact UX/SSO | Must test cross-site navigation |
| **SameSite=None; Secure** | Allows cross-site sending where browsers support it | Requires `Secure`; increases need for CSRF defense |
| **Path** | Limits the URL path where the cookie is sent | Not a strong isolation boundary between apps on the same origin |
| **Domain** | Limits or expands hosts receiving the cookie | Too broad a Domain increases subdomain risk |
| **Max-Age/Expires** | Cookie lifetime in the browser | Does not replace server-side session TTL |
| **`__Host-` prefix** | Host-only cookie: `Secure`, `Path=/`, no `Domain` | Reduces risk of subdomain cookie interference |

### Rules for `__Host-` Cookies

A cookie named **`__Host-session`** requires **`Secure`, `Path=/`, and must not set `Domain`**. Browsers supporting the prefix will enforce these requirements. **`HttpOnly` and `SameSite` should still be configured explicitly** per use case.

### Two Lifetimes Are Not Identical

**A cookie existing in the browser** does not prove **the session on the server is still valid**. If the server has revoked it, the old cookie must be rejected. Conversely, deleting the browser cookie does not necessarily delete the server record if the logout API is not called; both must be handled.

## 12. Session Cookies, `localStorage`, and Token Storage

Common architectural options:

| Mechanism | Advantages | Risks |
|---|---|---|
| **HttpOnly Secure cookie + server session** | JS cannot easily read session ID; server can revoke | Requires CSRF defense and session store |
| **HttpOnly cookie + BFF** | Backend tokens are not exposed directly to browser JS | Requires protecting BFF, cookie, and CSRF |
| **`localStorage` holding bearer token** | Convenient access from client code | Token is easily stolen if XSS runs in the origin |
| **`sessionStorage` holding bearer token** | Lifetime typically scoped to tab | XSS can still read it; tab lifetime is not a session policy |
| **In-memory access token in SPA** | Avoids long-term persistence in storage | XSS can still abuse it at runtime |
| **Secure OS keystore on mobile** | Protects tokens better than plain files | Compromised device still poses risk |
| **Server-side vault/token store** | Credentials are not given directly to the client | Needs RBAC, rotation, and audit |

**There is no single optimal storage for every architecture.** For web browsers handling sensitive data, a **BFF or server-managed session with well-protected cookies** is usually easier to manage for tokens and revocation than leaving long-lived refresh tokens in JavaScript.

### `HttpOnly` Does Not Eliminate XSS

An attacker with XSS can still **send requests in the user's context**, even without reading the cookie. Defenses must include **input/output encoding, CSP where appropriate, origin restrictions, CSRF controls, authorization, and revocation capability**.

## 13. Session Timeouts: Idle, Absolute, and Reauthentication

Three limits that typically need separate design:

| Limit | Measured From | Meaning |
|---|---|---|
| **Idle timeout** | Most recent valid activity | Prevents abandoned sessions from staying open too long |
| **Absolute timeout** | Session creation or policy-defined reauthentication | Prevents holding a session indefinitely despite continuous activity |
| **Reauthentication timeout** | Most recent identity/assurance proof | Forces re-authentication before sensitive actions |

### Illustrative Example

- Session created at **09:00**.
- Idle timeout: **15 minutes**.
- Absolute lifetime: **8 hours**.
- Reauthentication for **payment.approve** when `auth_time` is too old per policy.

If there is no valid activity from 09:10 to 09:26, the session can expire due to idle timeout even though absolute expiry has not arrived. If used continuously until 17:01, the session must hit its absolute lifetime even if `lastActivity` was just updated.

**These numbers are examples**, not mandatory configuration for every product. Timeouts should be based on **assurance level, action risk, usability, internal policy, and applicable standards**.

### Beware of Sliding Expiration

If every static request, poll, or keep-alive counts as valid activity, a session can stay alive indefinitely without real user interaction. You must define **qualified activity** and maintain an independent absolute timeout.

### Trusted Clock

Compute expiration on the **server clock** with appropriate clock skew handling; do not trust a client sending its own `"lastActiveAt"` to extend a session.

## 14. Login, Reauthentication, and Step-Up

### Login

The user completes an authentication mechanism (passwordless/MFA/SSO) and the application verifies the result. Only then is an authenticated session created or upgraded.

### Reauthentication

When a session's assurance has expired or a security event occurs, the system requires the user to **re-authenticate** per policy, not merely refresh a cookie.

### Step-Up

A session sufficient for reading reports but insufficient for **exporting sensitive data** may require step-up. For example:

~~~mermaid
flowchart TD
    R[Request: report.export] --> S{Session active?}
    S -->|No| LOGIN[Login required]
    S -->|Yes| A{Entitlement and resource valid?}
    A -->|No| DENY[403 Deny]
    A -->|Yes| M{MFA assurance and auth_time sufficient?}
    M -->|No| STEP[Step-up / Reauthenticate]
    M -->|Yes| POLICY[SoD + Data Policy + Limits]
    STEP --> M
    POLICY -->|Permit| DONE[Execute and audit]
    POLICY -->|Deny| DENY
~~~

### Security Assurance and Authorization Are Independent

**Successful step-up does not grant a new role.** If the user lacks the export permission, the API still denies even with a security key. If the user has the export role but the account is a Leaver, the session cannot Permit either.

### Regenerate Session After Privilege Change

Logging in or elevating trust level may require **rotating the session ID** and updating the authentication context to reduce fixation/hijacking risk. Related tokens or sessions must also be handled according to architecture, rather than simply flipping a client-sent `isMfa=true` flag.

## 15. Session Fixation

**Session fixation** is an attack in which the attacker makes the victim use a known session ID before logging in; after the victim logs in, the attacker can exploit the same ID if the application **does not change the ID upon upgrading the session**.

### Progression

1. Attacker obtains an anonymous session ID.
2. Attacker causes the victim to use that ID via a flawed application mechanism.
3. Victim logs in successfully.
4. Application keeps the pre-login session ID unchanged.
5. Attacker uses the known ID to access the authenticated session.

### Countermeasures

- **Regenerate the session ID** upon successful authentication or privilege increase.
- Do not accept session IDs via URL/query parameters whenever possible.
- Prevent client-chosen session IDs or IDs imposed via URL parameters.
- Configure **`Secure`, `HttpOnly`, `SameSite`, host-only** cookies appropriately.
- Invalidate or downgrade the anonymous session after login.
- Test that the old session can no longer access anything after regeneration.

**Encrypting session state stored in the database alone does not solve fixation** if the same identifier remains known to and usable by the attacker.

## 16. Session Hijacking and Replay

**Session hijacking** occurs when an attacker obtains the session ID/token or context needed to impersonate a user.

### Common Attack Paths

- Cookie/token leaked via XSS or logs.
- Transmitting sessions over unprotected HTTP.
- Compromised browser extension or device reading the browser profile.
- Session ID in URL/referrer.
- Token in CI artifacts, screenshots, or error reports.
- Cookie sent to an untrusted subdomain.
- Missing timeout or failure to revoke after password reset/Leaver.
- Bearer token stolen and replayed from another environment.

### Layered Controls

1. **TLS/HTTPS**, HSTS where appropriate, and disallowing downgrades.
2. Session ID generated with CSPRNG, sufficient entropy, and never logged.
3. **`HttpOnly`/`Secure`/`SameSite`** with origin isolation.
4. Bounded TTLs and event-driven session rotation.
5. Concurrent device management, risk signals, and alerts.
6. Blocking XSS/CSRF and injection.
7. Server-side revocation and updating authorization version.
8. Sender-constrained tokens/PoP in supported use cases.
9. Monitoring anomalous behavior and session anomalies.
10. Negative tests after revocation to prove permissions can no longer be used.

**Strictly binding a session to an IP address can break mobile/VPN/NAT users and does not by itself stop all attackers.** Use controlled risk-based signals rather than treating every IP change as an attack.

## 17. CSRF and the Role of `SameSite`

**Cross-Site Request Forgery (CSRF)** occurs when a malicious site causes an already-logged-in browser to send an unintended request to the target application, potentially with cookies automatically attached.

### Risk Example

A user is logged into the Finance Portal. A malicious page attempts to make the browser send **`POST /payments/approve`**. If the application only checks the session cookie without a CSRF guard, the action may execute if the browser sends the cookie.

### Countermeasures

- Use **anti-CSRF tokens** or framework-appropriate request verification mechanisms.
- Verify **`Origin`/`Referer`** per policy on state-changing requests.
- **`SameSite=Lax`/`Strict`** where appropriate and test SSO flows.
- Do not allow **`GET`** to modify business state.
- Require **step-up** for privileged actions.
- Check **permissions, object ownership, and SoD** on the server.
- Isolate sensitive policy endpoints from unnecessary cross-origin requests.

**`SameSite` does not replace CSRF protection.** Subdomains within the same site, navigation exceptions, browser behavior, and federation flows must all be considered. If **`SameSite=None`** is required, the cookie must be `Secure` and CSRF defenses become even more critical.

### CSRF vs. XSS

- **CSRF:** the browser is tricked into sending requests within a valid session.
- **XSS:** untrusted code runs within the origin, able to read script-accessible data and issue actions on the user's behalf.

The two classes typically require **combined defenses** and cannot be fully mitigated by a single cookie flag.

## 18. XSS and Session Protection

**Cross-Site Scripting (XSS)** can allow an attacker to run JavaScript inside the application's page, abusing the user's session.

### Why `HttpOnly` is Still Useful

`HttpOnly` prevents JavaScript from accessing the cookie value directly under browser behavior. This **reduces the risk of raw cookie theft via XSS**, but an attacker can still:

- Send same-origin requests via `fetch` with the cookie attached by the browser.
- Read page contents accessible to JavaScript.
- Abuse the UI to trigger actions.
- Harvest data not protected by authorization.
- Manipulate forms or alter what the user sees.

### Key Controls

- Context-aware output encoding for HTML/JS/URL.
- Sanitization for rich HTML using trusted libraries.
- Appropriate Content Security Policy and restricting inline scripts where possible.
- Restricting third-party scripts, dependency integrity, and browser permissions.
- Not storing long-lived refresh tokens where JS can read them unless architecturally necessary.
- Sensitive action reauthentication, transaction authorization, and least privilege.
- Having a mechanism to revoke sessions if compromise is suspected.

**Do not treat `SameSite` as XSS prevention**, and do not treat `HttpOnly` as sufficient to stop all abuse within a compromised origin.

## 19. Sessions and IdP/SSO: Two Sessions Can Live Independently

In **Single Sign-On (SSO)**, the IdP and each application (Relying Party/Service Provider) may manage separate sessions.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant APP1 as Finance Portal
    participant IDP as IdP
    participant APP2 as CRM
    U->>APP1: Access Finance Portal
    APP1-->>U: Redirect to IdP
    U->>IDP: Authenticate / existing IdP session
    IDP-->>U: Login success / federation response
    U->>APP1: Federation response validated
    APP1-->>U: App1 local session cookie
    U->>APP2: Access CRM
    APP2-->>U: Redirect to IdP
    U->>IDP: Existing IdP SSO session
    IDP-->>U: Federation response
    U->>APP2: Federation response validated
    APP2-->>U: App2 local session cookie
~~~

### Common Confusions

- Logging out of **Finance Portal** may only destroy Finance's **local session**.
- The IdP session remains alive, so the next time Finance is opened it may **re-SSO** if policy allows.
- IdP logout does not automatically guarantee every application has destroyed its local sessions.
- Each SP may have **different absolute/idle timeouts from the IdP**.
- SaaS apps may hold sessions or API keys independent of federation.
- **An `ACTIVE` IdP session** does not automatically prove the user still has permission to access an application.

### SSO Requires Clear Ownership

When designing logout or Leaver handling, list the **IdP, RPs/SPs, PAM, token issuers, and local apps**. Do not assume an event at one component synchronizes immediately across all sessions.

## 20. OIDC Sessions, ID Tokens, and Session Identifiers

**OpenID Connect (OIDC)** builds on OAuth 2.0 to support federated login. A Relying Party must validate the **authorization code, ID token, and protection parameters** according to the flow in use before creating a local session.

### Relevant Values

| Component | Role |
|---|---|
| **ID token** | Authentication assertion from the OpenID Provider to the client |
| **`iss`/`sub`/`aud`** | Identifies issuer, user, and client receiving the ID token |
| **`auth_time`** | Time of authentication when provided/requested per protocol |
| **`acr`/`amr`** | Claims about authentication context/methods when present |
| **`sid`** | OP session identifier used in certain logout mechanisms |
| **`state`/`nonce`** | Protects the OIDC flow per corresponding requirements |
| **Authorization code + PKCE** | Limits unauthorized interception/exchange of the code |
| **RP local session** | Session created by the app after validating the OIDC response |

### Something Not To Do

Do not use an **ID token as a perpetual sole session cookie** or send the ID token directly as an API credential just because it is also a JWT. The ID token has an audience/purpose intended for the **client**, whereas an API must verify an **OAuth access token and separate authorization**.

### OIDC Sessions Can Be Re-established

If a user logs out of a local RP while the OP session remains valid, the RP may be logged back in via OIDC depending on configuration. For **global logout**, you must coordinate the OIDC logout mechanisms supported by the OP/RP and verify the outcome, rather than simply deleting one cookie.

## 21. Sessions and OAuth Access/Refresh Tokens

OAuth uses tokens to delegate API access; tokens are related to but **not identical** to a browser session.

| Artifact | Where Used | Lifetime and Revocation |
|---|---|---|
| **Browser session cookie** | Browser ↔ web application/BFF | Server session TTL or signed cookie policy |
| **OAuth access token** | Client ↔ Resource Server | `exp`, `audience`, `scope`; revocation/introspection depends on architecture |
| **OAuth refresh token** | Client ↔ Authorization Server | Requests new access tokens; rotation/revocation policy |
| **OIDC ID token** | OP ↔ RP/client | Proves authentication event; not an API bearer token for arbitrary resources |
| **PAM/JIT grant** | Broker/target | Activation window, expiry, forced revoke |
| **SaaS session token** | SaaS/browser/app | Separate local policy |

### Refresh Token Rotation

For appropriate clients, the authorization server can issue a **new refresh token** and invalidate the old refresh token on each use. Detecting reuse of an old token can help identify **theft/replay** and revoke the entire token family per policy.

**Refresh token rotation does not guarantee immediate invalidation of all already-issued access tokens.** Resource servers must have an appropriate mechanism to deny actions after revocation or wait for `exp` if risk permits.

### Bearer and Sender-Constrained Tokens

A **bearer token** can generally be used by anyone holding it within its scope/TTL. Mechanisms such as **DPoP or mTLS sender-constrained tokens** can bind a token to a verified key/endpoint under appropriate deployment conditions.

They **reduce certain replay risks**, but do not replace resource-level authorization checks or Leaver mechanisms.

## 22. Logout: Local, IdP, and Federated Logout

**Logout** can have multiple scopes:

| Type | Target | Does Not Automatically Guarantee |
|---|---|---|
| **Local application logout** | Destroys the app's current session | That the IdP or other apps also logged out |
| **All sessions logout** | Destroys all sessions of the subject within the app | That tokens issued by another AS are revoked |
| **IdP logout** | Terminates the OP/IdP session | That all RP local sessions are destroyed |
| **OIDC RP-initiated logout** | RP asks the OP to process logout | That all downstream RPs fully comply |
| **OIDC front-channel logout** | OP notifies logout via the browser | Delivery when browser/network is restricted |
| **OIDC back-channel logout** | OP sends a logout token directly to an RP endpoint | Non-implementing RPs remain open |
| **SAML Single Logout** | SAML ecosystem signals logout | That all SPs respond successfully |
| **PAM session termination** | Ends a privileged session | That the user loses all other roles or API keys |

**There is no automatic effective "global logout" for every system** without integrating and testing each RP/SP/target.

### Local Logout Example

~~~http
POST /logout HTTP/1.1
Host: finance.example.org
Cookie: __Host-session=opaque-session-id
X-CSRF-Token: example-csrf-protection
~~~

The server performs:

1. Verify the request and the scope of the current session.
2. Invalidate the **session ID in the store** or equivalent mechanism.
3. Clear the cookie with matching attributes.
4. Revoke related tokens/refresh tokens if required by policy and capability.
5. Record a logout audit event without logging credentials.

~~~http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

**Clearing the cookie is only a browser-side operation.** A secure result requires the server to reject the old session ID if an attacker saved a copy.

## 23. Sessions and SCIM Provisioning: Two Separate Responsibilities

**SCIM 2.0** is typically used to synchronize **Users/Groups** between IAM/IdP and applications. When a user becomes a Leaver, IAM may send **`active=false`**, remove memberships, or call appropriate APIs.

### What Can SCIM Do?

- Create/Update/Deactivate Users per provider capabilities.
- Add/remove memberships via **`Group.members`** when supported by the SP.
- Synchronize account/role mapping data.
- Provide reconciliation data about accounts or groups on the target.

### What Does SCIM Not Do By Default?

- Close every browser session on the SP.
- Revoke all unexpired OAuth access tokens.
- Delete PATs/API keys/local credentials.
- Disconnect all SSH/VPN/PAM sessions.
- Prevent an application relying solely on stale JWT claims from continuing to Permit.
- Enforce all object-level RBAC/ABAC conditions inside the API.

**Deprovisioning and session termination must work together**; an HTTP 200 from SCIM cannot be treated as proof that no access remains.

### One Event May Require Multiple Tasks

~~~mermaid
flowchart TD
    HR[HRIS: Leaver effectiveAt] --> IAM[IAM / IGA]
    IAM --> IDP[Disable login, revoke IdP sessions]
    IAM --> SCIM[SCIM/API: deactivate user, remove groups]
    IAM --> AS[Revoke refresh tokens / token families]
    IAM --> PAM[Terminate privileged sessions]
    IAM --> APP[Application local-session revoke]
    IAM --> AUDIT[Audit and Reconciliation]
    IDP --> AUDIT
    SCIM --> AUDIT
    AS --> AUDIT
    PAM --> AUDIT
    APP --> AUDIT
    AUDIT --> CHECK{Observed access denied?}
    CHECK -->|No| REM[Remediation / escalation]
    CHECK -->|Yes| DONE[Verified within coverage]
~~~

## 24. Per-Request Authorization Must Not Rely on Session ID Alone

A session may be authenticated as user Lan, yet **authorization** must check:

1. Are the subject and relationship still ACTIVE?
2. Is the session still valid and compliant with MFA/reauthentication policy?
3. Is the action allowed via RBAC/ABAC/PBAC?
4. Does the resource belong to an authorized tenant/department/project?
5. Is there a **SoD conflict** or dynamic rule forbidding this action?
6. Was the entitlement recently Revoked/Moved/Leavered and stale in cache?
7. Is the access grant/JIT activation still within its validity window?
8. Are the resource classification, amount limit, and context still appropriate?
9. Does the API enforce **object-level permission** rather than only endpoint-level checks?
10. Is the result audited with the right user/session/action/resource?

~~~text
function authorizeRequest(sessionId, action, resourceId):
    session = loadSessionByOpaqueId(sessionId)

    if session is absent or revoked or expired:
        return UNAUTHENTICATED

    identity = loadAuthoritativeIdentity(session.subjectId)
    relationship = loadCurrentRelationship(session.relationshipId)

    if identity.disabled or relationship.notActive:
        revokeSession(session)
        return UNAUTHENTICATED

    resource = loadTrustedResource(resourceId)
    effective = resolveCurrentEffectivePermissions(identity)

    if not matchesTenantAndScope(identity, resource):
        return FORBIDDEN

    if not permits(effective, action, resource):
        return FORBIDDEN

    if not meetsSessionAssurance(session, action):
        return REAUTHENTICATION_REQUIRED

    if violatesDynamicSoD(identity, action, resource):
        return FORBIDDEN

    return PERMIT
~~~

This is **conceptual pseudocode**, not a replacement for a production security filter/framework. The disabled-account path may return 401 or another response depending on architecture; what matters is **not returning Permit** when policy disallows it.

### Permission Caches Must Have an Invalidation Strategy

If effective permissions are cached in the session, there must be a **TTL, version, or invalidation event** fast enough for the risk level. Do not let an admin session retain elevated privileges simply because the backend failed to check fresh permissions.

## 25. Sessions in the Joiner Lifecycle

A **Joiner** is a new person who is verified and provisioned with an identity, account, and baseline permissions.

### Session-Related Flow

1. HRIS/contract source records **`personId`, `relationshipId`, `effectiveAt`**.
2. Identity proofing/enrollment verifies the person and authenticator.
3. IdP/SSO is configured for the account; MFA per policy.
4. IAM grants **birthright access** and additional permissions after approval if needed.
5. Only allow authenticated sessions at the appropriate effective time.
6. Each app creates a local session when the federation response is valid.
7. APIs enforce RBAC/ABAC by resource and scope.
8. Log session creation, device/risk context, and access audits.

### Before the Start Date

An account may be prepared before `effectiveAt`, but **must not automatically create sessions capable of early production access** if policy prohibits it. Distinguish between **account prepared** and **identity eligible to authenticate/use resources**.

### Example

Lan starts working on 01/12. On 28/11 HRIS already created the account, but Finance Portal only allows access to approved onboarding materials. At `effectiveAt`, the Finance Reader permission becomes active per policy; the session must also be evaluated against the new state.

## 26. Sessions in the Mover Lifecycle

A **Mover** occurs when a user changes department, role, manager, project, tenant, or contract relationship.

### Risks

Lan is logged in to Sales CRM with an active session cookie. Lan moves to Finance; IAM removes the Sales role at the IdP, yet:

- The CRM local session remains active.
- An already-issued JWT/claim in the app contains the `SALES_EXPORT` role.
- The permission cache has not been updated.
- A local group in the SaaS has not been removed.
- An old PAM eligible grant has not been revoked.

If CRM relies only on stale session data, Lan can still export customers.

### Controls to Implement

1. Receive the Mover event with **`sourceVersion`/`effectiveAt`**.
2. Recompute **desired entitlements**; revoke old roles/groups and apply new permissions.
3. Identify active sessions holding revoked permissions.
4. **Invalidate or re-evaluate the session authorization context**; force reauth/step-up where appropriate.
5. Remove delegated grants/JIT/PAM privileges lacking basis.
6. Synchronize SCIM/API targets and read back state.
7. Block the old action at the resource server, even if tokens/sessions remain alive.
8. Record a finding if residual access remains.

### A Session May Continue with Reduced Permissions

Not every Mover requires logging out of every app. If an application has authorization that always evaluates current permissions, the authenticated session may continue while old actions are Denied. For high-risk changes, **forcing reauthentication or session termination** may be required by policy.

**What must be guaranteed is effective access**, not necessarily zero open sessions on every Mover.

## 27. Sessions in the Leaver Lifecycle

A **Leaver** requires cutting off access paths that no longer have a basis as of `effectiveAt`, or earlier in emergency cases.

### Layers to Examine

| Layer | Remaining Risk | Action |
|---|---|---|
| **HRIS / identity lifecycle** | Late event or wrong relationship | Source of truth, version, `effectiveAt` |
| **IdP** | IdP session/SSO remains active | Disable login, revoke IdP sessions |
| **Application session** | Local browser sessions in SaaS | Session revocation/API or runtime deny |
| **SCIM target** | User/group/entitlement still exists | Deactivate/remove, readback |
| **OAuth AS/RS** | Refresh tokens and access tokens remain usable | Revoke/deny/introspect per capability |
| **PAM/JIT** | Privileged active grants and terminal sessions | Terminate, revoke eligibility/activation |
| **Local credentials** | PATs, API keys, SSH keys, VPN certs | Revoke/rotate and reconcile |
| **Cache/long-lived connections** | Stale claims/scopes or WebSockets still running | Invalidate, close/revalidate |
| **Audit** | Unknown whether access was actually blocked | Verified readback, negative tests |

### Emergency Leaver Scenario

- 16:00 HRIS emits an immediately effective Leaver event.
- 16:01 IdP disables the user.
- 16:03 Old CRM session can still call the API using the session cookie.
- 16:04 Gateway/CRM has not received revocation or still trusts role cache.

**The Leaver is not complete in terms of access revocation.** CRM session/authorization must be handled and reconciled rather than concluding "done" solely from IdP status.

### Session Stores and Access Tokens Must Be Distinguished

A server-side session can be deleted immediately from the store. However, a previously issued JWT access token may continue to be accepted by the RS until **`exp`** if there is no runtime state/revocation mechanism. Leaver policy must account for both and establish acceptable latency bounds.

## 28. Sessions in Rejoiner and Multiple Relationships

Someone returning to the organization may reuse a historical identity per policy, but typically has a **new relationship** with different roles and scopes.

### Do Not Reuse Old Sessions

- Sessions from ended relationships must be invalidated and never resurrected.
- Old refresh tokens / SSO remember-me tokens must not re-grant access under the new relationship without verification.
- Old roles and old JIT eligibility must not be automatically activated.
- Identity/account linking must use **stable identifiers**, not just emails that can be reused.
- MFA/reauthentication per new policy.
- Resource servers check relationship/version, not only `personId`.

### Multiple Simultaneous Relationships

One person may hold two valid separate relationships. When one relationship ends, the system must revoke **permissions derived from that relationship**, without automatically deleting genuinely valid permissions of the other relationship if policy allows.

For sessions, it should be explicit **which relationship/tenant context is active**. A session carrying only `personId` without scope distinction can cause permission confusion between contractor/employee roles or across tenants.

## 29. Privileged Sessions, PAM, and Just-in-Time Access

**Privileged Access Management (PAM)** and **Just-in-time (JIT)** typically provide controls for privileged sessions.

### Objects to Distinguish

- **Eligible role:** user is permitted to request activation.
- **Active grant:** privilege activated within a time window.
- **Privileged session:** session using high privileges via SSH, RDP, database, or console.
- **Authentication session:** user is authenticated with PAM/IdP.
- **Workload or API token:** credential issued while the grant is active.

A user may still have a regular IdP session yet **no longer hold admin rights** once the JIT grant expires.

### Illustrative JIT Workflow

~~~mermaid
flowchart TD
    REQ[User requests privileged access] --> EL{Eligible and business need?}
    EL -->|No| DENY[Deny]
    EL -->|Yes| SOD{SoD, MFA, risk and approval}
    SOD -->|Fail| DENY
    SOD -->|Pass| ACT[Activate time-bound grant]
    ACT --> SESSION[Privileged session brokered/recorded]
    SESSION --> EXP[Expiry / Emergency revoke / Leaver]
    EXP --> TERM[Terminate session and revoke grant]
    TERM --> VERIFY[Verify target no longer permits privileged action]
~~~

### Safety Objectives

- Step-up close to the time of activation.
- Do not create standing admin just to avoid approval.
- Bound **actions, resources, and TTL**.
- Log/record sensitive sessions with appropriate privacy policies.
- Ability to **kill sessions** and revoke grants during incidents/Leavers.
- Handle tokens/credentials spawned from privileged sessions.
- Readback and negative tests after expiry.

**Closing the JIT window is insufficient if an active terminal session or issued token can still execute actions.**

## 30. Concurrent Sessions, Device Sessions, and Remember Me

Users can hold multiple sessions across laptops, phones, and browsers.

### Policy Choices

| Policy | Benefits | Cost / Risk |
|---|---|---|
| **Allow multiple sessions** | Multi-device experience | More paths to revoke |
| **Limit concurrent sessions** | Reduces number of existing sessions | Can disrupt legitimate users |
| **Logout all devices** | Response during account compromise | Requires a registry and coverage |
| **Device-aware sessions** | Track/scope by device | Device ID can be spoofed if self-asserted by client |
| **Remember me** | Reduces repeated logins | Long-lived credential requires protection/rotation |
| **Risk-based reauthentication** | Increases control on anomalies | False positives and UX friction |
| **Privileged single session** | Reduces concurrent privilege | Must be applied to the right access types |

### Remember Me Is Not an Infinite Session

A "remember this device" mechanism may use a different token/cookie from a normal session. It must have **expiration, rotation, revocation, device verification, and reauthentication conditions**. Remember-me should not be used to elevate a session into MFA-high-assurance arbitrarily.

### Session Inventory

Users/admins may need to view a list of sessions, creation times, devices, approximate locations, or recent activity; this data must be presented responsibly without exposing raw session identifiers, and only authorized actors may revoke them.

## 31. Session Management in Distributed Architectures

A production system typically has multiple application instances and multiple zones.

### Reference Architecture

~~~mermaid
flowchart LR
    B[Browser] --> LB[Load Balancer]
    LB --> A1[App Instance A]
    LB --> A2[App Instance B]
    A1 --> REDIS[(Session Store)]
    A2 --> REDIS
    A1 --> PDP[Policy / Identity State]
    A2 --> PDP
    HR[HRIS / IAM Event] --> INV[Session Revocation Consumer]
    INV --> REDIS
    INV --> PDP
    A1 --> AUDIT[Audit/Telemetry]
    A2 --> AUDIT
~~~

### Design Requirements

1. Session IDs must be looked up consistently across multiple instances.
2. The store must have appropriate TTL, encryption in transit, and access control.
3. Do not store sensitive secrets directly when unnecessary.
4. Revocation operations must have **consistency and observable status**.
5. Do not let a node use a **stale local cache** too long when permissions are revoked.
6. Protect against session ID collision, enumeration, and session fixation.
7. Configure fallback for store failures according to risk level.
8. Session data schemas and encryption key rotation need migration plans.
9. Metrics and logs sufficient for incident analysis without leaking bearer secrets.
10. In multi-region deployments, define **revocation synchronization latency**.

### When the Session Store Fails

An application must not default to **Permit-all** merely because the session store cannot be queried. For sensitive actions, **fail-closed** is usually required; public pages may be handled separately. Degradation strategies must be designed, tested, and aligned with availability goals.

## 32. Concurrency, Eventual Consistency, and Stale Sessions

In IAM, data arrives from many systems and may not synchronize instantaneously.

### A Typical Race Condition

1. 10:00 User is a Mover; `SALES_EXPORT` permission is revoked.
2. 10:01 Session service marks the session as requiring revalidation.
3. 10:02 A request using an old session cache still submits `report.export`.
4. 10:03 App instance B has not yet received the invalidation event.
5. 10:04 App returns data violating policy if current permissions are not checked.

### Risk Mitigation Mechanisms

- **Authorization version / session generation** bound to subject/relationship.
- Check version on requests or at sensitive action boundaries.
- Cache TTL aligned with risk level and event invalidation.
- **Idempotent revoke** and deduplication mechanisms.
- Source events carry **version/fencing** to prevent old events from reopening sessions.
- Revalidation right before privilege escalation.
- On store timeout, do not assume "revocation not yet seen" means Permit if policy requires hard deny.
- Monitor **revocation latency**, not only whether a job received the event.

### Stale Login Response

An OIDC login completes after HRIS already emitted a Leaver event. If the application checks only the ID token at login without checking current identity status, it could create a new session for someone who has left.

**Policy must block creating new sessions for accounts/relationships that are no longer valid**, even if the login request started before the Leaver event.

## 33. WebSockets, SSE, and Long-Lived Connections

Not every session goes through short HTTP requests.

### WebSocket

After the handshake, the connection can persist for hours. If the application checks cookies/sessions only at connection time without rechecking, a Leaver user can continue sending actions over the open connection.

### Server-Sent Events (SSE)

SSE is a long-lived stream from server to client. Even if the initial endpoint was checked, the data stream can continue after entitlements change if there is no close/revalidation mechanism.

### SSH/RDP/Database Connections

Many remote sessions or database connections check authorization at session creation time, and do not necessarily disconnect when the IdP account is disabled.

### Necessary Measures

1. Bind connections to a traceable **`sessionId`/`subjectId`/`relationshipId`**.
2. Enforce appropriate **idle/absolute limits** or heartbeats/revalidation.
3. Close connections on **logout, Leaver, JIT expiry, or security incident** when policy requires.
4. Check permissions on **every sensitive action**, not just the handshake.
5. Check token refreshes and role changes.
6. Do not treat a **still-open network connection** as proof that entitlements remain valid.
7. Log `connection terminated/revoked` and reconcile when needed.

## 34. Session Auditing and Personal Data Protection

A good audit system should answer:

> Who created the session, how, in which application, what actions were performed using the session, when did the session expire or get revoked, and were any requests Permitted after that point?

### Useful Events

- **AuthenticationSucceeded/Failed**.
- **SessionCreated**.
- **SessionRotated**.
- **SessionRefreshed/ActivityUpdated**.
- **ReauthenticationRequired/Completed**.
- **StepUpSucceeded/Failed**.
- **PrivilegedGrantActivated**.
- **SessionRevoked/Expired**.
- **AllSessionsRevoked**.
- **FederatedLogoutReceived**.
- **AccessDeniedAfterRevoke**.
- **StaleSessionRejected**.
- **LongLivedConnectionTerminated**.
- **SessionReconciliationFinding**.

### Illustrative Audit Record

~~~json
{
  "eventId": "session-evt-20261123-081",
  "eventType": "SessionRevoked",
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v2",
  "applicationId": "finance-portal",
  "sessionReference": "hashed-or-random-audit-ref",
  "reasonCode": "LEAVER_EFFECTIVE",
  "sourceEventId": "hris-event-8192",
  "sourceVersion": 24,
  "revokedAt": "2026-11-23T16:00:04+07:00",
  "policyVersion": "session-policy-v7",
  "correlationId": "corr-session-889"
}
~~~

This is an illustrative schema, not a SCIM/OIDC standard. **A `sessionReference` used for auditing must not enable unauthorized login or lookup**; avoid logging raw cookies, access/refresh tokens, private keys, or passwords.

### Privacy

- Collect **only data necessary** for security and operations.
- Restrict who can view session/device/IP metadata.
- Define retention per policy and applicable obligations.
- Avoid using session history for purposes beyond authorized scope.
- Distinguish **security signals** from inferring user identity solely from IP or device.
- Protect logs against unauthorized modification and avoid leaks in traces.

## 35. Session Management Metrics and Alerts

| Metric | Purpose | Misinterpretation to Avoid |
|---|---|---|
| **Active sessions by application** | Know scope of live sessions | Active session does not equal active entitlement |
| **Session creation rate** | Detect login anomalies | Can rise due to legitimate traffic |
| **Idle/absolute expiration counts** | Verify timeouts operate | High expiration count does not by itself prove security |
| **Session fixation prevention rate** | Track ID rotation/login security | Must verify old ID is no longer usable |
| **Concurrent sessions per user** | Detect excessive device usage | Can be legitimate for on-call |
| **Step-up completion/failure** | Assess security and UX | Does not equal granting permission |
| **Session revocation latency** | From JML/incident to local sessions unusable | Measure at target, not just queue |
| **Leaver residual sessions** | Sessions still usable after `effectiveAt` | Prioritize action-level validation |
| **Token replay/reuse alerts** | Detect suspected token theft | Must investigate false positives |
| **Stale authz cache denies** | Old permissions denied after Mover | Good, but verify coverage |
| **Federated logout success** | Whether OP/RPs received/applied logout | Do not conclude all RPs logged out together |
| **Local session inventory coverage** | How many SaaS apps have session API/visibility | Legacy apps may be missing |
| **Privileged session termination time** | PAM grant/session cut at expiry | External tokens/connections may remain |
| **WebSocket termination coverage** | Long-lived connections revalidated | Check all protocols in use |
| **Unauthorized action after revoke** | Negative validation once access is cut | Must treat any remaining Permit as an incident |

**Do not optimize solely by "how many sessions were deleted."** The security goal is **no policy-violating actions executed**, while managing UX and availability reasonably.

## 36. Common Session Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Predictable Session ID** | Session enumeration/hijacking | CSPRNG and sufficient entropy |
| **No rotation after login** | Session fixation | Regenerate upon identity upgrade |
| **Putting Session ID in URL** | Leaked via logs/referrer | Protected cookies |
| **Missing `Secure`/`HttpOnly`** | Easier cookie leakage | Cookie flags + TLS |
| **Relying solely on `SameSite`** | CSRF can still happen | CSRF tokens / Origin policy |
| **Storing refresh tokens in `localStorage`** | XSS steals token | BFF/server storage or suitable design |
| **No absolute timeout** | Sliding session lives too long | Independent max lifetime |
| **Not distinguishing IdP and RP sessions** | Incomplete logout | Federated logout integration |
| **Only disabling IdP on Leaver** | SaaS/API sessions continue | Multi-layer revoke/readback |
| **Trusting stale JWT role claims** | Mover retains old permissions | State/version checks, appropriate TTL |
| **Not handling refresh tokens** | Client can mint new tokens | AS revocation/rotation |
| **Not closing WebSockets** | Actions continue over old connection | Connection lifecycle/revalidation |
| **MFA = admin Permit** | Authorization bypass | Check action/resource/SoD |
| **Sessions in single-node RAM** | Lost/inconsistent sessions across load balancing | Shared store or proper architecture |
| **Permit on session store failure** | Unintended fail-open | Fail-closed for sensitive actions |
| **Trusting overly broad cookie `Domain`** | Subdomain attacks / session confusion | Host-only cookies |
| **Logout only clears cookie** | Server session remains usable | Invalidate backend session |
| **Not mapping `relationshipId`** | Permissions from old relationship survive Rejoiner | Scoped session context |
| **Logging raw session cookie** | Bearer secret leaks into observability | Redaction and separate audit reference |
| **Closing incident on revocation job `SUCCESS`** | Target access not yet cut | Readback, negative action tests |

## 37. Session Testing: Functional, Security, and JML

| Test Case | Scenario | Expected Result |
|---|---|---|
| **Valid login** | ACTIVE user, authentication succeeds | New session created for the right subject |
| **Failed login** | Wrong credential/MFA | No authenticated session created |
| **Session fixation** | Anonymous ID known by attacker | ID changes at login; old ID invalid |
| **Randomness** | Multiple sessions created | IDs cannot be guessed/reused per policy |
| **Idle expiry** | Inactivity past threshold | Session no longer usable |
| **Absolute expiry** | Continuous requests past limit | Session still expires |
| **Reauth freshness** | Stale `auth_time` on sensitive action | Reauthenticate/step-up |
| **Cookie flags** | `Set-Cookie` response | Correct `Secure`, `HttpOnly`, `SameSite`, `Path` |
| **Host-only cookie** | `__Host-session` with `Domain` | Browser rejects or policy test fails |
| **CSRF** | Cross-site POST without protection | Deny |
| **XSS** | Script injection attempts to read cookie | `HttpOnly` protects raw cookie; app must prevent XSS |
| **Logout** | Session revoked | Old cookie not accepted by server |
| **Logout all devices** | Two sessions on two devices | All in-scope sessions revoked |
| **IdP logout only** | RP keeps local session | Do not assume RP logged out; test integration |
| **RP logout only** | OP session still active | Re-login behavior per policy; do not falsely report global logout |
| **Refresh token reuse** | Rotated token reused | Detected/handled per AS policy |
| **Stale access token** | Role removed, JWT unexpired | API Denies policy-violating action |
| **Wrong audience** | Token for API A sent to API B | Deny |
| **Wrong tenant** | Tenant A user calls Tenant B object | Deny |
| **MFA success no permission** | User lacks `report.export` | 403/Deny despite successful step-up |
| **Mover** | Sales role removed while CRM session remains | Sales action Denied |
| **Leaver** | Account disabled while session remains | Disallow new session creation / continuing actions |
| **Rejoiner** | New relationship, old session still around | Do not resurrect old session/roles |
| **PAM expiry** | Privileged grant expired | Admin action Denied, session handled |
| **Long-lived socket** | Leaver while WebSocket active | Socket closed/revalidated, action not Permitted |
| **Multi-instance** | Requests across different app nodes | Consistent session state/expiry |
| **Out-of-order revocation event** | Login event arrives after Leaver event | Version/fencing prevents re-grant |
| **Session store outage** | Store unavailable | Do not automatically Permit sensitive actions |
| **Audit** | Session create/revoke | Full traceability without leaking credentials |
| **Reconciliation** | Local SaaS session not yet revoked | Finding stays OPEN until blocked |

### Required Test Layers

1. **Unit tests:** TTLs, session state transitions, version checks.
2. **Cookie/browser tests:** flags, `SameSite`/SSO compatibility, and cross-origin.
3. **Authentication tests:** login, MFA, reauth, risk changes.
4. **Authorization tests:** action/resource/tenant/SoD with a valid session.
5. **Federation tests:** RP/OP sessions and supported logout protocols.
6. **Token tests:** access/refresh validity, replay, revocation.
7. **JML regression tests:** Joiner, Mover, Leaver, Rejoiner.
8. **Concurrency/failure injection:** session store outages, event reordering, races.
9. **Long-lived connection tests:** WebSockets, SSE, SSH/PAM.
10. **Audit/privacy tests:** event correlation without recording raw secrets.

## 38. Runbook: Session Errors and Session Hijacking Incidents

### A. User Logged Out Prematurely

1. Check **idle/absolute TTL**, cookie `Max-Age`, and server clock.
2. Check load balancer / shared session store and node-specific caching.
3. Check cookie `Path`/`Domain`/`SameSite`/`Secure` or browser policies.
4. Check IdP/RP login/logout and OIDC callback/`nonce`/`state`.
5. Check whether session rotation or an account/risk signal legitimately revoked it.
6. Do not fix by setting TTL to infinite or disabling session validation.

### B. User Logged Out But Access Still Works

1. Determine whether logout scoped to **app, IdP, or all devices**.
2. Check whether the backend session record was invalidated.
3. Check RP/SaaS local sessions and global logout integration.
4. Check access/refresh tokens, local PATs, and caches.
5. Check long-lived connections.
6. Retry the old action with the revoked credential in a controlled test environment.
7. Log a finding if any Permit path remains.

### C. Session Hijacking Detected

1. Prioritize blocking sensitive actions and **revoking in-scope sessions**.
2. Revoke/rotate related refresh tokens and credentials as needed.
3. Identify timestamp, user, application, and session audit reference.
4. Check for signs of XSS, cookie/token leaks in logs, browser extensions, or compromised devices.
5. Force strong reauthentication per policy.
6. Audit actions performed and data accessed.
7. Remediate root cause and update detection/risk controls.
8. Do not paste raw session cookies into incident tickets.

### D. Leaver Still Has Active Sessions

1. Obtain HRIS Leaver event, `relationshipId`, `effectiveAt`, and version.
2. Verify IdP disablement and ability to create new logins/sessions.
3. Revoke local sessions per app and token families at the AS.
4. Check SaaS SCIM User/Group, PAM, SSH/VPN, PATs/API keys.
5. Close or revalidate WebSockets/SSE and long-lived connections.
6. Block resources/actions at the PEP/RS according to risk.
7. Perform readback, negative tests, and revoke SLA checks; do not conclude from job status alone.
8. Keep an assigned finding open until effective access complies with policy.

### E. User Moved and Lost Needed Permissions

1. Check the JML source and desired roles for the new position.
2. Determine whether the removed permission was right or wrong for the Mover event.
3. Check SCIM/API provisioning and authorization cache/`sessionVersion`.
4. If the new permission requires approval, follow the proper Access Request process.
5. Do not restore old Sales Admin just to fix a Finance Reader error.
6. After changes, test both **new action Permit** and **old action Deny**.

## 39. End-to-End Scenario: Lan's Working Session

Suppose an enterprise uses **HRIS, an IdP with MFA, Finance Portal, CRM, IAM/IGA, SCIM**, and a **PAM broker** for privileged access.

### Phase 1 — Joiner and First Session

HRIS creates identity **person-2046**, `relationshipId`, and `effectiveAt` for Lan. After identity proofing and passkey/MFA enrollment, Lan logs in to the IdP; Finance Portal validates the OIDC login response and creates a **local session** with a `Secure`/`HttpOnly`/`SameSite` cookie. Lan reads reports via the API, where the system checks Finance Reader and tenant.

### Phase 2 — Normal Session and Privileged Access

Lan needs to export sensitive data. The normal session only satisfies read conditions, so the API requires **step-up**. Lan completes strong authentication, yet the API still checks the **`report.export` entitlement** and verifies the data belongs to an authorized project. When Lan needs JIT export for 30 minutes, PAM/IGA activates a time-bound grant; it does not turn the entire browser session into an unlimited export right.

### Phase 3 — Device Change

Lan logs in on another device. The system creates a **new session** with separate identity and device metadata while tracking concurrent sessions. If Lan selects "logout all devices," the backend must revoke both sessions in Finance and related tokens within supported scope.

### Phase 4 — Mover

Lan transfers from Sales to Finance. HRIS emits a Mover event. CRM still holds a local session and a JWT containing the old `SALES_EXPORT` role. IAM removes the role/group and CRM re-checks `authorization version`; the **`customer.export`** request is Denied. Finance Portal can keep the authenticated session while only Permitting under the new permissions, without necessarily logging out every service if policy does not require it.

### Phase 5 — Leaver

Lan leaves the company effective immediately. The IdP blocks new logins, yet Finance Portal still holds an unexpired cookie. The app receives the revocation event and the server store invalidates the session; the authorization layer also checks the updated lifecycle state. OAuth refresh tokens are handled at the AS, and APIs stop allowing tokens with old claims per policy. PAM terminates privileged sessions. A long-lived WebSocket connection must be closed or revalidated.

### Phase 6 — Rejoiner

Lan returns under a new employment relationship. IAM may link the historical identity, but does not reuse previously revoked sessions/tokens/approvals. The app creates a new session after authentication, and permissions are computed from current roles, relationship, and policy.

### Scenario Conclusion

**A session is a mechanism for maintaining an authentication context, not an immutable source of permissions.** A secure system must simultaneously manage **IdP sessions, application sessions, API tokens, out-of-band credentials, and permissions at resource servers**, especially during Mover/Leaver events.

## 40. Secure Session Management Design Checklist

1. **Definitions:** Have sessions, cookies, ID tokens, access tokens, and refresh tokens been distinguished?
2. **Identity:** Are sessions bound to the right `subjectId`, tenant, and relationship/version when needed?
3. **Creation:** Are authenticated sessions created only after validating login/federation results?
4. **Session ID:** Does it use CSPRNG and appropriate randomness?
5. **Fixation:** Are session IDs rotated on login/step-up or privilege changes?
6. **Cookies:** Are `Secure`, `HttpOnly`, `SameSite`, `Path`/`Domain`, and `__Host-` configured properly?
7. **Transport:** Is TLS used exclusively, with no raw session IDs in URLs/logs?
8. **Timeouts:** Are idle and absolute lifetimes enforced on the server?
9. **Reauthentication:** Do sensitive actions require appropriate MFA/step-up?
10. **Browser token storage:** Have XSS/CSRF and BFF/server-side alternatives been evaluated?
11. **CSRF:** Do cookie-authenticated state-changing APIs have effective defenses?
12. **XSS:** Are appropriate output encoding/CSP/script controls in place?
13. **Logout:** Does logout both clear cookies and invalidate the backend session, not just one side?
14. **Federated logout:** Is it clear which IdPs/RPs support OIDC/SAML logout?
15. **Token revocation:** Are access/refresh tokens handled according to issuer and RS capabilities?
16. **RBAC/ABAC:** Does a valid session still require action/resource permission checks?
17. **SoD:** Are dynamic SoD and object ownership still enforced?
18. **Authz cache:** Are stale permissions invalidated/versioned after Mover/Leaver?
19. **SCIM:** Is deactivating an account/group never mistaken for killing all sessions?
20. **JIT/PAM:** Do privileged sessions/grants terminate on expiry?
21. **Concurrent sessions:** Are inventory, device-aware revocation, and logout-all-devices available when needed?
22. **Remember me:** Do separate tokens have TTL, rotation, and revocation?
23. **Long-lived connections:** Are WebSocket/SSE/remote sessions revalidated or terminated?
24. **Distributed store:** Do multiple instances share consistent session state and TTLs?
25. **Failure mode:** Do store/IdP/PDP failures avoid automatically Permitting sensitive actions?
26. **JML Joiner:** Are sessions prevented from gaining early production access before `effectiveAt` if policy forbids it?
27. **JML Mover:** Are old roles Denied even while the session remains authenticated?
28. **JML Leaver:** Are local sessions, IdP, refresh tokens, PAM, and local credentials revoked?
29. **Rejoiner:** Are sessions and permissions from old relationships prevented from resurrecting?
30. **Event version:** Are stale events/logins/refreshes prevented from re-granting access after Leaver?
31. **Audit:** Are session creation/rotation/revocation/actions logged with non-credential references?
32. **Privacy:** Are IP/device/login metadata collected and retained minimally?
33. **Monitoring:** Are session revocation latency and access-denied-after-revoke measured?
34. **Tests:** Are fixation, CSRF, XSS, stale JWT claims, and replay tested?
35. **Coverage:** Is there an inventory of SaaS/local apps that do not support global logout?
36. **Negative verification:** Must old tokens/sessions be Denied on critical action paths?
37. **Closure:** Are incidents/JML events never closed solely because "IdP was disabled" or cookies cleared?

### Key Takeaways

**A session is a maintained context that enables a system to identify and control a sequence of interactions from an authenticated subject.** Sessions may rely on **opaque IDs + server stores**, **protected cookies/tokens**, or specialized models; what matters is **proper creation, protection, time bounding, rotation, logout, reauthentication, and revocation**. **A cookie is not a server session; a session is not an access token; an IdP session is not all local application sessions; authentication is not authorization.** Within the **IAM Identity Lifecycle**, changes across **Joiner–Mover–Leaver** must propagate into **sessions, tokens, RBAC/ABAC, SCIM provisioning, PAM/JIT, and resource servers** to ensure **no residual access remains** once the basis for identity or permissions has ended.
