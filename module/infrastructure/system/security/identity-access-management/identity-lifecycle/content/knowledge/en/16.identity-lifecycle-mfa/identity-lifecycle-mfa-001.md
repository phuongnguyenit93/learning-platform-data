# What Is MFA? Multi-Factor Authentication in Identity Lifecycle Management

> **Chapter:** MFA  
> **Lesson:** What Is MFA  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Scope:** Explains Multi-Factor Authentication, authentication factors and methods, assurance levels, and how to manage MFA across the **Joiner–Mover–Leaver** lifecycle. Connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. What problem does MFA solve?

An employee with the correct login password is not necessarily the legitimate owner of the account: passwords can be exposed in a data breach, guessed, reused from another website, or captured via a fake login page. If an application checks only a password, an attacker who obtains the password has an opportunity to log in as the user.

**MFA (Multi-Factor Authentication)** is a mechanism that requires the person logging in to prove their identity using **at least two authentication factors from different categories**, verified according to appropriate protocols and policies. The goal is to reduce the likelihood that an attacker bypasses authentication solely by compromising one type of evidence.

For example, employee Lan accesses the reporting system:

1. Lan enters a password: evidence of **something Lan knows**.
2. Lan uses a security key or an authenticator app on a device she controls: evidence of **something Lan possesses/controls**.
3. The system checks the result and, if the policy is satisfied, establishes a login session.

If an attacker knows the password but does not control the second factor, the login attempt is usually blocked. However, MFA does **not** automatically prevent all attacks: OTP codes can be tricked into being entered on a fake website, an authenticated session can be hijacked, and account recovery processes can be abused.

### 1.1. Where does MFA sit in IAM?

IAM (Identity and Access Management) answers different questions:

- **Identity proofing:** Is the person for whom an identity is being created truly the person claimed?
- **Authentication:** Does the person requesting access prove their identity? MFA supports this step.
- **Authorization:** Is the authenticated person permitted to perform an action on a specific resource?
- **Lifecycle:** When joining, changing roles, or leaving the organization, how are identities, authenticators, permissions, and sessions updated/revoked?
- **Audit:** Is there evidence of who, at what time, and by what method accessed or was denied?

A user who completes strong MFA still cannot approve payments without the `payment.approver` role. Conversely, a person with this role may still be required to perform additional authentication when accessing from an untrusted device or performing a high-risk transaction.

**MFA is an authentication control; it does not replace authorization, monitoring, or access revocation.**

## 2. Three fundamental authentication factor categories

MFA is not defined by the number of screens or clicks, but by the **types of evidence** used.

| Factor category | Question the system checks | Examples | Risks to understand |
|---|---|---|---|
| **Something you know — Knowledge** | What secret do you know? | Password, appropriate secret PIN | Phishing, password reuse, exposure, or guessing |
| **Something you have — Possession/control** | Which device/key do you control? | Security key, smart card, key-holding authenticator, TOTP device | Device loss, seed/key copying, code relay |
| **Something you are — Biometrics** | Is a biometric characteristic verified? | Fingerprint, face, iris when appropriately deployed | Sensor spoofing, error rates, difficulty changing characteristics if exposed |

### 2.1. Why are two passwords not yet MFA?

A login password and a static "second-level password" both belong to the **something you know** category. Even if the user enters them on two screens, the application is still checking **two secrets of the same type**, which does not inherently constitute multi-factor authentication.

Similarly:

- Password + security question: both are knowledge, often very weak.
- Password + another static PIN entered on a website: still knowledge.
- Password + TOTP code from a separate authenticator app: can satisfy MFA by adding a device/secret control factor.
- Cryptographic key on a device + local user verification with a PIN or biometrics: can satisfy multi-factor requirements with a **multi-factor authenticator**, depending on design and policy.

Therefore, **two factors do not necessarily require two devices**. What matters is whether proof of key possession and user verification are securely combined, properly verified by the verifier, and meet assurance policies.

### 2.2. Are location and behavior MFA factors?

IP address, location, working hours, device type, EDR signals, and anomalous behavior can be useful for **risk-based authentication**. However, they are generally treated as **contextual/risk signals**, not automatically as an independent MFA factor category equivalent to possession or knowledge.

For example, "correct password + on the office network" should not automatically be promoted as standard MFA, because networks can be shared/spoofed and do not directly prove the user controls a separate authenticator.

## 3. MFA, 2FA, authenticator, and credential

