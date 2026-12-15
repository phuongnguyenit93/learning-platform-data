# Setting Up MFA and Recovery — End-to-End Practice from Enrollment to Account Recovery

## 1. Practice Context and Objectives

An enterprise profile management application currently uses passwords for sign-in. The security team wants to add multi-factor authentication (MFA) and a recovery workflow for when users lose their phone or can no longer access their authenticator. This practice builds a complete flow: preparing policies, enrolling factors, verifying factors, creating sessions, storing recovery codes, handling lost devices, revoking old credentials, and verifying access after recovery.

The goal is not merely adding an OTP entry screen. The system must prove the user controls an additional factor, bind the factor to the right account, prevent replay, protect secrets, resist recovery abuse, and maintain an audit trail across the entire credential lifecycle.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this practice connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, account linking, and account recovery. Learners will model trust boundaries, prevent phishing/replay, handle login abuse, and design an operationally safe workflow.

After this practice, learners can:

- Select factors aligned with risk and user accessibility.
- Design enrollment verified by an existing session/factor.
- Register TOTP or passkeys without exposing secrets.
- Generate and manage single-use recovery codes.
- Build a recovery flow that does not turn email or the helpdesk into a bypass path.
- Revoke old sessions, tokens, and authenticators after recovery.
- Record audit events and security notifications without logging secrets.
- Test success paths, failure paths, replay, concurrency, and abuse.

## 2. Scenario and Scope

The application has three principal groups:

| Group | Need | Protection Level |
| --- | --- | --- |
| Employee | Daily sign-in and profile access. | MFA for login; step-up for sensitive operations. |
| Administrator | Managing users, roles, and security configs. | Phishing-resistant factor preferred; approval for high-risk actions. |
| Service/workload | Calling APIs without human interaction. | Workload identity, certificates, or client credentials; never use user recovery flows. |

This lesson focuses on employee and administrator accounts. Workload identity is mentioned for distinction so user TOTP/recovery codes are not misapplied to service accounts.

Assumed existing infrastructure:

- Identity database with principal ID and tenant ID.
- Password verifier and login sessions.
- HTTPS across all authentication endpoints.
- Notification service sending email or push.
- Audit pipeline with event IDs and correlation IDs.
- Secret manager/KMS to protect encryption keys.

If any component does not yet exist, the practice must document the dependency and required controls prior to deployment.

## 3. Functional Requirements and Security Invariants

### Functional Requirements

1. Users can enroll at least one additional factor.
2. Users can enroll a backup factor.
3. Every factor must be verified before transitioning to active.
4. Users can view enrolled factors and revoke appropriate factors.
5. The system can generate single-use recovery codes.
6. Users can initiate recovery when losing a factor.
7. Recovery must verify via evidence per policy and risk.
8. After recovery, users can enroll new factors and receive a new set of recovery codes.
9. The system notifies of security changes over verified channels.
10. Support can assist via an audited workflow without viewing secrets.

### Security Invariants

- Never create an authenticated session before required factors are verified.
- Enrolling a new factor requires verifying an existing session/factor or recovery policy.
- TOTP secrets are shown only during controlled provisioning; never logged.
- Single-use challenges and recovery codes cannot be consumed twice.
- Recovery must not downgrade assurance simply because the user lost a factor.
- Email/SMS notifications do not by themselves prove identity.
- Revoked credentials must not reactivate via retries, stale caches, or snapshot restores.
- MFA/recovery changes must emit audit events.
- Tokens, cookies, passwords, OTPs, recovery codes, and private keys must not appear in logs.

## 4. Threat Model and Trust Boundaries

Assets to protect:

- Password verifiers and principal sessions.
- TOTP seeds, passkey credentials, and recovery codes.
- Verified email/phone channels.
- Recovery transactions and evidence.
- Refresh token families, access tokens, and authorization grants.
- Audit records and notification destinations.

Threat actors may:

- Phish passwords and OTPs.
- Steal session cookies or refresh tokens.
- Send push bombing to trick users into accidental approvals.
- Compromise email or SIM to attempt recovery.
- Exploit helpdesk/social engineering.
- Replay TOTP/recovery requests or submit concurrently.
- Compromise devices holding authenticators.
- Exploit account enumeration and recovery rate limits.

