# Authentication Factors in IAM: Factor Types and Usage Lifecycle

> **Chapter:** Authentication  
> **Lesson:** Authentication factor  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Scope:** Types of authentication factors, combining them in MFA, assurance levels, phishing resistance, enrolling–modifying–revoking factors across the **Joiner–Mover–Leaver (JML)** identity lifecycle, and connections to IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing.

## 1. Why Understanding Authentication Factors Matters

Suppose an employee logs into an accounting system using a password. An attacker steals the password from a spoofed website. If the application only requires a password, the attacker can attempt to log in as that employee. If an independent authentication factor is added, the probability of successfully abusing a leaked password drops significantly.

Yet the question is not merely "is MFA enabled or not":

- What **type of evidence** is the system checking?
- Do the two login steps genuinely belong to **two independent factor categories**?
- Can that factor be phished on a spoofed page or hijacked via phone?
- If a user changes phones, switches roles, or leaves, who manages the enrolled factors?
- Does a successful login mean the user is permitted to view all data?

An **authentication factor** is a category of evidence helping a system verify whether a subject has the right to use a declared identity. The classic categories are **something the subject knows**, **something the subject possesses/controls**, and **a biometric characteristic of the subject**. By combining appropriate factor groups and authentication mechanisms, a system increases confidence in the login event.

**Authentication** answers "can the subject requesting access prove their identity via an accepted mechanism?" **Authorization** answers "is the identified subject allowed to perform this action on this resource?" These are related yet distinct steps.

### 1.1. Example in the IAM lifecycle

Employee Lan joins (Joiner), undergoes identity proofing, and enrolls a passkey on an approved device. Six months later, Lan moves to system administration (Mover): the new privileges may require an authentication method with higher assurance and an extra verification step for privileged operations. When Lan leaves (Leaver), the organization must lock account authentication, revoke or invalidate authenticators/credentials tied to the identity, inspect active sessions, and remediate residual access in target applications.

Requiring MFA on day one without managing changes, loss, recovery, and revocation of factors leaves the IAM lifecycle incomplete.

## 2. Three Basic Authentication Factor Groups

| Group | Core Question | Examples | Typical Risks |
|---|---|---|---|
| **Knowledge — Something you know** | What secret does the user know? | Password, PIN used for remote authentication, secret answers (discouraged) | Guessing, reuse, phishing, data breaches |
| **Possession — Something you have** | What object/key does the user control? | FIDO security key, key-holding authenticator, one-time token device, smart card | Theft, device handoff, cloned or coerced keys/tokens |
| **Inherence — Something you are** | Which biometric attribute is matched? | Fingerprint, face, iris via suitable sensor | Biometric spoofing, sensor limits, difficulty changing attributes if exposed |

These are the three classic groups used to analyze MFA. Some literature also mentions location, behavior, or environment (*somewhere you are*, *something you do*). In IAM control models, these signals should generally be distinguished as **context/risk** rather than automatically counted as a compliant independent MFA factor group.

### 2.1. Something you know

Passwords and PINs are examples of the knowledge group. Using a **password + another static PIN** does not automatically become two-factor MFA, because both remain secrets the user knows.

Appropriate controls include:

- Checking secrets against breached or common password lists, within system capabilities.
- Defending against guessing via rate limiting, anomaly detection, session protection, and controlled recovery flows.
- Never storing plaintext passwords; using dedicated password storage with salts and proper hashing functions.
- Avoiding easily guessed security questions as strong authentication or recovery mechanisms.
- Limiting arbitrary forced password changes without security justification; focusing on compromised passwords and real protective controls.

Do not confuse a **PIN unlocking a local authenticator** with sending a PIN as a password to a server. How a PIN contributes to authentication assurance depends on the protocol and how the authenticator protects keys.

### 2.2. Something you have

A security key or hardware holding a private key can sign a server-generated challenge to prove key control. An OTP app can hold a secret used to generate codes. A SIM/phone can receive codes via SMS.

These options do not share identical phishing resistance. **Adding a possession factor does not automatically grant phishing resistance**: attackers can trick users into entering OTP codes on a spoofed page while the code remains valid.

### 2.3. Something you are

Fingerprints or faces can be used to unlock an on-device authenticator. For example, a passkey keeps its private key protected on the device; biometric verification confirms the operator before signing.

In such designs, **the server typically does not directly receive fingerprint or face images** during a standard WebAuthn flow; the server receives cryptographic proof from the authenticator along with protocol flags/attributes.

