# What is Authentication in IAM Identity Lifecycle Management?

## 1. Concept of Authentication

**Authentication** is the process of verifying whether a subject requesting to use a system can **prove control over one or more authentication credentials** that have been bound to the identity or account the subject claims. A subject can be a human user, an application, an automated service, or a workload. The authentication outcome allows the system to make a bounded assertion about **who is interacting and the assurance level of that interaction**, rather than automatically granting all permissions on resources.

For example, an employee logs into the internal portal using a passkey. The browser performs a cryptographic challenge with the user's private key; the server verifies the result using the public key bound to the account and the required security conditions. If verification succeeds, the system may create a login session. When the employee opens a financial report, the application still must check **authorization**: whether that person has the role and conditions to access that specific report.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, authentication is a component of identity lifecycle management under **Joiner–Mover–Leaver (JML)**. An organization must verify the subject when creating an identity, enroll authenticators when provisioning an account, adjust policies when roles change, and disable authenticators/sessions when the relationship ends. This topic connects to **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, readers can explain authentication, distinguish it from identity proofing and authorization, identify authentication factors, describe MFA/passkeys/SSO and login sessions, design protections against common attacks, and handle authentication changes across the entire IAM lifecycle.

## 2. Distinguishing Identification, Identity Proofing, Authentication, and Authorization

In IAM, these terms are easily used interchangeably. A complete access flow can consist of multiple independent decisions.

| Activity | Question | Example | Boundary |
| --- | --- | --- | --- |
| **Identification — declaring identity** | Who does the subject claim to be? | Entering a username or selecting an account | An account name does not prove the claimant is the account owner |
| **Identity proofing — verifying real-world identity** | Is the evidence sufficient to bind a real person to an identity record? | Checking identity documents and the subject per policy | Does not by itself create a login session or data permissions |
| **Enrollment/binding** | Which authenticator is bound to which account? | Registering a passkey, assigning a security key to `identityId` | Binding to the wrong person weakens all subsequent logins |
| **Authentication** | Can the subject currently prove control over the login authenticator? | Verifying a WebAuthn assertion, password/MFA | Does not itself determine what data the subject may read |
| **Authorization** | Which actions can the authenticated subject perform, on which resources, and when? | RBAC/ABAC checking report read permission | Permissions can be revoked even while an authentication session still exists |
| **Accounting/audit** | What happened and can it be traced? | Recording login successes, failures, step-up events | Logs must not store passwords, OTP codes, or secret tokens |

Someone who knows a `username` and employee ID has **provided identification information**, not authenticated successfully. An account confirmed by the HRIS as an employee still must set up and protect login authenticators. Someone who logs in with MFA can still be denied database access for lacking sufficient permissions.

### What does authentication prove?

The authentication result depends on **the authenticator type**, **how it was set up and stored**, **the protocol**, **session conditions**, and **current risk**. For instance, checking a password indicates that someone knows the secret bound to the account, but does not guarantee that person is the real-world account owner; a password can be leaked. Passkeys provide better phishing resistance under proper deployment conditions, but still require device protection, recovery procedures, and login policies.

One should not use the phrase "authenticated" as an unconditional certification that all attributes of the subject are accurate. Business attributes such as `department`, `employmentStatus`, or `partnerId` must come from an authoritative source.

## 3. Authentication Factors and Authenticators

An **authentication factor** describes the category of evidence over which a subject proves control. The traditional classification consists of three groups.

| Factor Group | Meaning | Examples | Typical Risks |
| --- | --- | --- | --- |
| **Knowledge — something you know** | A secret the user knows | Password, PIN used to unlock an authenticator | Phishing, password guessing, secret reuse |
| **Possession — something you have/control** | A device or key the user controls | FIDO2 security key, OTP generator app, private key on a device | Device loss, token theft, or cloning of weak authenticators |
| **Inherence — something you are** | A biometric characteristic being verified | Fingerprint, face used to unlock an authenticator | Biometric error rates, presentation spoofing, difficulty changing characteristics if exposed |