~~~mermaid
flowchart TD
    USER["User / Browser / Authenticator"]
    EDGE["TLS edge / API gateway"]
    ID["Identity and MFA service"]
    DB[("Account + factor registry")]
    KMS["KMS / Secret encryption"]
    REC["Recovery service"]
    NOTI["Notification provider"]
    SESS["Session / token service"]
    AUD[("Audit store")]
    SUPPORT["Helpdesk / approver"]
    USER --> EDGE --> ID
    ID <--> DB
    ID <--> KMS
    ID --> SESS
    ID --> NOTI
    ID --> AUD
    USER --> REC
    REC <--> ID
    REC --> SUPPORT
    REC --> NOTI
    REC --> AUD
~~~

The browser and authenticator are user-controlled zones that may be lost or compromised. The identity service is the authority for account and factor status. KMS protects secrets at rest. The notification provider is a third party and must not be treated as an independent authentication source. The helpdesk may approve certain recovery cases but is subject to separation of duties and audit.

## 5. Selecting Factors and MFA Policy

Factors belong to three categories:

- **Something you know:** password or PIN.
- **Something you have:** authenticator, security key, device holding a private key.
- **Something you are:** biometric traits processed by the authenticator/device.

A method counts as a factor only when properly designed and verified. Two steps relying on the same secret or a compromised single device do not necessarily yield two independent factors.

| Method | Strengths | Limitations |
| --- | --- | --- |
| Passkey/WebAuthn | Phishing-resistant via RP ID/origin binding; good UX. | Requires platform support; need to understand syncable vs. device-bound. |
| Security key | Phishing-resistant, can be independent of phone. | User must retain device; needs backup factor. |
| TOTP authenticator | Works offline, widespread. | Codes can be phished or relayed; secret needs protection. |
| Push approval | Easy to use when properly implemented. | Risk of MFA fatigue/push bombing; needs number matching/context. |
| SMS OTP | Accessible in some cases. | SIM swap, SS7/social engineering; not phishing-resistant. |
| Email OTP | Useful in some recovery policies. | Mailbox can be compromised; generally not a strong independent factor. |

Reference policy:

- Employees: passkey/security key or TOTP depending on risk and supportability.
- Admins: prefer phishing-resistant factors; maintain controlled backup factors.
- Sensitive actions: step-up with sufficient-assurance factor and appropriate authentication freshness.
- Recovery: use independent evidence; do not automatically substitute weaker SMS/email.

Not every organization must mandate the same factors. Decisions must reflect assets, threat models, assurance targets, user populations, and compliance obligations.

## 6. Factor State Model

Factors should not jump directly from “created” to “trusted.” Use an explicit state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Proof verified
    Pending --> Expired: Enrollment timeout
    Pending --> Cancelled: User cancels
    Active --> Suspended: Risk / admin action
    Active --> Revoked: User or policy revoke
    Suspended --> Active: Approved reactivation
    Suspended --> Revoked: Confirmed compromise
    Revoked --> [*]
    Expired --> [*]
    Cancelled --> [*]
~~~

`Pending` cannot complete login. `Active` may participate in authentication per policy. `Suspended` pauses usage during investigation or risk handling. `Revoked`, `Expired`, and `Cancelled` must never authenticate.

Do not reuse a revoked record by flipping status back to active. If the user re-enrolls, create a new credential reference and link audit records to the old factor.

## 7. Data Preparation and Schema

Each factor needs an independent record:

| Field | Purpose |
| --- | --- |
| `factor_id` | Unique internal identifier. |
| `principal_id` / `tenant_id` | Owner and tenant scope. |
| `factor_type` | TOTP, WebAuthn, security key, push... |
| `status` | `pending`, `active`, `suspended`, `revoked`, `expired`. |
| `created_at` / `verified_at` | Enrollment and successful proof timestamps. |
| `last_used_at` | Most recent use if reliably updated. |
| `display_name` | User-chosen friendly label, length-limited and escaped. |
| `secret_ciphertext` | Present only for types storing shared secrets; envelope encrypted. |
| `public_key` / `credential_id` | Public key/identifier data for WebAuthn. |
| `version` | Prevents stale updates from overwriting newer state. |
| `revoked_at` / `reason` | Timestamp and reason for revocation. |

