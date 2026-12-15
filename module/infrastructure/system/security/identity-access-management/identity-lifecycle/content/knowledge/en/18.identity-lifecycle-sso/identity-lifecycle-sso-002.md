# SSO Session in IAM Identity Lifecycle Management

> **Chapter: SSO.** An **SSO session** is the session state established while a user performs federated login (**Single Sign-On — SSO**), allowing trusted applications to recognize that the user has been authenticated without forcing them to re-enter credentials at every application. In practice, there is no single "global SSO session" spanning every system: the session at the **Identity Provider (IdP)**, local sessions at **Relying Parties/Service Providers (RP/SP)**, and **tokens issued for APIs** differ in lifecycle, storage location, and revocability. Understanding those differences is essential to managing sessions properly during **Joiner–Mover–Leaver**, RBAC/ABAC permission changes, and safe Leaver execution.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **IdP session**, **application session**, **authentication assertion/token**, **access token**, and **refresh token**.
2. Explain how sessions are established in **OIDC/OAuth 2.0** and **SAML 2.0**, including the relationships among cookies, redirects, tokens, and application sessions.
3. Design **idle timeout**, **absolute timeout**, reauthentication requirements, MFA step-up, logout mechanisms, and session revocation.
4. Recognize risks of **session fixation, hijacking, CSRF, token replay, cookie leakage, stale claims, and residual sessions**.
5. Analyze the impact of **Joiner–Mover–Leaver**, IdP, SCIM, RBAC/ABAC, and privileged accounts on existing sessions.
6. Build testing, monitoring, and reconciliation procedures for SSO sessions across multiple applications to avoid false revocation conclusions.

## 1. What Is an SSO Session and Why Is It Easily Misunderstood?

An employee opens CRM, is redirected to the IdP, completes login with MFA, and returns to CRM. Later, this person opens the wiki system and does not have to enter a password again. This is the typical SSO experience.

However, there are at least **three state layers**:

- **IdP session:** The IdP remembers that the browser or client has authenticated, typically using a cookie or its own session management mechanism. This session can allow the user to obtain an authentication result for another application without repeating the entire login step.
- **Application session (RP/SP session):** CRM, wiki, or another application may create its **own session cookie**, or use an application session mechanism after validating the SSO result. Each application has its own lifetime, state, and policies.
- **Access tokens and credentials:** An application may hold or use ID tokens, access tokens, refresh tokens, or other credentials to call APIs. They have separate usage conditions and lifetimes; they should not be equated with IdP cookies or application sessions.

Therefore, **IdP session expiration does not mean every app session expires immediately**. Similarly, logging out of CRM once does not necessarily clear the IdP session or log out of the wiki. Synchronization depends on the protocol, logout configuration, architecture, and capabilities of each system.

### Illustrative scenario

**Lan** logs in to the IdP at 08:00, then enters CRM and wiki.

| Component | Post-login result | Managing entity | Impact if IdP session expires at 12:00 |
| --- | --- | --- | --- |
| IdP | Has central login session. | IdP. | Next authentication request may require re-login. |
| CRM | Has local session cookie. | CRM/RP. | CRM may still accept the session until its own limit, if it does not re-check. |
| Wiki | Has separate session or token-based mechanism. | Wiki/SP. | Does not auto-sync with CRM unless specifically designed to. |
| Reporting API | Has access token for API. | Authorization Server and Resource Server. | Token may remain valid depending on validation and revocation mechanisms. |

Do not infer a specific product's actual behavior solely from an example table. During implementation, read the system's policies, test login/logout flows, and **verify actual state**.

## 2. Distinguishing Identity, Account, Authentication, and Session

An SSO session is the outcome of **authentication**, but it operates within a broader **IAM lifecycle** system with distinct concepts:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Identity** | Who is the subject managed by IAM? | Identity ID-2041 linked to HR record. |
| **Account** | Which systems does the subject have accounts in? | IdP User, CRM User, wiki User. |
| **Identity proofing** | Has the identity been bound reliably to the right person? | Joiner profile verified per policy. |
| **Authentication** | How does the requester prove control over an authenticator? | Passkey or password with MFA. |
| **SSO session** | How is the authentication result maintained for subsequent interactions? | IdP session and application cookies. |
| **Authorization** | What is the user allowed to do on which resource, under what conditions? | RBAC/ABAC decides permission to view reports. |
| **Provisioning** | Have accounts and permissions at the application been created/updated/locked? | SCIM User active=false after Leaver. |

**A valid authenticated session does not equate to all permissions being valid.** For example, after a Mover event, Lan is still the same person and can continue authenticating successfully; however, the SupportAdmin permission must no longer be usable once Lan moves to Finance. The application must update and enforce authorization independently of whether the SSO session is still alive.

### Three-layer session model

~~~mermaid
flowchart TD
    U["User and device"] --> B["Browser / Native client"]
    B --> IDP["IdP: authentication, MFA<br/>IdP SSO session"]
    IDP --> RP1["RP/SP: CRM<br/>App session A"]
    IDP --> RP2["RP/SP: Wiki<br/>App session B"]
    IDP --> RP3["RP/SP: Dashboard<br/>App session C"]
    RP1 --> API["API: access token<br/>per-request authorization"]
    HR["HR / JML source"] --> IAM["IAM lifecycle<br/>Identity + state"]
    IAM --> IDP
    IAM --> SCIM["SCIM / provisioning"]
    SCIM --> RP1
    SCIM --> RP2
    SCIM --> RP3
    IAM --> AUD["Audit and reconciliation"]
    IDP --> AUD
    RP1 --> AUD
    RP2 --> AUD
    RP3 --> AUD
~~~