Signals such as IP address, location, device history, login time, or behavioral assessment **are usually contextual/risk signals**, not automatically counted as an independent MFA factor. Entering **two passwords** also does not constitute two-factor authentication: both belong to the *knowledge* group.

One authenticator can require multiple mechanisms. For example, a passkey may require a fingerprint or PIN **locally** to activate use of the private key; the server typically verifies cryptographic proof from the authenticator, without directly receiving the user's fingerprint. How an organization satisfies multi-factor requirements depends on the authenticator type, user verification signals, and applicable authentication policy.

### Authenticator and factor are not synonymous

An **authenticator** is the means that executes the authentication mechanism: an OTP app, hardware key, passkey, or key store. A **factor** is the category of evidence. For instance, a TOTP app on a phone is a possession authenticator when properly controlled; entering TOTP alongside a password combines two different groups. However, TOTP codes can still be stolen via a phishing site and used in near real time.

## 4. Single-Factor Authentication, MFA, and Step-Up Authentication

**Single-factor authentication (SFA)** uses one factor, such as a password alone. **Multi-factor authentication (MFA)** requires factors from **at least two independent groups** according to an appropriate policy. **Two-factor authentication (2FA)** is a case of MFA using two factors.

Example login flow using password and TOTP:

1. The user declares their account and submits their password over a protected channel.
2. The server checks the password using a secure secret verification mechanism.
3. The system requests a TOTP code from the bound authenticator.
4. The server validates the TOTP code within the time window and retry/replay-prevention constraints.
5. If policy is satisfied, the system creates a session with the corresponding assurance level and records the authentication event.

**MFA does not eliminate every attack type.** A phishing site can harvest both password and TOTP and relay them immediately; *push approval* prompts can be abused to cause fatigue and trick users into approving. For sensitive applications, consider **phishing-resistant methods** such as WebAuthn/FIDO2 and evaluate the actual assurance level of each flow.

### Step-up authentication

**Step-up** is requesting additional or stronger authentication verification when risk or sensitivity increases. A user may log into a portal with a standard method, but when attempting to change a payout bank account or grant administrative privileges, the system requires fresh authentication with an authenticator that meets a higher policy bar.

Step-up does not replace authorization. Even after stronger authentication, the application must still verify that the user **is permitted to perform the operation** and has a valid business justification.

### Risk-based/adaptive authentication

An IdP can evaluate device, network, anomalous behavior, and threat intelligence data to adjust authentication requirements. Risk signals must be used transparently with explainability, low false positives, and exception handling mechanisms. An "in-office" IP address should not be treated as sufficient evidence to bypass all authentication steps for high-risk actions.

## 5. Passwords: A Familiar Mechanism and Its Limits

Passwords are a common knowledge mechanism but face risks from phishing, reuse, credential stuffing, automated guessing, and database breaches.

A system that still uses passwords should:

- Encourage long passwords or memorable passphrases, support password managers, and avoid imposing harmful rules such as arbitrary periodic password changes.
- Block common or breached passwords using reliable mechanisms, rate-limit automated attempts, and monitor anomalies.
- Transmit secrets over protected connections; never store or send plaintext passwords via email, logs, or telemetry.
- Store **password verifiers** using a salted password hashing algorithm with appropriate cost parameters such as Argon2id or an option evaluated for the environment; never use fast general-purpose hashes alone.
- Separate authentication errors from information that could reveal whether an account exists; implement lockout/throttling policies that limit attackers' ability to lock out others' accounts.
- Use appropriate MFA, prioritizing phishing-resistant authenticators for high-risk scopes.

For example, **reversible encryption that can decrypt and recover the password** is not equivalent to one-way password hashing with cost parameters. Similarly, using raw SHA-256 is not a good choice for storing passwords because it is far too fast against offline guessing attacks.

### OTP, SMS, and email magic links

- **TOTP:** short code generated from a shared secret and time. Easy to deploy, but vulnerable to real-time phishing; must protect the TOTP seed, limit retries, and prevent reuse where policy requires.
- **SMS OTP:** relies on telecom channels; carries risks of SIM swap, message interception, or forwarding. Should not be assumed to be phishing-resistant.
- **Email OTP/magic link:** typically proves the user controls a mailbox at a given point in time. Assurance depends on email security, single-use enforcement, expiration, transaction binding, and replay resistance. Email is useful as a recovery or authentication channel in some scenarios, but is not automatically equivalent to an independent possession factor when both password reset and the link rely on the same compromised mailbox.