It is necessary to distinguish:

| Term | Meaning | Examples |
|---|---|---|
| **SFA** | Authentication based on a single factor category | Password only |
| **2FA** | Two factors from different categories | Password + TOTP authenticator |
| **MFA** | At least two factors from independent categories | Password + security key, or an appropriate multi-factor authenticator |
| **Authentication factor** | Type of evidence | Knowledge, possession, inherence |
| **Authenticator** | Device/software used to prove a factor | FIDO security key, OTP app, platform authenticator |
| **Credential** | Material/secret bound to an identity | Password, private key, TOTP seed |
| **Verifier** | Party that verifies authentication evidence | IdP, authentication server, or relying party |
| **Authenticator enrollment/binding** | Process of binding an authenticator to an identity | Registering a passkey for user `emp-108` |
| **Authentication assurance** | Level of confidence in the authentication result per policy/protocol | Higher assurance required for administrative accounts |

A "passwordless" method can still be MFA: a passkey using a cryptographic key together with a local PIN/biometric is a common example when verification requirements are met. Conversely, not every use of a passkey or authentication key has the **same level of assurance**; user verification, key storage/syncing approach, authenticator type, and verifier policy must be considered.

## 4. Common MFA methods

### 4.1. Password + TOTP

**TOTP (Time-based One-Time Password)** generates short codes that change over time from a secret shared between the authenticator app and the verification server.

Typical flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant I as IdP / Verifier
    participant T as TOTP App
    U->>App: Request login
    App->>I: Redirect to authentication step
    U->>I: Provide password
    I->>I: Verify password and policy
    I->>U: Request TOTP code
    U->>T: Open authenticator app
    T-->>U: Display current code
    U->>I: Enter TOTP code
    I->>I: Check seed, time window, rate limit
    I-->>App: Authentication result
~~~

**Advantages:** supported across many systems, independent of SMS, easy to deploy for many accounts.  
**Limitations:** codes can still be captured and relayed in real time via phishing sites; the seed used to generate codes must be protected and revoked/re-enrolled if suspected of being copied.

Note: TOTP is commonly used in combination with a password; entering only a TOTP code without other independent evidence is **not automatically** MFA.

### 4.2. Password + SMS/voice

The system sends a code via a phone number controlled by the user. This approach has a simple user experience but has weaknesses: SIM swap, number porting, message forwarding, tricking users into entering the code, or loss of cellular coverage.

In modern design, SMS/voice is often evaluated as a factor with **higher risk than cryptographic phishing-resistant methods** and may be restricted or disallowed for certain assurance levels. SMS should not be used as the sole evidence for administrative accounts when better solutions exist.

A phone number is **a channel whose control can change hands**, not an immutable employee identifier.

### 4.3. Push approval

The authenticator app displays a login request, and the user chooses to approve or deny. This can be convenient, but it is susceptible to **push fatigue**: an attacker who already knows the password sends repeated requests until the user taps approve out of confusion or exhaustion.

Improvements can include **number matching**, displaying request context, rate limiting, temporary lockouts on anomalies, and incident reporting instructions. Number matching reduces certain accidental approvals but **does not automatically make push approval phishing-resistant via the same mechanism as WebAuthn**.

### 4.4. Security keys, smart cards, and certificates

These devices typically use cryptographic keys and sometimes a PIN or user verification step. They can be suitable for sensitive privileges when the organization manages them well:

- Issuance source, owner, and binding to the identity.
- Protection of the private key and usage conditions.
- Protocol/policy for verifying evidence.
- Loss/damage, backup keys, and revocation procedures.
- Certificate validity periods and key lifecycle if PKI is used.

**Not all certificate-based mechanisms should be treated as equally phishing-resistant**: one must evaluate which protocol uses the certificate, whether it binds to the right endpoint/session, and whether the issuance process is trustworthy.

### 4.5. Passkeys and FIDO2/WebAuthn

**WebAuthn** enables an authenticator to create and use an asymmetric key pair to authenticate to a service (*Relying Party, RP*). The RP holds the public key, while the private key is managed by the authenticator. At login, the RP sends a fresh challenge, and the authenticator signs evidence matching the **RP ID/origin** and user presence/user verification policies.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Client
    participant F as FIDO Authenticator
    participant R as RP / IdP
    U->>B: Choose to sign in with passkey
    B->>R: Request challenge
    R-->>B: Challenge and RP details
    B->>F: WebAuthn get() for RP ID
    F->>U: Request local verification if needed
    U-->>F: Appropriate PIN or biometric
    F-->>B: Assertion and signature
    B->>R: Send assertion
    R->>R: Verify challenge, RP ID, origin, signature, and UP/UV
    R-->>B: Success or denial