Recovery codes require dedicated records or verifier lists with consumed status. Recovery transactions include ID, principal reference, purpose, expiry, evidence status, decision, actor/approver, and outcome. Never store plaintext recovery codes after initial display.

## 8. Designing the Enrollment Flow

Enrollment begins from an authenticated session:

1. User opens the Security/Authentication settings.
2. Server verifies the session is valid and sufficiently fresh.
3. For sensitive operations, require step-up using an existing factor.
4. User chooses the method to add.
5. Server creates a short-lived, purpose-bound enrollment transaction.
6. Authenticator is configured or creates a credential.
7. User submits proof demonstrating control over the factor.
8. Server verifies proof, challenge, account binding, and transaction state.
9. Factor transitions to active in an atomic transaction.
10. Audit event is recorded and notification sent via verified channels.

Enrollment transactions must bind to principal, tenant, factor type, and expiry. Never permit switching principal or factor type mid-flow. If the user cancels, consume/cancel the transaction so it cannot be reused.

## 9. TOTP Enrollment Practice

TOTP uses a shared secret and time to produce one-time codes. Implementation steps:

1. Server generates a random secret for the enrollment transaction.
2. Server encrypts the secret with a DEK; the DEK is wrapped by a KMS/HSM-managed key.
3. Server displays QR/otpauth provisioning URI over an authenticated HTTPS page.
4. User scans the QR code with an authenticator app.
5. User enters the current code to prove the app received the secret.
6. Server validates the code within the policy-permitted time window.
7. If valid, server activates the factor and records `verified_at`.
8. QR/secret must never enter logs, analytics, screenshot telemetry, or support tickets.

### Provisioning URI Example

~~~text
otpauth://totp/Example%20Corp:alice@example.test
  ?secret=<BASE32_SECRET>
  &issuer=Example%20Corp
  &algorithm=SHA1
  &digits=6
  &period=30
~~~

This is a structural example, not a real secret. Provisioning URIs contain the plaintext secret; never place them in query logs, referrers, analytics, or third parties. Pages displaying QR codes should restrict external scripts and set appropriate cache policies.

### TOTP Verification

- Bind the code to the exact factor and principal.
- Accept a narrow time window to handle clock skew.
- Limit attempts and submission rates.
- Reject reusing the same time-step/code if policy requires replay resistance.
- Atomically update the last accepted counter/time-step.
- Do not disclose account/factor existence via responses.

TOTP is vulnerable to real-time phishing/relay. Where strong phishing resistance is needed, prefer passkeys/security keys.

## 10. Passkey Enrollment Practice

Passkey/WebAuthn uses a key pair. The relying party stores credential ID and public key; the private key stays within the authenticator under the platform's model.

Flow:

1. Server generates a random, single-use challenge with short TTL.
2. Server builds creation options with appropriate RP ID, user handle, algorithms, and authenticator selection.
3. Browser calls the WebAuthn API; authenticator enforces user verification per policy.
4. Browser sends attestation/credential response to the server.
5. Server checks challenge, origin, RP ID hash, flags, and fields per policy.
6. Server stores credential ID, public key, transports, and needed metadata.
7. Factor activates once the transaction is verified and committed.

Never store private keys on the server. Never accept client-chosen origin/RP IDs. Challenges must be consumed once and bound to the exact account/transaction.

### Device-Bound vs. Syncable

Passkeys may sync across platforms or remain bound to a specific authenticator. UI should accurately explain the model when metadata is available and guide enrolling a backup factor. Do not assume users can export or recover device-bound private keys.

## 11. Enrolling Backup Factors

Relying on a single factor risks account lockout if a device is lost. After primary factor enrollment, guide users to:

- Add a passkey on another device or a backup security key.
- Configure TOTP if allowed by policy.
- Generate and safely store recovery codes.
- Verify recovery email/phone per policy without treating them as strong factors by default.
- Review active sessions and devices.

Discourage storing backup factors on the exact same single device if the goal is surviving device loss. Backup factors need sufficient independence from the primary factor and protection like real credentials.