Every recovery code or link must have an expiration, scope, single-use enforcement where appropriate, and the ability to be invalidated when anomalies are detected.

## 6. Passkeys, FIDO2/WebAuthn, and Phishing Resistance

A **passkey** is typically a public-key cryptographic credential used via **WebAuthn/FIDO2**. During registration, the authenticator generates a key pair: the **private key** is managed by the authenticator or a supported syncing ecosystem, and the **public key** is stored at the relying service. At login, the server sends a challenge; the authenticator generates a signed response bound to the expected website context.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant B as Browser
    participant A as Authenticator / passkey
    participant S as Relying Party (server)
    U->>B: Open legitimate login page
    B->>S: Request to start WebAuthn
    S-->>B: Challenge and authentication options
    B->>A: Request assertion for matching RP ID
    A->>U: Verify presence/user verification per policy
    A-->>B: Authenticator data and signature
    B->>S: Send credential ID, signature, client data
    S->>S: Verify challenge, origin, RP ID, signature, and flags
    S-->>B: Create session if all conditions pass
```

WebAuthn is **phishing-resistant** because the authenticator and browser bind credential usage to the matching **Relying Party ID/origin**. A spoofed site on a different domain cannot arbitrarily obtain a valid signature for the real domain the way it can trick a user into typing an OTP. Security still depends on server-side validation implementation, device protection, enrollment/recovery workflows, and fallback login paths.

**Technical notes:**

- The server must verify the challenge, origin, RP ID hash, signature using the bound public key, user presence/user verification flags per policy, and related conditions.
- The **passkey enrollment** flow is just as critical as login; if an attacker can stealthily add a new key to an account, subsequent authentications will authenticate the wrong subject.
- Passkeys come in device-bound and cross-device synced variants; high-risk requirements or administrative environments must select appropriate authenticators.
- Fingerprints or faces are typically verified **on the device** to authorize key usage; applications should not by default receive or store raw biometric data.
- A recovery mechanism may be needed when a device is lost without downgrading overall authentication assurance.

**Phishing-resistant does not mean immune to account takeover.** On-device malware, stolen sessions, weak recovery processes, or misconfigured privilege grants can bypass the benefits of passkeys at the authentication layer.

## 7. Authentication Flow from Account to Session

A system can authenticate directly or delegate to an IdP. Basic flow:

```mermaid
flowchart TD
    A["Client requests login"] --> B["Identify account / select IdP"]
    B --> C["Check identity status, account, and policy"]
    C --> D{"Allowed to start authentication?"}
    D -->|No| X["Deny and record security audit trail"]
    D -->|Yes| E["Challenge via authenticator"]
    E --> F{"Valid evidence?"}
    F -->|No| G["Throttling, non-enumerating response"]
    F -->|Yes| H["Evaluate MFA, device, risk, re-auth"]
    H --> I{"Meets requirements?"}
    I -->|No| J["Step-up / deny / review"]
    I -->|Yes| K["Create session or issue token per protocol"]
    K --> L["Application checks per-resource authorization"]
    L --> M["Record audit and control session lifecycle"]
