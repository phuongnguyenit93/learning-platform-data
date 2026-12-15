# MFA Method Enrollment in Identity Enrollment

**Multi-Factor Authentication (MFA) enrollment** is the process of binding one or more **authenticators** to an established identity so the Identity Provider (IdP) can require the user to prove control over them when signing in or performing sensitive operations. This workflow is just as critical as MFA verification at sign-in: an attacker does not need to break a password or security key if they can **enroll their own MFA method** onto a victim's account.

This lesson belongs to the **Identity enrollment** chapter in module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, governing identity lifecycles across **Joiner–Mover–Leaver (JML)**: identity verification, account creation, access provisioning, periodic review, and revocation upon role changes or offboarding. MFA enrollment directly connects to **identity proofing**, IdP/SSO, SCIM provisioning, RBAC/ABAC permissions, service identities, audit evidence, and reducing **residual access**.

**Opening scenario:** Hạnh is hired into the Finance department. After HR confirms her record and IAM creates her account, Hạnh enrolls a corporate passkey or security key per policy. If an outsider merely learns Hạnh's email and password, they must not be allowed to use that info to attach a new phone number or OTP app to her account. Enrollment requires sufficiently strong authentication/verification, binding to the right person's session, and audit logging.

## 1. How does MFA enrollment differ from MFA authentication?

| Activity | Question | Input | Output |
| --- | --- | --- | --- |
| **Identity proofing** | Is this genuinely the person tied to the declared record? | Identity evidence, HR record, or authoritative source. | Identity established with an assurance level and audit trail. |
| **Account provisioning** | Which accounts must be created/activated, on what date, with which roles? | JML events, approvals, IAM metadata. | Identities in the IdP and target applications. |
| **MFA enrollment** | Which authenticators may be bound to this identity, and how? | Trusted enrollment session, policy, proof of authenticator possession. | Authenticator record bound to account and managed state. |
| **MFA authentication** | At access time, does the principal prove control of a registered authenticator? | Challenge or credentials from the current session. | Success/failure per method and assurance conditions. |
| **Authorization** | What is this principal permitted to do on specific resources? | Roles, attributes, action, resource, context. | Allow/deny decision, even after successful MFA. |

Enrolling MFA **does not mean future authentications are already satisfied**. A user may enroll a method today, yet tomorrow's sign-in session must still satisfy active policies. Conversely, an existing SSO session does not automatically permit enrolling a new method if changing authenticators requires higher assurance than the current session holds.

**Foundational principle:** the protection of **enrollment, reset, and recovery** workflows must never be weaker than the assurance of the strong MFA methods deployed.

## 2. Understanding authentication factors and authenticator types

Three fundamental authentication factor categories:

- **Something you know:** password, PIN, or memorized secret.
- **Something you have (possess/control):** physical security key, device holding a dedicated cryptographic key, properly bound OTP app.
- **Something you are (biometrics):** fingerprint or face recognition, used per system design.

**MFA** requires at least two **independent factor categories** as defined by policy and authentication mechanisms; asking a user for two different passwords does not constitute two factors. One authenticator may combine factors (e.g., a device holding a private key unlocked via local user verification). Verify actual capabilities and configurations rather than guessing based solely on labels like "passkey" or "MFA."

| Method | High-level operation | Phishing resistance | Enrollment considerations |
| --- | --- | --- | --- |
| **FIDO2/WebAuthn passkey / security key** | Private key signs challenge; server stores public key; may require user verification (PIN/biometric at authenticator). | **Strong when implemented properly** via RP/origin binding and cryptographic protocol. | Validate origin, RP ID, challenge, user verification, device type, and backup/sync policy. |
| **TOTP authenticator app** | App and server share a secret and compute time-based OTPs. | Not inherently phishing-resistant: codes can be captured and replayed promptly. | Protect seed confidentiality, verify test code, and prevent single-code reuse. |
| **HOTP** | Computes OTP from a counter and shared secret. | Not phishing-resistant. | Manage counter sync and acceptance windows; less common than TOTP in many apps. |
| **Push approval** | Enrolled app receives approval prompt; may show number matching. | Design-dependent; plain push is vulnerable to fatigue/context spoofing. | Bind device/app, use number matching, display session context, and rate-limit pushes. |
| **SMS/voice OTP** | Code sent to phone number via telecom networks. | Weak against phishing; exposed to SIM swap and number porting. | Use only where policy allows; verify number ownership, upgrade path, and number-change controls. |
| **Recovery codes** | Single-use codes for policy-governed recovery. | Not inherently phishing-resistant. | Issue securely, store hashed or safely protected, mark single-use, invalidate old codes on rotation. |

**Email OTP** should not automatically be treated as an independent second factor alongside passwords, especially when the email inbox is reachable using the same credentials or session. An IdP labeling something "MFA" does not substitute for evaluating actual assurance.

