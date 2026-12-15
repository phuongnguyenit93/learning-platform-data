# Authentication in the System Lifecycle

> **Chapter: The Big Picture.** Authentication is the process of verifying evidence to determine who an interacting subject is or which identity they control. In a real-world system, authentication begins when designing identification and credential issuance, continues through login and session maintenance, and reappears during device changes, account linking, access recovery, incident response, and service decommissioning.

A working login screen does not mean a system has a secure authentication architecture. If an account can be taken over via the password reset flow, tokens are accepted by the wrong API, sessions are not revoked when an employee leaves, or fallback login methods are vulnerable to phishing, the system still has serious flaws. This lesson places authentication across **the entire system lifecycle** and connects its components: credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery.

## 1. Two Concurrent Lifecycles

When discussing the "system lifecycle," distinguish two closely linked timelines:

1. **Product and infrastructure lifecycle:** requirements definition → design and threat modeling → development → deployment → operations and monitoring → change management and incident response → decommissioning.
2. **Identity and access lifecycle:** identity creation → verifying required attributes → registering authentication methods → login → issuing and using sessions/tokens → re-authentication or credential rotation → recovery → account disabling/deletion.

A change in the first timeline can always impact the second. For example, when a system migrates from server-side sessions to self-contained JWTs, session revocation must also be redesigned; when adding login via an Identity Provider (**IdP**), identity linking and duplicate account handling must be reviewed.

| System Stage | Authentication Questions to Answer | Required Outputs or Mechanisms |
| --- | --- | --- |
| Requirements analysis | Who logs in? What is the risk of impersonation? | Subject types, assurance levels, sensitive operations |
| Design | Who verifies evidence? Which data crosses trust boundaries? | Login flow, credential store, sessions/tokens, recovery |
| Development and testing | Can authentication steps be bypassed or old evidence reused? | Tests for success, failure, replay, and abuse flows |
| Deployment | How are secrets, keys, certificates, and cookie configs protected? | Key management, TLS config, redirect URIs, secret rotation |
| Operations | How to detect credential stuffing, phishing, or session hijacking? | Logging, alerts, rate limiting, user support |
| Change / incident response | How to change login methods or revoke credentials and tokens? | Migration plan, revocation, handling active sessions |
| Service or account termination | Which access rights must end? | Disabling subjects, sessions, and credentials; data policies |

### 1.1. Three Cross-Cutting Questions

- **Who is the subject?** Could be end users, administrators, automated apps, internal services, or devices. Each type needs an appropriate authentication mechanism.
- **What evidence is verified?** A password, passkey private key, OTP code, private key matching a certificate, or a token issued by a trusted issuer.
- **What may the system trust after authentication?** An authentication result usually only asserts that the subject controlled a credential at a point in time, at a certain assurance level. It does not by itself prove the subject holds all access permissions or that all profile details are accurate.

## 2. Clarifying Easily Confused Concepts

**Identification** is the step where users say who they are, such as entering a username. **Identity proofing** is the process of verifying identity attributes when business rules require it, such as customer onboarding checks. **Authentication** checks evidence of control over a registered identity. **Authorization** decides which actions an authenticated subject may perform on which resources.

For example, verifying an email address only proves control of the mailbox at verification time; it does not prove real name, age, or employee status. A successfully logged-in user may be permitted to view courses they enrolled in, yet disallowed from viewing another student's data. Permission checks must run independently in data-handling APIs, even when the frontend hides feature buttons.

Common components:

| Term | Role | What Must Not Be Inferred |
| --- | --- | --- |
| **Principal / subject** | The entity to which the system attaches identity and permissions | Display name or email is always an immutable identifier key |
| **Credential** | Evidence/material used to prove control of an identity | All credentials share the same phishing resistance |
| **Authenticator** | Physical object or software generating authentication responses: OTP app, security key, passkey | Possessing a phone always equals owning the account |
| **Authentication service / IdP** | Verifies evidence, constructs authentication results, issues sessions or assertions | Every piece of data returned by an IdP can be trusted without verification |
| **Session** | State representing an authenticated interaction | An existing session means permissions never change |
| **Token** | Data artifact representing an authentication result or delegated access within a defined scope | A token with a valid signature is usable everywhere |
| **Relying Party (RP)** | Application trusting results from an IdP after appropriate verification | RP can skip verifying issuer, audience, and account status |