```

Policies such as locked accounts, terminated employees, or expired guests must be checked **before issuing a session**, while still maintaining mechanisms to handle **existing sessions**. Authentication is a point-in-time event; its result can lose validity when the subject is revoked, risk increases, or a credential is compromised.

### How does a session differ from a credential?

A **credential** is the means of authenticating an identity, such as a private key or password. A **session** is post-authentication state allowing the system to recognize subsequent requests without repeating every full step. A session may use a cookie, token, or server-side reference.

Common session controls include:

- Cookies with appropriate flags such as `Secure`, `HttpOnly`, `SameSite`; CSRF protection for cookie-based flows where needed.
- Generating sufficiently random session IDs, rotating them after login or privilege changes, and enforcing idle timeouts and maximum lifetimes.
- Not placing session tokens in URLs, logs, or storage readable by untrusted code.
- Providing logout and session invalidation mechanisms within design capabilities.
- Re-evaluating permissions upon role changes or sensitive data access, rather than treating permissions inside an old token as permanent.

An **access token** is not always a session cookie, and an OIDC **ID token** is not a substitute for an authorization token across all APIs. Each token type has its own audience, purpose, lifetime, and validation requirements.

## 8. Identity Provider, SSO, and Federation

An **Identity Provider (IdP)** is the component that provides identity authentication services, manages login credentials, and issues protocol-compliant assertions or tokens. **Single Sign-On (SSO)** allows a user, after a single authentication flow, to access multiple applications within trust boundaries and session policies without re-entering credentials at each application.

**Federation** is a trust relationship between different identity domains. For example, a partner employee logs into an enterprise application using the partner's IdP. The relying application can trust certain authentication claims from the external IdP, but **resource access permissions are still decided by the receiving organization**.

| Component | Role | Controls Needed |
| --- | --- | --- |
| **IdP** | Authenticates and provides authentication results | MFA policy, credential enrollment/recovery, session locking |
| **Service Provider/Relying Party** | Application consuming authentication results | Verify token/assertion source, audience, expiration, account mapping |
| **SSO** | Reuses central login across applications | Session freshness, logout, and access handling for Leavers |
| **Federation trust** | Accepts results from an IdP in another domain | Restrict issuer, certificates/keys, claim types, trust rotation |
| **SCIM/provisioning** | Creates/updates/disables users and groups at targets | Mapping, authoritative source, effective permissions; **not a login protocol** |
| **IGA** | Governs approvals, roles, and entitlement lifecycles | Do not let a login event self-grant admin groups without approval |

### OpenID Connect (OIDC)

**OIDC** is an identity layer built on OAuth 2.0, enabling clients to receive information about an authentication event and subject via tokens in an appropriate flow. For modern web/mobile apps, **Authorization Code Flow with PKCE** is a widely recommended choice suited to the architecture. Protocol checks must be implemented properly, including protecting `state` and `nonce` where applicable, strict redirect URI binding, preventing authorization code leakage, and validating tokens.

Illustrative **ID token payload example** (not a signed token):

```json
{
  "iss": "https://idp.example.org",
  "sub": "subject-1042",
  "aud": "enterprise-portal",
  "iat": 1795410000,
  "exp": 1795413600,
  "auth_time": 1795409900,
  "amr": ["pwd", "otp"]
}
```

Upon receiving an ID token, the client must verify the signature, `iss`, `aud`, `exp`, and related fields per protocol rules; if the application requires a specific authentication method or recency, it must evaluate `amr`, `acr`, and `auth_time` according to the **IdP contract and policy**. `amr` values do not carry a universal assurance meaning unless both sides have agreed on their interpretation.

**`sub` is a subject identifier issued by the issuer**; to link accounts, it must be evaluated within the issuer context, and email should not be assumed as a unique primary key. Some issuers use per-client/sector subject identifiers, so correlating identities across applications requires an appropriate linking model.

### SAML 2.0

**SAML 2.0** is commonly used in enterprise federation. The IdP issues a protected assertion or response per trust configuration; the receiving application must verify the signature, issuer, audience, recipient/destination, expiration, login request correlation where applicable, and replay protection. An assertion valid for application A must not be arbitrarily accepted at application B.

**A successful SSO login does not prove a user still holds a valid contract or business role.** Those attributes must be evaluated against authoritative sources and policies in the resource organization.

## 9. MFA at the IdP and Authorization in the Application

To minimize integration mistakes, separate:

1. **Authentication policy at the IdP:** governs credentials/MFA, device, risk, and assurance levels for creating a session.
2. **Application access policy:** governs which identities, groups, or conditions may use the application.
3. **Resource authorization:** decides on **each action and resource** based on RBAC/ABAC, not merely whether the UI allowed login.

For example, a user logs in successfully with a passkey but only holds the `partner-order-reader` role. When accessing `GET /orders/583`, the API must check that `order.partnerId` matches the user's partner, the contract status is active, and the role permits reading. Having a valid OIDC token does not allow returning orders belonging to another partner.

Pseudocode checking a request:

```text
authorizeOrderRead(request, currentTime):
    session = validateSessionOrAccessToken(request)
    if session.invalid:
        return UNAUTHENTICATED

    identity = loadCanonicalIdentity(session.subject)
    if identity.lifecycleStatus != ACTIVE:
        return FORBIDDEN

    order = loadOrder(request.orderId)
    if not policy.allows(
        subject=identity,
        action="order:read",
        resource=order,
        context={time: currentTime, assurance: session.assurance}
    ):
        return FORBIDDEN

    return order