The connectors in the diagram represent conceptual relationships only; they do not imply that the IdP directly creates app sessions or that SCIM is always integrated across all applications.

## 3. How Is an SSO Session Formed via OIDC?

**OpenID Connect (OIDC)** is an identity protocol layer built on OAuth 2.0. A **Relying Party (RP)** application can rely on an IdP/OpenID Provider to authenticate users. In modern web applications, **Authorization Code Flow with PKCE** is often an important choice for suitable clients.

### Reference flow

~~~mermaid
sequenceDiagram
    actor User as Lan
    participant Browser as Browser
    participant RP as CRM / Relying Party
    participant OP as OIDC Provider / IdP
    User->>Browser: Access CRM
    Browser->>RP: GET /dashboard
    RP-->>Browser: Redirect to authorization endpoint
    Browser->>OP: Authorization request: client, state, PKCE
    OP->>OP: Check IdP session
    alt IdP session insufficient
        OP->>User: Require login/MFA per policy
        User-->>OP: Complete authentication
    else IdP session sufficient
        OP->>OP: Use valid IdP session
    end
    OP-->>Browser: Redirect authorization code and state
    Browser->>RP: Callback to redirect URI
    RP->>RP: Validate state and callback
    RP->>OP: Exchange code with PKCE verifier
    OP-->>RP: Token response
    RP->>RP: Validate ID token and identity
    RP-->>Browser: Create secure application session
    Browser->>RP: Subsequent request with app cookie
    RP-->>Browser: Return resource per current permissions
~~~

In this flow:

1. The IdP decides whether fresh authentication is needed or the current IdP session can be used.
2. The RP validates the callback and tokens per OIDC requirements, including issuer, audience, signature, expiration, and claims/constraints applicable to the flow.
3. The RP links the **subject from the specific issuer** to the right application account; avoid using email as the sole key.
4. The RP may create a **separate app session** for the browser, typically using a secure cookie.
5. When the app session expires, the RP can initiate the OIDC flow again. If the IdP session is still alive and meets policy, the user can achieve SSO again without entering a password.

### ID token, access token, and refresh token are not the same

| Artifact | Typical purpose | What must not be inferred |
| --- | --- | --- |
| **ID token** | Conveys authentication/identity result from the OpenID Provider to the RP per OIDC. | Must not be used arbitrarily as an access token for APIs. |
| **Access token** | Allows a client to call a resource server per audience, scope, and policy. | Not inherently user authentication proof intended for an RP. |
| **Refresh token** | Allows a client to request new tokens per issued mechanism and controls. | Does not mean all old access tokens are revoked when the refresh token is withdrawn. |
| **IdP session cookie** | Maintains session at the IdP per browser or product mechanism. | Not CRM's or Wiki's cookie. |
| **App session cookie** | Maintains separate CRM/Wiki session after SSO. | Does not force the IdP to still have a session on every app request. |

**OAuth 2.0 alone is an authorization framework**; an arbitrary access token should not automatically be treated as proof that a user is logged in to an RP. Use OIDC results for their intended purpose or the corresponding authentication protocol.

### Critical OIDC checks

- **state** protects request–callback binding and serves as part of CSRF defense in appropriate flows.
- **PKCE** binds the authorization code to the client that initiated the request, reducing the risk of code interception and unauthorized exchange.
- **nonce**, when used per profile/flow, must be matched properly against the ID token.
- Validate **issuer** and **audience**; do not trust a token solely because its signature is valid if it was issued for another issuer/client.
- Validate signatures against configured algorithms and trusted keys; do not accept arbitrary algorithms/keys from untrusted data.
- **sub** is the subject identifier scoped to the issuer, not interchangeable with email, display name, or HR ID.
- **auth_time, acr, amr** can serve as signals supporting freshness and authentication method checks when provided by the IdP under contract; do not infer assurance levels solely from a claim's presence.

**Key point:** OIDC tells the RP the authentication outcome from the IdP. The RP remains responsible for its own app session and how permissions are enforced at APIs/resources.

## 4. SSO Session via SAML 2.0

In **SAML 2.0**, the **Identity Provider** authenticates the user and issues a SAML Response/Assertion to the **Service Provider (SP)**. The SP validates the message and can create a separate application session.

### Typical SP-initiated steps

1. User accesses the SP without a valid app session.
2. SP redirects or sends an **AuthnRequest** to the IdP.
3. IdP evaluates whether the current session qualifies or requires re-authentication per policy.
4. After authentication, IdP returns a SAML Response/Assertion to the appropriate endpoint.
5. SP verifies the signature on the appropriate element, trust metadata, issuer, audience, recipient/destination, validity window, SubjectConfirmation, and request binding when applicable.
6. SP maps the subject to the right account/tenant and creates an **SP session**.

### Session-related attributes

| SAML element | Role | Points to note |
| --- | --- | --- |
| **AuthnStatement** | Information about user authentication. | May include AuthnInstant and SessionIndex. |
| **SessionIndex** | Supports identifying an AuthnStatement's session in related mechanisms. | Not the session cookie ID of every SP and does not guarantee system-wide SLO. |
| **SessionNotOnOrAfter** | Upper time bound beyond which the session tied to the authentication statement should not continue per protocol semantics. | Does not automatically dictate total local cookie lifetime if the SP does not apply it properly. |
| **Conditions/NotOnOrAfter** | Limits the validity window during which the assertion may be used. | Assertion expiration does not mean every prior SP session expires instantly. |
| **NameID** | Subject identifier in the configured format. | Must consider IdP, namespace, and mapping; email format does not guarantee uniqueness/immutability. |
| **ForceAuthn** | SP requests the IdP to re-authenticate directly rather than relying only on an old session when properly supported. | Re-authentication and assurance factors still depend on actual policy. |