Biometrics have limitations: recognition error rates, sensor spoofing risks, immutability of biological traits, and accessibility needs for users unable to use sensors. Safe and appropriate fallback/recovery methods are needed.

## 3. How Do Factor, Authenticator, and Credential Differ?

A common mistake is using these three terms synonymously.

| Term | Meaning | Example |
|---|---|---|
| **Factor** | Category of evidence used in authentication | Knowledge, possession, inherence |
| **Authenticator** | Device/software/mechanism used to prove one or more factors | Security key, TOTP app, platform authenticator |
| **Credential** | Secret or authentication material bound to an identity and authenticator | Public/private key pair, TOTP seed, password |
| **Verifier** | Component verifying authentication evidence | IdP checking TOTP; Relying Party checking WebAuthn assertion |
| **Authenticator binding** | Registered relationship between an authenticator/credential and an identity | User `emp-204` has one passkey and one backup security key |
| **Authentication event** | A single instance of proving identity per protocol | Passkey login session accepted at 09:10 |

One device can support multiple authenticators. Conversely, a multi-factor authenticator can combine **proof of cryptographic key possession** with **local user verification via PIN or biometrics**, depending on device/protocol type and policy.

**Counting screens, taps, or notifications is not how factor count is determined.** One must analyze what evidence is verified and the independence of those factors.

### 3.1. Authentication vs verification vs identification

- **Identification:** declaring or looking up the claimed identity, e.g., username, account ID.
- **Identity proofing/enrollment verification:** checking whether an individual is truly the person recorded before issuing or recovering an identity.
- **Authentication:** proving the requester currently controls the authenticator/credential bound to the identity.
- **Authorization:** evaluating permissions on specific resources.
- **Accounting/audit:** recording the event, source, outcome, and applied conditions.

Having a valid username is not enough to authenticate. Having a valid session does not automatically grant payment approval permission if the principal lacks the entitlement.

## 4. Single-Factor, 2FA, and MFA

**Single-factor authentication (SFA)** relies on one factor group. **Two-factor authentication (2FA)** uses two appropriate factor groups. **Multi-factor authentication (MFA)** uses at least two factors from independent groups; the number of login steps is not the number of factors.

| Method | Factor Analysis | Is It MFA? | Notes |
|---|---|---|---|
| Password | Knowledge | No | Vulnerable to phishing or password leaks |
| Password + security question | Knowledge + knowledge | Should not be considered MFA | Two secrets in the same group; questions are guessable |
| Password + TOTP app code | Knowledge + possession of OTP device/secret | Can be MFA | OTP codes can still be phished and relayed |
| Password + SMS code | Knowledge + code delivery channel on device/SIM | Can be MFA | Risks of SIM swap, number forwarding, phishing; evaluate per policy |
| Password + remotely prompted PIN | Knowledge + knowledge | No | Adds a step, not a factor group |
| Security key with local user verification | Key possession + PIN/biometric check at authenticator | Can satisfy MFA depending on method and policy | Must check user verification, key management, and assurance level |
| Passkey using on-device biometrics | Proof of key control + on-device user verification | Can provide an MFA experience | Do not infer assurance solely from the word "passkey" |
| Email OTP opened on the same device | Depends on how email account/delivery channel is protected | Should not be assumed independent | If email is compromised simultaneously, extra evidence is very weak |

### 4.1. MFA is not an absolute guarantee

MFA reduces many risks but does not eliminate:

- Real-time phishing harvesting passwords and OTP codes.
- Theft of session cookies or tokens post-login.
- Push fatigue causing users to accept unauthorized prompts.
- Weak account recovery allowing authenticator replacement.
- Endpoint malware, overly broad app permissions, or abuse of authenticated sessions.

Therefore, MFA must be combined with **session protection, least privilege, risk detection, and auditing**.

## 5. Common Types of Authenticators

### 5.1. Passwords and passphrases

Passwords are secrets users know. They can be appropriate where still supported, yet require anti-guessing policies, storage protection, and consideration of additional factors for critical resources.

Never pass passwords to another service to "verify on your behalf" without a valid security protocol and purpose. Avoid sharing one account and password among multiple people; auditing will fail to distinguish subjects.

### 5.2. HOTP and TOTP

**HOTP** generates one-time codes based on a counter; **TOTP**, a common variant, uses time. Verifier and authenticator share a root secret to compute codes, with acceptance within an appropriate window.

~~~text
User enrolls TOTP app
        |
        v
App stores issued OTP secret
        |
        v
At login: user enters current code
        |
        v