**Phone biometrics** are typically **local unlock mechanisms** authorizing the device to use a cryptographic key, rather than raw facial images or fingerprint data transmitted to the IdP. Distinguish biometrics serving local user verification from how the server verifies cryptographic proof.

## 3. Prerequisites before allowing enrollment

Before exposing an "Add authentication method" capability, the system should verify:

1. **Identity from a trusted source:** user profile linked to the right stable ID; flows requiring identity proofing must hold valid results for the enrollment context.
2. **Eligible account:** HR/contract and IdP account statuses permit onboarding; not pending review, suspended, or terminated.
3. **Trusted access origin:** user is either in an approved bootstrap onboarding session or a session stepped up with an existing authenticator.
4. **Method policy:** regular staff, administrators, staff handling sensitive data, or contractors may be permitted different methods.
5. **Device and operational conditions:** if policy mandates managed devices or corporate-issued security keys, verify attestation/ownership from an authoritative source; never trust a self-declared device ID string.
6. **Completion capability:** browser/app supports the protocol, device is usable, clock accuracy suffices for TOTP, and a support channel exists for failures.
7. **Traceability:** every enrollment request carries transaction ID, actor, target account, method type, policy version, and timestamp.

### Bootstrap authentication: the "first factor enrollment" problem

New users do not yet have an MFA authenticator to prove possession of an existing one. This **bootstrap trust** problem must be designed up front:

- An initial sign-in using credentials delivered via a secure channel **paired** with recipient verification per onboarding workflow.
- Assisted enrollment under an authorized support team, backed by identity/HR source checks and approval logs.
- Pre-issued authentication methods or hardware keys delivered via a trusted handover workflow.
- A **temporary access credential** restricted in lifetime, actions, usage count, and bound strictly to enrollment—never treated as full login access to sensitive resources.

Never default to "just knowing username and date of birth" to enroll a first MFA factor. Personal data can leak; an impersonator would bypass the very barrier the organization aims to establish.

## 4. Safe MFA enrollment flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Enrollment App
    participant IDP as IdP / Authenticator Service
    participant REG as Registry / Audit
    U->>UI: Request to add method
    UI->>IDP: Check session, policy, and account status
    IDP-->>UI: Require step-up or bootstrap if needed
    U->>UI: Complete identity/session assurance step
    UI->>IDP: Start enrollment transaction
    IDP-->>UI: One-time challenge / registration data
    U->>UI: Interact with authenticator
    UI->>IDP: Submit proof of possession
    IDP->>IDP: Verify binding, challenge, expiry, anti-replay
    alt Valid
        IDP->>REG: Persist authenticator and enrollment event
        IDP-->>UI: Enrollment succeeded
        UI-->>U: Confirm and guide backup/recovery
    else Invalid
        IDP->>REG: Log rejection reason, limit retries
        IDP-->>UI: Enrollment failed
    end
~~~

At the implementation level:

1. **User picks a method** from the policy-permitted list.
2. Server checks account state and **session authentication assurance**, requiring step-up for sensitive changes. The enrollment session must bind strictly to the authenticated account; never let clients target another account via an ID parameter.
3. Server creates a **dedicated enrollment transaction** with a strong random challenge, short TTL, pending state, and retry cap; each transaction binds to a specific subject and method.
4. Client interacts with the authenticator to generate keys/secrets or obtain protocol proof; returned data must be verified by the server **before** marking it active.
5. Server binds the credential to the subject, stores necessary metadata, and marks `ACTIVE` only after valid proof of possession.
6. Server writes audit logs and sends a **security change alert** to previously trusted channels (where available) so users can spot unauthorized enrollments.
7. If backup/recovery methods apply, guide the user to enroll and protect them; using recovery methods must also satisfy applicable policy.

Any canceled, expired, replayed, or cross-account transaction must be rejected. Never treat clicking **"Save"** in the UI as proof of completion before server-side credential verification passes.

## 5. TOTP enrollment: secret, QR code, and verification code

TOTP typically uses a **shared secret** between an authenticator app and the server. Both sides derive codes from the secret and current time. Typical enrollment flow:

1. After session verification, the server generates a unique random secret for **one authenticator of one account**.
2. The server delivers the secret to the enrollment UI strictly over protected HTTPS, typically encoded as a configuration URI to render a QR code.
3. The user opens the authenticator app and scans the QR code or enters the secret manually.
4. The app generates a current TOTP code; the user submits the test code to the server.
5. The server verifies the code, time step within a reasonable window, retry limits, and transaction status.
6. **Only after a valid test code** does the method transition from pending to active; expiration or cancellation must invalidate unactivated secrets.

A fictional URI takes the form:

~~~text
otpauth://totp/ExampleIAM%3Auser-4821?secret=EXAMPLEONLY&issuer=ExampleIAM&algorithm=SHA1&digits=6&period=30
~~~