~~~

**Strength in phishing resistance:** a phishing site at a different origin cannot simply capture a code and reuse a valid assertion for the real RP, if WebAuthn is implemented and verified properly. This is an important difference compared to OTPs that users manually type.

Two misconceptions should be avoided:

- **"Using passkeys eliminates all risk."** False: hijacked sessions, weak recovery, lost devices, or misconfigured RPs still create risk.
- **"All passkeys have the same assurance level."** False: device-bound passkeys and synced passkeys differ in their key protection and governance models; assurance depends on the solution, policy, and system requirements.

## 5. Comparing methods by security goals

| Method | Experience | Phishing resistance | Lifecycle governance |
|---|---|---|---|
| Password + SMS | Relatively familiar, depends on cellular signal | No origin protection; can be relayed | Managing numbers, SIM swap, devices, and lost phones |
| Password + TOTP | Widely used, works offline | Codes can be phished/relayed | Protecting seeds, re-enrolling when a device is lost |
| Password + push | Fast interaction | Requires measures to reduce push fatigue; not inherently phishing-resistant | Managing devices and authenticator app sessions |
| Passkey/WebAuthn with proper checks | Less typing, supported across many devices/platforms | Bound to RP/origin; resists typical code-based phishing | Credential binding, user verification protection, backup/recovery |
| Hardware security key with user verification | Requires physical device, suited for sensitive privileges | Can be phishing-resistant when using FIDO2/WebAuthn properly | Issuance, key replacement, backup keys, revocation |
| Smart card/PKI | Suited for certain administrative environments | Depends on protocol/implementation | Certificates, CA, expiration, revocation, card lifecycle |

There is no single best method for everyone and every resource. An organization needs to balance **risk, user accessibility, supported devices, operational cost, recovery, and desired assurance level**.

## 6. How does MFA differ from risk-based authentication and step-up?

**MFA** answers which factors must be used to authenticate. **Risk-based authentication** decides the level of verification based on context and trusted signals, whereas **step-up authentication** requires additional or stronger authentication when a sensitive action occurs.

For example, employee Binh has already signed in via SSO to read internal newsletters. Binh switches to the payment approval function:

1. The application knows the upcoming operation is `payment.approve`.
2. The policy checks the user role, transaction sensitivity/amount, and authentication level already achieved.
3. If the prior authentication is not strong enough or is too old, the IdP prompts for step-up.
4. After step-up, the API still checks whether Binh is allowed to approve that payment.

It is important to distinguish: **strong step-up without the required role** must still be denied; **a valid role without sufficient authentication level** must also be denied or require additional verification.

### 6.1. Authentication assurance

Authentication assurance cannot be inferred solely from the statement "MFA is enabled." A policy may evaluate:

- Quality and number of factor categories actually proven.
- Phishing resistance, replay resistance, and key protection.
- Authenticator enrollment process and user verification checks.
- Session protection, time since last authentication, and recoverability.
- Ability to detect/respond when an authenticator is lost or stolen.

Systems referencing Authentication Assurance Level (AAL) standards must map against the **specific conditions of each standard and version**, rather than self-assigning a level simply by looking at a method's name.

## 7. How MFA works in IdP and SSO architectures

In the **Identity Provider (IdP)** model, users sign in at an identity provider. Many applications can use **Single Sign-On (SSO)** with OIDC or SAML to receive authentication results without each application storing passwords itself.

~~~mermaid
flowchart TD
    U[User] --> APP[Enterprise Application]
    APP --> IDP[IdP / SSO]
    IDP --> POL[Authentication Policy]
    POL --> AUTH[Registered Authenticator]
    AUTH --> IDP
    IDP --> RESULT[Protocol-compliant AuthN Result]
    RESULT --> APP
    APP --> API[API / Authorization Enforcement Point]
    API --> DATA[(Protected Resource)]
    GROUP[IAM Groups, Roles, Attributes] --> API
    POLICY[RBAC / ABAC / Resource Policy] --> API
~~~

This is a conceptual diagram. In practice, authentication and authorization logic may reside across multiple components and must follow their respective protocols.

### 7.1. ID tokens and access tokens are not the same

In OIDC:

- **ID token** conveys information about the user authentication result to the appropriate client.
- **Access token** serves for calling APIs with verified scopes/roles/audience.
- **Session cookie** maintains login state at the IdP or application as managed by each party.

An ID token indicating that a login was accepted does not automatically grant permission to use every API. Likewise, the IdP verifying MFA does not automatically prove the user still has permission to approve payments in the target system.

### 7.2. Authentication method information in OIDC

Some systems use fields such as:

- `amr`: authentication methods used according to the issuer's conventions.
- `acr`: authentication context class according to the contract between the issuer and relying party.
- `auth_time`: time at which the user was authenticated per protocol.

**Claim names and values do not have identical semantics across all IdPs.** Applications must verify token signature/issuer, audience, expiration, and the issuer's official policy contract; never merely see the string `mfa` and declare all requirements satisfied.

### 7.3. Does SSO delete all sessions after a Leaver event?

Not necessarily. The IdP can block new logins, but SaaS applications may keep their own session cookies, or APIs may continue accepting already-issued tokens until expiration. Therefore, **revoking access and sessions at target applications** is part of the IAM lifecycle and cannot rely solely on MFA/SSO.

## 8. How do SCIM, RBAC, and ABAC relate to MFA?

| Component | Primary responsibility | Should not be confused with |
|---|---|---|
| **MFA/IdP** | Authenticating principals with appropriate evidence | Granting access to business data |
| **SSO** | Allowing multiple apps to consume centralized authN results | Revoking all local accounts/sessions when a user leaves |
| **SCIM** | Provisioning/syncing Users and Groups per supported systems | A default protocol to enroll passkeys, TOTP seeds, or revoke all tokens |
| **RBAC** | Roles defining sets of permissions | Proving the credential holder is genuinely the principal |
| **ABAC** | Access decisions based on subject/resource/action/context attributes | Replacing authentication checks |
| **PAM/JIT** | Controlling privileges and duration of use | Exempting administrators from MFA/step-up |

For example: Lan holds the `finance-viewer` role and accesses from a managed device using phishing-resistant MFA. The API must still deny `invoice.delete` because the role does not allow it. If Lan is appointed as an approver, IAM can update permissions via RBAC/ABAC while requiring appropriate MFA when the new privileges take effect.

### 8.1. Example policy combining MFA with authorization

~~~text
function approveInvoice(request):
    principal = authenticateAndValidateSession(request)
    invoice = loadInvoiceFromTrustedStorage(request.invoiceId)

    if principal.status != "ACTIVE":
        return DENY

    if not principal.hasRole("invoice-approver"):
        return DENY

    if invoice.businessUnit != principal.businessUnit:
        return DENY

    if not principal.authenticationContext.meetsPolicy("approval-high"):
        return REQUIRE_STEP_UP

    if invoice.createdBy == principal.id:
        return DENY  # Prevent self-creation and self-approval when SoD policy forbids it

    return ALLOW
~~~

This is **pseudocode**, not a specific vendor's configuration. Role, session, and factor information must come from a verified source; never trust self-asserted HTTP headers such as `X-MFA-Completed: true`.

## 9. MFA in Joiner: enrolling and verifying authenticators

Joiner includes creating the identity, verifying the new hire, provisioning accounts, and **enrolling authentication methods**. Simply sending an email saying "please enable MFA yourself" may be insufficient if the enrollment path or initial verification step can easily be hijacked by someone else.

### 9.1. Reference enrollment flow

1. **Identity source:** HRIS/contract or an authoritative system confirms the identity ID, status, and start date.
2. **Identity proofing:** Ensure the person arriving to enroll is genuinely bound to the identity being provisioned.
3. **Controlled bootstrap:** Use a valid initialization channel, short lifetime, and checks commensurate with risk.
4. **Select authenticator:** Based on policy, sensitivity, device, and accessibility needs.
5. **Bind authenticator:** Link the credential to a stable identity, not just a mutable name/email.
6. **Verify operation:** The enrollee completes a challenge to prove control of the authenticator.
7. **Set up backup:** Prepare valid backup/recovery login methods to avoid locking out users when devices are lost.
8. **Target verification:** Applications receive sufficiently strong results, and unauthorized operations remain denied.
9. **Audit:** Record the event, authenticator type, approver, and timestamp; never store raw secrets.

### 9.2. Example enrollment state