One account can link to **multiple credentials** (password, two passkeys, one security key) and **multiple sessions** (desktop, phone). Thus, deleting one credential does not necessarily delete the account; logging out on one device does not automatically log out all devices.

## 3. Trust Boundaries: Where Authentication Actually Happens

In security design, the vital question is: **where are untrusted inputs located, and which component has the authority to turn those inputs into a usable conclusion?**

~~~mermaid
flowchart LR
    U["Browser / app<br/>Untrusted zone"] -->|"TLS + credential / cookie"| G["BFF or API Gateway"]
    G -->|"Authentication request"| A["Authentication Service"]
    A -->|"Read verifier / public key"| D[("Account and<br/>credential store")]
    A <-->|"OIDC / SAML, if applicable"| I["External IdP"]
    A -->|"Issue / revoke session"| S[("Session Store")]
    G -->|"Verified context"| R["Resource API"]
    R -->|"Check resource permissions"| P["Authorization / Policy"]
~~~

*Conceptual diagram; real systems may merge or split services. Every connection and assertion crossing a boundary requires its own verification mechanism.*

Boundaries needing special attention:

1. **Client → server:** browsers, mobile apps, and any client-sent parameters can be modified. Never trust self-asserted headers like X-User-Id, a role field in a request, or the fact that a UI button was hidden.
2. **Gateway → internal services:** a service should not trust identity headers solely because a request "came from the internal network." Use protected transport, workload authentication, and clear rules on which components may inject/forward identity context.
3. **Application → external IdP:** accept only configured issuers; verify signatures/assertions, audience, expiration, state/nonce where applicable, and map identities accurately.
4. **Token → Resource API:** the API must verify the token was issued **for that specific API** (audience), from a trusted issuer, of the right type, unexpired, and compliant with policy; a valid signature alone is insufficient.
5. **Runtime environment → key/secret store:** credential verifiers, private keys, signing keys, and refresh tokens must never appear in logs, source code, or public configuration.

Design rule: **every component must verify the exact assertions it relies upon**, at the boundary where data enters. If a BFF authenticates the user, the Resource API still needs a trustworthy way to receive and verify the identity forwarded by the BFF, while always enforcing business permissions.

## 4. Analysis and Design Stage: Determining Assurance Levels

Not every operation requires the same authentication level. Reading purchased course content, changing a recovery email address, exporting personal data, and granting admin privileges carry vastly different impacts.

### 4.1. Mapping Subjects, Assets, and Sensitive Actions

A useful specification should explicitly document:

- **Who:** students, instructors, administrators, support staff, background jobs, third-party integrations.
- **What is protected:** accounts, personal data, payment info, API keys, class records, role-assignment features.
- **Which states:** newly registered, unverified, active, pending additional verification, suspended, recovering, disabled.
- **Which evidence per action:** basic login, MFA, phishing-resistant passkey, recent re-authentication, admin confirmation, or dedicated approval workflows.
- **Fail-safe behavior:** if the IdP or authentication service is disrupted, are sensitive actions blocked; is there a controlled emergency access mechanism?

### 4.2. Flow-Based Threat Modeling