The example shows **illustrative formatting**, not a secure secret or usable QR code. Algorithm, digit count, and period must match server/app capabilities and policy. **A TOTP seed is a secret capable of generating login codes** and must be strictly protected.

### Common TOTP implementation pitfalls

- **Never log QR codes/secrets in logs, analytics, URL histories, support tickets, or automated screenshots.** Display in the UI only during valid transactions.
- The server must **store the seed in a way that still allows computing/verifying OTPs** using proper encryption and key protection—you cannot hash a seed like a password and still compute TOTP.
- Re-enrollment should issue a fresh seed; old seeds must be revoked per replacement decisions.
- OTPs remain vulnerable to **real-time phishing** on fake login pages. Prefer phishing-resistant methods for high-risk accounts.
- Enforce attempt throttling, allow only narrow clock-drift windows, and prevent **replay** within configured windows where method/architecture dictates.
- Never treat "user saw the QR code" as proof of possession; require a **valid test code or equivalent verification** before activation.

## 6. FIDO2/WebAuthn and passkey enrollment

WebAuthn enables a **Relying Party (RP)** to register a public key bound to an authenticator and subsequently verify signatures produced by the private key over a challenge. The server never stores the user's private key. Private keys are typically protected inside hardware tokens or device platforms; some passkeys sync across a user's ecosystem per provider mechanisms.

A typical registration flow includes:

1. The RP/IdP identifies the enrolling account and creates **registration options** containing a random challenge, RP ID, stable user ID, algorithm parameters, and appropriate user verification/attestation requirements.
2. The browser invokes WebAuthn `navigator.credentials.create()` within an authorized origin.
3. The authenticator generates a key pair and returns the **attestation object**, client data, and public key/credential ID per protocol; user presence and/or user verification occur per configuration.
4. The server verifies **challenge**, **origin**, **RP ID hash**, attestation/authenticator data structure, credential ID, and required flags.
5. If policy mandates, the server evaluates attestation or authenticator provenance; do not assume every passkey type supplies enterprise attestation.
6. The server persists **public key, credential ID, method, status, and necessary metadata** linked to the right account; never store private keys.
7. The server returns confirmation and notifies the user; on later logins, the server uses `navigator.credentials.get()` to verify corresponding signatures.

~~~mermaid
flowchart LR
    IDP["IdP / RP: challenge + RP ID"] --> WEB["Browser: WebAuthn create"]
    WEB --> AUTH["Authenticator: generate key pair"]
    AUTH --> WEB
    WEB --> VER["Server: verify origin, challenge, RP ID, UV"]
    VER --> STORE["Registry: credential ID + public key"]
    STORE --> LOGIN["Subsequent sign-in: sign challenge"]
~~~

**Why is this more phishing-resistant than OTP?** WebAuthn binds credentials to the RP ID/origin and proves key possession by signing the specific challenge. A phishing site at a different origin cannot simply capture a code and replay it on the legitimate site like with TOTP. Nevertheless, protocol checks, enrollment session security, account takeover defenses, and recovery controls must all be implemented properly.

### Platform, roaming, and syncable passkeys

| Authenticator type | Characteristics | Policy impact |
| --- | --- | --- |
| **Roaming security key** | Portable hardware key usable across machines; many protect private keys in hardware. | Suited for privileged accounts requiring dedicated physical keys; requires handover, loss, and replacement management. |
| **Platform authenticator** | Built into the device (TPM, secure enclave, or platform hardware/software). | Can integrate with device policies; requires understanding device migration or repair impacts. |
| **Syncable passkey** | Credential synced/recoverable through a platform provider. | Convenient for users, yet requires evaluating syncing accounts, recovery paths, and device policies. |

**Passkeys do not automatically deliver identical assurance across all configurations.** Depending on risk and organizational standards, you may need to enforce and verify **user verification**, key protection properties, attestation, or dedicated hardware keys.

**Biometrics/PIN** serve as local authenticator unlock mechanisms; the RP typically receives cryptographic proof of a user verification flag rather than raw fingerprint or facial images.

## 7. Push MFA, SMS, and fallback methods

### Push approval

Push MFA is convenient but prone to **MFA fatigue** if attackers possessing a password spam "Approve/Deny" prompts. Controls include:

- Clearly displaying the application, sign-in context, and helpful details so users recognize legitimate prompts.
- Enforcing **number matching** or request/session binding where supported by the platform.
- Rate limiting, detecting repeated rejections, and flagging anomalous logins.
- Requiring push devices/apps to enroll with trusted credentials rather than accepting arbitrary client-submitted push tokens.
- Giving users a way to report unexpected prompts; automatically alerting and inspecting the account upon attack indicators.

Number matching reduces accidental approvals from push fatigue, yet **does not turn every push approval into a phishing-resistant method equivalent to WebAuthn**.

### SMS and voice calls

SMS/voice OTP can serve compatibility needs or users without authenticator apps, yet carries risks including **SIM swap**, number hijacking, message interception/redirection, and phishing. Where accepted:

1. Allow only where policy permits for the corresponding resources.
2. Verify **control of the phone number** during enrollment rather than just saving a typed number.
3. Require strong verification when **changing phone numbers**, especially when replacing the sole MFA method.
4. Set short code lifetimes, cap attempts, and avoid disclosing whether accounts exist.
5. Encourage migrating to passkeys/security keys for sensitive transactions when feasible.

### Recovery codes and backup methods

Users can lose phones or security keys. Allow enrolling **policy-compliant backup methods** or issue **single-use recovery codes** with guidance to store them safely away from the primary device.

Recovery codes must be generated with strong randomness, shown via a secure flow, **stored hashed or safely protected server-side where appropriate**, attempt-limited, marked used upon redemption, and old codes invalidated when issuing a new set. Never send recovery codes or secrets through support channels for agents to read aloud.

If policy requires two security keys for admins, enrolling the backup key should undergo independent proof of possession and separate logging. Never allow a backup factor so weak that it **bypasses** policies applied to privileged sign-ins.

## 8. Enrollment policies by account sensitivity

| Account group | Policy example | Enrollment controls |
| --- | --- | --- |
| General workforce | Prefer passkeys or authenticator apps; encourage backup method. | Bootstrap assurance, proof of possession, method add/remove alerts. |
| Sensitive-data staff | Phishing-resistant method for high-risk apps or actions. | Step-up and session verification; validate authenticator type before granting sensitive access. |
| Privileged administrators | Security key/credential meeting high-assurance policy; at least one controlled recovery path. | Separate approvals, reset controls, continuous logging/alerts; avoid arbitrary SMS downgrades. |
| Contractors | Methods matching access conditions, contract term, and revocability. | Bind sponsor, identity source, expiry, and support accountability. |
| Users needing accessibility | Equivalent-assurance alternatives with appropriate support flows. | Never mandate one single device or biometric for everyone. |

### Illustrative policy

~~~yaml
policyId: workforce-authenticator-enrollment
accountType: HUMAN
allowedAuthenticators:
  - WEBAUTHN_PASSKEY
  - FIDO2_SECURITY_KEY
  - TOTP
enrollment:
  requireEligibleAccount: true
  requireTrustedBootstrapOrStepUp: true
  transactionTtlMinutes: 10
  proofOfPossessionRequired: true
  notifyOnChange: true
privilegedAccount:
  requirePhishingResistantAuthenticator: true
  requireIndependentRecoveryApproval: true
  disallowSmsAsSoleRecoveryPath: true
fallback: DENY
~~~

This is **illustrative YAML for business requirements**, not a configuration schema for a specific IdP. TTL numbers are illustrative; actual policies must reflect protocol properties, risk, and testing. Never let a client-sent `privilegedAccount: true` field drive policy decisions.

## 9. States and managed data in MFA enrollment

Workflows should distinguish **enrollment transactions** from **authenticator records** to avoid premature activation or lingering incomplete credentials.

~~~mermaid
flowchart LR
    S["STARTED"] --> P["PENDING_PROOF"]
    P --> A["ACTIVE"]
    P --> X["EXPIRED / CANCELLED"]
    A --> Q["SUSPENDED"]
    Q --> A
    A --> R["REVOKED"]
    Q --> R
~~~

Each state carries specific meaning:

- `STARTED`: request created, initial conditions not yet completed.
- `PENDING_PROOF`: registration challenge/secret issued, awaiting proof of possession.
- `ACTIVE`: verified successfully and eligible under policy.
- `EXPIRED/CANCELLED`: transaction failed/canceled; pending credentials must not be accepted.
- `SUSPENDED`: temporarily blocked during incident investigation, risk signals, or lock requests.
- `REVOKED`: credential permanently revoked and no longer accepted.

These state names are a conceptual model; not all IdPs expose exact matching labels. In real designs, distinguish clearly between **temporary suspension** and **irreversible revocation**.

A managed record might contain:

~~~yaml
authenticatorId: authn-6f28
subjectId: person-4821
identityProviderRef: workforce-idp
type: WEBAUTHN_PASSKEY
registeredAt: "2026-11-23T09:30:00Z"
status: ACTIVE
credentialRef: public-key-credential-reference
policyVersion: workforce-mfa-v4
enrollment:
  transactionId: enroll-17c9
  assuranceSource: trusted-bootstrap
  proofOfPossessionVerified: true
  verifiedAt: "2026-11-23T09:30:00Z"
device:
  managementRef: device-optional
  label: "Work laptop"
lastUsedAt: null
~~~

This is an **illustrative schema**, not production config data. For WebAuthn, the registry stores public keys and protocol metadata; for TOTP, seeds belong in a protected secret store. **Never write TOTP seeds, private keys, OTPs, recovery codes, or access tokens into audit-reporting records.**