With **IdP-initiated SSO**, the SP may lack a matching AuthnRequest to check InResponseTo as in the SP-initiated flow. If an organization allows this mode, dedicated protections and trust boundaries must be defined; do not skip signature, audience, time, or subject checks just to "make login work".

### IdP session differs from SP session

When the IdP session ends, the SP can continue keeping its own session until the app expires it or receives and executes a trusted logout event. Thus, **SAML Single Logout (SLO)** is a configurable protocol capability, **not a guarantee** that all applications always log out simultaneously.

## 5. Session Lifecycle: Creation, Maintenance, Step-Up, and Termination

An internal design can consider these states:

~~~mermaid
stateDiagram-v2
    [*] --> UNAUTHENTICATED
    UNAUTHENTICATED --> AUTHENTICATING: Start SSO
    AUTHENTICATING --> AUTHENTICATED: Valid IdP result
    AUTHENTICATING --> UNAUTHENTICATED: Failed/canceled
    AUTHENTICATED --> STEP_UP_REQUIRED: Sensitive resource
    STEP_UP_REQUIRED --> AUTHENTICATED: Step-up satisfied
    STEP_UP_REQUIRED --> REVOKED: Policy denied
    AUTHENTICATED --> EXPIRED: Idle/absolute timeout
    AUTHENTICATED --> LOGGED_OUT: Logout
    AUTHENTICATED --> REVOKED: Suspend/Leaver/risk
    EXPIRED --> [*]
    LOGGED_OUT --> [*]
    REVOKED --> [*]
~~~

This is an illustrative state machine, not a mandatory state machine for OIDC/SAML or any IdP product. **IdP session, RP/SP session, and tokens** can be in different states at the same time.

### Idle timeout and absolute timeout

Two common concepts:

- **Idle timeout:** the session becomes invalid after a period of inactivity as defined by the system.
- **Absolute timeout:** the session has a maximum lifetime from the time it was established, even if the user remains active.

Internal example:

~~~text
createdAt = 08:00
lastActivityAt = 09:40
idleLimit = 30 minutes
absoluteLimit = 8 hours

expiresAt = min(
    lastActivityAt + idleLimit,
    createdAt + absoluteLimit
)
~~~

This is a conceptual calculation; it is necessary to define which events count as activity, the renewal mechanism, timezones, and the clock source. Do not use the same timeout values for every application without considering sensitivity, operational needs, and technical capabilities.

### Reauthentication and step-up

**Reauthentication** requires proving control over the authentication method again after a period or upon risk. **Step-up authentication** requires a higher assurance level before permitting a sensitive action.

For example, a user reading the wiki can use the current SSO session; when opening the production admin console, policy requires **phishing-resistant MFA** and possibly PAM/JIT. A prior session authenticated only with a weak method does not automatically become sufficient simply because an admin role was assigned after a Mover event.

In OIDC, an RP can use mechanisms requesting appropriate freshness such as **max_age** or **prompt=login** per contract; however, forcing re-authentication at the IdP **does not automatically mean** strong MFA required by the resource was applied. Authentication context/assurance must be verified and policy enforced in the application.

## 6. Cookies and Application Sessions: Browser-Side Protection

In the web model, an RP/SP can use cookies to associate requests with an authenticated session. Cookies and server-side state must be protected, because a stolen cookie can allow using the session without repeating MFA.

### Key controls

| Control | Security meaning | Verification point |
| --- | --- | --- |
| **HTTPS/TLS** | Protects session data in transit. | Do not accept insecure transport for credentials/sessions. |
| **Secure cookie** | Cookie sent only over secure connections per browser attribute. | Ensure the attribute is configured in production environments. |
| **HttpOnly cookie** | Restricts JavaScript from reading the cookie. | Inspect where tokens/cookies are stored and XSS impact. |
| **Appropriate SameSite** | Restricts certain cross-site cookie-sending scenarios. | Do not treat SameSite as a substitute for all CSRF defenses. |
| **Cookie scope** | Limits domain/path receiving the cookie. | Do not share sessions with unnecessary subdomains or apps. |
| **Session ID rotation** | Reduces session fixation risk upon authentication state changes. | After login/step-up, the new session does not depend on a potentially fixed prior ID. |
| **Server-side revocation** | Provides a way to invalidate sessions or check status before processing. | Old cookies after logout/Leaver cannot be used per policy. |
| **Session lifetime** | Idle, absolute, and time-bound privileged sessions. | Sessions expire per defined rules. |
| **CSRF defense** | Protects state-changing actions. | Invalid requests do not execute actions even when the browser holds cookies. |

**Session fixation** occurs when an attacker forces a victim to use a known session ID, then exploits it after the victim logs in. An application must establish/rotate session identifiers appropriately at login boundaries, assurance-level changes, or security events.

### Multi-device logins

A single person can simultaneously have:

- An IdP session on a corporate laptop browser.
- An IdP session on a mobile phone.
- A CRM session in a different browser.
- API tokens held by an authorized client.

"Logout this device" and "logout all devices" features must have **defined semantics**. Testing must verify the scope of each command; do not assume deleting one browser cookie immediately invalidates all devices, applications, refresh tokens, and access tokens.

## 7. Cross-Application Logout and Session Revocation

A common issue occurs when a user clicks "Sign out" in one application, yet can still access another application because the IdP or other SPs still hold their own sessions.

### Different logout scopes