| Point in Lifecycle | Attack Scenario | Typical Design Controls |
| --- | --- | --- |
| Registration | Bulk account creation, email existence enumeration | Rate limiting, automation detection, responses limiting info disclosure |
| Credential check | Credential stuffing, password guessing, hash database leak | Slow salted password hashing, multi-dimensional brute-force controls, MFA |
| MFA | Fake sites stealing OTPs, push fatigue, stolen backup codes | Prefer passkeys/security keys, number matching for push where fit, alerts and attempt limits |
| SSO callback | Login CSRF, authorization code swapping, issuer confusion | Exact redirect URI, state, nonce, PKCE, issuer/audience validation |
| Session/token | Session fixation, cookie theft, token replay | Rotate session ID at login, secure cookies, TTL, revocation, token binding when needed |
| Account linking | Matching-email linking causing identity confusion | Re-authenticate parties, verify subject, never auto-merge solely on matching email |
| Recovery | Account takeover via email/phone or support staff | Sufficiently strong verification, single-use tokens, anti-enumeration, alerts and controlled workflows |
| Offboarding | Former staff retain active sessions/refresh tokens | Synchronized deprovisioning, subject disabling, revoking sessions and credentials |

Threat modeling is an iterative activity: whenever adding passkeys, SSO, mobile apps, or "remember me" login features, update data flows and trust-boundary assumptions.

## 5. Account Creation and Credential Enrollment

An identity's lifecycle typically starts with **account provisioning**: the system assigns a stable internal identifier, sets account status, and binds authentication methods. The internal identifier should be an immutable key; do not use email or phone numbers as primary keys because they can change or be reassigned.

A secure registration flow in sequence:

1. Collect the minimum required information; rate-limit automated account creation based on risk.
2. Create the account in an appropriate state, such as **PENDING_VERIFICATION**, with its own internal identifier.
3. If email/phone verification is needed, send a time-limited, single-use challenge bound to the specific account and purpose; prevent token leakage via URLs, referrers, or logs.
4. Enroll at least one authentication method, and encourage adding a second method or secure recovery codes.
5. Once conditions are satisfied, transition to **ACTIVE**; log key events and send confirmation notices.

A verified email should only mean "proved control of this email in the corresponding flow." In enterprise environments, tenant membership or role ownership must be governed by organizational policy, not by an email domain suffix alone.

### 5.1. How the System Stores Verifiers

| Method | Login Evidence | What Should the Server Store? | Lifecycle Notes |
| --- | --- | --- | --- |
| Password | Secret the user knows | Password hash via Argon2id or suitable algorithm, unique salt, managed cost parameters | Password changes, breached-password checks, revoke sessions on suspicion |
| TOTP | Time-based code from shared secret | Protected secret and state preventing code reuse within acceptance window | Re-enroll if device is lost; shared secret can be leaked |
| Passkey / WebAuthn | Challenge signature using private key bound to RP ID/origin | Credential ID, public key, and required metadata | Can use synced or device-bound passkeys; needs multiple recovery paths |
| Client certificate | Proof of possessing private key matching certificate | Trust chain, identifier name policy, certificate status | Issuance, renewal, revocation, and private-key protection |
| Recovery codes | Single-use random strings | Hash or protected verifier form, used status | Issued once; regeneration invalidates old codes per policy |

**Passwords:** never store plaintext, reversible encryption, or bare fast hashes like SHA-256 for password storage. Use dedicated password-hashing algorithms with salts and cost parameters suited to system capacity; if using a pepper, protect it separately in a secrets management system. Allow long passwords, password managers, and check against leaked passwords; do not force mechanical periodic rotations without risk indicators or specific compliance policies.

**Passkeys:** in WebAuthn, the server sends a fresh challenge and verifies the signature against the registered public key along with RP ID/origin, operation type, challenge, and user verification requirements. The private key is never sent to the server. Passkeys offer strong phishing resistance because evidence is bound to the legitimate domain/RP; real-world effectiveness still depends on device security, key syncing, and recovery flows. Do not assume "passkey enabled" is safe if a weaker fallback path still exists.

**Certificates:** suited for many device, workload, or enterprise user authentication cases. Merely possessing a public certificate file is insufficient; the authenticating party must prove private-key possession. The verifier must validate the trust chain, expected identity, validity period, intended usage, and applicable revocation policy.

## 6. Login: From Evidence to an Active Session