Verifier computes/checks code, time, retry count
        |
        v
Allow continuation or deny
~~~

Notes:

- The TOTP secret must be protected; if copied, another party can also generate codes.
- Codes expire, yet can still be captured and relayed by a spoofed page during their validity window.
- The verifier must limit attempts, handle clock skew, and enforce anti-reuse within policy scope.
- QR codes used to enroll seeds must not be saved, screenshotted, or broadly shared; they can contain enough data to clone the authenticator.

TOTP is a helpful supplementary control yet **lacks WebAuthn's origin binding**, so it should not by itself be called phishing-resistant.

### 5.3. SMS and voice calls

Codes sent via SMS or voice use the telephone channel to help verify control. Risks include **SIM swap**, number porting, SMS/call forwarding, phishing, and telecom infrastructure dependency.

Where organizations can deploy better phishing-resistant mechanisms, evaluate migrating to passkeys/FIDO2 or suitable solutions. If temporarily using SMS, limit risk, secure recovery flows, and monitor anomalies; never treat a phone number as immutable identity proof.

### 5.4. Push notifications

An authenticator app sends a prompt for the user to approve/deny. If the user only needs to tap "Approve," an attacker who knows the password can repeat prompts and cause **MFA fatigue**.

Controls may include:

- Number matching or clearly linking transaction/session context.
- Displaying the application, approximate geography, or context when data is reliable.
- Limiting push counts, detecting multiple rejections or anomalous requests.
- Training users to reject uninitiated prompts and report incidents.

Number matching reduces confusion/push fatigue yet **does not turn every push OTP into phishing resistance equivalent to WebAuthn**.

### 5.5. Smart cards, certificates, and hardware security keys

A smart card or security key can hold private keys, produce signatures during authentication, and protect against key export depending on hardware. Safe usage requires:

- Provisioning and binding to the right person/device.
- Protecting private keys, PINs if any, and retry-limit policies.
- Validating certificates, issuers, and lifetimes when using PKI.
- Revocation procedures upon loss, damage, or termination.
- Controlled backup options to avoid permanent account lockouts.

**Not every use of certificates automatically achieves phishing resistance equivalent to FIDO2.** Evaluation must examine the protocol and how evidence is bound to the target session/destination.

## 6. Passkeys, FIDO2/WebAuthn, and Phishing Resistance

**WebAuthn** enables a website/service (relying party, RP) to register a public-key credential and subsequently ask the authenticator to sign a challenge. **FIDO2** typically refers to the ecosystem combining WebAuthn with client-to-authenticator protocols. **Passkey** is a common term/implementation for FIDO-based passwordless authentication credentials.

### 6.1. Core concepts

- **Relying party (RP):** service requesting authentication.
- **Authenticator:** device/software holding the credential and performing signing.
- **Public key:** stored by the RP to verify evidence.
- **Private key:** managed by the authenticator, never sent to the RP in standard flows.
- **Challenge:** fresh data preventing evidence replay.
- **Origin / RP ID:** data binding authentication to the exact trusted website or domain.
- **User presence (UP):** signal that the user interacted with the authenticator when needed.
- **User verification (UV):** signal of local user verification, e.g., PIN or biometrics when supported.

### 6.2. Passkey authentication model

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / client app
    participant A as Authenticator / passkey
    participant R as IdP or RP
    U->>B: Choose login with passkey
    B->>R: Request challenge
    R-->>B: Challenge + RP requirements
    B->>A: Request assertion for RP ID
    A->>U: Request interaction / appropriate user verification
    U-->>A: Complete PIN / biometrics if needed
    A-->>B: Signed assertion with credential
    B->>R: Send assertion
    R->>R: Verify challenge, origin, RP ID, signature, UP/UV flags, and policy
    R-->>B: Authentication success or denial
~~~

Illustrative flow. Actual steps depend on browser, platform, credential selection method, and RP requirements.

### 6.3. Why is WebAuthn more phishing-resistant than OTP?

A spoofed site can ask a user to type a TOTP code into a form and relay it to the legitimate site. With properly implemented WebAuthn, the authenticator produces evidence for the **valid RP ID/origin**; a spoofed site on a different domain cannot simply reuse that signature as valid evidence for the real website.

Nevertheless, WebAuthn does not make an application immune to all attacks. Systems must still address session hijacking, compromised devices, insecure account recovery, malicious credential enrollment, or RP misconfigurations.

### 6.4. Device-bound vs. syncable passkeys