| Action | Achievable scope | Common limitations |
| --- | --- | --- |
| **Local logout at RP/SP** | Invalidates only that application's session. | May leave the IdP session and other app sessions intact. |
| **IdP logout** | Ends the central session per IdP capabilities. | App sessions or separate API tokens may persist. |
| **OIDC RP-Initiated Logout** | RP sends the user to the OpenID Provider's logout endpoint per support/config. | Does not guarantee all RPs have destroyed their local sessions. |
| **OIDC Front-Channel Logout** | Notifies integrated RPs via browser flows. | Depends on browser, cross-site behavior, and RP support. |
| **OIDC Back-Channel Logout** | OpenID Provider sends a logout token server-to-server to supported RPs. | Requires validating logout token, session/sub mapping, and delivery/retry handling. |
| **SAML Single Logout** | Coordinates logout between IdP and SPs implementing SLO. | Some SPs may not participate, or may encounter timeouts or independent sessions. |
| **Revoke refresh token/session** | Prevents certain renewals or session continuations. | Does not automatically invalidate valid self-contained access tokens. |
| **Application/API-specific revocation** | Invalidates cookies, PATs, tokens, or sessions directly at the target. | Must integrate APIs and verify each provider's semantics. |

### Principles for handling logout events

1. Verify the logout message was issued by a **trusted source**, with matching issuer, audience, signature, and protocol requirements.
2. Bind logout to the exact **subject and session**; avoid logging out the wrong person solely due to identical emails.
3. Operations must be **idempotent**: re-delivery of the same event must not create new sessions or cause cascading errors.
4. Prevent replay, enforce time bounds, check message status, and write audits with correlation IDs.
5. When delivery fails, retry with limits and route to a handling/reconciliation queue; do not assume all RPs logged out.
6. Catalog which RP/SP supports which logout type and **test the actual revocation path**.

**Do not use logout as the sole Leaver control.** Leaver typically requires disabling accounts, revoking groups/permissions, revoking sessions/tokens/credentials, and verifying at target applications.

## 8. Self-Contained Tokens, Caching, and Residual Access

Even after the IdP session ends, application tokens and sessions may remain usable under each Resource Server's policies.

### Access tokens and refresh tokens

- **Self-contained access tokens**, such as JWTs used as bearer tokens, can be validated by a Resource Server for signature and expiration without querying the IdP again. Without a revocation or status-checking mechanism, the token may still be accepted until it expires.
- **Opaque tokens** can be verified via introspection if the architecture uses it; this lets the Resource Server rely on server-side state, but is only safe when it actually performs the check with an appropriate caching policy.
- **Refresh tokens** allow obtaining new tokens if not expired and not revoked. Revoking a refresh token blocks renewal, but does not automatically invalidate already-issued access tokens.
- **App session cookies** may continue existing even after the ID token expires; local sessions require separate lifetime and revocation controls.

### Stale claims after Mover

Lan is in Support at 08:00 and logs in via SSO; the application creates a session containing `department=Support`. HR emits a Mover to Finance at 09:00.

If the application uses the department in the old session to decide ticket viewing permissions, Lan may continue enjoying the old department's permissions until the session expires, unless:

1. The application checks authorization via a policy engine or sufficiently fresh attribute source at usage time.
2. The application has a mechanism to receive changes and invalidate/refresh sessions, claims, or caches.
3. The system enforces short lifetimes or risk-accepted residual bounds.

**Do not treat a validly signed claim as permanently current organizational data.** A signature proves origin and integrity of the claim at issuance time, not that `department`/`manager` remain accurate after a Mover event.

### Controlling residual exposure time

A design needs to define:

| Access path | Practical limit | Appropriate control |
| --- | --- | --- |
| Server-side app session | Until invalidated or expired. | Central/local revocation, check User status on sensitive actions. |
| Offline JWT access token | Until `exp` or blocked via supplemental mechanism. | Appropriate TTL, introspection/gateway/policy check when needed, denylist per capability. |
| Refresh token | Can request new tokens until revoked/expired. | Token rotation/revocation and session management. |
| Cached RBAC/ABAC attributes | Until cache invalidation/refresh. | Event updates, TTL, policy lookup, request-time permission checks. |
| Separate PAT/API key | May be independent of SSO sessions. | Inventory and revoke/rotate in application/secret manager. |

If policy requires **immediate revocation**, do not rely solely on long-lived self-contained tokens verified offline without supplemental controls meeting the requirement.

## 9. SSO Session in Joiner–Mover–Leaver

SSO sessions are closely tied to **identity sources**, **effective dates**, and **actual effective permissions**.

### Joiner: preparing accounts does not mean opening sessions

In Joiner:

1. HR/contract source defines identity, start date, manager, and working conditions.
2. IAM checks identity proofing, deduplication matching, and creates/links `identityId`.
3. IdP User and SaaS accounts may be **pre-provisioned** via SCIM/connectors prior to the activation date.
4. Prepared accounts must be prevented from establishing **valid business sessions** before the policy-permitted time, except for limited onboarding enrollment flows.
5. Once eligible, the User enrolls MFA/passkey and can start SSO sessions with proper authentication assurance.
6. IAM reconciles IdP, app accounts, session policies, groups, and permissions per RBAC/ABAC.

**Critical test:** Can a pre-provisioned User establish an IdP session or app session for business resources before the activation date? If yes, fix it at the actual enforcement point, not merely by labeling it `PENDING_ACTIVATION` in IAM.

### Mover: session stays alive while permissions must change

Mover can change department, groups, roles, manager, or tenant scope without changing the identity owner.

For example:

- Lan moves from Support to Finance at 09:00.
- The IdP session remains valid for authentication.
- The application must remove the obsolete `SupportAdmin` permission and grant only `FinanceViewer` per approval.
- Old sessions or tokens containing the `SupportAdmin` role pose a risk if the Resource Server still permits actions based on stale claims.