## 12. Generating Recovery Codes

Recovery codes are single-use backup methods to initiate or complete a recovery process per policy. They are not codes for support staff to ask over the phone.

Design:

- Generate via CSPRNG with adequate entropy.
- Issue a set of multiple independent codes.
- Display plaintext once after the user authenticates.
- Store verifiers/hashes and unused/consumed status server-side.
- Instruct users to store offline or in a password manager.
- Never send recovery codes over email/SMS.
- When generating a new set, revoke/consume the old set per policy.
- When a code is used, mark it consumed atomically to prevent race conditions.

Consumed recovery codes must never be restored from old backups. If users lose all codes, they must go through another recovery flow and obtain a fresh set after verification.

## 13. Recovery Readiness and Onboarding

Do not wait until users lose their phones to teach recovery. Once MFA is enabled, UI should show readiness status:

| Status | UX Guidance |
| --- | --- |
| No factors enrolled | Guide enrolling a primary factor. |
| One factor enrolled | Recommend adding a backup factor. |
| Backup factor present, no recovery codes | Guide generating and storing codes. |
| Recovery codes nearly exhausted | Prompt generating a new set after authentication. |
| Unverified recovery channel | Explain how to verify via the official flow. |
| Unknown credentials or unusual changes | Warn and guide a security checkup. |

Never display secrets or recovery codes in readiness status. Show only metadata needed for users to understand their preparedness.

## 14. Designing the Recovery Flow

Recovery must begin with an anti-enumeration response:

1. User submits a recovery request with an identifier.
2. Server returns a generic message without revealing whether the account exists.
3. If the account is valid, create a recovery transaction with random ID and TTL.
4. Collect evidence per policy: recovery code, backup factor, another passkey, proofing, or helpdesk.
5. Evaluate risk, account sensitivity, change history, and compromise signals.
6. Require independent approval for privileged/high-risk cases.
7. If eligible, transition transaction to approved/completing.
8. Revoke lost/compromised factors, related sessions, and tokens per policy.
9. User enrolls a new factor and generates fresh recovery codes.
10. Send notification over previously verified channels.
11. Close transaction, record audit, and monitor post-recovery activity.

Recovery transactions require a state machine and idempotency. Retried requests must not perform multiple credential replacements or reuse consumed evidence.

## 15. Recovery State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> EvidencePending
    EvidencePending --> Approved: Evidence meets policy
    EvidencePending --> Rejected: Evidence invalid
    EvidencePending --> Expired: TTL elapsed
    Approved --> Completing
    Completing --> Completed: Credential replaced
    Completing --> Failed: Operation error
    Failed --> Completing: Safe retry
    Completed --> [*]
    Rejected --> [*]
    Expired --> [*]
~~~

`Requested` grants no permissions. `EvidencePending` is awaiting verification. `Approved` means only that evidence satisfied policy, not yet that credentials have been replaced. `Completing` executes revocations/new enrollments. `Completed` is recorded only after all mandatory steps are verified.

Never move a transaction from `Rejected` or `Expired` back to `Approved` by editing a record. Create a new transaction after the user restarts and provides fresh evidence.

## 16. Selecting Recovery Evidence

No single recovery method fits every account. Methods may be combined:

| Evidence | Value | Limitations |
| --- | --- | --- |
| Unused recovery code | Proves user retains previously issued codes. | Can be copied; must be single-use and high-entropy. |
| Backup factor | Verifies using an independent authenticator. | Might be lost or compromised together. |
| Passkey on another device | Phishing-resistant when properly verified. | Depends on device/platform and credential state. |
| Verified contact | Notification channel or supporting step. | Email/SMS can be hijacked; not strong proof by default. |
| Identity proofing/helpdesk | Used when all factors are lost under controlled workflow. | Social engineering, insider, and personal-data risks. |
| Organizational sponsor | Confirms employment relationship or request authority. | Does not replace user proof for all account types. |

For admins or high-privilege accounts, require higher assurance, independent approval, and cross-checks. Never let a single helpdesk agent verify, approve, and complete recovery for themselves.

## 17. Preventing Recovery Abuse and Social Engineering