Passkeys can be bound to a single authenticator/device or synced across a credential management ecosystem. This creates trade-offs between **recoverability and availability** versus **key protection, synchronization, and device governance models**.

- Dedicated hardware keys offer strong binding to one physical token; issuance, loss/damage, and backups must be managed.
- Synced passkeys enable multi-device usage, but organizations must evaluate sync account protection, device policies, and assurance evidence.
- Never claim **every passkey achieves the highest assurance level** simply because it uses FIDO/WebAuthn; suitability depends on implementation and policy.

## 7. MFA, Authentication Assurance, and Risk-Based Policy

Organizations can classify authentication methods by **authentication assurance**. Some reference standards define Authentication Assurance Levels (AAL), yet **one should not infer achieved level solely from a technology name**. Requirements can cover authenticator type, phishing resistance, replay resistance, enrollment method, credential protection, recovery, and session policy.

| Scenario | Authentication Goal | Example Controls to Consider |
|---|---|---|
| Viewing low-sensitivity internal portal | Authenticate adequately per baseline policy | SSO, active account check, risk-assessed MFA |
| Accessing customer data | Reduce phishing/takeover risk | Suitable MFA, session restrictions, and device checks |
| Approving payments | Higher confidence, potential step-up | Phishing-resistant MFA where supported, reauthentication, and transaction permission check |
| Administering IdP/cloud production | Reduce privilege takeover risk | Strong methods, PAM/JIT, trusted devices, and auditing |
| Recovering lost authenticator | Prevent takeover via helpdesk | Independent identity verification, risk-based approval/monitoring |

### 7.1. Adaptive/risk-based authentication

**Risk-based authentication** may evaluate signals like enrolled device, login behavior, anomalous location, resource sensitivity, or session state. Systems can prompt for extra authentication, restrict, or deny access per policy.

Note: IP address, location, device, and behavioral patterns are typically **contextual signals**. Do not automatically count them as independent MFA factors merely because the system collects them.

### 7.2. Step-up authentication

A user can log into a portal with a baseline method, yet when clicking "Approve large payment," the API/app requires **step-up**: re-proving identity using a sufficiently strong and fresh method.

Step-up should bind to **sensitive actions**, policy, and authentication recency. Reauthentication does not replace business permissions: someone lacking `payment.approver` must still be denied even after passing strong MFA.

## 8. Authentication Factors in IdP, SSO, and OAuth/OIDC

The IdP is typically the central point where users enroll authenticators and perform MFA. Applications rely on authentication results via supported protocols such as OIDC or SAML. However, **SSO does not automatically guarantee all applications enforce the same authentication level**, especially for existing app sessions or apps with separate local logins.

### 8.1. Path of a login request

~~~mermaid
flowchart LR
    U[User] --> A[App / Relying Party]
    A --> I[IdP / Authorization Server]
    I --> P[Authentication & risk policy]
    P --> F[Enrolled authenticator]
    F --> V[Verifier checks evidence]
    V --> I
    I --> S[Issue auth result / session per protocol]
    S --> A
    A --> Z[Authorization at app / API]
~~~

When an application requires high assurance, it can pass authentication requirements in the protocol where supported and verify the actual result confirmed by the IdP. Never assume using SSO means MFA occurred at the moment of the operation.

### 8.2. AMR, ACR, and auth_time

In some OIDC deployments, tokens or claims from the IdP may include:

- **`amr` (Authentication Methods References):** information on authentication methods used, per issuer semantics.
- **`acr` (Authentication Context Class Reference):** authentication context class value per the IdP and RP contract.
- **`auth_time`:** timestamp of user authentication per protocol.

These claims **must not be treated as a universal dictionary with identical meanings across all IdPs**. APIs/apps must validate the token/trusted source, understand mapping policies, and ensure actual assurance meets business needs.

### 8.3. ID tokens, access tokens, and permissions

- An **ID token** in OIDC conveys user authentication event results to the appropriate client.
- An **Access token** is used by APIs to evaluate access requests by audience, scope/role, expiration, and policy.
- A **Session** is login/authorization state maintained by the IdP or app depending on architecture.

Never use an ID token as a blank check to call all APIs, never trust self-asserted client claims, and never conclude a user is authorized solely because they just completed MFA.

### 8.4. What does SCIM do with authentication factors?

**SCIM** supports provisioning identities/groups across compatible systems. It does not by default enroll passkeys, rotate TOTP seeds, revoke security keys, or terminate sessions across every application.

A Leaver may require **SCIM/connectors** to disable accounts in SaaS and **IdP/authenticator management** to remove credentials and block new logins; meanwhile target applications must handle existing sessions/tokens via their own mechanisms.