Controls to evaluate include **re-checking permissions against the fresh source, invalidating caches/sessions when needed, step-up for sensitive permissions, revoking appropriate access tokens, and testing actions before/after Mover**.

It is not mandatory to log out every application after every Mover if the system has sufficiently reliable runtime permission checks; however, **stale residual permissions** must not persist beyond policy bounds.

### Leaver: blocking new logins and handling existing sessions

In Leaver:

1. Receive an authoritative event with a clear **effectiveAt**.
2. At effective time, prevent new session creation at the IdP and applications with local auth.
3. Revoke or restrict IdP sessions per supported capabilities.
4. Emit logout/revocation events to integrated RPs/SPs when available; do not treat event dispatch as proof of enforcement.
5. Lock app accounts via SCIM/API and handle **app-local sessions, refresh tokens, access tokens, PATs, API keys, and local credentials** appropriately.
6. Reconcile permissions, sessions, and tokens per system; record verified states and items that could not be revoked.
7. Prevent stale Joiner/Mover retries from reactivating the User or restoring sessions/permissions.

A valid Leaver event should not be delayed merely because HR has not yet updated the new manager or completed data handover.

### JML impact matrix

| Event | IdP session | RP/SP sessions and tokens | What must be proven |
| --- | --- | --- | --- |
| Joiner pending activation | Do not establish business access sessions violating policy. | No path into internal data outside approved onboarding. | Pre-provision does not equal active access. |
| Joiner activated | Permit authentication per proofing/MFA policy. | App sessions created only for the right identity/account. | Right person, effective date, and permissions. |
| Routine Mover | May continue authenticating. | Permissions, claims/caches, and sessions reviewed per policy. | No old permissions retained, no unintended privilege escalation. |
| Mover to sensitive role | May require reauthentication/step-up. | Low-assurance session does not suffice for admin privileges. | Sufficient assurance and SoD/PAM when needed. |
| Suspend | Block new logins per suspension scope. | Evaluate revoking/limiting existing sessions. | No bypass via applications or local auth. |
| Leaver | Disable new authentication; handle IdP sessions. | Revoke or control residuals across all targets. | No policy-violating access remains within defined bounds. |
| Rehire | Do not auto-restore old sessions. | Recompute permissions and enrollment per current role. | Do not auto-re-enable revoked permissions. |

## 10. IdP, SCIM, RBAC/ABAC, and Special Accounts

### SCIM manages Users, not session management

SCIM (**System for Cross-domain Identity Management**) helps create, update, and disable Users and Groups in applications. For example, a connector can update **active=false** when Leaver takes effect.

This is critical, but **does not guarantee**:

- Session cookies at the RP/SP have been destroyed.
- Non-expired JWT access tokens are rejected by the Resource Server.
- Refresh tokens across all clients have been revoked.
- Local accounts, PATs, or API keys outside SCIM have been disabled.
- Groups/roles assigned directly inside the application have vanished.

Therefore, in a Leaver workflow, **SCIM update is a provisioning step**, while **session/token revocation and access verification** are supplemental controls depending on target capabilities.

### RBAC and ABAC throughout the session

**RBAC** determines permissions by role; **ABAC** evaluates attributes of subject, resource, action, and context. A session can be valid for authentication while no longer eligible for authorization.

Illustrative pseudocode:

~~~text
ALLOW report.read WHEN
    identity.lifecycleState = ACTIVE
    AND appSession.isValid
    AND session.authenticationAssurance >= requiredAssurance
    AND roleAllows(identity, "report.read")
    AND identity.tenantId = report.tenantId
    AND currentPolicyAllows(identity, report)
ELSE DENY
~~~

Conditions must be enforced at **appropriate permission check points**, not evaluated once at login and cached forever as an allow decision. For sensitive actions, lifecycle data and authorization attributes must be sufficiently fresh per risk requirements.

### Privileged accounts and PAM

A user may have a standard account and a separate administrative account. For privileged sessions:

- Require appropriate MFA, preferring phishing-resistant methods when policy requires.
- May require **step-up** or session re-verification before dangerous actions.
- Grant privileges via JIT/PAM, with time limits and session monitoring.
- Do not let a standard user session automatically execute admin actions just because a new role was assigned.
- On Leaver, withdraw PAM sessions, credentials, and admin accounts as well, not just locking the standard User.

### Service accounts and workload identities

Machine identities may use OAuth client credentials, workload federation, mTLS, or certificates. These channels **are not interactive human SSO sessions**.

Nevertheless, lifecycle management remains essential:

| Relationship | Required check |
| --- | --- |
| Registered workload | Has a service owner, purpose, and trusted identity issuer. |
| Machine credential/token | Correct audience, scope, environment, and expiry; rotatable/revocable. |
| Owner departs | Transfer owner, revoke personal permissions/secrets, do not blindly delete valid workloads. |
| Service decommissioned | Revoke trust relationships, service principals, and related permissions. |
| Audit | Distinguish workload identities from human accounts; trace to owner and system. |

Do not apply browser cookie timeout rules directly to machine-to-machine tokens; dedicated policies are needed for each identity type and usage pattern.

## 11. Safe Session Management Against Distributed Failures

In an SSO system spanning multiple services, changes are often asynchronous. This leads to **race conditions, stale events, and out-of-sync states**.

### Failure 1 — Leaver occurs during an active login

A user starts an OIDC login at 16:59, HR emits a Leaver effective 17:00, and the callback returns to the RP at 17:01. If the RP only evaluates a token issued prior to lock time without checking current access policy, it may establish an unauthorized app session.