~~~json
{
  "identityId": "emp-108",
  "eventType": "AUTHENTICATOR_ENROLLED",
  "authenticatorId": "auth-key-092",
  "method": "WEBAUTHN",
  "status": "ACTIVE",
  "ownerTeam": "identity-security",
  "registrationVerified": true,
  "registeredAt": "2026-11-23T09:00:00+07:00",
  "correlationId": "IAM-JOIN-118"
}
~~~

This is illustrative data, not a standard schema. Never write TOTP seeds, passwords, backup codes, private keys, or raw access tokens into audit logs.

### 9.3. People who cannot use a mandatory method

Some people do not have a personal smartphone, cannot use a certain biometric, work in areas without cellular signal, or must use shared devices. MFA policy needs **alternative methods of commensurate assurance** and clear support workflows, rather than disabling MFA for all exception cases.

## 10. MFA in Mover: device changes, role changes, and privilege elevation

Mover does not necessarily mean changing departments. Employees may change phone numbers, replace computers, take on a new project, or receive temporary sensitive privileges. These changes can render **the old authentication method no longer suitable**.

| Mover event | What to evaluate | Risk if missed |
|---|---|---|
| Employee becomes production administrator | Higher authentication assurance, step-up, PAM/JIT | Using weak methods to obtain strong privileges |
| Changing phone running authenticator | Bind new device, revoke old device | Old device still generates codes / can log in |
| Moving from company laptop to BYOD | Device policy, session, authenticator type | Failing device requirements when accessing sensitive data |
| Changing phone number | Verify requester, recovery channel, SIM swap | Attacker hijacks recovery |
| Ending emergency admin shift | Revoke bypass/JIT permissions, check sessions | Residual privileges remain after expiration |
| Changing teams or manager | Review owners and provisioning paths | Former owner retains admin rights over authenticators or groups |

### 10.1. Replacing an authenticator safely

Suppose Mai loses her phone used for TOTP:

1. Record the event and assess credential/session risk.
2. Verify Mai through an approved recovery workflow, not solely based on a phone call.
3. Revoke the lost authenticator if it is no longer trustworthy.
4. Enroll a new authenticator and verify it works.
5. Consider limiting sessions or terminating tokens if the situation indicates compromise risk.
6. Notify of the change via a confirmed channel and monitor for anomalous access.
7. Log sufficient audit data proving the user/owner and remediation steps.

**Losing an authentication factor does not equate to a full Leaver for the user.** The user can continue working once the controlled replacement workflow is completed.

### 10.2. Do not let bypass become permanent access

During an incident, an employee may be granted an emergency fallback mechanism per policy. When the incident ends, every bypass, exception, administrative privilege, and temporary credential must **expire and be reconciled**. An indefinite MFA exception can serve as an attack path that neutralizes stronger controls.

## 11. MFA in Leaver: terminating authentication capability and residual access

When an employee's contract ends, merely **deleting one security key** is insufficient if the user still has a password, TOTP, synced passkeys, or application sessions. Conversely, **locking a user at the IdP** does not guarantee that old tokens and sessions across every SaaS application have expired.

The Leaver process should include:

1. **Authoritative event:** Stable identity ID and termination effective time from the business source.
2. **Block new sessions:** Disable or restrict login at the IdP per policy.
3. **Authenticators:** Revoke/unbind linked credentials as required by policy and technology.
4. **Application accounts:** Use connectors/SCIM/APIs to lock accounts and remove groups, roles, and permissions at targets.
5. **Sessions and tokens:** Revoke refresh tokens/sessions where supported, and assess issued access tokens and remaining lifetimes.
6. **Other access paths:** Check local logins, VPN, SSH, API keys, and privileged access.
7. **Handover:** Transfer data and work ownership without keeping the departing person's account active.
8. **Readback:** Verify accounts/roles/credentials in relevant systems have reached the expected state.
9. **Evidence:** Store results, connector errors, exceptions, and accountable owners.

To avoid confusion, separate:

- **Disable account:** Block login capability along managed paths.
- **Revoke authenticator:** Remove the binding between the factor and the identity.
- **Revoke access:** Remove permissions on applications/resources.
- **Invalidate session/token:** Invalidate active sessions or tokens via supported mechanisms.

These four operations are related but not synonymous; depending on the platform, separate steps may be required.

## 12. Recovery is part of MFA security

If an organization uses WebAuthn to resist phishing, yet the helpdesk allows disabling MFA immediately after an unverified phone call, attackers will target the **recovery process** instead of trying to break cryptographic keys.