User-chosen labels like `"Work laptop"` are display-only, not proof of corporate device management. Enforcing device compliance requires linking to a trusted MDM/IdP source and verifying signal freshness.

## 10. MFA enrollment across Joiner–Mover–Leaver

MFA enrollment belongs to the **authenticator** lifecycle, yet must react to **user identity** and role transitions:

| Event | Required MFA actions | Related IAM actions | Risk to prevent |
| --- | --- | --- | --- |
| **Joiner** | Establish strong bootstrap session; enroll first authenticator and suitable backup. | Identity proofing, create/activate IdP account, role entitlements, SCIM provisioning. | Self-enrolling MFA before recipient verification; premature access. |
| **Mover (standard)** | Retain trusted authenticators; re-evaluate policy if new role is more sensitive. | Remove old access, grant new access, update groups/policies. | Using weak MFA for newly added privileges; stale role access. |
| **Mover to high privilege** | Require phishing-resistant authenticator, step-up, and policy-compliant enrollment. | Special access approval, segregation of duties, time-bounded privileged access. | Elevating privileges before authentication conditions are met. |
| **Leaver** | Lock login, revoke/lock authenticators per IdP capability, handle sessions and registered devices. | IdP disable, SCIM deprovision, strip roles/ACLs, revoke sessions/tokens, check SaaS. | Old authenticators or sessions still accessing external apps. |
| **Rehire** | Verify linkage to old record and re-enrollment policy; never blindly trust old authenticators. | Verify HR source, check status, provision new permissions from scratch. | Reused email or old account leading to unauthorized access. |

**Example:** Phúc moves from support staff to infrastructure administration. Phúc's account and identity need not change; the existing passkey may remain valid. Yet if admin policy demands a high-assurance hardware security key, IAM must block admin privileges until Phúc enrolls a qualifying authenticator and completes approval. Privilege elevation and MFA enrollment require separate evidence.

**Leaver:** Never assume deleting a passkey from an account page suffices. Disable the account, revoke entitlements, terminate IdP and application sessions/refresh tokens, and inspect local accounts or standalone API keys.

## 11. Adding, replacing, and removing MFA methods

**Adding a new authenticator** is particularly sensitive: an attacker holding a hijacked session could enroll their own device for persistent access. Therefore:

- Require **recent authentication or step-up** using a trusted registered method, or a recovery flow of commensurate assurance.
- Bind the operation to the account from server-side session context; never let clients swap `subjectId` to modify another user.
- Enforce proof of possession on the new authenticator prior to activation.
- Notify existing trusted contact channels, not solely a newly added channel.
- When replacing the sole method, strongly verify the requester and avoid accidental lockouts.
- When admins/helpdesk act on a user's behalf, require admin permissions, reason/ticket, approver, audit trail, and scoped authority.

**Removing a method** must account for remaining methods and fallback policies. A user may remove an old device after enrolling a new one. Removing the **last remaining method** should require an approved recovery or re-enrollment flow rather than disabling MFA for "temporary login."

### Preventing race conditions and state reversals

Suppose a user submits two concurrent delete/approve authenticator requests. The server must process consistently so it never deletes all mandatory factors or **activates** a **revoked** transaction. Use database transactions, versioning/optimistic concurrency, or proper synchronization, verifying state at commit time.

All enrollment operations should enforce **idempotency and anti-replay** on challenges/transactions; completed requests must never be replayed to register extra authenticators.

## 12. Recovery: lost phone, lost security key, or no remaining MFA

Recovery is one of the most frequent MFA attack vectors. Users lose devices, uninstall OTP apps, change phone numbers, or lose access to passkey sync accounts.

The workflow should include:

1. User initiates recovery via an officially published channel, tied to a stable identity.
2. Server or helpdesk evaluates **risk signals**: new device, unusual geography, repeated failures, recent changes, privileged rights.
3. If recovery codes or backup authenticators exist, verify them per policy; when no factors remain, use an **identity re-verification flow** with appropriate assurance.
4. For privileged accounts, require independent approvals, in-person checks, or policy-equivalent measures.
5. Suspend or revoke lost/suspected compromised authenticators where appropriate; create a new enrollment transaction with dedicated TTL and limits.
6. Verify the new authenticator via proof of possession, write audit logs, and notify trusted channels.
7. Consider requiring re-authentication, revoking sensitive sessions, and monitoring post-recovery; reconcile credential add/remove events.

**Never use only a name, birth date, employee ID, public info, or an unverified phone call to reset MFA for an administrator.** Helpdesk staff must never ask users to send passwords, OTPs, or recovery codes over chat/email.

### Losing the sole security key

When no second factor or recovery code remains, the organization needs an **approved support workflow** rather than turning MFA off entirely. Issue a short-lived, monitored bootstrap credential scoped strictly to enrolling a new method. Lost methods must be disabled where appropriate, especially if someone else might possess both the key and PIN.