Controls:

- Rate limit by account, source, device, and system-wide.
- Uniform public responses to prevent enumeration.
- Recovery transactions with TTL, purpose binding, and single-use evidence.
- Step-up or independent approval for privileged accounts.
- Notifications to previously verified channels.
- Cooldowns/restrictions on sensitive changes post-recovery per risk policy.
- Helpdesk scripts never ask for passwords, OTPs, recovery codes, or private keys.
- Log actor, approver, evidence type, and decision.
- Detect bursts of recovery requests, contact changes, and back-to-back enrollments.

Never use guessable security questions or public personal info as primary evidence. Never treat an attacker knowing a name, birth date, or HR details as proof of account ownership.

## 18. Revoking Sessions, Tokens, and Credentials After Recovery

When an account recovers due to a lost or suspected compromised factor, assess prior access paths:

- Revoke lost or suspected copied factors.
- Revoke the current session or all sessions per policy.
- Revoke related refresh token families and OAuth grants if needed.
- Increment security epoch/version to invalidate old sessions/tokens per architecture.
- Inspect newly added passkeys, API keys, certificates, and recovery methods.
- Verify revocation propagation across all regions/resource servers.
- Do not restore old sessions from snapshots or stale caches.

Not every recovery requires logging out all devices; base the decision on evidence and impact. However, if a factor was compromised or account takeover is suspected, broader revocation is usually necessary.

## 19. Notifications After Enrollment and Recovery

Security notifications should go to previously verified channels:

- New factor added or removed.
- Recovery requested, approved, denied, or completed.
- Sessions/tokens revoked.
- Recovery methods or contacts changed.
- New set of recovery codes created.

Messages should state only the event, timestamp, application, and how to report. Never send OTPs, recovery codes, TOTP seeds, private keys, or bearer recovery tokens. Links in emails must use official domains; sensitive actions must open the app and verify rather than trusting a click alone.

If the notification provider fails, keep events in a durable queue and retry idempotently. Never treat notification delivery as proof the user read or approved the change.

## 20. Session Freshness and Step-Up

Enrollment and recovery can alter how an entire account authenticates. Therefore:

- Check authentication time and assurance of the current session.
- Require step-up before adding/removing factors if policy dictates.
- Bind step-up to a specific purpose, e.g., `add_totp` or `remove_passkey`.
- Challenges have short TTLs and are single-use.
- Do not accept an old session solely because the cookie remains valid.
- After security changes, evaluate whether other sessions should be revoked.

Session freshness must rely on server-verified timestamps, never browser timestamps. A session may be valid by expiry yet lack sufficient freshness for sensitive factor changes.

## 21. Pseudocode: TOTP Enrollment and Recovery Codes

The pseudocode below illustrates transactions and state changes. It does not replace tested TOTP, WebAuthn, KMS libraries, or identity systems.

~~~text
beginTotpEnrollment(principal, session):
    require session.isValid
    require session.principal == principal.id
    require session.isFreshFor("add_totp")

    tx = createOneTimeTransaction(
        principal = principal.id,
        purpose = "totp_enrollment",
        expiresAt = now + shortTtl
    )
    secret = CSPRNG()
    encryptedSecret = envelopeEncrypt(secret, kmsKeyVersion)
    savePendingFactor(tx.id, encryptedSecret)
    return provisioningUriForCurrentAuthenticatedSession(tx, secret)

verifyTotpEnrollment(tx, submittedCode):
    require tx.isPending and not tx.isExpired
    factor = loadPendingFactor(tx)
    step = verifyTotpWithinAllowedWindow(factor.secret, submittedCode)
    require step.valid
    atomically:
        require tx.status == "pending"
        require step > factor.lastAcceptedStep
        activateFactor(factor.id)
        consumeTransaction(tx.id)
        appendAudit("factor.enrolled", factor.reference)
    return success

createRecoveryCodes(principal, freshSession):
    require freshSession.isFreshFor("create_recovery_codes")
    codes = generateIndependentHighEntropyCodes(count = policy.codeCount)
    verifiers = codes.map(code => keyedVerifier(code))
    atomically:
        revokeUnusedRecoveryCodeSet(principal)
        storeRecoveryVerifiers(principal, verifiers, unused = true)
        appendAudit("recovery_codes.created", principal.reference)
    return displayOnce(codes)