**Control:** At session issuance or critical access points, verify account/lifecycle state per system requirements, process received logout/revocation events, and do not treat a pre-Leaver token as an indefinite license.

### Failure 2 — Joiner retry re-enables an account

1. A Joiner job sends a create/enable User command and times out.
2. Leaver becomes effective; IAM locks the User and revokes sessions.
3. The Joiner job is retried, re-enabling the User or old groups.

**Control:** All provisioning tasks must use **sourceVersion, effectiveAt, identityId** and read current state; use conditional updates/idempotency so stale events cannot overwrite Leaver decisions.

### Failure 3 — Out-of-order logout events

An app creates a new session after a valid authentication, while simultaneously receiving a logout event for an old session. Without a clear session identifier or correlation point, the application might wrongly kill the new session or keep the revoked one.

**Control:** Process session identifiers and subjects per protocol contract, verify timestamps, event IDs, anti-replay, idempotency, and accurately map logout scope.

### Failure 4 — Connector update finishes, yet RP retains old permissions

SCIM changed the group, but the RP created a session with the old role and cached permissions for hours.

**Control:** Observe actual state and effective permissions; when policy requires, invalidate sessions/caches or perform authorization lookups against current data. Do not declare Mover complete based solely on `SCIM 200 OK`.

### Failure 5 — IdP is unreachable

Existing sessions may still be accepted by an RP when the IdP experiences a temporary outage; this rule must be an **intentional policy decision**, not an unconditional fallback.

For sensitive resources, define behavior when user, session, or permission status cannot be confirmed: fail closed, restrict functionality, or apply compensating controls per design. Do not skip token or issuer validation just because the IdP is temporarily unresponsive.

## 12. Lifecycle-Driven Session Evaluation and Revocation Algorithm

Illustrative logic for an application after SSO authentication:

~~~text
authorizeRequest(request):
    session = resolveApplicationSession(request)
    if session is absent or session.expired or session.revoked:
        return DENY

    identity = resolveIdentityByTrustedIssuerAndSubject(
        session.issuer,
        session.subject,
        session.tenant
    )
    if identity is unresolved:
        return DENY_AND_REVIEW

    lifecycle = getCurrentLifecycleState(identity.sourceKey)
    if lifecycle is unavailable:
        return applyDocumentedRiskPolicy(request.resource)
    if lifecycle.status in [TERMINATED, SUSPENDED]:
        revokeOrFlagSession(session)
        return DENY

    if request.requiresFreshAuthentication:
        if session.authTime too old or assurance insufficient:
            return REQUIRE_REAUTH_OR_STEP_UP

    if not currentAuthorizationAllows(
        identity,
        request.action,
        request.resource,
        request.context
    ):
        return DENY

    return ALLOW
~~~

This snippet is **educational pseudocode**. A real system must handle cache TTLs, availability, transaction boundaries, concurrency, source query permissions, logging, and valid exceptions. Not every API needs to call HR directly on every request; a trusted IAM/policy engine state source that is sufficiently fresh per requirements can be used.

### Post-Leaver session termination workflow

~~~mermaid
flowchart TD
    E["HR or authoritative source<br/>Leaver effectiveAt"] --> V["Validate identity, time, sourceVersion"]
    V --> B["Block new sign-in at IdP<br/>and local auth"]
    B --> I["Revoke IdP session<br/>refresh token per support"]
    I --> N["Notify RP/SP via logout/event<br/>when configured"]
    N --> A["Revoke app-local sessions<br/>PAT, tokens, credentials"]
    A --> P["SCIM/connector updates User,<br/>Groups, and permissions"]
    P --> R["Readback account, permissions,<br/>sessions/tokens within feasible scope"]
    R --> D{"Required conditions<br/>verified?"}
    D -->|Yes| C["REVOKED_VERIFIED<br/>record audit"]
    D -->|Not yet| F["PARTIAL_FAILURE<br/>retry, owner, compensating control"]
~~~

In practice, blocking login, revoking sessions, and updating provisioning can execute **in parallel** to reduce latency. The diagram simply emphasizes the layers that must be covered and not declaring success prior to readback.

## 13. Testing SSO Sessions

Testing must cover **positive paths**, **negative paths**, distributed failures, and JML cases. Use authorized test identities, clients, and test applications, avoiding modifications to production users' sessions or permissions.

### Test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| SSO-SESSION-01 | First-time CRM login, no IdP session yet. | IdP authenticates/MFA; CRM creates session for the right User. |
| SSO-SESSION-02 | Open Wiki while IdP session is alive and meets assurance. | SSO works without re-entering password; Wiki validates subject/issuer. |
| SSO-SESSION-03 | IdP session expires, CRM session still alive. | Behavior matches CRM policy; do not assume CRM session ended automatically. |
| SSO-SESSION-04 | App cookie expired while IdP session remains. | RP can restart SSO; no security checks bypassed. |
| SSO-SESSION-05 | Logout at CRM. | CRM session invalidated; IdP/other-app logout scope matches commitment. |
| SSO-SESSION-06 | Logout from IdP; RP supports back-channel logout. | RP validates logout event and revokes the right session/subject. |
| SSO-SESSION-07 | Tampered logout token/event or from wrong issuer. | Rejected; does not mistakenly terminate another User's session. |
| SSO-SESSION-08 | Session cookie fixed before login. | Post-login does not reuse a hijackable session ID. |
| SSO-SESSION-09 | Expired access token, wrong audience. | API rejects per validation policy. |
| SSO-SESSION-10 | Mover changes department, app still has old claim. | Old permissions blocked within policy bounds; app does not rely solely on stale claims. |
| SSO-SESSION-11 | Step-up required for admin console. | Low-assurance session does not suffice for permission. |
| SSO-SESSION-12 | Leaver becomes effective while User has 3 active app sessions. | Block new sign-in, handle sessions/tokens per app, and measure residual access. |
| SSO-SESSION-13 | Leaver complete, old Joiner retry runs again. | Does not re-enable User/session or old entitlements. |
| SSO-SESSION-14 | Old API token used after IdP logout. | Behavior matches token lifetime/revocation policy; fails if exceeding bounds. |
| SSO-SESSION-15 | Replayed SAML assertion or wrong audience. | SP does not create unauthorized session. |
| SSO-SESSION-16 | Two parallel login sessions, logout one session. | No mix-up of subject, session ID, or logout scope. |
| SSO-SESSION-17 | SCIM User disabled, app still has local password. | Leaver test detects and addresses separate local auth path. |
| SSO-SESSION-18 | IdP or SCIM API times out during revocation. | Per-target status PENDING/FAILED, bounded retries, and readback. |