Syncable passkey recovery also depends on the platform provider's account recovery controls. IAM teams must evaluate the assurance of external recovery chains before relying on them for high-privilege access.

## 13. Connecting IdP/SSO, SCIM, RBAC/ABAC, and service accounts

| Component | Relation to MFA enrollment |
| --- | --- |
| **IdP** | Common store for authenticators and execution point for enrollment/authentication, enforcing group, status, and risk policies. |
| **SSO (OIDC/SAML)** | Applications rely on IdP authentication results; must still check assurance, authentication timestamp, and conditions for sensitive actions. |
| **OAuth 2.0/OIDC** | Tokens and claims convey session metadata per protocol; never accept wrong-audience access tokens or unverified claims. |
| **SCIM** | Syncs identities/groups to applications; **SCIM is not a protocol for enrolling passkeys, TOTP, or MFA challenges**. |
| **RBAC** | Admin, finance, and regular roles can define minimum MFA policies required for access. |
| **ABAC** | Evaluates authentication level, step-up recency, device, risk, action, and resource in access decisions. |
| **IGA/identity lifecycle** | Ensures Joiners enroll properly, Movers meet new role requirements, and Leavers lose access/sessions. |
| **Service account/workload** | Typically authenticates via workload identity, certificates, client assertions, or short-lived tokens; never mechanically force interactive user MFA onto automated jobs. |

### Step-up authentication

Suppose an employee signed in via SSO to read a work calendar. When approving a large payment, the application can require **step-up** using a phishing-resistant method and a **sufficiently recent authentication time**. Being enrolled in MFA does not prove the **current session** just satisfied that requirement.

The IdP/application must inspect reliable, contract-defined claims or auth results, such as `auth_time` or declared authentication context/method. Never rely on a frontend-asserted boolean like `mfa=true`.

**Authorization remains separate:** even after completing step-up, APIs must check action permissions, tenant, target object, approvals, and business limits.

### Do service accounts need MFA?

Automated service accounts cannot tap push prompts or enter interactive TOTP codes on every API call. For non-human identities, prefer **managed identities, workload federation, mTLS, private-key client authentication**, or properly protected and rotated credentials. Apply MFA to the **human administrators** managing service accounts, accessing vaults, modifying trust policies, or granting permissions; govern service runtime access through dedicated controls.

## 14. Bugs and attack paths to prevent

| Bug/threat | Risk scenario | Required control |
| --- | --- | --- |
| **MFA enrollment hijack** | Attacker hijacks a session and adds their own authenticator. | Step-up, re-authentication, security alerts, principal verification. |
| **Overly weak bootstrap** | Knowing email/employee ID suffices to enroll the first factor. | Policy-compliant proofing and assured bootstrap channels. |
| **OTP phishing / AiTM** | TOTP code entered on fake site and replayed instantly on real site. | Prefer WebAuthn/passkeys; user training and risk detection. |
| **MFA fatigue** | Attacker floods push notifications until user approves. | Number matching, push rate limits, anomalous login detection. |
| **SIM swap** | Attacker hijacks phone number to intercept SMS OTP. | Avoid SMS for sensitive systems; protect number-change workflows. |
| **TOTP seed leak** | QR or seed exposed in logs/screenshots/tickets. | Protect secrets, restrict to verified sessions, revoke/rotate on exposure. |
| **Incomplete WebAuthn checks** | Server skips origin, challenge, RP ID, or mandatory user verification. | Enforce full protocol checks, session binding, and policy. |
| **Method added to wrong account** | API trusts client-supplied `userId`. | Derive subject from authenticated session; verify ownership server-side. |
| **Recovery weaker than login** | Helpdesk resets MFA via unverified call. | Assurance-matched recovery workflow, approvals, and auditing. |
| **Weak downgrade/fallback** | Admin account requires security key yet allows SMS bypass. | Enforce assurance policy across all login and recovery paths. |
| **Deleting only authenticators on Leaver** | Old app retains active sessions or tokens. | Disable identity, revoke sessions, and reconcile target systems. |
| **Missing anti-replay/rate limits** | Reusing transactions or brute-forcing OTPs. | Challenge TTL, transaction state, throttling, single-use enforcement. |

**MFA does not eliminate account takeover completely.** Accounts can still be compromised via malware, session theft, recovery abuse, or authorization flaws. Secure enrollment is one defensive layer within overall IAM.

## 15. Designing an enrollment API: Java logic example

The code below expresses **necessary backend conditions**, not a full WebAuthn/TOTP protocol implementation. Use vetted IdP/WebAuthn libraries rather than rolling custom cryptography.