## 9. Enrolling Authentication Factors: Joiner

Enrolling an authentication factor is a sensitive operation: if an attacker can add their own authenticator to a victim's account, MFA no longer protects as intended.

### 9.1. Typical enrollment flow

1. **Identity proofing:** authoritative source confirms the new hire's identity and effective date.
2. **Initial authentication:** user passes a controlled bootstrap flow; restrict enrollment links and validity windows.
3. **Method selection:** per account type, risk level, device, and organizational policy.
4. **Bind credential:** authenticator/credential is bound to a stable identity ID in the IdP.
5. **Verify possession:** require user to complete an authentication challenge proving the authenticator works.
6. **Enroll backup:** provide valid backup mechanisms appropriate to risk and policy.
7. **Notify/audit:** record timestamp, method, credential ID metadata, and enrollment event.
8. **Verify at application:** test valid login and verify denial when missing factors or failing assurance level.

**Never place raw OTP seeds, private keys, or backup codes into logs or tickets.** If support tracing is needed, log only minimal metadata, never secrets.

### 9.2. Why is a backup authenticator needed?

Users can lose a phone or break a security key. Without a backup option, the organization may face risky account recovery procedures. Backups can be a second security key, a valid passkey on another device, or a strongly verified recovery process.

However, do not create an overly weak "backdoor": if someone can disable a strong passkey simply by answering an easily guessed question, the entire policy degrades to the weak level of recovery.

### 9.3. Example metadata for an enrolled factor

~~~json
{
  "identityId": "emp-204",
  "authenticatorId": "auth-7f42",
  "kind": "WEBAUTHN_CREDENTIAL",
  "registrationStatus": "ACTIVE",
  "registeredAt": "2026-11-23T09:00:00+07:00",
  "verified": true,
  "usageScope": "corporate-idp",
  "ownerTeam": "identity-security",
  "lastReviewRequired": false
}
~~~

This data is an **illustrative schema**, not output from an actual IdP; store sufficient public/metadata fields for protocol authentication and audit without arbitrarily exposing sensitive info or private keys.

## 10. Mover: Changing Factors and Authentication Levels When Roles Change

**Mover** events include transferring departments, replacing devices, changing phone numbers, gaining privileged functions, or changing authentication methods per policy.

### 10.1. Elevating to a privileged role

Engineer Nam previously only read logs. Upon receiving production administrative privileges, policy may require:

- Enrolling a phishing-resistant authentication method meeting the new requirement.
- Using a managed/compliant device meeting access conditions.
- Activating PAM/JIT privileges for an approved window.
- Step-up when performing sensitive operations.
- Checking actual roles/entitlements on cloud and APIs.

**Key point:** adding a strong security key does not self-grant admin rights. Conversely, granting an admin role without meeting authentication conditions should yield a state where using that privilege remains blocked per policy.

### 10.2. Changing phones or losing an authenticator

A user changing phones needs a defined flow:

1. Verify identity and authority to make the change based on risk.
2. Bind new authenticator and complete verification.
3. Determine whether the old authenticator remains under user control.
4. Revoke old authenticator when no longer trusted or needed.
5. Consider terminating sessions, refresh tokens, or updating recovery channels if risk exists.
6. Notify of the event and retain evidence; monitor anomalous actions immediately post-change.

Do not assume a **phone number change** itself proves the user still controls the identity. Number-change processes can be weak points for social engineering and SIM swapping.

### 10.3. Role changes should not retain temporary authentication bypasses past expiry

If a team was permitted an emergency bypass during incident response, once the project/shift ends the bypass must be revoked and status verified. Residual authentication exemptions can be just as dangerous as residual administrative privileges.

## 11. Leaver: Revoking Factors and Blocking Login Paths

When someone leaves, deleting one authenticator in the IdP may be insufficient if the account can still log in with a password, other tokens, or local accounts. Conversely, disabling the account alone without addressing independent sessions and credentials can also leave access paths open.

A Leaver workflow should include:

1. Verify authoritative event and effective timestamp.
2. Block new logins at the IdP per policy.
3. Revoke or disable identity-bound credentials/authenticators where appropriate, including passkey bindings, TOTP, security keys, passwords, and recovery factors.
4. Revoke refresh tokens, sessions, API keys, and app permissions in supporting systems.
5. Inspect local accounts and apps not using SSO.
6. Orchestrate SCIM/APIs to deprovision accounts and groups/roles in target applications.
7. Address cloud, VPN, device, and service-account access within revocation scope.
8. Reconcile status at each target, logging cases that could not be verified.