Typical scenarios:

- Impersonating a traveling user who "lost their phone and needs urgent access."
- Hijacking a phone number via SIM swap and then resetting the authenticator.
- Taking over a recovery email before enrolling a new factor.
- Hijacking a session with privileges to manage authentication devices.
- Stealing backup codes or documents containing TOTP enrollment QR codes.
- Abusing helpdesk privileges to replace an authenticator without approval.

### 12.1. Controlled recovery principles

- Re-verify identity at a level commensurate with the access privileges.
- Use only trusted verification channels/sources; never trust caller ID or easily searchable information.
- Privileged accounts may require independent checks, manager confirmation, or appropriate approval levels.
- Revoke lost devices/credentials; review already-issued sessions/tokens.
- Record clearly who handled it, the verification method, timestamp, and reason.
- Notify via a trusted channel whenever an authenticator is added/removed.
- If necessary, restrict certain sensitive actions immediately after recovery and monitor for anomalous logins.

**A weak recovery mechanism can drag the effective security of MFA down to the weakest link.**

## 13. Which threats does MFA not solve?

The following table helps select complementary measures instead of merely increasing the frequency of MFA prompts.

| Threat | How does MFA help? | Complementary controls |
|---|---|---|
| Compromised password | Usually blocks login if attacker lacks another factor | Phishing-resistant MFA, leaked password checks, login detection |
| Fake login page capturing TOTP | OTP-style MFA can still be relayed | FIDO2/WebAuthn, training, and session protection |
| Session cookie hijacking after login | Cannot block all cases | Session protection, timeouts, token binding where supported, monitoring |
| Application has IDOR/BOLA flaws | MFA does not fix resource authorization bugs | RBAC/ABAC, per-object permission checks in APIs |
| Overbroad admin privileges | MFA only authenticates the privileged user | Least privilege, SoD, PAM/JIT, access reviews |
| Helpdesk tricked into resetting MFA | MFA can be bypassed via recovery | Identity re-proofing, approvals, and auditing |
| Device infected with malware | MFA does not guarantee endpoint integrity | Endpoint security, device compliance, risk isolation |
| Exposed service token / API key | User MFA does not block workload tokens | Workload identity, secret rotation, scope limits |
| Departed employee still has SaaS session | Disabling MFA at IdP may not terminate SaaS sessions | Account deprovisioning, session/token revocation, readback |

MFA is one layer in an identity protection strategy; it must work together with **identity lifecycle, authorization, device protection, auditing, and incident response**.

## 14. Do service accounts have MFA?

A workload such as `billing-sync`, a CI/CD pipeline, or a service account usually runs automatically without a human present to enter OTPs or perform biometric verification. Requiring an engineer to tap an OTP every time a job runs can lead to sharing personal accounts or disabling controls.

**Machine authentication** has its own mechanisms, such as:

- Workload identity federation based on strict issuer/subject/audience and trust policies.
- OAuth 2.0 Client Credentials with approved client authentication methods.
- Certificates and mTLS when architecture/protocols fit.
- Short-lived credentials issued per workload/role with limited scope.
- Secret manager, rotation, and API key revocation if the platform still requires static secrets.

These machine-to-machine mechanisms should not be called "user MFA" simply because multiple cryptographic steps occur. **Human operators of workloads**, when logging in to administer credentials or production, must still be subject to appropriate MFA/step-up policies.

In service account JML, there must be a dedicated owner, environment, purpose, role, trust binding, and revocation mechanism. When a technical owner leaves, transfer ownership of active workloads and revoke personal access; never leave a script running indefinitely on a departed employee's personal account.

## 15. Practical scenario: integrating MFA into an enterprise system

An enterprise has three applications:

- **NewsPortal:** internal newsletter.
- **CRM:** customer data by branch.
- **PaymentAdmin:** financial transaction approval.

Illustrative policy:

| Application or action | Business permissions | Authentication requirement |
|---|---|---|
| Read NewsPortal | Active employee status | SSO and baseline requirements per policy |
| View customers in CRM | `crm.viewer` role, matching branch | Appropriate MFA and device policy |
| Export all customers | Approved `crm.export` permission | Step-up or stronger method depending on risk |
| Approve payment | `payment.approver` role, within limit, SoD | High-assurance MFA, sufficiently fresh authentication |
| Administer IdP | Approved admin role | Phishing-resistant method, PAM/JIT, audit |

### 15.1. A payment approval request

