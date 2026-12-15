# Security Keys in MFA and IAM Identity Lifecycle

## 1. What is a security key?

A **security key** is typically a portable hardware authentication device supporting protocols such as **FIDO2/WebAuthn** and, in some legacy systems, **FIDO U2F**. The device can connect to a computer or phone via USB, NFC, or manufacturer-supported transports. Instead of asking users to type an OTP code that can be phished, a security key uses an **asymmetric cryptographic key pair** to prove control of a credential registered to a service.

For example, an employee opens the corporate login portal, enters their account name, and is prompted to authenticate with a security key. The browser interacts with the security key; the user touches the device and, if required by policy, enters a PIN or performs biometric verification on the authenticator. The security key signs a challenge issued by the service; the server verifies the signature using the **stored public key**. The private key never needs to be sent to the server.

This topic belongs to the **MFA** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**: learning **Joiner–Mover–Leaver (JML)** identity lifecycle management from proofing, account creation, and provisioning to review and revocation; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access. In this lifecycle, a security key is an **authenticator** that must be enrolled, managed, recovered, and removed at the right time—not a role or business permission.

### Distinguishing components

| Component | Role | Examples |
|---|---|---|
| **Identity** | The identity being managed | Employee ID verified by HRIS |
| **Account** | Login record at IdP/application | Employee account in IdP |
| **Authenticator** | Tool proving control at login | FIDO2 security key, passkey |
| **Credential** | Cryptographic material/identifier bound to RP | Registered public key and credential ID |
| **Authorization** | Decision on what is permitted post-authN | Finance-Reader, approval rights |
| **Session** | Granted login state | Session cookie or token issued post-authN |

**A security key proves permission to use a credential, not automatically the legal identity or access permissions of whoever holds it.** Identity proofing, authorization, and session control remain separate steps.

## 2. Why are security keys more useful than many traditional MFA methods?

Passwords, OTP codes, and push notifications can be tricked onto fake pages or attacked in various ways. With **WebAuthn**, credentials are cryptographically bound to the **Relying Party (RP)**, and the browser/authenticator participate in origin context checks. A fake page cannot simply receive a six-digit code and replay it to the real site to complete WebAuthn the way it can with OTPs.

| Mechanism | Typical user action | Phishing resistance and limits |
|---|---|---|
| **Password** | Type secret | Can be stolen and reused on fake sites |
| **SMS/TOTP OTP** | Copy one-time code | Codes can be proxied or handed to phishers by the user |
| **Simple push approval** | Tap approve | Can be tricked into approving or hit by MFA fatigue if weakly designed |
| **FIDO2 security key** | Touch key, PIN/biometric when required | Phishing-resistant via RP/origin binding; still must protect sessions and devices |
| **Synced passkey** | Confirm via device or credential manager | Can use phishing-resistant WebAuthn, though key storage/sync traits differ from hardware-bound keys |

WebAuthn's **phishing-resistant** property is a core strength, yet its scope must be accurately understood: if an attacker already holds a **session cookie**, has compromised the endpoint, or tricks the user into performing an **authorized transaction**, possessing a security key alone cannot prevent all damage. Session monitoring, endpoint defense, RBAC/ABAC, and app policies must work together.

## 3. Components in FIDO2/WebAuthn architecture

FIDO2 includes components and protocols that should be distinguished:

- **WebAuthn:** Web API/interface and public-key authentication model between the browser or client and the **Relying Party (RP)**.
- **CTAP (Client to Authenticator Protocol):** Protocol for clients to talk to external authenticators such as USB/NFC security keys; FIDO2 typically pairs with **CTAP2**.
- **Authenticator:** Device/software capable of generating and using key pairs. There are **roaming authenticators** (external security keys) and **platform authenticators** built into computers/phones.
- **RP:** Service authenticating and holding needed registration data (credential ID, public key, policy).
- **IdP:** In enterprises, typically the RP for centralized login; business apps use SSO to consume login results.