A proper login flow is more than comparing passwords. It must check account status, request origin, brute-force limits, supplementary evidence, and session issuance.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Authentication Service
    participant V as Credential/Verifier Store
    participant S as Session Store
    U->>C: Start login
    C->>A: Identifier + evidence over TLS
    A->>A: Abuse controls, status, risk
    A->>V: Verify verifier or public key
    V-->>A: Comparison result
    alt Valid evidence and sufficient assurance
        A->>S: Create new session, store minimal metadata
        A-->>C: Secure session cookie / auth result
        C-->>U: Grant access to app
    else Additional authentication required
        A-->>C: Request MFA / step-up
    else Failed
        A-->>C: Generic error, record failure
    end
~~~

Core steps:

1. **Ingestion:** transmit evidence over TLS; normalize identifiers under consistent rules, avoiding ambiguity across tenants.
2. **Abuse prevention:** apply limits and risk scoring by account, request source, device, and behavior; include strategies avoiding easy victim account lockouts by attackers.
3. **Evidence verification:** match password verifiers, verify WebAuthn signatures, TOTP codes, or IdP results strictly per protocol.
4. **Assurance evaluation:** require MFA/step-up if business rules, device, or risk signals demand it; never allow bypassing additional steps via client-asserted flags.
5. **Session issuance:** generate a sufficiently random new session ID bound to subject, timestamp, method, assurance level, and lifetime; replace old session IDs vulnerable to fixation.
6. **Recording:** log successful/failed login events and critical changes without logging plaintext passwords, OTPs, recovery codes, or raw tokens.

Pseudocode illustrating verification boundaries:

~~~text
authenticate(request):
    enforce_abuse_controls(request)
    account = lookup_account_with_tenant_scope(request.identifier)
    result = verify_credential_without_leaking_account_existence(account, request.proof)
    if result is not valid or account is not eligible:
        record_security_event("login_failed", minimal_context)
        return generic_failure

    assurance = evaluate_method_and_risk(result, request.context)
    if assurance is insufficient:
        return begin_server_controlled_step_up(account)

    session = create_new_opaque_session(account.id, assurance, bounded_expiry)
    record_security_event("login_succeeded", account.id)
    return set_secure_session_cookie(session)
~~~

This is **pseudocode** showing component responsibilities; implementation still requires designing CSRF protection, session storage rules, input validation, anti-enumeration, and error policies. Do not treat this pseudocode as a complete authentication library.

### 6.1. MFA and Phishing Resistance Levels

MFA combines **different factor categories**: something you know (password), something you have (device/key), and biometric traits unlocking an authenticator where appropriate. Two passwords or a password plus a security question still fall under the same knowledge category and do not form true MFA.

| Authentication Method | Advantages | Main Risks |
| --- | --- | --- |
| Password | Easy to deploy, broad compatibility | Phishing, reuse, credential stuffing |
| Password + SMS OTP | Adds a barrier beyond password | SIM swapping, OTP phishing, mobile network dependency |
| Password + TOTP | Independent of SMS, widely deployed | Codes can be phished in real time or reused if uncontrolled |
| Push approval | Convenient interaction | Push fatigue and accidental approval; needs transaction context and anti-spam measures |
| Passkey / FIDO2 security key | Phishing-resistant via origin/RP binding; no reusable shared secret on server | Device risks, authenticator add/remove flows, and recovery |

If a system offers parallel login methods, **account assurance also depends on the weakest path allowing account takeover**. For instance, using passkeys daily while allowing all credentials to be reset via an easily compromised email can undermine strong protections.

## 7. Sessions and Tokens: Continuing Proof Across Requests

Every API request cannot ask the user to re-enter their password. After login, the system needs a mechanism to carry the verified result. Two common models are **server-managed sessions** and **issuer-issued tokens**; both can coexist.

### 7.1. Cookie-Based Sessions

The server generates a random session identifier, stores session info server-side, and sends a cookie to the browser. Subsequent browser requests send the cookie, and the server checks state to decide whether the session remains valid.

Key design points:

- Cookies use **Secure** to transmit only over HTTPS; **HttpOnly** to reduce risk of JavaScript reading the cookie; **SameSite** matched to navigation needs and CSRF policy. For state-changing operations, apply proper CSRF protection rather than relying solely on SameSite.
- Session IDs must be unpredictable and **re-issued after login or privilege elevation**; never retain an identifier that existed prior to authentication.
- Enforce **idle timeouts** and **absolute timeouts** matching risk; require re-authentication for sensitive actions even when the regular session has not expired.
- Block continued session usage when an account is disabled, permissions change, or session hijacking is detected; support logging out the current device and explicitly logging out all devices.
- Never put session IDs in URLs or logs; protect the session store and control access to session data.

### 7.2. How Do ID Tokens, Access Tokens, and Refresh Tokens Differ?

| Token Type | Recipient / Purpose | Minimum Checks and Notes |
| --- | --- | --- |
| **ID token** (OpenID Connect) | Tells the RP application the user's login result with the IdP | Verify issuer, audience is client, signature, timestamps, nonce when applicable; **never use as an API access token** |
| **Access token** | Tells a resource server/API granted access within scope | Check issuer, audience, expiration, permissions/scope, and token type; may be JWT or opaque token |
| **Refresh token** | Client requests new access tokens upon expiration | Protect very tightly, limit lifetime and scope, rotation/reuse detection or sender binding depending on architecture |
| **Session cookie** | Browser sends handle referencing app-managed session | Check server-side session state, timeouts, anti-fixation, CSRF, and cookie policy |

**JWT** is a token format, not an authentication protocol or complete session-management solution. When accepting JWTs, a resource server must enforce an algorithm allowlist, verify keys belonging to the right issuer, signature, expiration (`exp`/`nbf`), audience, issuer, and policy-mandated claims. Never blindly trust header fields like `alg` or `kid` to fetch keys from unapproved sources. A valid signature also does not prove the token was not stolen; whoever holds a bearer token can usually use it.

**Replay** is reusing valid evidence that was copied or already used. For OTPs, enforce policies preventing reuse within the same window; for WebAuthn, each request needs a fresh challenge and matching response verification; for tokens, shrink abuse windows via TTL, protect transport/storage, monitor usage, and use sender-constrained mechanisms like DPoP or mTLS when risk warrants it. These technologies address different facets of replay and do not replace each other.

### 7.3. Choosing a Session Model by Architecture

- Web apps with their own backend are usually easier to revoke using **server-side sessions + cookies**. The BFF pattern also helps avoid having the browser directly hold access tokens when designed properly.
- For distributed APIs or third-party integrations, **access tokens with clear audience/scope** are more convenient. If using self-contained JWTs, design revocation strategies, short lifetimes, or supplementary checks when needed.
- Native apps need OS secure storage for tokens/secrets and platform-appropriate login flows; never hardcode client secrets into publicly distributed apps.

An unexpired session only confirms a prior login context. Every API must still check account status and **current authorization** by design; being logged in does not allow skipping access controls.

## 8. SSO, Federation Protocols, and Identity Changes

Many systems do not verify passwords directly. An app may delegate authentication to an enterprise IdP and receive results via OpenID Connect (OIDC) or SAML. This shifts part of the trust anchor to the IdP and introduces identity linking, revocation, and status synchronization activities.

### 8.1. OIDC Model for Web Applications

In an Authorization Code flow with PKCE:

1. The application generates state and PKCE code verifier/challenge, redirecting the user to the IdP's authorization endpoint with an exact registered redirect URI.
2. The user authenticates at the IdP; the IdP returns an authorization code to the valid redirect URI.
3. The application verifies state and exchanges the code using the code verifier via an appropriate channel; codes must be short-lived and single-use.
4. The RP verifies the ID token for issuer/audience, signature, timestamps, and nonce if used; maps the IdP's **issuer + subject** pair to an internal account.
5. The application establishes its own session; resource APIs validate access tokens for the intended audience if APIs receive tokens.