Employee An holds the `payment.approver` role and signed in with password + TOTP. When An approves a large amount, policy requires a stronger method and sufficiently fresh authentication.

~~~mermaid
sequenceDiagram
    participant A as An
    participant UI as PaymentAdmin
    participant I as IdP
    participant API as Payment API
    A->>UI: Click approve transaction
    UI->>API: Approval request
    API->>API: Check role, limit, SoD, auth context
    API-->>UI: Step-up required
    UI->>I: Request authentication elevation
    I->>A: Challenge with policy-compliant method
    A-->>I: Complete authentication
    I-->>UI: Fresh result per protocol
    UI->>API: Resubmit request with valid evidence
    API->>API: Verify token, freshness, role, transaction data
    API-->>UI: Allow or deny
~~~

The diagram illustrates principles, not how every product transmits auth context. Requiring stronger authentication at the API must be bound to policy and trusted evidence; do not rely on `mfaCompleted=true` self-sent by the browser.

### 15.2. After Mover and Leaver

When An transfers to an audit role, IAM revokes `payment.approver`, adds approved report-viewing permissions, and reviews appropriate MFA/step-up requirements. Even if the auth context has already achieved a high level, the API **must still deny payment approval** because the role has been revoked.

When An leaves the company, the IdP blocks new authentications and deprovisions accounts at PaymentAdmin/CRM. Sessions/tokens, authenticators, and residual access must be handled; completion is only recognized once state is verified at targets within system capabilities.

## 16. Auditing MFA: what should be recorded?

A useful MFA audit log must help explain **why the system accepted or denied an authentication attempt** without exposing secrets.

| Information group | Required values |
|---|---|
| Principal | Stable identity ID, identity type, status at request time |
| Event | Enrollment, login, step-up, failure, authenticator removal, recovery, bypass |
| Authenticator | Method type and metadata ID, without storing secrets |
| Policy | Policy version, requested app/action, required assurance level |
| Context | Timestamp, relevant device/risk indicators, and data source |
| Decision | Success, denial, step-up required, reason |
| Lifecycle | JML event, owner, approval, and effective time |
| Reconciliation | Whether authenticator, session/token, or target permission state was verified |

Example simulated event:

~~~json
{
  "eventId": "mfa-event-2026-041",
  "identityId": "emp-108",
  "eventType": "STEP_UP_AUTHENTICATION",
  "relyingParty": "payment-admin",
  "requestedAction": "payment.approve",
  "authenticatorType": "WEBAUTHN",
  "policyId": "approval-high-assurance",
  "result": "SUCCESS",
  "verifiedAt": "2026-11-23T09:15:00+07:00",
  "correlationId": "TX-8405"
}
~~~

Fields are illustrative only. Never log passwords, OTP codes, TOTP seeds, private keys, recovery codes, or raw tokens. Biometric data should likewise not be logged simply because the system uses a fingerprint sensor.

### 16.1. Useful operational metrics

1. **Percentage of MFA-required accounts with appropriate authenticators enrolled**, segmented by risk group.
2. **Percentage of logins using phishing-resistant methods** in sensitive applications.
3. **Count of overdue MFA bypasses/exceptions** and owners requiring action.
4. **Handling time for lost authenticators or recovery**, combined with verification quality, not speed alone.
5. **Rate of anomalous push generations and denials**, to support behavioral detection.
6. **Step-up success rate** and count of requests blocked properly by policy.
7. **Time to revoke authenticators/sessions after Leaver**, distinguishing sent commands from target state.
8. **Count of orphaned identities or credentials**, lacking an owner or valid business engagement.

Clearly define denominators, data sources, and telemetry limitations. For instance, a user having two authenticators does not imply every login by that user uses phishing-resistant MFA.

## 17. Common mistakes

**"Two login steps are definitely MFA."** No; two secrets both belonging to knowledge can still be a single factor category.

**"Password + TOTP prevents all phishing."** No; TOTP can be captured and relayed. Methods bound to RP/origin typically resist this attack style better.

**"SMS is a long-term user identifier."** No; phone numbers can change control and are targets for SIM swap.

**"Biometrics are automatically sent to the server to verify passkeys."** Incorrect for typical WebAuthn flows; user verification usually occurs locally on the authenticator, while the RP verifies cryptographic evidence.

**"With strong MFA, RBAC/ABAC isn't needed."** False; authentication and authorization are two distinct decisions.