~~~mermaid
flowchart LR
    U[User] --> B[Browser / WebAuthn client]
    B <-->|CTAP2 when applicable| K[Security key / authenticator]
    B <-->|WebAuthn ceremony| I[IdP or RP application]
    I --> V[Public key & credential state store]
    I --> S[SSO / federation]
    S --> A[Enterprise applications]
    A --> P[RBAC / ABAC & access conditions]
~~~

The diagram depicts a common architecture without forcing every enterprise to use one IdP. An application may implement WebAuthn directly. **SCIM** primarily handles user/group provisioning and does not enroll FIDO2 keys itself; key enrollment/removal generally occurs via **RP/IdP** APIs or workflows.

### RP ID and origin

The **RP ID** is typically a valid domain of the service. The browser validates the relationship between the active origin and the RP ID; the server must also verify the **allowed origin** in the response. Credentials are bound to the RP ID, so a phishing site on another domain cannot arbitrarily use credentials registered for the real domain.

Implementations must never merely "see a valid signature" and allow login. They must verify **challenge, origin, RP ID hash, signature, credential ID, user verification/presence, credential state**, and related protocol conditions.

## 4. What is stored inside a security key?

During WebAuthn registration, the authenticator creates or manages a **key pair** bound to the RP. In typical key-bound models, **the private key is protected by the authenticator** and **the public key is stored by the RP** for verification. The credential ID helps the RP locate the matching record; internal authenticator storage details depend on the product and credential type.

### Data on each side

| Storage location | Example data | Principle |
|---|---|---|
| **Security key** | Private key material and protection mechanisms, PIN/biometric state if supported | Never export private keys for routine login |
| **IdP/RP** | Credential ID, public key, RP ID, bound principal, status, policy | Public keys are not passwords; metadata still needs protection |
| **Browser/client** | Challenge, ceremony data, origin info | Never replaces server validation |
| **IAM/IGA** | Enrollment status, approval source, owner, ticket, lifecycle milestones | Never store private keys in business tables |
| **Audit system** | Event ID, method, timestamp, outcome, alerts | Never log secrets or raw biometric data |

With physical security keys, many credential types are designed to be **bound to the authenticator** so private keys cannot be extracted through standard interfaces. However, one must not assert every product, firmware, or passkey shares identical properties. **Synced passkeys** may back up/sync keys across a credential-management ecosystem; they are not identical to credentials forced onto a single physical security key.

### Credential ID, user handle, and private key

Three distinct concepts:

- **Credential ID:** Opaque identifier for the RP to look up the public key and credential record.
- **User handle:** RP-side account identifier used in WebAuthn flows, especially with discoverable credentials.
- **Private key:** Cryptographic secret used by the authenticator to sign challenges; should never be provided to the RP.

Neither credential ID nor user handle is a secret substituting for a **valid signature**; knowing an ID alone is insufficient to authenticate.

## 5. Registration/enrollment workflow

Security key enrollment must occur **after the system has grounds to bind the key to the right principal**. For existing accounts, the RP should require a sufficiently strong session or **step-up** before allowing a new authenticator to be added. For Joiners, the enrollment flow must control invitations, proofing, and the recipient.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / WebAuthn client
    participant K as FIDO2 security key
    participant I as RP / IdP
    U->>I: Enroll authenticator
    I->>I: Verify identity, session, permission to add key
    I-->>B: Registration options + challenge + RP
    B->>K: Create credential for RP
    K->>U: User presence / verification per policy
    U-->>K: Touch / enter PIN or biometric as needed
    K-->>B: Attestation object + public key data
    B->>I: Registration response
    I->>I: Verify challenge, origin, RP ID, and requirements
    I->>I: Bind credential ID/public key to identity
    I-->>U: Confirm enrolled and advise backup
~~~

### Key steps