~~~java
// Pseudocode: session is server-verified and bound to the exact account.
EnrollmentTransaction beginEnrollment(
        TrustedSession session,
        AuthenticatorType requestedType) {

    UserIdentity subject = identityStore.get(session.subjectId());
    if (!subject.isEligibleForEnrollment()) {
        throw new AccessDeniedException("account_not_eligible");
    }

    if (!enrollmentPolicy.allows(subject, requestedType)) {
        throw new AccessDeniedException("method_not_allowed");
    }

    // Modifying sign-in factors requires sufficiently strong bootstrap/step-up.
    if (!session.satisfiesRecentEnrollmentAssurance()) {
        throw new StepUpRequiredException();
    }

    // Store challenge + subjectId + policyVersion server-side;
    // transaction is time-bounded with limited attempts.
    return enrollmentService.startOneTimeTransaction(
        subject.id(), requestedType, session.id());
}

AuthenticatorRecord finishEnrollment(
        TrustedSession session,
        String transactionId,
        AuthenticatorProof proof) {

    EnrollmentTransaction tx = enrollmentService.loadForUpdate(transactionId);
    if (!tx.subjectId().equals(session.subjectId())
            || !tx.isPendingAndNotExpired()
            || !tx.isBoundTo(session)) {
        throw new AccessDeniedException("invalid_enrollment_transaction");
    }

    // Dedicated verifier for TOTP or WebAuthn; checks
    // challenge, proof-of-possession, RP/origin/UV as applicable.
    VerifiedAuthenticator verified =
        authenticatorVerifier.verify(tx, proof);

    // Complete atomically so the transaction cannot activate twice.
    AuthenticatorRecord record =
        enrollmentService.activateAndConsume(tx, verified);

    audit.logAuthenticatorAdded(session.subjectId(), record.id());
    securityNotification.sendToTrustedExistingChannel(session.subjectId());
    return record;
}
~~~

Key invariants to maintain:

- **Never accept someone else's `subjectId` from the request body** as the primary basis for binding authenticators.
- **Never persist `ACTIVE` state before `verify()` passes.**
- TOTP proof is a code matching the pending seed; WebAuthn proof is valid registration data passing all protocol checks.
- Transaction records must be single-use, TTL-bounded, replay-protected, and safe under concurrency.
- Logs must not contain QR/TOTP secrets, private keys, passwords, recovery codes, or tokens.
- Error responses must avoid disclosing account existence/status to unauthorized callers.

## 16. Auditing and reconciling enrollment

To answer "who enrolled which method, when, and under what authority?", logs need more than a single `"MFA enabled"` line.

| Event group | Recommended fields | Audit question |
| --- | --- | --- |
| Enrollment initiation | Subject ID, method type, transaction ID, policy version, timestamp, request source. | Who started enrollment and under which rules? |
| Bootstrap/step-up | Assurance type/method used, timestamp, outcome, correlation ID. | Why was the session eligible to add an authenticator? |
| Credential confirmation | Credential reference (not secret), type, proof result, status. | Did the authenticator successfully prove control? |
| Add/remove/replace | Actor, target subject, method ID, before/after, reason, ticket and approver if any. | Who changed the method—was it self-service or helpdesk/admin? |
| Recovery/reset | Trigger, decision, re-verification method, exceptions, approver. | Why was someone allowed to regain account access? |
| Review/revocation | Account lifecycle state, authenticator state, notified systems, confirmation timestamp. | After Mover/Leaver, are any authenticators or sessions still usable? |

Store only necessary references and metadata; protect audit logs against tampering with appropriate retention and restricted access. Avoid storing biometrics, full phone numbers, or sensitive device identifiers unnecessarily.

Useful operational metrics:

- **MFA enrollment coverage:** share of MFA-required accounts with policy-compliant active methods.
- **Phishing-resistant coverage:** share of sensitive accounts genuinely holding compliant phishing-resistant authenticators.
- **Enrollment failure/abandonment:** failure or drop-off rates broken down by method and reason.
- **Recovery rate:** reset requests by account group, alerting on spikes.
- **Unexpected authenticator additions:** new methods added after risky logins, unknown devices, or helpdesk resets.
- **Stale/unused authenticators:** methods unused for long periods needing review, accounting for intentionally idle backup keys.
- **Leaver revocation completeness:** share of departed accounts with authenticators, sessions, and related permissions locked within SLA.

**Never rely on a single "MFA enabled" percentage to declare security**: weak methods, lax recovery, or unmonitored admin exceptions still introduce substantial risk.

## 17. Lifecycle deployment scenarios

### Scenario A – New hire enrolling a passkey

Phương receives a corporate laptop on her start date. HR has verified her record and IAM created an eligible IdP account. The system issues a time-bounded bootstrap flow for Phương to enroll a passkey; the browser triggers WebAuthn, the authenticator generates keys, and the server validates challenge/origin/RP ID before saving the public key. Phương completes a first verification, receives an enrollment alert, and registers a backup method per policy.

**Failures to handle:** if Phương forgets to finish confirmation, the pending transaction must expire; if someone obtains a bootstrap code for an unverified identity, permissions must not activate automatically; if the machine fails security policies, the system can block sensitive resources even though passkey enrollment succeeded.