### 11.1. Does locking the IdP invalidate old sessions?

Not necessarily. Some apps keep separate session cookies or accept issued access tokens until expiry. Distinguish between:

- Blocking new authentication at the IdP.
- Blocking issuance of new tokens holding old permissions.
- Invalidating or waiting out expiry of old tokens/sessions per supported mechanisms.
- Verifying APIs/apps deny no-longer-valid actions.

For high privileges, organizations should have emergency blocking workflows or risk-mitigating controls within technical capabilities, rather than relying solely on session age.

### 11.2. Lost authenticator while the user has not left

That **is not a user Leaver event**. The account likely needs to stay active; revoke the lost authenticator, require re-enrollment via controlled recovery, and review sessions. Never delete an entire identity merely because a single device/key was lost.

## 12. Recovery: The Link That Can Undermine MFA

In practice, attacks more often target **re-enrolling factors** than breaking the cryptography of a strong method. For instance, an attacker calls the helpdesk impersonating an executive, demanding an "urgent MFA reset" to add their phone.

### 12.1. Recovery attack patterns

- **Helpdesk social engineering:** persuading support staff to bypass MFA without strong enough identity verification.
- **SIM swap/number takeover:** hijacking a phone number used for recovery codes.
- **Email account takeover:** compromising the mailbox used as a recovery channel.
- **Session hijacking:** using a hijacked session to enroll an extra authenticator.
- **Recovery code theft:** stealing backup codes from unprotected files or messages.
- **Administrator misuse:** helpdesk staff acting outside procedures without approval.

### 12.2. Designing a secure recovery workflow

- Enforce **re-proofing/verification** commensurate with identity sensitivity and role.
- Require independent checks and extra approvals for privileged accounts.
- Never allow an unverified phone call to nullify all strong factors.
- Send security notifications via trusted channels whenever authenticators are added/removed.
- Consider delays or restrictions on sensitive privileges post-recovery if risk demands.
- Log the event, handler, verification method, and correlation ID.
- Revoke lost authenticators and inspect related sessions/tokens.
- Provide support paths for users without smartphones or unable to use biometrics, without arbitrarily lowering security standards.

Recovery should be tested as a **sensitive authentication flow**, not an ancillary helpdesk task.

## 13. MFA and Authorization: RBAC/ABAC in Access Decisions

Authentication factors only help verify identity. Privilege levels and resource permissions must be determined separately.

### 13.1. RBAC: business roles

Suppose the IdP authenticates an employee with a strong passkey, yet the employee has role `invoice.viewer`. When submitting `invoice.approve`, the API must deny because the role does not allow approval.

**Strong MFA does not promote a user from viewer to approver.**

### 13.2. ABAC: attribute and context conditions

ABAC can combine:

| Component | Example | What to Check |
|---|---|---|
| User | `employmentStatus=active`, `department=finance` | Attributes from authoritative sources |
| Role | `payment-approver` | Actually granted role/entitlement |
| Authentication | Method, auth time, assurance level | Verified by IdP and sufficiently fresh |
| Device | Managed, compliant, posture | Trusted device signals, not self-asserted |
| Resource | Payment amount, limit, tenant | Real data and API policy |
| Action | `approve`, `export` | Checked on the exact invoked action |

An illustrative pseudo-policy:

~~~text
function authorizePaymentApproval(request):
    principal = verifyAuthenticatedPrincipal(request)
    resource = loadPaymentFromTrustedStore(request.paymentId)
    assurance = getVerifiedAuthenticationContext(principal.session)

    if principal.employmentStatus != ACTIVE:
        return DENY
    if not principal.hasRole("payment-approver"):
        return DENY
    if resource.department != principal.department:
        return DENY
    if resource.amount > principal.approvalLimit:
        return DENY
    if assurance.isTooOld or not assurance.meetsPolicy:
        return REQUIRE_STEP_UP
    if resource.createdBy == principal.userId and policy.prohibitsSelfApproval:
        return DENY

    return ALLOW
~~~

This is **pseudocode**, not production integration code. Fields such as role, authentication method, or department must be verified via trusted sources; never trust client-supplied headers or JSON claims.

### 13.3. Different resources have different factor requirements

A company may allow reading internal bulletins via SSO while requiring stronger MFA for bulk data exports. Clearly document **which policy applies to which app/action** and enforce it at the IdP/API rather than hiding UI buttons.

## 14. Service Accounts and Authentication Factors