1. **Identify the principal:** The account and personnel engagement must be accurately linked, not based solely on a self-declared name or email.
2. **Authenticate permission to add key:** If an account already exists, require current authentication per risk policy; never let someone holding only an insufficiently assured email link add a security key to a privileged account.
3. **Server generates unpredictable challenge:** Must be fresh, bound to the enrollment session, and reasonably time-limited.
4. **Authenticator creates credential:** Key is generated or managed per device traits and WebAuthn parameters.
5. **User presence / user verification:** Depending on policy, the user touches the key and completes PIN/biometric verification at the authenticator.
6. **Server verifies response:** Never trust a client "success" flag; verify structure, attestation signature if required, origin/RP/challenge, and needed policies.
7. **Persist binding:** Credential ID, public key, and needed metadata are bound to the right identity, RP, and status.
8. **Write audit:** Key addition event, timestamp, session, approval, and notification to account owner; never store PINs/private keys.
9. **Recommend backup:** Users should have an approved recovery option, typically a second security key or sufficiently strong backup method per policy.

**Do not treat "key enrolled" as concluding the employee has all app permissions.** MFA enrollment, account provisioning, authorization, and account activation are separate states.

## 6. Authentication assertion workflow

When the user logs in again, the RP generates a **fresh challenge**. The authenticator signs data specified by WebAuthn; the RP verifies the signature and conditions. Neither a shared password nor a replayable OTP is transmitted for the RP to verify.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / WebAuthn client
    participant K as Security key
    participant I as RP / IdP
    U->>I: Request login
    I-->>B: Challenge + RP ID + policy
    B->>K: Request assertion
    K->>U: Touch / PIN / biometric if required
    U-->>K: Confirm operation
    K-->>B: Authenticator data + signature
    B->>I: Assertion response
    I->>I: Verify credential, signature, origin, RP ID
    I->>I: Check challenge, UP/UV, and status
    I-->>U: Create session if policy satisfied
~~~

### Server-side checks that must never be skipped

- **Challenge:** Matches the exact challenge just issued for this flow, unexpired and not improperly consumed.
- **Origin:** Matches allowed browser/RP origin; never trust unverified client-claimed values.
- **RP ID hash:** Matches expected RP ID.
- **Credential ID/public key:** Belongs to an eligible account/engagement and the credential remains active.
- **Signature:** Valid over signed data using the registered public key.
- **User Presence (UP):** Requires user interaction signal when policy demands.
- **User Verification (UV):** Requires and verifies the UV flag when policy demands PIN/biometric verification or equivalent.
- **Counter/metadata when present:** Handle risk signals per authenticator traits; never assume all keys maintain strictly incrementing sign counters.

A **valid signature** proves control of the credential at assertion time, **not automatically that the account remains an active employee or has permission to open confidential documents**. Session issuance must continue checking lifecycle state, risk policy, and related conditions.

## 7. Touch, PIN, and biometrics: single factor or multi-factor?

Security keys are not always used in the same mode. Distinguish:

| Mechanism | What does it prove? | Enough to call MFA? |
|---|---|---|
| **User presence (UP): touch key** | Interaction with the authenticator at operation time | **Does not automatically prove two factors**; touching is not an independent factor |
| **Key + PIN verified at authenticator** | Key possession and PIN knowledge per implemented mechanism | Can satisfy MFA per applicable standards/policies |
| **Key + biometric at authenticator** | Key possession and biometric trait verification on device | Can be a multi-factor authenticator if meeting requirements |
| **Key as second factor after password** | Key possession + user's password | Can be MFA when both factors are properly verified |
| **Synced passkey with local user verification** | Public-key proof and UV method | Assurance level depends on key traits, storage, and applicable standard |

**A security key PIN is not a website password.** Normally, the PIN is entered via client UI for the authenticator to verify or use in the supported mechanism; the PIN is not sent to the RP as a conventional web credential.

**A fingerprint used to unlock** likewise does not mean a fingerprint image is sent to the website. In WebAuthn, the RP typically receives the **UV verification result** and signature, without needing raw biometric data.

### Assurance level classification

When assessing against **NIST SP 800-63B**, check the standard version and **all AAL requirements**, phishing resistance, key protection, UV mechanisms, channels, and operational policies. A security key marketed as "FIDO2 certified" does not automatically qualify every deployment for a specific **AAL** level; the outcome depends on configuration and authentication context.

## 8. Physical security keys, passkeys, and platform authenticators

Terms are often used interchangeably:

- **Physical security key:** External authentication device, typically carried, usable across multiple machines; many support USB/NFC.
- **Platform authenticator:** Authenticator built into a laptop/phone, which may use TPM/secure element and on-device user verification.
- **Passkey:** Term commonly used for FIDO/WebAuthn credentials supporting passwordless experiences; can be **device-bound** or **synced** depending on key management.
- **Discoverable credential:** Credential that the authenticator can locate for the RP without the RP specifying a credential ID beforehand; supports account-picker / username-less login flows.
- **Non-discoverable credential:** Flow where the RP may need to supply the appropriate credential ID; suitable for some second-factor deployments.

| Criterion | Physical security key | Platform authenticator | Synced passkey |
|---|---|---|---|
| Typical location | External device | User device | Multi-device credential ecosystem |
| Portability across machines | Possible via supported transports | Depends on mechanism and device | Usually convenient via supported sync |
| Specific hardware dependency | Common for key-bound credentials | Platform-dependent | Not necessarily bound to a single piece of hardware |
| WebAuthn phishing resistance | Yes when properly implemented | Yes when properly implemented | Yes when properly implemented |
| Enterprise management | Issue, revoke, keep backup keys | Device/OS/IdP management | Requires policy on sync provider and recovery |

**Not every security key yields the same passwordless experience.** Some keys support discoverable credentials and PIN/biometric user verification; some integrations only use them as a second factor after a password.

## 9. Attestation: is verifying key model required?

During registration, **attestation** can help the RP identify the authenticator type/model or credential provenance through appropriate cryptographic data. However, **attestation is not necessarily mandatory for every application**, and verifying a device model does not prove the user underwent identity proofing or cannot have sessions hijacked.

### Design decisions

- **WebAuthn success only:** General apps can allow compliant authenticators without demanding enterprise attestation.
- **Approved device policy:** Some organizations mandate approved model lists, non-exportable keys, and specific protection traits; actual attestation support must be verified.
- **Enterprise attestation:** Can reveal authenticator-identifying info with potential privacy implications, thus requiring approval, scoping, and valid justification.
- **AAGUID/metadata:** Useful for identifying authenticator families or compatibility policies, yet an unverified metadata field must never serve as sole security evidence.

Never conclude **"attestation accepted = user identity verified."** Attestation relates to authenticator information; identity proofing verifies the human and their relationship to the claimed identity.

## 10. Designing a security key enrollment policy

An organization should clearly define **who may enroll, when they enroll, how many keys are required, backup options, and permission prerequisites**.

| Item | Design question |
|---|---|
| **Initial eligibility** | Has the Joiner been properly identity-proofed with a valid IdP account? |
| **Enrollment channel** | Do users enter the official portal or use time-limited invitations? |
| **Adding a second key** | Is authenticating with an existing authenticator or step-up required? |
| **PIN/UV** | Does each privilege tier require UP or UV? Do devices support it? |
| **Supported devices** | Which USB/NFC/platform keys are accepted; is attestation enforced? |
| **Backup key** | Who holds it, how is it enrolled and periodically tested? |
| **Lost key** | How is loss reported, credential revoked at RP, and a replacement issued? |
| **MFA coverage** | Do admin, helpdesk, and regular users have distinct policies? |
| **Audit/notification** | Are users notified whenever keys are added or removed? |
| **External identity** | At which IdP do contractors/partners enroll, and how are they handled at termination? |

### Illustrative policy sample (pseudocode)

~~~text
allowAuthenticatorRegistration(request):
    require identity.lifecycleState == ACTIVE_OR_APPROVED_JOINER
    require request.origin in APPROVED_ENROLLMENT_ORIGINS
    require identity.proofingSatisfies(enrollmentRiskPolicy)
    require session.isAuthenticatedAtRequiredStrength
    require authenticator.supportsRequiredUserVerification
    require enrollmentApprovalIfPrivileged(identity)
    recordRegistrationAuditEvent()