**OAuth 2.0** is primarily an access authorization framework; **OIDC** adds the identity authentication layer. Do not treat an OAuth access token issued by a provider as complete identity proof without the appropriate protocol and checks. For SAML as well, verify signature, audience/recipient, timestamps, InResponseTo, and issuer configuration per context.

### 8.2. Account Linking and Unlinking

Matching emails across two providers is not enough to conclude they represent one person or one internal identity. Emails can change, be unverified, revoked, or reassigned; different IdPs have different namespaces.

Typical secure linking flow: user holds a valid internal session → **recent re-authentication** with a sufficiently strong method → authenticate at the target IdP → verify issuer and subject → confirm linking action → record audit and send notice. If the system allows unlinking a credential/IdP, ensure the account still retains a viable login/recovery path and does not let someone with a hijacked session replace all authentication methods.

In multi-tenant systems, identity mapping must include **tenant** and membership policies. Do not automatically assign an account to a tenant merely because an email domain or subject value looks similar.

## 9. Re-Authentication, Credential Changes, and Sensitive Actions

Login is a point-in-time event; confidence decays as a session ages or when anomalous signals appear. Systems need **step-up authentication** rules to close the gap between "authenticated previously" and "trusted enough to do this right now."

Actions typically requiring recent re-authentication:

- Changing passwords, adding/removing passkeys or MFA.
- Changing recovery email/phone numbers, generating new recovery codes.
- Linking an account to an IdP or transferring ownership.
- Elevating admin privileges, exporting sensitive data, or executing high-value transactions.

Example: an instructor logged in this morning; in the afternoon they request adding an admin account. The admin API requires re-authentication at an appropriate assurance level, records the authentication timestamp, and checks approval rights. The client must never self-declare "re-authenticated"; the server must verify evidence or authentication context issued by a trusted component.

**Password change workflows** should require appropriate evidence, safely update the verifier, notify of the event, and evaluate revoking existing sessions/refresh tokens. **Passkey enrollment workflows** are equally sensitive as adding a new account-control factor; carefully inspect current session permissions and send out-of-band alerts when appropriate.

## 10. Account Recovery: A Distinct Authentication Path

Account recovery occurs when users lose credentials or devices. It is **a path that changes who can log in in the future**, so it typically carries higher risk than a standard login.

A recovery flow may include:

1. User requests recovery; UI responses avoid inadvertently confirming account existence.
2. Server generates a sufficiently strong random, single-use, short-lived token bound to the specific account and purpose; stores a verifier/token hash instead of logging raw tokens.
3. User proves control over a registered recovery channel or uses recovery codes/secondary credentials; high-risk cases may require multi-step manual verification.
4. After verification, allow re-enrolling credentials; old tokens are invalidated, suspicious sessions revoked, and the account receives change notifications.
5. Apply temporary restrictions on sensitive operations when policy requires, and support reporting "this wasn't me."

Model both **recovery when a device is lost** and **recovery when email/phone channels are compromised**. Never use guessable or searchable security questions as an authentication basis. Emailed codes should not be treated as high-assurance proof if email itself is a weak point of the account.

For admin or high-impact accounts, consider requiring in-person verification, a second approver, waiting periods with notifications, or specialized procedures. These safeguards must be designed upfront so support teams do not become an MFA bypass path.

## 11. Devices, Services, and Workloads Also Have Authentication Lifecycles

Authentication is not only for humans. Cron jobs, CI/CD, microservices, servers, IoT devices, and autonomous agents all have identities and credentials.

Example of service A calling service B:

- Service A must receive a narrowly scoped **workload identity** and prove identity via mTLS, service-issued tokens, or infrastructure identity mechanisms.
- Service B validates issuer/CA, workload name, audience, and credential status; then **authorization** decides which actions A may invoke.
- Machine credentials must be provisioned via secrets management systems, have short lifetimes or rotation, expiration monitoring, and revocation when the workload is decommissioned. Avoid sharing static API keys across services when stronger options exist.