```

This is **illustrative pseudocode separating authentication and authorization**, not a complete API template. In a real system, token validation, audience, attribute sources, tenant isolation, and permission changes between requests must be thoroughly designed.

## 10. Authentication in the Joiner–Mover–Leaver Lifecycle

Authentication is not configured once and left untouched. Lifecycle processes must ensure **valid subjects, authenticators, and active sessions** always reflect the current business relationship.

### Joiner — initializing credentials and binding to the right person

After the HRIS or contract source confirms a joiner, IAM/IGA determines the canonical identity. Depending on risk, **identity proofing** links the real person to the record; **authenticator enrollment** binds a passkey, security key, or MFA authenticator to the right account. The IdP configures authentication status, while provisioning/SCIM can create target application accounts.

Avoid sending account setup info over easily hijacked channels, avoid automatically binding MFA to someone solely because they know an employee ID, and do not activate sensitive permissions before the effective start date. If an account is pre-created before the start date, policy must clearly specify **when login is allowed** and **when resource access is allowed** — these two timestamps may differ.

### Mover — role changes can change authentication requirements

When an employee moves into a system administrator role, the new privileges may require **phishing-resistant authenticators**, stronger MFA, or step-up before sensitive actions. Access rights are granted/revoked per RBAC/ABAC, but the IdP must also update session policies, device conditions, and relevant groups.

When an employee no longer holds production privileges, revoke privileges and review existing sessions carrying stale claims, issued tokens, or PAM access credentials. **A role change in HRIS or SCIM does not guarantee all old sessions lose permissions immediately.**

### Leaver — blocking new logins and handling existing sessions

When a user leaves the company, a contractor engagement ends, or a guest expires, the system must act according to policy:

- Mark the identity/account as no longer eligible based on **authoritative sources** and effective timestamps.
- Disable or block new logins at the IdP and target applications as appropriate.
- Revoke or invalidate sessions, refresh tokens, API tokens, registered devices, or other credentials **within what each system supports**.
- Revoke local permissions, groups, and entitlements in applications via SCIM/API or administrative procedures.
- Reconcile actual accounts, sessions, and permissions; record systems that do not support immediate revocation so compensating controls can be applied.

**Note:** self-contained tokens like JWTs may continue to be accepted until expiration if the resource server only checks signature and expiration without querying revocation status. Therefore, design TTLs, status checks, or revocation/introspection where appropriate; never promise "locking the IdP makes every access token vanish immediately."

### Rehire and relationship transitions

When an employee returns or a contractor converts to a full-time employee, do not automatically reopen the account and restore all previous MFA devices/roles just because the email matches. Verify identity binding per procedure, review which credentials remain valid, remove old recovery channels no longer controlled, and re-provision permissions according to the current assignment.

## 11. Account Recovery, Credential Replacement, and MFA Lifecycle

**Account recovery** is an especially sensitive access path: if an attacker bypasses recovery, strong MFA in the normal login flow is effectively defeated.

Common scenarios:

| Scenario | Risk | Handling Approach |
| --- | --- | --- |
| Lost OTP phone | Standard possession factor is gone | Use registered backup method or re-proof according to risk |
| Device/passkey replacement | Registering a new key under the wrong subject | Require existing authentication or sufficiently strong alternative verification; log audit |
| Employee changes email/phone number | Old recovery channel could be reused | Update via authoritative source and proper approval/verification |
| Suspected credential compromise | Attacker could create new sessions | Invalidate affected credential, re-enroll, and handle related sessions |
| User locked out by mistake | Work disruption and pressure to bypass policy | Provide controlled support channel, never share secrets |
| Elevated admin privileges | Old MFA method no longer meets required assurance | Step-up or switch to policy-compliant privileged method |

Manage **binding** (authenticator registration), **replacement**, **revocation**, and **recovery** as authoritative events. Record `credentialId`, authenticator type, enrollment/revocation timestamp, assurance level, and verification event; **never log secrets, private keys, or OTP codes**.

If recovery codes are supported, they must be sufficiently random, stored/verified securely, single-use or invalidated after use per design, and have a proper re-issuance workflow. Helpdesk staff must not bypass policy simply because a caller knows a name, date of birth, or employee ID — such details may no longer be secret.

## 12. Authentication for Service Accounts and Workload Identities

Not every identity is human. A service account may call an API nightly, a pod may access a secret manager, or a deployment pipeline may log into a cloud provider. These principals typically use **machine-to-machine authentication**, not interactive human MFA.

| Method | Example | Key Controls |
| --- | --- | --- |
| **OAuth 2.0 client credentials** | Backend obtains access token to call an API | Protect client authentication, restrict scope/audience, TTL, and API permissions |
| **mTLS** | Two services authenticate via client/server certificates | Trusted CA, certificate identity, rotation, and revocation |
| **Managed/workload identity** | Cloud workload obtains tokens via platform-managed identity | Bind right workload/issuer/subject, least privilege, avoid long-lived secrets |
| **Workload federation** | CI/CD exchanges provider attestation for cloud access | Verify issuer, audience, subject, workflow/repo/environment, and token expiration |
| **API key or static secret** | Legacy app calling an API | Protect secret, least privilege, rotation, leak detection, migrate when possible |

**OAuth 2.0 client credentials** fits system-to-system token exchanges, but an access token is only meaningful when the resource server verifies issuer, audience, signature or introspection, expiration, and scope per architecture. A leaked bearer token can be reused until it expires or is invalidated where supported; minimize privileges and token lifetimes.

For workloads, identity setup focuses on verifying **which service is running, which environment, which repo/deployment, who the owner is, and which policy authorizes access**. Do not require personal identity documents for machine accounts, nor use the creating engineer's email as the sole basis for long-term permissions.

### Service accounts and JML

- **Joiner:** service is registered, owner confirms purpose, workload receives identity and appropriate credentials.
- **Mover:** application changes owner, environment, or function; API permissions and trust conditions must be recalculated, rotating credentials when needed.
- **Leaver:** workload is decommissioned; revoke tokens/secrets/certificates or trust conditions, disable identity, and reconcile permissions in target systems.

If the **service owner leaves the company** while the workload remains active, transfer ownership and review permissions; do not blindly shut down production workloads just because the original creator became a leaver. Conversely, an active machine account with no valid owner is a risk that must be addressed.

## 13. Common Authentication Attacks

| Attack Type | Description | Controls to Consider |
| --- | --- | --- |
| **Phishing** | Tricking users into entering passwords/OTPs on fake sites | Phishing-resistant passkey/FIDO2, training, and domain controls |
| **Credential stuffing** | Trying leaked username/password pairs across multiple services | Throttling, breached-password detection, MFA, anomaly monitoring |
| **Password spraying** | Trying a few common passwords across many accounts | Multi-dimensional rate limiting, alerting, and password policy management |
| **MFA fatigue/push bombing** | Flooding MFA prompts to trick users into approving | Number matching where appropriate, attempt limits, phishing-resistant MFA, alerts |
| **SIM swap** | Hijacking a phone number to intercept OTPs | Reduce SMS reliance for sensitive accounts; secure number-change workflows |
| **Session hijacking** | Stealing cookies/sessions or tokens and reusing them | Cookie/token protection, XSS defense, TTL, anomaly detection, revoke where supported |
| **OAuth/OIDC misconfiguration** | Wrong issuer/audience tokens, unsafe redirect URIs, or missing checks | Proper protocol validation, PKCE, `state`/`nonce` per flow, client management |
| **SAML assertion replay** | Reusing an assertion or accepting it out of context | Verify signature, recipient/audience, expiration, correlation, and replay resistance |
| **Recovery abuse** | Bypassing MFA via weak reset/helpdesk workflows | Risk-appropriate proofing/recovery, approvals, and auditing |
| **Stale access after leaver** | Sessions/tokens remaining valid after identity source termination | Leaver synchronization, TTL, session revocation, runtime permission checks |
| **Service secret leakage** | API keys or client secrets leaked from repos/logs | Workload federation, secret managers, rotation, least privilege |

A system can defend well against phishing yet still fail when **authorization** checks data improperly. For example, a genuinely authenticated user could exploit *broken object-level authorization* to read another user's resources. Therefore, threat modeling should connect authentication, sessions, identity binding, authorization, and entitlement lifecycles.

## 14. Auditing and Observing Authentication Events

Authentication logs should support security investigations, policy evaluation, and JML tracking, without turning into a repository of login secrets.

| Event to Track | Useful Data Fields | What to Avoid |
| --- | --- | --- |
| Login success/failure | `identityId`, issuer, application, timestamp, outcome, correlation ID | Logging passwords, OTPs, raw tokens |
| MFA/step-up | Authenticator type, assurance level, decision, risk context | Logging TOTP seeds, raw biometric data |
| Credential enroll/replace/revoke | Credential reference, actor, approval channel, outcome | Exposing private keys or recovery codes |
| Account lock/unlock | JML source, before/after state, actor, and reason | Using email alone as sole identifier |
| Session terminated or expired | Safe reference session ID, application, triggering event | Storing full session cookies in logs |
| Workload login | Service ID, issuer, audience, scope, environment, outcome | Logging bearer tokens, client secrets, or API keys |
| External federated login | Partner/issuer, identity mapping, trust check result | Trusting external claims beyond allowed scope |

Monitoring can detect: multiple failed logins from diverse sources, leaver accounts still holding valid tokens, new MFA credentials added right before sensitive actions, service accounts calling APIs from unapproved environments, or federation failures spiking after certificate rotation.

Operational metrics require careful interpretation:

- **Authentication success/failure rate:** segmented by application, method, source, and risk tier.
- **MFA coverage:** percentage of in-scope accounts with compliant authenticators enrolled and enforced.
- **Phishing-resistant coverage:** percentage of scenarios requiring phishing resistance that actually use compliant methods.
- **Recovery incident rate:** number of anomalous, failed, or abused recovery workflows.
- **Leaver session revocation latency:** time from authoritative termination signal until required sessions are invalidated within each system's capabilities.
- **Non-human credential age/rotation compliance:** secret age, owner status, and workload policy compliance.

Targets depend on risk and architecture; one cannot apply a single number across every identity type. A high count of successful logins alone does not prove security policy compliance.

## 15. Practical Scenario: One Identity Moving Through JML

An enterprise has an employee **Mai** with `identityId=id-1042`. Mai works in customer support, logs in via the IdP, and uses the CRM with the `customer-support-read` role.

**Joiner Phase.** The HRIS confirms Mai starts on the approved date. IAM links identity proofing results to the canonical record, and the IdP requires Mai to enroll a passkey and an appropriate recovery option. IGA approves the basic CRM role, and provisioning creates the target account via a connector. Mai logs in successfully; the application only allows viewing customers within her authorized scope.

**Mover Phase.** Mai transfers to the finance team. The HRIS updates her department and manager effective on the transfer date. IGA recalculates RBAC/ABAC, revokes unneeded CRM permissions, and grants `finance-report-read`. Because financial reports are more sensitive, the IdP/application requires step-up or an approved MFA condition. An old CRM session remains open and the application has not re-evaluated permissions; reconciliation alerts so it is handled rather than declaring the mover complete.

**Leaver Phase.** Mai leaves the company. The HRIS emits a termination event; IAM directs blocking the IdP account, disabling application accounts, and revoking entitlements per policy. Revocable sessions are terminated; self-contained access tokens in systems without revocation checks are managed via TTL and resource-server permission checks. Logs show which systems confirmed status and which exceptions await remediation.

This scenario illustrates three conclusions:

1. **Authentication answers whether the subject controls login credentials**, without replacing IGA and application authorization.
2. **Strong MFA is meaningful only when enrollment/recovery and sessions are also protected.**
3. **Leaver handling requires addressing both new logins and existing access paths**, not just deleting one IdP account record.

## 16. Common Misconceptions

**Misconception 1 — Authentication = Authorization.** Successful authentication does not automatically allow reading data. Permissions must be checked per action/resource and policy.

**Misconception 2 — Logging in via SSO means applications don't need accounts or separate permissions.** Depending on the product, target accounts are still created/synced via SCIM, JIT, or other connectors; local permissions may exist independently.

**Misconception 3 — MFA of any kind is phishing-resistant.** Password + TOTP/SMS can still be phished and relayed; understand each method's protection boundaries and prioritize phishing resistance where needed.

**Misconception 4 — Two secret codes equal two factors.** Two secrets of the same knowledge category do not automatically form independent MFA.

**Misconception 5 — Passkeys eliminate all account takeover risk.** Authenticator enrollment, recovery, malware, sessions, and fallback login paths must still be controlled.

**Misconception 6 — If a JWT has a valid signature, the user is definitely still allowed to use the resource.** Signature and token expiration do not automatically reflect HRIS leaver status, changed roles, or updated resource policies.

**Misconception 7 — Locking the IdP revokes all tokens and licenses in applications.** SSO sessions, local accounts, API keys, and licenses have separate lifecycles; each target must be reconciled.

**Misconception 8 — Service accounts must authenticate like humans with OTPs.** Workloads need machine-to-machine mechanisms, service owners, and separate trust conditions; do not attach artificial human interaction to automated tasks.

**Misconception 9 — Logging every request in full makes things safer.** Recording tokens, passwords, OTP codes, or unnecessary identifying data creates severe risk.

## 17. Authentication Design Checklist in IAM

When building or evaluating an authentication system, answer:

1. **Subjects:** who logs in — employees, contractors, B2B/B2C guests, or workloads? By what stable key is an identity bound to an account?
2. **Authoritative sources:** who decides whether an identity remains valid, start/end dates, department, contract, or service owner?
3. **Proofing and enrollment:** are authenticators bound to the right subject through a sufficiently trusted process that prevents misbinding?
4. **Authenticators:** are passwords, OTPs, passkeys, security keys, mTLS, or workload identities accepted? Which risks does each suit?
5. **MFA:** are genuinely independent factors, assurance levels, and phishing-resistant methods required for sensitive access paths?
6. **SSO/federation:** which IdPs are trusted, and how do applications validate issuer, audience, signatures, expiration, origin/redirects, and replay protection per protocol?
7. **Sessions/tokens:** how are lifetimes, cookie protections, refresh tokens, logout, step-up, session theft, and permission changes handled?
8. **Authorization:** do applications enforce RBAC/ABAC on every resource rather than relying solely on login?
9. **Mover:** upon role change, are MFA/assurance updated, old permissions revoked, and stale sessions/claims handled?
10. **Leaver:** are new logins blocked and sessions, tokens, local accounts, API keys, and residual access handled within product capabilities?
11. **Recovery:** who can add/replace authenticators, what proofing or approvals are required, and are social engineering/helpdesk abuses mitigated?
12. **Non-human identities:** what trust and credentials do workloads use, who is the owner, and how are they rotated and revoked upon decommissioning?
13. **Auditing:** are login decisions, MFA enrollments, recoveries, account locks, JML events, and reconciliation results logged without exposing secrets?

**Authentication is the mechanism for establishing trust in an accessing subject at a specific point in time.** A secure IAM system not only authenticates accurately at login, but also **enrolls credentials for the right person, protects sessions, enforces RBAC/ABAC permissions, and responds promptly to Joiner–Mover–Leaver changes**. When the IdP, SSO, SCIM, applications, and auditing coordinate in their proper roles, the organization reduces account takeover risk and limits residual access without equating authentication with permission to use every resource.