### Scenario B – Moving to an administrator team

Minh previously used TOTP for ordinary apps and now becomes a database administrator. IGA grants admin privileges only after approval and once Minh enrolls a method meeting phishing-resistant requirements. Adding the new key requires recent step-up or an equivalently strong verification flow; afterward, the admin API checks permissions, device posture, authentication recency, and task scope.

**Core takeaway:** enrolling a strong key does not automatically grant admin rights; assigning an admin role does not turn TOTP into a phishing-resistant method.

### Scenario C – Losing a phone holding TOTP

Linh reports a lost phone but still has a backup security key. Linh uses the backup method to complete step-up, disables the old TOTP, and enrolls a new method per protocol. The system sends a security alert, revokes suspect sessions, and logs the audit trail. If Linh **has no** backup method left, the request goes through a recovery flow with proper identity checks and approvals—never using "disable MFA for one day" as a shortcut.

### Scenario D – Departing employee

When Hạnh leaves, HR emits a Leaver event. The IdP disables the account; IAM removes groups, roles, deprovisions via SCIM, and handles application sessions/tokens. The registry marks Hạnh's authenticators invalid for corporate identity use while reconciling apps with standalone logins to ensure no access paths remain. Logs preserve the event chain per retention rules, while secrets and tokens are excluded from audit records.

## 18. Minimum test suite

| Test scenario | Expected outcome |
| --- | --- |
| New user with valid proofing, eligible account, and policy-compliant bootstrap. | Permitted to start enrollment; becomes active only after valid proof. |
| Client swaps `subjectId` to another user's account when adding MFA. | Server binds subject from trusted session and rejects cross-account binding. |
| WebAuthn response has wrong origin/RP ID/challenge. | Rejected; credential not saved as active. |
| TOTP QR displayed without submitting test code. | Authenticator stays pending and cannot be used to sign in. |
| Valid TOTP code submitted on expired or replayed transaction. | Old transaction rejected; credential not activated. |
| Logged-in user has session too old to modify MFA. | Step-up or approved recovery required. |
| Admin account with TOTP only accesses action requiring phishing-resistant MFA. | Bypass blocked; requires enrolling/authenticating with qualifying method. |
| Push enrolled, then receives burst of anomalous prompts. | Rate limiting, alerts, and abuse reporting operate properly. |
| User changes SMS number proving only the new number. | Rejected; must prove authority to modify account per policy. |
| Two requests finish the same transaction in parallel. | Only one succeeds; never creates two active methods from one proof. |
| User deletes their last authenticator. | Requires proper replacement/recovery flow; MFA never silently disabled. |
| Leaver retains legacy app session after IdP disable. | Reconciliation flags incomplete revocation and addresses target access path. |
| Automated job service account needs API tokens. | Uses appropriate workload auth; job is not forced to accept interactive employee push prompts. |

## 19. Self-check questions

**Question 1.** A user enters the right password and scans a TOTP QR code. Can the method be marked enrolled immediately?

**Answer:** Not yet. Verify session eligibility and confirm the user actually controls the TOTP seed—typically via a valid test code—before marking it active.

**Question 2.** Why can helpdesk MFA resets be riskier than normal sign-in?

**Answer:** If helpdesk accepts easily guessed information to swap authenticators, impersonators can bypass the strong factor protecting login. Recovery requires matching assurance, approvals, auditing, and safeguards.

**Question 3.** How do WebAuthn passkeys and TOTP differ against phishing sites?

**Answer:** WebAuthn binds cryptographic proof to RP/origin and challenge, providing strong phishing resistance when verified properly. TOTP codes can be typed into fake sites and replayed immediately while still valid.

**Question 4.** Does an employee who enrolled MFA automatically get permission to access Finance data?

**Answer:** No. Enrollment/authentication addresses proof of identity at login, while authorization depends on roles, user attributes, resource, action, and business approvals.

**Question 5.** When an employee moves to an admin role, must all previous MFA methods be re-enrolled?

**Answer:** Not by default. Evaluate whether current methods satisfy the new policy; if not, enroll additional or replacement compliant methods and activate privileged access only once requirements are met.

**Question 6.** Does disabling an account on the IdP guarantee all SaaS and API access paths stop working immediately?

**Answer:** No. Sessions/refresh tokens, target-application accounts/permissions, and standalone credentials must be handled and actual outcomes reconciled.

---

**Key takeaway:** MFA enrollment is **a security ceremony for binding authenticators to the right identity**, governed by bootstrap/step-up prerequisites, proof of possession, single-use transactions, auditing, and recovery mechanisms. MFA strength depends on **enrollment, authentication, recovery, and revocation** alike. Across the Joiner–Mover–Leaver lifecycle, the IdP and IAM must manage these changes in sync with RBAC/ABAC grants and target-application revocations so invalid methods or sessions never linger.