With mTLS, each peer validates the partner's certificate against trust policies; an encrypted connection does not automatically grant business permissions. With devices, device enrollment, device replacement, and lost-device handling are as critical as user credential enrollment: the server must distinguish device identity, user identity, and access permissions.

## 12. Operations, Change Management, and Incident Response

Authentication systems must be operated as continuous security services, not one-off features.

### 12.1. Logs and Monitoring Signals

Events to observe include: login successes/failures, failure rates by account and source, consecutive rejected MFA challenges, credential additions/removals, IdP linking, account resets, session creation/revocation, admin privilege grants, token verification errors, expiring certificates, and anomalous refresh token usage.

Each event should include correlation ID, timestamp, action type, status, method, subject (if identified), and minimal investigative context. **Never log passwords, OTPs, recovery codes, raw session IDs, or raw access/refresh tokens.** Restrict log read permissions and adhere to proper data retention limits.

Useful operational metrics include login success rates by method, MFA drop-off rates, account recovery trends, abnormal failure spikes, verification latency, and IdP error rates. When tuning bot controls or rate limits, also monitor blocked legitimate users to avoid causing indirect denial of service.

### 12.2. Key Rotation, Method Updates, and Architecture Changes

- **Token signing keys:** rotation plans need controlled transition windows; resource servers pull new keys from trusted sources, reject unconfigured algorithms and issuers, and avoid keeping old keys indefinitely.
- **TLS/client certificates:** track expirations, automate reasonable renewals, verify chains/identities when changing CAs, and maintain procedures for compromised private keys.
- **Passwords/verifiers:** upgrade algorithm parameters or hashing methods along compatible paths; re-hash verifiers safely at login or require resets when necessary.
- **Session/token migration:** define how long legacy sessions remain valid, how to revoke them, and impacts on mobile apps, multi-device users, and third-party integrations.
- **Adding SSO/passkeys:** test fallback and recovery paths; distinguish legacy account migration, new accounts, and login states across multiple systems.

### 12.3. Example Response When Credential Compromise Is Suspected

An operations team detects repeated failed logins on an instructor account, followed by a successful login from an unfamiliar device and a request to add an MFA method.

Possible actions include: raising risk checks and restricting sensitive actions; requiring re-authentication via a previously registered method; temporarily revoking suspicious sessions/refresh tokens; verifying credential changes and inspecting permission-change logs; notifying the owner and assisting recovery per policy. Post-incident, review how the attacker crossed boundaries and add regression tests.

**Account disabling** must reach everywhere the identity is used: session stores, refresh tokens, unexpired access tokens (via appropriate controls), trusted devices, API keys, and external app delegations. A "disabled" flag in a users table is insufficient if APIs still accept old bearer tokens without a revocation strategy.

## 13. End-to-End Example: A Learning Platform

Suppose a platform has students, instructors, and administrators. Students log in using passkeys or password + MFA; instructors can connect their school IdP; administrators must use phishing-resistant methods for admin actions.

| Moment | Scenario | Required Security Decision |
| --- | --- | --- |
| Day one | Student registers with email | Create internal user ID, verify email, prevent automated signups |
| Post-registration | Student adds passkey on laptop | Require sufficiently trusted session; store public key/credential ID and log audit |
| Daily | Student enters class from browser | Issue secure session cookie, check session status and per-class permissions |
| Device change | Student uses synced passkey or backup credential | Verify exact RP/origin, avoid assurance downgrade via fallback path |
| School link | Instructor connects SSO via OIDC | Verify issuer + subject, state/PKCE, re-authenticate before linking |
| Privilege elevation | Instructor granted admin role | Check granter's authorization and require step-up for sensitive actions |
| Lost phone | Student requests recovery | Use registered recovery channel, single-use token, alerts, manage old sessions |
| Leaves school | Instructor account disabled | Revoke tenant permissions, sessions, refresh tokens, and appropriate credentials |
| Incident detected | Access token leaked in logs | Eliminate leak source, revoke per token architecture, rotate keys if needed, scope investigation |