### Given–When–Then test cases

~~~gherkin
Feature: SSO sessions follow IAM lifecycle

  Scenario: Joiner account is prepared but not yet active
    Given an identity is pending activation
    And the IdP and CRM accounts are pre-provisioned
    When the user attempts to start a business SSO session
    Then business access is denied by the effective-date policy
    And no authorized CRM session is established

  Scenario: Mover cannot keep access from an old role
    Given the user has a valid SSO session with role SupportAdmin
    And an authoritative Mover event removes SupportAdmin
    When the user requests a SupportAdmin-only resource
    Then the request is denied after required policy convergence
    And the stale permission is reported and reconciled

  Scenario: Leaver cannot start a new session
    Given an authoritative Leaver event has become effective
    When the user attempts SSO into CRM
    Then the IdP denies authentication according to policy
    And existing application sessions are evaluated for revocation
    And all residual access is measured against the required boundary
~~~

The example is a **behavioral specification**, not test code for a specific provider. During implementation, model policies explicitly to avoid vague assertions like "session must end immediately" in systems without instant revocation mechanisms while still marking them as passed.

### Testing in practice instead of just checking logs

1. Create IdP and app sessions in separate simulated browsers/devices.
2. Record session/token issuance times, issuer/subject IDs, policies, and initial permissions.
3. Emit JML events or policy changes through a trusted test source.
4. Perform authorized requests to test resources before and after the effective timestamp.
5. Test new logins, old session cookies, refresh tokens, access tokens, and out-of-band non-SSO credentials in scope.
6. Read back IdP and per-application states, linked via correlation ID.
7. Measure **actual residual time** and compare against policy limits.
8. Classify unverifiable outcomes as **UNVERIFIED/INCOMPLETE**, never masking failures with an overall PASS.

## 14. Session Monitoring and Auditing

An SSO system typically spans multiple log streams. For investigation, events must be correlated across **IdP, RP/SP, provisioning engine, and applications/APIs** without leaking secrets.

### Useful audit data

| Data | Purpose |
| --- | --- |
| Identity ID and source | Binds session to the right HR/IAM subject. |
| Issuer, subject, clientId/SP entityID | Identifies scope and trust relationship. |
| Session reference / correlation ID | Correlates events across systems without logging cookies or tokens. |
| Authentication method/context | Explains assurance level and step-up performed. |
| CreatedAt, lastActivityAt, expiresAt | Analyzes lifetime and timeouts. |
| Logout/revoke time, verifiedAt | Measures actual access termination time. |
| JML event, sourceVersion, effectiveAt | Distinguishes valid sessions from post-Mover/Leaver sessions. |
| Target and local account ID | Traces applications that have not terminated sessions. |
| Result and failure reason | Identifies partial failures, retries, unknown states. |

Conceptual internal event example:

~~~json
{
  "eventType": "SSO_SESSION_REVOKE_CHECK",
  "identityId": "ID-LAN-2041",
  "sourceKey": "HRIS:EMP-2041",
  "lifecycleEvent": "LEAVER",
  "sourceVersion": 53,
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "issuer": "https://id.example.org",
  "subjectRef": "idp-user-551",
  "application": "CRM",
  "sessionRef": "crm-session-redacted-ref",
  "action": "REVOKE_APP_SESSION",
  "observedResult": "REVOKED_VERIFIED",
  "verifiedAt": "2026-12-01T17:00:15+07:00",
  "correlationId": "leaver-2041-v53"
}
~~~

This is an **illustrative schema**, not a standard OIDC, SAML, or SCIM format. Do not store **session cookies, passwords, private keys, OTPs, recovery codes, or intact ID/access/refresh tokens** in logs or tickets. Restrict viewing permissions, protect integrity, and enforce retention policies.

### Operational metrics

| Metric | Meaning |
| --- | --- |
| **Active sessions by user/app** | Detects invalid sessions or concurrency policy violations. |
| **Session lifetime distribution** | Evaluates whether idle/absolute timeouts are enforced as designed. |
| **SSO reauthentication rate** | Checks experience and re-authentication behavior. |
| **Step-up compliance** | Whether sensitive actions required appropriate assurance. |
| **Leaver session revocation delay** | From effectiveAt until in-scope sessions can no longer access resources. |
| **Residual active session count** | Sessions persisting after Leaver or suspension beyond limits. |
| **Logout propagation failures** | Percentage of RPs/SPs failing to apply logout events within deadline. |
| **Stale claims/permission incidents** | Old permissions used after Mover due to caches/sessions/tokens. |
| **Unknown/unverifiable sessions** | Targets lacking APIs or evidence to confirm revocation. |
| **Stale reactivation attempts** | Old Joiner/Mover retries risking re-enabling access after Leaver. |