~~~

In real implementations:

- TOTP secrets must be encrypted before storage and decrypted only inside authorized verifiers.
- Never store provisioning URIs or QR images in uncontrolled logs/caches.
- Enrollment transactions and counter updates must be atomic.
- `displayOnce` has no API to retrieve plaintext codes again.
- Recovery code verifiers need appropriate keyed protection and durable consumed state.
- Endpoints must defend against CSRF/session fixation and enforce rate limits.

## 22. Pseudocode: Controlled Recovery

~~~text
startRecovery(identifier):
    publicResponse = genericRecoveryResponse()
    principal = resolveIdentifierInternally(identifier)
    if principal is null:
        return publicResponse

    tx = createRecoveryTransaction(
        principal = principal.id,
        purpose = "account_recovery",
        expiresAt = now + recoveryTtl
    )
    sendMinimalNoticeToPreviouslyVerifiedChannel(principal, tx.reference)
    return publicResponse

submitRecoveryEvidence(tx, evidence):
    require tx.status == "evidence_pending"
    require tx.notExpired
    require rateLimitAllows(tx.principal)
    result = verifyEvidenceUnderPolicy(tx.principal, evidence)
    recordEvidenceTypeAndOutcome(result)  # never store reusable secret
    if not result.accepted:
        updateRecoveryState(tx, "rejected_or_pending_review")
        return genericNextStep()
    require independentApprovalIfHighRisk(tx.principal)
    approveRecovery(tx)

completeRecovery(tx, newFactorProof):
    require tx.status == "approved"
    require verifyNewFactorProof(tx.principal, newFactorProof)
    atomically:
        revokeLostOrCompromisedFactors(tx.principal)
        revokeSessionsAndRefreshFamiliesByPolicy(tx.principal)
        activateNewFactor(tx.principal, newFactorProof)
        consumeRecoveryEvidence(tx)
        incrementSecurityEpoch(tx.principal)
        markRecoveryCompleted(tx)
        appendAudit("account.recovery.completed", tx.reference)
    notifyPreviouslyVerifiedChannels(tx.principal)
    return success
~~~

Recovery evidence should record only the necessary type and outcome. Never log plaintext recovery codes, OTPs, or proofing documents in standard logs. If organizational policy requires retaining sensitive evidence, store it in an isolated store with strict retention and access controls.

## 23. Realistic Scenario: Employee Loses Phone

An employee had password + TOTP enabled on their personal phone. The phone was lost during a business trip. The employee still has a passkey on their company laptop and a set of recovery codes saved in a password manager.

### Step 1 — Intake

The user opens the official recovery page and enters their identifier. The system returns a generic message, creates a transaction if the account exists, and sends a minimal alert to a verified channel.

### Step 2 — Verification

The user verifies with their backup passkey or an unused recovery code per policy. For privileged accounts, independent approval may also be required.

### Step 3 — Containment

The system suspends/revokes the TOTP binding on the lost phone, reviews sessions on that device, and revokes tokens/sessions per policy. It keeps the trusted laptop passkey if evidence indicates it was unaffected.

### Step 4 — Re-enrollment

The user enrolls a new TOTP secret on a replacement phone, verifies the code, and generates a new set of recovery codes. The old recovery code set is consumed/revoked per policy; used codes cannot be reused.

### Step 5 — Confirmation and Monitoring

The system sends notifications to previously verified channels, displays active factors, and logs audits. The user reviews sessions/devices while the system monitors for anomalous post-recovery logins.

### What If the User Has No Passkey or Recovery Codes Left?

The transaction moves to an identity proofing/helpdesk flow. Support staff must not ask for passwords or OTPs. Independent verification, dual control for sensitive accounts, defined SLAs, and full decision audits are required. Never skip MFA merely for speed.

## 24. End-to-End Testing