The system must store **authentication evidence** and **business permissions** separately. A validly authenticated student cannot access grading endpoints simply by changing the path from /students to /teachers. Conversely, when an instructor loses access to a class, their session does not necessarily have to be deleted, yet requests for that class must be denied immediately under updated permission policies.

### 13.1. Visualizing the Account State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create identity
    Pending --> Active: Complete verification/enrollment
    Active --> Recovery: Credential lost
    Recovery --> Active: Valid recovery
    Active --> Restricted: Risk or policy
    Restricted --> Active: Additional verification/clearance
    Active --> Disabled: Deprovision
    Restricted --> Disabled: Deprovision
    Recovery --> Disabled: Deprovision
    Disabled --> [*]: End lifecycle per policy
~~~

This is an **illustrative model**, not a mandatory state set. Account state and session state must be managed separately: an Active account may have multiple sessions; Disabled must render related sessions/tokens unusable via the system's chosen mechanism. "Restricted" may block risky actions while still permitting a controlled recovery flow.

## 14. Lifecycle Design and Testing Checklist

Before shipping an authentication flow, the implementation team should be able to answer:

1. **Design:** are subjects, assets, trust boundaries, issuers/audiences, and required assurance levels clearly specified?
2. **Registration:** are email/phone numbers properly treated as attributes verified at a point in time, rather than confused with permanent identity?
3. **Credentials:** are password verifiers securely stored; do passkeys/WebAuthn verify challenge and origin/RP; do certificates verify identity and expiration?
4. **Login:** are credential stuffing, enumeration, and MFA bypass prevented; do error responses avoid leaking account existence?
5. **SSO:** are redirect URI, state, PKCE, issuer, subject, and audience checked, including when the IdP returns abnormal results?
6. **Sessions:** do session IDs rotate after login/elevation; are cookies secure; are idle/absolute expiries enforced; do logout and logout-all-devices take proper effect?
7. **Tokens:** do APIs reject misused ID tokens, wrong-audience/issuer tokens, expired tokens, tampered signatures, or disallowed algorithms?
8. **Sensitive actions:** do adding credentials, changing recovery channels, and elevating privileges require appropriate recent authentication?
9. **Recovery:** are reset tokens single-use/time-limited/purpose-bound; could support channels be abused to bypass MFA?
10. **Operations:** have key rotation, credential compromise handling, deprovisioning, session revocation, log controls, and incident drills been tested?

### Scenario Exercise

An application allows: (a) logging in with passkeys; (b) account recovery via email link; (c) changing recovery email from any open session; (d) one-hour JWT access tokens with no mechanism for immediate revocation when an account is locked.

**Task:** draw the trust boundary diagram, identify at least three paths for account takeover or continued unauthorized access, and propose prioritized remediations.

Reference points:

- Is the email recovery path strong enough relative to passkeys? If the email is compromised, can an attacker replace authenticators?
- Can an attacker holding an old session change the email and trigger recovery for long-term account ownership? Where are re-authentication/step-up and alerts needed?
- When an account is locked, will APIs keep accepting old JWTs until expiry? Can TTL be shortened, status checked, or revocation mechanisms applied per risk?
- Which logs and alerts help detect unfamiliar credential additions, recovery channel changes, and post-disablement token usage?

## 15. Principles to Keep as the System Matures

Authentication is not a function that returns true/false and finishes. It is a set of time- and context-bounded security decisions spanning from binding a credential to an identity until revoking every ability to use that identity.

**Remember three core points:**

- **Verify at trust boundaries:** never use client-asserted data in place of evidence verified by an authoritative component.
- **The weakest path determines account security:** weak phishing resistance, replay protection, identity linking, or recovery can break even strong login mechanisms.
- **Every authentication result has a lifecycle:** sessions, tokens, keys, certificates, and account states require proper lifetimes, monitoring, rotation, and revocation capabilities.

Only when these principles are embedded into design, testing, deployment, operations, and decommissioning can a system maintain secure authentication throughout its real-world lifecycle.