Machine identities (*service accounts*, *service principals*, *workload identities*) usually have no human to type OTPs or touch biometrics. Thus, pipelines should not be designed to require an employee to tap MFA every hour for scheduled jobs to run. That fights automation and drives workarounds like sharing personal accounts or disabling MFA.

For workloads, choose suitable **machine authentication** mechanisms:

- Workload identity federation binding issuer, subject, audience, and trust policy to receive short-lived credentials.
- OAuth 2.0 Client Credentials where APIs and authorization servers support it, combined with approved client authentication.
- Certificates/mTLS to authenticate services or channels per design.
- Keys/secrets protected in a secrets manager when federation is not yet viable, with rotation and expiration.
- Least-privilege roles/permissions scoped by application, environment, and resource.

These mechanisms **should not be called human MFA** simply because they involve multiple cryptographic steps. Conversely, for **human administration of credentials/service identities**, operator MFA/step-up can still be required.

### 14.1. Workload Joiner–Mover–Leaver

- **Joiner:** register principal, owner, trust source, scopes, and credential lifecycle.
- **Mover:** change APIs, environment, owner, or permissions; review old access, rotate trust/credentials as needed.
- **Leaver:** revoke principal, secrets, certificates, roles, API grants, and trust bindings; verify at targets.

Never use an employee's personal account to run standing jobs. When an employee leaves, their personal permissions and authentication factors must be revoked, while valid workloads must have ownership and credentials handed over via a dedicated workflow.

## 15. Auditing Authentication Factors and MFA Events

### 15.1. Required evidence

Systems should be able to trace:

- Identity ID, subject type, status, and event source.
- Authenticator type and bound ID (not secret credentials).
- Enrollment, replacement, lock, removal timestamps, and approver if needed.
- Authentication method used, policy/assurance satisfied or denied.
- Timestamp, application, device context, and risk sufficient for investigation per policy.
- Failures, rejected pushes, recoveries, bypasses, and helpdesk actions.
- Revocation outcomes post-Mover/Leaver, evidence at IdP and target apps.
- Open exceptions, owner, remediation deadline, and readback outcomes.

Never log passwords, OTPs, TOTP seeds, private keys, recovery codes, or raw access tokens.

### 15.2. Example audit event when removing an authenticator

~~~json
{
  "eventId": "iam-auth-2026-0418",
  "identityId": "emp-204",
  "eventType": "AUTHENTICATOR_REVOKED",
  "authenticatorId": "auth-7f42",
  "authenticatorType": "WEBAUTHN_CREDENTIAL",
  "reason": "DEVICE_LOST",
  "initiatedBy": "verified-helpdesk-workflow",
  "verificationStatus": "CONFIRMED_UNBOUND",
  "sessionReviewStatus": "COMPLETED",
  "correlationId": "INC-3127"
}
~~~

This is illustrative mock data. `CONFIRMED_UNBOUND` should only be logged after evidence confirms the credential was disconnected from the identity in the authoritative system; existing sessions must be handled per separate policy.

### 15.3. Operational metrics

| Metric | Meaning | Misinterpretation to Avoid |
|---|---|---|
| Share of identities with compliant authenticators | Method coverage across risk tiers | Counting accounts with "any factor" as meeting all requirements |
| Share of logins using phishing-resistant MFA | Phishing risk reduction per policy | Mixing TOTP/SMS with WebAuthn without distinction |
| Share of enrollments verified successfully | Authenticator onboarding quality | Counting only "added" clicks |
| Time to handle lost authenticator | User support capability and risk containment | Fast recovery using a weak process |
| Rejected push counts and anomalous prompts | Detecting potential MFA fatigue | Concluding an attack with certainty from a single signal |
| Overdue bypasses/recoveries | Residual weaknesses needing remediation | Exceptions lacking owners/deadlines |
| Time to remove authenticators post-Leaver | IdP revocation quality | Equating authenticator removal with terminating all sessions |

## 16. Dangerous Misconceptions

**"Password + PIN is MFA."** No, if both belong to the knowledge group supplied to the system as independent secrets of the same type.

**"TOTP is phishing-resistant because the code changes every 30 seconds."** No. Attackers can relay unexpired codes to the real site.

**"Biometrics means the server stores fingerprint images."** Not necessarily. In many passkey/WebAuthn models, biometrics are used locally to unlock the credential; the server verifies cryptographic proof.

**"A passkey on any device carries identical assurance."** No. Syncability, key protection, user verification, device, and policy requirements can differ.