**"IdP disabling a user means all SaaS sessions disappear."** Not by default; mechanisms to handle accounts/sessions at targets are required.

**"SCIM manages all authenticators."** SCIM is primarily for User/Group provisioning; it does not automatically enroll/revoke all passkeys and tokens.

**"Lost phone? Just disable MFA quickly."** Weak recovery can become a takeover gateway; identity checks and appropriate assurance alternatives are needed.

**"Machine-to-machine must use an employee account to enter OTPs."** Workload identities and machine authentication mechanisms should be separated according to proper design.

## 18. Self-check scenarios

### Scenario A: two secrets

A website asks users to enter a password and a second secret answer. The administrator calls this "2FA."

**Analysis:** Both belong to knowledge; this does not inherently achieve two-category MFA. A possession/control method or appropriate multi-factor authenticator should be evaluated.

### Scenario B: TOTP phished

Binh enters a password and TOTP on a fake site. The attacker immediately uses those details to log into the real website.

**Analysis:** OTP-style MFA is not origin-bound, so it can be relayed. WebAuthn/FIDO2 and session protection measures should be considered.

### Scenario C: user passes MFA but lacks permissions

Mai uses a valid passkey, then attempts to open another department's payroll report.

**Analysis:** The API must still check roles/attributes and data permissions; MFA does not grant business permissions.

### Scenario D: role transfer

Lan transfers from accounting to audit, but still holds the `payment.approver` role. Lan completes strong MFA and approves a payment.

**Analysis:** This is a Mover/old-permission deprovisioning failure, not a lack of MFA. IAM must remove the role and verify effective access at the target.

### Scenario E: helpdesk tricked

A caller claiming to be an executive says they lost their phone and demands removing the passkey and adding a new device immediately.

**Analysis:** Urgent requests do not override identity re-proofing processes. Independent verification, risk-based approval/post-review, revocation of the lost credential, and session monitoring are needed.

### Scenario F: departed account

IdP locks Nam's account at 18:00. At 18:05 Nam still accesses SaaS via an old cookie.

**Analysis:** Leaver is incomplete on the SaaS application. Sessions and permissions at the app must be checked, revocation/containment applied as supported, and evidence saved.

## 19. Checklist for deploying MFA in IAM

Before putting an MFA policy into operation:

1. **Identify subjects:** Employee, partner, administrator, or workload accounts? Avoid forcing human interactive mechanisms onto machine jobs.
2. **Identify factors:** Are there at least two appropriate factor categories or a multi-factor authenticator meeting practical requirements?
3. **Assurance goals:** Which apps/actions require phishing-resistant MFA, step-up, or managed devices?
4. **Initial enrollment:** Have identity proofing and authenticator binding been tied to the right identity ID?
5. **Secrets/keys:** Are private keys, TOTP seeds, and recovery codes protected?
6. **Phishing resistance:** Are methods bound to RP/origin or still relying on relayable codes?
7. **Backup and accessibility:** Do users without smartphones or unable to use biometrics have suitable options?
8. **Recovery:** Do lost devices, phone number changes, and MFA resets have independent verification processes?
9. **IdP/SSO:** Do apps verify auth context from trusted sources and required authentication freshness?
10. **SCIM:** Is user provisioning distinguished from authenticator management?
11. **RBAC/ABAC:** Do APIs still evaluate role, resource, scope, and SoD after MFA completes?
12. **Mover:** Do device/role changes review factors, sessions, bypasses, and JIT/privileges?
13. **Leaver:** Are accounts disabled, authenticators revoked, permissions deprovisioned, and tokens/sessions checked?
14. **Monitoring:** Are push fatigue, unauthorized factor changes, and anomalous login behaviors detected?
15. **Audit:** Are event IDs, owners, policies, outcomes, timestamps, and readback evidence captured?
16. **Exceptions:** Do emergency bypasses have clear owners, reasons, and expiration times?

---

**Key takeaway:** MFA requires proving identity with **multiple factors from independent categories of evidence**, not merely increasing the number of data-entry steps. Phishing-resistant methods like WebAuthn/FIDO2 offer stronger protection against OTP theft, but sessions and recovery still need protection. In **Joiner–Mover–Leaver** lifecycle management, MFA must be governed across **enrollment, usage, step-up, replacement, recovery, and revocation**; only by combining IdP/SSO, RBAC/ABAC permissions, provisioning/deprovisioning, and auditing can an organization reduce account takeover risk and **residual access**.