| Scenario | Expected Result |
| --- | --- |
| TOTP enrollment succeeds | Secret generated, valid proof, factor becomes active. |
| Wrong/expired TOTP code | Factor not activated; rate limit and safe message applied. |
| Replay same TOTP time-step | Rejected per replay policy. |
| Enrollment transaction expires | Cannot be reused; pending factor cleaned up per policy. |
| Passkey enrollment | Challenge, origin, RP ID, and user verification checked. |
| Enrollment without session freshness | Step-up requested or rejected. |
| Generate recovery codes | Displayed once; server retains only verifiers and status. |
| Use valid recovery code | Code atomically consumed and cannot be reused. |
| Two requests use same recovery code | At most one request succeeds. |
| Non-existent recovery identifier | Public response does not disclose account existence. |
| Invalid recovery evidence | No permissions granted; transaction limited and audited. |
| Admin account recovery | Additional assurance/approval enforced per policy. |
| Lost phone | Lost factor/device revoked; other trusted factors retained per policy. |
| Recovery completes | New factor active, old sessions/tokens handled, security epoch updated. |
| Notification provider failure | Event retained/retried; does not falsely succeed recovery. |
| KMS unavailable | Does not store or verify TOTP by bypassing secret protection. |
| Stale cache after revocation | Verifier rejects old factor within propagation SLA. |
| Old snapshot restore | Newer revocation/consumed states are not rolled back. |
| Helpdesk self-approval | Blocked by separation of duties. |
| Log/trace inspection | No passwords, OTPs, seeds, recovery codes, or tokens. |
| Cross-tenant factor reference | Rejected due to tenant/principal mismatch. |

## 25. Testing Abuse and Failure Modes

Beyond happy paths, test:

- Password spraying prior to MFA challenge.
- Push bombing and accidental user approvals.
- Real-time phishing proxy relaying TOTP.
- Replaying enrollment or recovery challenges.
- Parallel submissions of the same recovery code.
- Swapping principal ID mid-enrollment.
- CSRF on adding/removing factors.
- Session fixation before and after MFA.
- Account enumeration via responses, timing, or notifications.
- Rate limit bypasses across multiple nodes/IPs.
- Helpdesk social engineering and approver collusion.
- Refresh token reuse after recovery.
- Credential status rollback from backups/caches.

Every test must specify preconditions, request sequences, expected state, and audit evidence. Never use real accounts or send mass push/SMS outside controlled test environments.

## 26. Operations, Monitoring, and Metrics

Monitor:

- MFA enrollment and completion rates.
- Factor verification failure rates by type.
- TOTP replay/clock skew signals.
- Push denies/timeouts and challenges per transaction.
- Recovery requests, approvals, rejections, expirations, and completions.
- Recovery code consumption and remaining codes.
- Unusual factor additions/removals/revocations.
- Session/token revocation propagation.
- KMS decrypt/sign errors and latency.
- Helpdesk recovery volume, approvers, and resolution times.

Never put OTPs, seeds, recovery codes, or tokens in metrics. Dashboards may use principal references/pseudonymized IDs and resolve identities only with authorization for valid cases.

### Notable Alerts

- Multiple factors added/removed in a short period.
- Recovery request followed by email/phone change and passkey addition in sequence.
- Unusual push approval after multiple denials.
- Recovery from an unfamiliar source on a privileged account.
- TOTP replay or challenge reuse.
- Session/token used after revocation.
- Out-of-process helpdesk recovery or missing approver.

## 27. Implementation Checklist

- [ ] Defined threat model, account sensitivity, and assurance targets.
- [ ] Selected suitable primary/backup factors; prioritized phishing-resistant where needed.
- [ ] Designed factor state machine and recovery state machine.
- [ ] Enrollment requires valid session, freshness, and step-up per policy.
- [ ] Challenges/transactions have entropy, TTL, purpose binding, and single-use semantics.
- [ ] TOTP secrets encrypted via envelope encryption; provisioning URIs never logged.
- [ ] Passkeys verify challenge, origin, RP ID, and user verification.
- [ ] Recovery codes randomly generated, displayed once, and atomically consumed.
- [ ] Recovery responses prevent account enumeration.
- [ ] Recovery evidence matches risk; helpdesk requires independent approval when needed.
- [ ] Recovery does not downgrade assurance or bypass account suspension.
- [ ] Post-recovery handles lost factors, sessions, refresh tokens, and security epoch.
- [ ] Notifications sent to verified channels without secrets.
- [ ] Audits record actor, subject, factor reference, decision, and outcome.
- [ ] Rate limits, abuse detection, and alerts enabled.
- [ ] Cache/revocation propagation and disaster restores tested.
- [ ] Accessibility and backup methods evaluated.
- [ ] Support runbooks, owners, escalation, and incident response in place.