**"Successful MFA means permission to access all data."** No. Authorization per RBAC/ABAC, resource, and SoD must still be enforced.

**"SSO has MFA enabled so all apps and active sessions are safe."** No. Policy, session state, local logins, and app permissions must be checked.

**"Locking a user in the IdP immediately invalidates every access token."** Not by default; depends on token, protocol, lifetime, and revocation mechanisms of each system.

**"An employee lost their phone so disable MFA temporarily for convenience."** That invites account takeover. Use recovery with risk-commensurate verification.

**"Service accounts also need a human to type OTPs."** Workloads require separate machine authentication mechanisms, while workload administrators must adhere to appropriate MFA policies.

## 17. Self-Check Scenarios

### Scenario A: two passwords

An application prompts for an account password followed by a secondary password to download sensitive data. Developers advertise it as "two-layer MFA."

**Analysis:** These remain two knowledge proofs, not automatically two factors. Evaluate more independent authentication mechanisms and policy-driven data controls.

### Scenario B: TOTP phished on a spoofed page

An employee receives a lookalike login link, enters password and TOTP; the attacker immediately uses that code on the real website.

**Analysis:** TOTP can be phished in real time. Evaluate adopting phishing-resistant WebAuthn/FIDO2, session protection, and anomalous login detection.

### Scenario C: lost phone and calling the helpdesk

A caller claiming to be a department head asks to remove MFA to log into production, yet cannot pass the defined verification workflow.

**Analysis:** Never waive authentication based on title or urgency. Use the approved recovery workflow, independent verification, alerts, and auditing.

### Scenario D: administrator elevated in privilege

An engineer just completed MFA entering the portal, then tries to modify production IAM policies.

**Analysis:** A fresh step-up or stronger method may be required per policy. APIs still check roles, SoD, PAM/JIT durations, devices, and resource permissions.

### Scenario E: departed employee with active SaaS session

The IdP disabled the account, yet the user still has an open SaaS tab with a valid session cookie.

**Analysis:** Leaver handling must address target sessions and permissions per platform capabilities; IdP disable is necessary yet insufficient to claim all access has ended.

### Scenario F: headless job

A data sync job needs to run nightly; an engineer proposes using a personal account with SMS OTP and configuring a phone to auto-read codes.

**Analysis:** Use a workload identity or appropriate machine authentication mechanism rather than automating human MFA by sharing credentials. Define owner, least privilege, credential rotation, and JML revocation.

## 18. Authentication Factor Design Checklist

When deploying or reviewing authentication in IAM, answer in order:

1. **Subjects:** user, partner, or workload? Are methods suited to each type?
2. **Factors:** which groups do pieces of evidence belong to; are they independent or merely extra steps in the same group?
3. **Authenticators:** which software/hardware verifies evidence, who owns it, and who manages it?
4. **Phishing resistance:** is the method bound to RP/origin or relying on relayable OTPs?
5. **Assurance:** what assurance level does policy demand per resource and action?
6. **Enrollment:** have registrants passed identity proofing and proven control of the authenticator?
7. **Backup/recovery:** if a device is lost, is the recovery path weaker than the primary method?
8. **Mover:** does privilege elevation require stronger methods, step-up, PAM/JIT, and bypass review?
9. **Leaver:** have authenticators, credentials, and IdP/target-app sessions/tokens been revoked/controlled?
10. **IdP/SSO:** do applications read and validate authentication context strictly per the issuer contract?
11. **SCIM:** is user/group provisioning distinguished from authenticator management?
12. **Authorization:** are RBAC/ABAC/SoD and resource-level permissions still enforced independently?
13. **Service accounts:** do jobs have dedicated machine identities without abusing personal account MFA?
14. **Audit:** is there evidence of enrollment, changes, revocation, recovery, and step-up decisions?
15. **Exceptions:** do accounts not yet supporting target methods have mitigation plans, owners, and approval deadlines?
16. **Readback:** was actual status verified post-Joiner/Mover/Leaver, rather than merely trusting command responses?

---

**Remember:** An authentication factor is a **category of authentication evidence**, not the count of login steps. MFA is valuable when combining appropriate factors, yet phishing resistance and assurance vary by authenticator/protocol. In the IAM lifecycle, you must fully manage **enrollment, usage, step-up, replacement, recovery, and revocation** of factors, connecting with IdP/SSO without conflating them with SCIM provisioning or RBAC/ABAC permissions. Only by verifying authenticator status, sessions, and permissions across related systems does an organization reduce account takeover risk and **residual access**.