allowPrivilegedAccess(request):
    require identity.lifecycleState == ACTIVE
    require request.session.phishingResistantAuthentication == true
    require request.session.userVerificationSatisfied == true
    require request.authorization.isAllowedByRBACandABAC
    require request.riskWithinPolicy
~~~

This is **illustrative pseudocode**, not a standard expression of WebAuthn or any specific product. **Client-asserted attributes are insufficient to prove** a phishing-resistant security key was used; the RP/IdP must properly verify the ceremony and session info before supplying trusted signals.

### Principle of least privilege

Having a security key only raises authentication assurance. It **does not let a user self-assign Admin roles** or bypass SoD approvals. In an RBAC/ABAC system, MFA can be a **mandatory condition** to exercise already-granted permissions, never a source generating business permissions.

## 11. Recovery: lost, broken, or forgotten security key

**Recovery** is frequently the weakest link in strong authentication systems. If an attacker can self-enroll a new key using weak secret questions, phishing-resistant authentication at login no longer protects the full account lifecycle.

### Recommended workflow when a key is lost

1. **Intake request:** Via published helpdesk, portal, or support workflows; never blindly trust unexpected emails.
2. **Verify principal:** Use a backup method or risk-based re-proofing; sensitive accounts require heightened controls.
3. **Identify exact credential:** Look up credential ID and enrollment history; avoid accidentally deleting a valid backup key.
4. **Disable at RP/IdP:** Remove or disable the lost credential so assertions from that key are no longer accepted.
5. **Review existing sessions:** Assess revoking or stepping up active sessions/tokens per incident policy.
6. **Enroll replacement key:** Through a trusted enrollment flow, bound to the right identity and notifying the account owner.
7. **Reconcile and save evidence:** Verify the old key is no longer active, the new key works, and exceptions are closed.

**Removing a credential from IdP/RP does not erase the physical private key inside the lost device.** However, once the RP no longer accepts the matching public key/credential ID, the lost key can no longer authenticate to that RP via the revoked credential. If the device was registered with **multiple RPs**, **every relevant RP** in scope must be handled, without assuming deletion at the IdP invalidates credentials registered directly at other apps.

### Backup key

Consider one or more **pre-enrolled backup keys**, particularly for critical accounts. Store them separately, manage owners, and test per policy; never mark "backup available" when the backup key sits on the exact same keyring facing the exact same loss risk as the primary key.

### When PIN is forgotten

Some keys enforce PIN attempt limits and manufacturer-defined resets. Resetting may **erase stored credentials** and require re-enrollment; never instruct users to keep guessing PINs or rely on a reset as a way to recover old private keys. Procedures must follow device documentation and organizational policy.

## 12. Security keys in Joiner–Mover–Leaver

### Joiner: enrolling keys for the right person at the right time

When HRIS emits a Joiner event, IAM/IGA verifies the engagement and orchestrates account creation. Users may receive a security key from IT and then enroll at the IdP using an approved proofing/enrollment workflow. If the new hire cannot yet access corporate email, a **trusted initial invitation channel** is needed rather than sending an uncontrolled link to an unverified address.

Milestones to distinguish:

1. **Account created** in IdP.
2. **User identity proofed** as required.
3. **Security key handed over/enrolled** and bound to the account.
4. **Authentication policy satisfied** for application scope.
5. **App permissions granted and verified** via SCIM/API/connectors per RBAC/ABAC.
6. **Active status** reached at the exact effective time.

Never report "employee has all permissions" merely because a key was enrolled.

### Mover: raising authentication requirements on role change

An employee transferring from a standard role to systems administration may need to use a **security key with UV** or phishing-resistant authentication policy before accessing high privileges. IAM must verify **whether a valid authenticator is already enrolled**, whether session policies are satisfied, and whether new permissions were approved.

However, **Mover is not just adding MFA**. Obsolete permissions must still be revoked; using a strong security key does not legitimize stale CRM, VPN, cloud, or privileged group rights.

### Leaver: revoking permissions and credentials within scope

When an engagement ends, the system must **disable login, revoke sessions/tokens, app permissions, groups, and credentials** per policy. For security keys:

- Remove/disable WebAuthn credentials bound to the corresponding account and RP.
- Recover company-issued physical keys, update asset inventory, and handle handover.
- Verify the IdP account cannot log in; inspect apps with direct WebAuthn registrations outside the IdP.
- Handle SSO-independent access paths such as API keys, local accounts, SSH keys, VPNs, certificates, and old sessions.
- If the person owned service accounts/bots, transfer ownership and review secrets; never blindly delete valid workloads.

**Removing a security key from the IdP does not automatically revoke previously issued sessions or tokens.** Leaver cannot be declared complete if residual access remains at target applications.

### Rejoiner

A returning former employee may reuse an identity record to preserve history, yet requires a **newly verified engagement**, recovery or enrollment of security keys under current workflows, and recalculated permissions. Never auto-reopen old credentials or old roles simply because the same person is returning.

## 13. IdP, SSO, SCIM, and apps using WebAuthn directly

### IdP as centralized key management point

In many enterprise systems, users enroll security keys **at the IdP**. The IdP verifies WebAuthn and issues sessions/federation assertions to apps using **SSO** (SAML/OIDC). Applications consume authentication signals under trust contracts without needing to store user public keys themselves.

~~~mermaid
flowchart TD
    HR[HRIS / Joiner-Mover-Leaver] --> IAM[IAM / IGA]
    IAM --> IDP[IdP / WebAuthn RP]
    USER[User's security key] --> IDP
    IDP --> SSO[SSO / SAML-OIDC federation]
    SSO --> SAAS[SaaS Applications]
    IAM --> API[SCIM / provisioning connector]
    API --> SAAS
    IAM --> AUDIT[Audit / access review]
    IDP --> AUDIT
    SAAS --> AUDIT
~~~

**SCIM** does not enroll or disable security keys via a universal default schema. SCIM typically manages users/groups; credential lifecycle lives at the **IdP/RP or specific APIs**. Thus, during Leaver, a SCIM connector can deactivate a SaaS user, yet one must still check whether the SaaS app holds **independent WebAuthn credentials and login sessions**.

### Applications enrolling WebAuthn directly

If, besides the IdP, another app lets users enroll security keys directly, **a separate credential exists for that app's RP**. Removing the key in the IdP **does not automatically remove** the credential in the app. IAM must inventory which RPs hold credentials, who owns them, revocation mechanisms, and readback evidence.

### Do not infer authentication strength from labels

An application seeing only that a user logged in via SSO **does not automatically know** whether WebAuthn with UV occurred in that session unless the IdP supplies trusted data and the app verifies that signal. Access conditions must use well-founded assertions/claims per policy and federation capabilities, never self-asserted browser labels like **mfa=true**.

## 14. Implementation flaws and remaining threats

| Flaw or risk | Consequence | Control |
|---|---|---|
| Not verifying **challenge** | Allows assertion replay | Fresh, session-bound challenge with proper consumption check |
| Not verifying **origin/RP ID** | Loses part of phishing context protection | Verify exact origin, rpIdHash, and RP ID |
| Ignoring **UV** flag when policy requires | Touching/possessing key alone grants access | Require and verify UV at RP |
| Accepting credential not belonging to account | Misbound identity | Verified credential ID -> account mapping |
| Letting keys be added via weak email only | Attacker enrolls their own key | Step-up/proofing and strong recovery workflow |
| Not revoking lost keys | Lost key remains usable | Disable credential at RP and review sessions |
| Deleting key only at IdP | Misses direct WebAuthn credentials at SaaS | Multi-RP inventory and scoped deprovisioning |
| Hijacked session | Attacker uses post-authN cookie/token | Endpoint, session, device risk, token lifecycle protections |
| Wrong business permissions | Strong key still performs unauthorized actions | RBAC/ABAC, SoD, access reviews |
| Compromised device | Malware acts within authenticated session | EDR/MDM, isolation, sensitive transaction design |
| Fake/non-compliant authenticator | Different key and storage properties | Attestation/metadata when needed and allowed |
| Weak backup workflow | Losing two keys causes lockout or insecure fallback | Controlled, audited backup and recovery |

### Security keys are not a "shield for every operation"

Phishing-resistant authentication stops many credential-harvesting attacks at login pages. Yet if an application fails to check **access permissions**, if a departed employee retains a **valid session**, or if an attacker compromises a **logged-in machine**, a security key does not replace other security controls.

For sensitive tasks, **step-up**, transaction approval, contextual auditing, session timeouts, user confirmation, and risk detection may be needed.

## 15. Logging, auditing, and privacy protection

### Events to capture

- New authenticator enrollment, authenticator removal, MFA policy changes.
- Timestamp and source of enrollment request; step-up/proofing checks per policy.
- Identity ID and involved RP, properly protected credential reference.
- WebAuthn ceremony outcome, accepted method type, and UP/UV conditions when reliably captured.
- Recovery requests, lost keys, re-issuance, approvals, exceptions, and operators.
- Leaver operations: account disablement, credential revocation, session revocation, readback results.
- Risk signals: repeated failures, anomalous key enrollments, unexpected security changes.

**Never log PINs, private keys, raw biometric data, recovery codes, or session secrets.** Certain model/attestation metadata and hardware identifiers may also carry privacy implications; store only what is needed and protect per policy.

### Measuring effectiveness

| Metric | Meaning |
|---|---|
| **Phishing-resistant MFA coverage** | Percentage of in-scope identities/apps capable of and actually requiring phishing-resistant authN |
| **Backup authenticator coverage** | Percentage of users with approved backup options |
| **Recovery success & abuse incidents** | Recovery effectiveness and count of suspected recovery-abuse cases |
| **Unregistered/lost-key incidents** | Count of lost-key cases not yet thoroughly resolved |
| **Time to revoke after Leaver** | From effectiveAt until credentials and sessions are verified blocked |
| **Privileged access compliance** | Whether high-privilege sessions satisfy UV/phishing-resistant policy |
| **Legacy/fallback exceptions** | Accounts still using weaker mechanisms and exception deadlines |
| **Direct-RP coverage** | Apps holding WebAuthn credentials outside the IdP brought under inventory |

Never equate **"issued a security key to the employee"** with **"credential enrolled and all apps appropriately protected."**

## 16. Sample security key management record

Example internal record at IdP/IAM—**not a standard WebAuthn or SCIM schema**, and **contains no private key**:

~~~json
{
  "identityId": "person-2046",
  "accountId": "idp-user-2046",
  "lifecycleState": "ACTIVE",
  "credentials": [
    {
      "credentialRef": "cred-ref-a10",
      "rpId": "login.example.org",
      "authenticatorClass": "ROAMING_SECURITY_KEY",
      "registeredAt": "2026-11-23T09:10:00+07:00",
      "userVerificationPolicy": "REQUIRED",
      "status": "ACTIVE",
      "ownerType": "EMPLOYEE"
    },
    {
      "credentialRef": "cred-ref-b22",
      "rpId": "login.example.org",
      "authenticatorClass": "BACKUP_SECURITY_KEY",
      "registeredAt": "2026-11-23T09:15:00+07:00",
      "userVerificationPolicy": "REQUIRED",
      "status": "ACTIVE",
      "ownerType": "EMPLOYEE"
    }
  ],
  "lastCredentialReviewAt": "2026-11-23T09:20:00+07:00"
}
~~~

In practice, the RP holds public key / credential ID data and info needed for verification. IAM systems may only need **references** and statuses. Fields like `ownerType`, `authenticatorClass`, and `lastCredentialReviewAt` are shown for governance illustration and should not be treated as mandatory WebAuthn attributes.

**Never use a serial number or physical key name as sole authentication evidence.** Only properly enrolled and verified WebAuthn credentials can support authentication.

## 17. End-to-end scenario: Joiner -> Mover -> Leaver

Suppose employee **Lan** joins Finance, later moves into an administrative position, and eventually leaves the company.

**Joiner — receiving keys:** HRIS creates a joiner event; IAM identifies the identity and account eligibility. IT issues security keys via asset management. Lan enters the official IdP portal to enroll two credentials: a daily-use key and a backup key stored per policy. The IdP verifies WebAuthn registration, binds public keys to the right account, and logs audits. No Finance permissions arise merely from possessing security keys.

**Starting work — SSO login:** Lan uses her security key to log into the IdP. The browser and RP verify WebAuthn; apps receive appropriate federation assertions. IAM has provisioned Finance permissions under RBAC/ABAC via SCIM/API and checked target status, so Lan can view only in-scope reports.

**Mover — receiving admin role:** Lan is nominated for an admin group. Policy requires phishing-resistant authentication with UV, SoD checks, and permission approval. Lan satisfies authentication with her security key, yet if the admin role is not yet approved, she still **has no admin permissions**. Upon role transfer, obsolete Finance permissions must be revoked; using a strong key does not replace that action.

**Lost key — recovery:** Lan loses her primary key. The system verifies the request using her backup method and valid workflow, revokes the lost key's credential at the IdP, assesses existing sessions, and enrolls a new key. The valid backup key stays active; apps with standalone WebAuthn are checked if applicable.

**Leaver — closing access:** HRIS emits an effective termination event. IAM disables the IdP account, revokes WebAuthn credentials, sessions/tokens, groups/permissions, and independent access paths. IT reclaims company keys and updates asset inventory. SaaS systems with separate credentials must be handled individually and read back; close the workflow only when no out-of-policy access paths remain in scope.

**Rehire — new engagement:** If Lan returns later, IAM re-verifies eligibility under Joiner, enrolls or recovers valid authenticators per current policy, and grants **new permissions**. Never auto-enable old accounts and old roles merely because Lan still holds a security key.

## 18. Checklist for implementing security keys in IAM Lifecycle

1. **Sound concepts:** Are security keys managed as authenticators rather than confused with accounts, permissions, or identity proofing evidence?
2. **Architecture:** Is it clear which RP/IdP owns credentials, which apps use SSO, and which enroll WebAuthn directly?
3. **Protocol compliance:** Does the server verify challenge, origin, RP ID hash, credential, signature, UP/UV, and account state per policy?
4. **Phishing resistance:** Are permissions requiring phishing resistance prevented from unconditionally downgrading to easily abused OTP/password recovery?
5. **Enrollment:** Are Joiners properly identity-proofed with secure invitations, and do key additions require risk-based step-up/approval?
6. **MFA semantics:** Are touch (UP) and PIN/biometric (UV) distinguished without calling every single-factor mode MFA?
7. **Authenticator types:** Are hardware-bound security keys, platform authenticators, device-bound passkeys, and synced passkeys distinguished?
8. **Device support:** Are USB/NFC, browsers, used devices, and policy requirements compatible?
9. **Backup:** Do users and admins have backup options that do not lower assurance, with backup keys inventoried and stored safely?
10. **Recovery:** Do lost/broken keys have verification, credential revocation, re-issuance, and user alerting workflows?
11. **JML:** Does Mover re-evaluate auth conditions and revoke old permissions; does Leaver lock accounts, credentials, sessions/tokens, and target permissions?
12. **Target applications:** Is SCIM provisioning kept distinct from enrolling or revoking WebAuthn credentials across every RP?
13. **Remaining security:** Are sessions, endpoints, RBAC/ABAC, and privileged operations protected beyond MFA?
14. **Audit/privacy:** Is logging sufficient for tracing without containing private keys, PINs, biometrics, or secrets?
15. **Reconciliation:** Is the workflow closed only once credential state and actual permissions in exact target systems are verified?

### Key takeaway

**FIDO2/WebAuthn security keys use public-key cryptography and RP/origin binding to support phishing-resistant authentication.** Touch, PIN, biometrics, synced passkeys, and physical security keys have distinct semantics; achieving MFA/AAL depends on configuration and policy. In **IAM Identity Lifecycle**, keys must be enrolled to the right identity at Joiner, strong-auth requirements evaluated at Mover, and **credentials, sessions/tokens, permissions, and independent access paths** revoked at Leaver. **Never treat a strong security key as a substitute for identity proofing, authorization, session management, or reconciling residual access.**