## 28. Practice Deliverables

Learners should submit or present:

1. Trust boundary diagram for enrollment, login, and recovery.
2. Factor policy table by user group and sensitivity.
3. State machines for factor and recovery transactions.
4. API contracts or pseudocode for TOTP/passkey enrollment.
5. Storage design for secrets/verifiers and recovery codes.
6. Recovery playbook for lost-device scenarios.
7. Audit event schema and redacted notification samples.
8. Test matrix covering happy path, failures, replay, concurrency, and abuse.
9. Metrics/alerts and operational runbooks.
10. List of trade-offs, assumptions, and residual risks.

## 29. Evaluation Criteria

| Criterion | Meets Bar When |
| --- | --- |
| Threat model | Correctly identifies assets, actors, trust boundaries, and abuse cases. |
| Factor selection | Explains assurance and limits of each factor. |
| Enrollment | Includes step-up, challenge binding, proof verification, and atomic activation. |
| Secret handling | TOTP/recovery materials are never logged or stored plaintext outside design. |
| Replay resistance | Challenges, OTP/recovery codes, and transactions are consumed properly. |
| Recovery | Has risk-appropriate evidence, anti-enumeration, approvals, and no MFA bypass. |
| Session/token | Lost/compromised credentials trigger properly scoped revocation and propagation. |
| Audit/notification | Provides attribution and notifications without exposing secrets. |
| UX/accessibility | Clear guidance, backup factors, and user support. |
| Testing/operations | Includes test matrix, metrics, alerts, owners, and runbooks. |

Submissions fail if they only provide an OTP input screen without enrollment proofs, recovery policies, replay handling, revocation, or audit evidence.

## 30. Self-Check Questions

**Question 1.** Why is successful password entry insufficient to add a new factor?

**Hint:** The session may be hijacked or stale. Factor enrollment alters long-term account access, so it needs session freshness and step-up per policy.

**Question 2.** Why must TOTP secrets be protected like credentials?

**Hint:** Anyone with the seed can generate valid codes. Secrets must be encrypted, decrypted minimally, and never appear in logs/QR caches.

**Question 3.** How do recovery codes differ from OTPs?

**Hint:** Recovery codes are pre-issued, high-entropy, single-use backup codes; OTPs are typically generated per challenge/time or delivered over a channel.

**Question 4.** Why must recovery responses prevent account enumeration?

**Hint:** Attackers can probe the endpoint to confirm account existence and then target phishing or social engineering.

**Question 5.** When a user loses their phone, should MFA be disabled automatically?

**Hint:** No. Use backup factors or recovery evidence per policy; if proof is insufficient, escalate to identity proofing/support workflows.

**Question 6.** Why must recovery handle existing sessions and refresh tokens?

**Hint:** Attackers may have established sessions before the user recovered. Changing factors does not automatically revoke those tokens/sessions.

**Question 7.** Why should helpdesk staff not both verify and approve privileged recovery?

**Hint:** Lack of separation of duties increases insider abuse and social engineering risk; independent approval and audit are required.

## 31. Key Takeaways

**Setting up MFA and recovery is a credential lifecycle process, not two disconnected features.** Enrollment must bind to a sufficiently fresh session, challenges need purpose/TTL/single-use semantics, and proofs must be verified before factors activate. TOTP seeds, passkey metadata, and recovery codes must be protected appropriately; recovery codes are shown once and consumed atomically. Recovery must use risk-based evidence, resist account enumeration/social engineering, enforce independent approval when needed, and never downgrade assurance solely due to device loss. Afterward, handle old factors, sessions, refresh tokens, security epochs, audits, and notifications. Consider the flow complete only when the new factor works, old credentials are properly revoked, and all verifiers reflect the updated state.