Alert thresholds and deadlines must be defined by **sensitivity level**, technical capability, and organizational policy; do not apply one generic number across all systems.

## 15. Practical Scenarios

### Scenario A — Logged out of CRM, but Wiki stays logged in

**Context:** Lan logs in to CRM and Wiki via the same IdP. Lan clicks logout in CRM, then opens Wiki and still gets in without logging in again.

**Question:** Is this necessarily a security flaw?

**Guidance:** Not necessarily. If CRM only performed **local logout**, IdP and Wiki may retain independent sessions. Check whether the product claims "log out of all applications"; if it does, test RP-initiated/front-channel/back-channel logout or SAML SLO per configuration and record per-target results.

### Scenario B — IdP session expired, CRM keeps working

**Context:** IdP requires reauthentication after eight hours, whereas the CRM cookie has a twelve-hour absolute lifetime. Lan keeps using CRM even though the IdP session has ended.

**Question:** What needs to be evaluated?

**Guidance:** Check RP session policy, resource sensitivity, reauthentication/step-up mechanisms, and how CRM enforces lifetime. IdP session timeout does not automatically destroy the CRM session; policy must determine whether this behavior is acceptable.

### Scenario C — Mover, yet old role remains in session

**Context:** Lan transfers from Support to Finance. IdP and SCIM removed `SupportAdmin`, but a JWT at an API still carries `SupportAdmin` and has not expired.

**Question:** Is the issue in authentication or authorization?

**Guidance:** The JWT may still be cryptographically valid, but authorization from the stale claim is no longer appropriate. Evaluate token lifetime, policy lookup, cache invalidation, available denylist/revocation, and test effective permissions post-Mover.

### Scenario D — Leaver locked at IdP, yet refresh token remains

**Context:** HR emits Leaver at 17:00. IdP blocks new logins, but a native client still holds a refresh token.

**Question:** Can offboarding be declared complete?

**Guidance:** Test within authorized scope whether the refresh token can still be exchanged, execute supported session/token revocation, and evaluate non-expired access tokens. Also check app sessions and local permissions; without sufficient evidence, complete revocation must not be concluded.

### Scenario E — Two accounts with the same email across two tenants

**Context:** An application links SSO accounts by email, while two tenants share the same nominal email.

**Question:** What risk could occur?

**Guidance:** Account misbinding or cross-tenant access. The RP must link by issuer/subject, tenant, and authoritative mapping; do not rely solely on email or displayName.

### Scenario F — Leaver arrives while OIDC callback is processing

**Context:** User starts login before Leaver. While the RP processes the authorization code callback, the IAM source updates to TERMINATED.

**Question:** What must be done to avoid creating a new access path?

**Guidance:** RP/IdP must enforce current status and policy at the appropriate checkpoint rather than blindly trusting a login initiated before the cutoff. Use version/event guards, session invalidation, and readback to ensure no policy-violating session exists.

## 16. Self-Check Questions

**1. Are the IdP session and RP session the same session?**

No. The IdP manages the central authentication session; the RP/SP can create its own session with independent cookies, timeouts, and revocation mechanisms.

**2. When the IdP session expires, do all SSO applications log out immediately?**

Not by default. Applications can continue using their own app sessions until they expire or are revoked through an integrated mechanism.

**3. Can OIDC access tokens and ID tokens be used interchangeably?**

No. ID tokens represent identity/authentication results for the RP; access tokens are for Resource Servers with corresponding audience/scopes.

**4. Does logging out of CRM guarantee terminating the Wiki session as well?**

No, unless an interoperable logout mechanism is supported, configured, and verified at Wiki.

**5. Why can a JWT with a valid signature still pose a risk after Mover?**

Because roles/departments in the token are a snapshot at issuance; current permissions may have changed and require authorization checks against updated policy.

**6. Does SCIM `active=false` prove all sessions/tokens have been invalidated?**

No. SCIM manages accounts/Groups per target capabilities; app-local sessions, refresh/access tokens, or PATs may need separate revocation.

**7. When a user departs and an old Joiner job retries, what must prevent the account from reopening?**

Latest lifecycle state, `sourceVersion`/`effectiveAt`, idempotency, and conditional write controls, alongside reconciliation.

**8. Should a service principal using client credentials use browser cookie session policies?**

Not by default. Machine identities need dedicated policies for issuer, tokens/credentials, scopes, rotation, trust relationships, and workload lifecycle.

**9. Why must RP sessions be checked after logging out at the IdP?**

Because the RP may continue accepting its own cookie; the IdP returning success alone does not prove the app session or Resource Server tokens were revoked.

## Key Takeaways

- **An SSO session is not a single session.** IdP sessions, RP/SP sessions, ID tokens, access tokens, and refresh tokens have different roles, scopes, and lifetimes.
- **OIDC/SAML** bridges authentication results from the IdP to applications; the RP/SP must still verify the right subject/issuer, protect sessions, and enforce authorization.
- **Secure cookies, timeouts, reauthentication, MFA step-up, CSRF defense, session rotation, and verified logout** are essential components of session management.
- **Logout and IdP locking** do not automatically terminate all application sessions, tokens, or credentials; **SCIM `active=false`** likewise does not prove all access is gone.
- **Joiners** must not open business sessions before the activation date; **Movers** must not retain old permissions via tokens/caches; **Leavers** must have new logins blocked and residuals revoked/controlled.
- **RBAC/ABAC, PAM, sourceVersion, idempotency, readback, and auditing** help keep permissions aligned with the lifecycle, detect sync errors, and reduce residual access across SSO ecosystems.
