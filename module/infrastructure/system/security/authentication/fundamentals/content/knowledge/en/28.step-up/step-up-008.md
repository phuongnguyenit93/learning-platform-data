# Step-up recovery — Recovering securely when elevated authentication cannot be completed

## 1. What is step-up recovery?

**Step-up authentication** requires users to provide stronger or fresher authentication evidence before performing a sensitive action. **Step-up recovery** is the workflow that enables users to continue legitimate access when they cannot complete the elevated authentication step—for example, losing a passkey device, a dead phone battery, an out-of-sync TOTP app, or an unavailable push authenticator.

Example: an employee logged into an HR system with a password and TOTP earlier in the day. When changing their payroll deposit account, the application requests recent passkey authentication. The user lost the phone holding their passkey. The system needs a sufficiently trustworthy recovery workflow so the user can prove account control, re-enroll a strong method, and complete step-up again. The system must never automatically drop the authentication requirement simply because the user lacks the device.

Within the **Step-up** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this topic connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners must design recovery flows with clear trust boundaries, defending against phishing, replay, social engineering, and abuse of support workflows.

**Step-up recovery is not bypassing step-up.** It restores the ability to prove identity and achieve the required assurance level. Post-recovery, the application must re-evaluate the authentication context and require step-up for the pending action per the original policy.

## 2. Distinguishing step-up, reauthentication, and account recovery

These terms are related but not synonymous:

| Workflow | Goal | Example |
| --- | --- | --- |
| **Step-up authentication** | Elevate assurance level or refresh evidence before an action. | Requiring a passkey before changing payroll details. |
| **Reauthentication** | Re-verify the user, potentially using the current factor. | Re-entering password or confirming passkey because session is stale. |
| **Step-up recovery** | Restore the ability to complete step-up when the required method is unavailable. | Using a backup passkey or recovery code to restore an authenticator. |
| **Account recovery** | Restore account control when the user cannot log in or lost primary credentials. | Recovery flow with identity proofing and risk checks. |
| **Factor replacement** | Replace a lost/broken authenticator with a new one. | Revoking passkey on lost device, enrolling a new key. |

A recovery code can assist account/factor recovery, yet entering that code does not automatically prove the user satisfies every assurance level demanded by a sensitive operation. Policy must define which factors recovery evidence can restore, under what conditions, and whether additional strong authentication is required.

## 3. Why can step-up fail?

Not every failed step-up indicates an account is under attack. Causes can be categorized as:

| Cause category | Example | Initial handling |
| --- | --- | --- |
| **Device unavailable** | Lost phone, broken security key, dead battery. | Check backup authenticators or initiate approved recovery. |
| **Technical authenticator error** | TOTP clock drift, push not arriving, browser lacks WebAuthn support. | Display safe troubleshooting guidance; never auto-downgrade assurance. |
| **User lost control of factor** | Switched phone, lost SIM, lost security key. | Verify via registered independent method or recovery process. |
| **Context fails policy** | Authentication too old, mismatched ACR, missing required claim. | Request IdP reauthentication/step-up per protocol. |
| **Risk signals** | Anomalous login, new device, multiple failures. | Pause, assess risk, and potentially escalate to enhanced verification. |
| **Service outage** | IdP, session store, or notification service temporarily down. | Report temporary error and allow controlled retry; never fail-open. |

The UI should distinguish retryable technical errors from scenarios needing recovery. Never disclose information helping attackers enumerate factors on other accounts or guess credential states.

## 4. Trust boundary model

Step-up recovery typically involves the RP application, IdP, authenticators, recovery service, notification channels, and support staff. Each party may perform only its authorized duties:

~~~mermaid
flowchart LR
    U["User"]
    RP["Application / RP<br/>holds pending action"]
    IDP["IdP / Authenticator service<br/>verifies step-up"]
    REC["Recovery service<br/>verifies recovery evidence"]
    REG[("Credential registry<br/>factor status")]
    AUD[("Audit / risk signals")]
    HELP["Helpdesk / approver"]
    U <--> RP
    RP <--> IDP
    RP -->|"Create recovery transaction"| REC
    REC <--> REG
    REC --> AUD
    HELP -->|"Verify per procedure"| REC
    REC -->|"Bound recovery outcome"| RP
    IDP -->|"Verified authentication context"| RP
~~~

The RP decides which action is pending and what assurance level is required. The IdP verifies credentials and issues authentication context. The recovery service verifies recovery evidence, manages factor status, and logs audits. Helpdesk may only assist under verified procedures and cannot unilaterally declare a user passed MFA.

Never trust client-submitted flags such as `step_up_passed=true`, `recovered=true`, or `device_trusted=true`. Recovery results must be stored and verified server-side, bound to principal, tenant, session, purpose, and transaction.

## 5. Preserving the pending action throughout recovery

When a user requests a sensitive action, the application should create a bound pending transaction:

- Verified principal and tenant.
- Specific resource and action.
- Critical transaction contents or parameters, or a hash/version to detect modification.
- Initiating session and current assurance level.
- Required assurance, expiry, and policy version.
- Random, single-use state/transaction ID.

For example, if a user starts changing their payroll deposit account and then must recover their passkey, the system must preserve the exact pending change request. Post-recovery, the user must review the payroll details and confirm again. Never allow another transaction to be substituted into the same transaction merely because recovery finished.

### Do not auto-execute action after recovery

Recovery only restores the ability to authenticate. Afterward:

1. Verify the recovery transaction completed.
2. Enroll or restore the authenticator per policy.
3. Generate a new authentication event and verify context.
4. Perform dedicated step-up for the pending resource/action.
5. Re-check authorization and data state right before commit.

This prevents recovery from being used as a shortcut to bypass transaction authentication.

## 6. Choosing recovery methods by assurance

No single recovery method suits all accounts. Evaluate evidence trustworthiness, takeover exposure, and consequences if an attacker succeeds in recovery:

| Method | When potentially appropriate | Limitations to evaluate |
| --- | --- | --- |
| **Backup passkey/security key** | User enrolled multiple independent authenticators. | Backup device can also be lost; must verify credential remains active. |
| **One-time recovery codes** | User generated and stored codes prior to incident. | Bearer secret; can be copied or stored insecurely. |
| **Another registered authenticator** | Backup TOTP or push still under user control. | May share dependency on one device/channel or lack phishing resistance. |
| **Organization-managed device** | Has MDM, device identity, and employee verification flow. | Managed device alone does not prove the person holding it is the account owner. |
| **Helpdesk/administrator recovery** | User lost all factors and needs an approver-backed flow. | Prone to social engineering, impersonation, and insider abuse. |
| **Time-delayed recovery** | High-risk changes needing window for detection and dispute. | Unsuitable for all emergencies; requires notifications and controlled exceptions. |

Policies need an **assurance floor**: the minimum assurance level recovery must meet. If available evidence fails this floor, the system can defer or deny the sensitive action while directing the user to official support channels.

## 7. Recovery via backup authenticator

This is usually the least complex recovery path if the user previously enrolled another passkey or security key:

1. User selects a backup method listed on the account.
2. Server verifies the credential ID belongs to the exact principal/tenant and remains active.
3. Generate a fresh challenge bound to the recovery/step-up transaction.
4. User performs WebAuthn assertion or corresponding evidence.
5. Server verifies challenge, origin, RP ID, signature, and credential status.
6. Create new authentication event; evaluate assurance per policy.
7. If the old device was lost, revoke that credential after verifying permissions and notifying.

Never let the client submit an arbitrary credential ID to pick an account. The server must retrieve the authenticator list belonging to the verified principal and verify cryptographic evidence.

## 8. Recovery via recovery codes

Recovery codes should be generated **before the user loses a factor**, during MFA setup or account security management:

- Each code has strong entropy and is single-use.
- Server stores an appropriate verifier/hash; never store plaintext codes unless required.
- Codes are displayed once and users are instructed to store them safely.
- Upon use, a code is atomically consumed to prevent two concurrent requests from using the same code.
- Generating a new set invalidates old sets.
- Using a recovery code emits an audit event and notifies the account owner.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant R as Recovery service
    participant D as Credential store
    U->>A: Choose to use recovery code
    A->>R: Send transaction ID + code
    R->>D: Look up verifier by principal
    R->>R: Check expiry, purpose, attempts
    R->>D: Consume code atomically
    D-->>R: Consume succeeded
    R->>R: Record recovery event
    R-->>A: Valid recovery evidence
    A-->>U: Require enrolling/verifying new authenticator
~~~

A recovery code only proves the user possesses a previously issued backup secret. Depending on policy, it may authorize starting factor replacement without necessarily being sufficient to complete a high-risk action. Never display already-used codes, never transmit codes over support email/chat, and never let helpdesk staff ask users to read codes aloud.

## 9. Helpdesk and approver-backed recovery

When a user loses every authenticator, support workflows may be required. This is a high-risk boundary because attackers can impersonate employees or pressure helpdesk staff.

A controlled workflow should:

1. User opens a request through an official support portal or verified channel.
2. Helpdesk verifies identity via organization-approved independent sources; never rely solely on email/phone that an attacker might control.
3. Request records a reference ID, principal, tenant, rationale, and recovery scope; never contains secrets.
4. Sensitive operations require independent approval/dual control if mandated by policy.
5. Recovery tokens or invitations are short-lived, bound to the exact account and purpose, and single-use.
6. User enrolls a new authenticator and verifies evidence prior to activation.
7. System revokes lost factors, related sessions/tokens per policy, and notifies via independent channels.
8. Audit actor, approver, timestamp, and outcome.

Helpdesk must never ask for passwords, OTPs, recovery codes, or private keys. Never accept requests to change recovery phone/email based solely on an incoming phone call. If evidence is insufficient, deny or escalate to higher-assurance verification.

## 10. Waiting periods, notifications, and dispute rights

For high-risk changes, systems may enforce a waiting period before a new authenticator can be used for sensitive operations. Waiting periods give account owners time to detect unauthorized changes:

- Send notifications via previously registered channels, not only the channel just modified.
- Display device, timestamp, and factor type added/removed without leaking secrets.
- Provide a button to report/lock recovery if the user did not initiate the request.
- Enforce waiting periods or restrict sensitive transactions post-recovery per risk policy.
- Never send recovery codes, QRs, secrets, or tokens in notifications.

Waiting periods do not replace identity verification. They serve as damage-containment and detection controls, balanced against UX and urgent scenarios.

## 11. Sessions, tokens, and credentials post-recovery

Recovery can indicate that old credentials or sessions are no longer under control. The system must decide which states require revocation:

| Asset | Potential action needed |
| --- | --- |
| Lost authenticator | Mark revoked; reject any new assertions/OTPs from that credential. |
| Used recovery code | Consume once; cannot be reused. |
| Active sessions | Revoke suspected hijacked sessions or all sessions per incident policy. |
| Refresh token family | Revoke when tokens may be exposed or minted from a compromised session. |
| Access tokens | Rely on short TTLs, introspection/denylist, or revocation mechanisms if early cutoff is needed. |
| Recovery transaction | Complete, cancel, or expire; never reuse challenge. |
| New credential | Active only after verification; record timestamp and recovery source. |

Revoking a passkey or TOTP secret does not automatically invalidate all previously issued sessions/tokens. Explicit policy links are required between credentials, authentication events, sessions, and tokens.

Post-recovery, the application may force logout of old sessions and establish a new session. If preserving certain sessions to avoid disruption, clearly define rationale, limits, and risk checks.

## 12. Preventing assurance downgrade during recovery

A system might advertise phishing-resistant passkeys yet let users switch to email OTP or security questions when a passkey fails. Attackers will target the weakest recovery branch.

Principles:

- Define an assurance floor for each action category and account tier.
- Never auto-downgrade from passkey/WebAuthn to SMS/email solely because an authenticator failed.
- Recovery must carry sufficiently strong independent evidence or equivalent approval workflows.
- If recovery only permits restoring factors, require re-enrollment and step-up before executing the original action.
- Modifying recovery methods requires step-up and notification.
- Never allow support to override assurance without dual control, rationale, and auditing.

If no trustworthy recovery method exists, the safe choice may be deferring the sensitive operation and requiring identity verification through an official process. Availability must never be maintained by silently dropping core controls.

## 13. Attacks targeting step-up recovery

| Risk | Scenario | Control |
| --- | --- | --- |
| **Recovery phishing** | Attacker sends spoofed page asking for recovery code or OTP. | Use official domains/channels, never ask for codes via support, send transaction notifications. |
| **Helpdesk social engineering** | Attacker impersonates employee requesting MFA reset. | Independent verification, dual control, auditing, and support training. |
| **SIM swap** | Attacker hijacks phone number and uses SMS recovery. | Do not use SMS as sole recovery for high-assurance accounts. |
| **Email account takeover** | Attacker compromises mailbox and resets factors. | Independent channels, recovery assurance, and distrusting newly altered emails. |
| **Recovery code replay** | Used code resubmitted or two requests consume concurrently. | Single-use, atomic consume, and transaction binding. |
| **Transaction substitution** | Recovery finishes yet pending action/resource is swapped. | Bind recovery to transaction/action; re-confirm contents prior to commit. |
| **Session hijack** | Attacker uses weak session to initiate recovery. | Existing step-up, risk checks, session binding, and notification. |
| **Factor downgrade** | Switching to weaker method to bypass policy. | Assurance floor and change approvals. |
| **Recovery token theft** | Support token is long-lived or multi-use. | Short TTL, purpose/account binding, single-use, and omit from URLs/logs. |
| **Race condition** | Two concurrent recovery requests activate two authenticators. | Atomic state transitions, unique constraints, and idempotency. |
| **Insider abuse** | Support agent arbitrarily adds factor or bypasses controls. | Least privilege, dual control, immutable audits, and alerts. |
| **Notification suppression** | Attacker alters notification channel first, then recovers. | Notify via old/independent channel and delay sensitive changes. |

## 14. Pseudocode: bound recovery without bypassing step-up

The following pseudocode describes conceptual logic and does not replace vetted cryptographic or identity proofing implementations:

~~~text
beginStepUpRecovery(session, pendingActionId):
    principal = requireActivePrincipalFromSession(session)
    action = loadPendingAction(pendingActionId)
    require action.principalId == principal.id
    require action.tenantId == principal.tenantId
    require action.status == "awaiting_step_up"
    require session.status == "active"
    require recoveryPolicyAllows(principal, action)

    tx = createOneTimeTransaction(
        principalId = principal.id,
        tenantId = principal.tenantId,
        sessionId = session.id,
        actionId = action.id,
        purpose = "step_up_recovery",
        requiredAssurance = action.requiredAssurance,
        expiresAt = shortExpiry()
    )
    return tx.publicReference

completeRecovery(txId, recoveryEvidence):
    tx = loadTransaction(txId)
    require tx.status == "pending"
    require tx.notExpired
    require recoveryEvidenceMatchesPrincipalAndPurpose(recoveryEvidence, tx)
    require riskPolicyAllows(recoveryEvidence, tx)
    require atomicallyConsumeRecoveryEvidence(recoveryEvidence)

    atomically:
        markRecoveryTransaction(tx, "verified")
        revokeLostFactorsIfConfirmed(tx.principalId)
        createFactorReplacementPendingIfRequired(tx.principalId)

    notifyThroughPreviouslyVerifiedChannel(tx.principalId)
    return recoveryVerifiedButActionStillPending()

resumeSensitiveAction(txId, newAuthenticationContext):
    tx = loadTransaction(txId)
    require tx.status == "verified"
    require tx.notExpired
    require newAuthenticationContext.issuerIsTrusted
    require newAuthenticationContext.principalId == tx.principalId
    require newAuthenticationContext.meets(tx.requiredAssurance)
    require newAuthenticationContext.isFresh
    require actionStillMatchesOriginalTransaction(tx.actionId)
    require currentAuthorizationAllows(tx.principalId, tx.actionId)

    atomically:
        markTransactionConsumed(tx)
        executeOrAuthorizePendingAction(tx.actionId)
    return success()
~~~

In real implementations:

- Recovery evidence must be verified by a dedicated verifier; never trust client-submitted flags.
- `atomicallyConsumeRecoveryEvidence` must prevent two concurrent requests from using the same code.
- Transactions must bind principal, tenant, session, action, resource, purpose, and expiry.
- Do not issue high-assurance context solely because a recovery code was valid; require verifying a new authenticator or matching recovery policy.
- Action contents, state, and permissions must be re-checked right before commit.
- Dependency errors must never transition recovery state to verified or action state to completed.

## 15. Real-world scenario: losing a passkey before a sensitive transaction

An employee logged into a finance app with a passkey in the morning. In the afternoon, they request to change their payroll deposit account; policy requires a passkey or equivalent phishing-resistant method within the last few minutes. The employee lost the phone holding their passkey.

### Assessment

| Check | Status | Decision |
| --- | --- | --- |
| RP session | Active | Can continue recovery workflow, insufficient for transaction. |
| Old authentication context | Passkey but expired freshness | Fails freshness. |
| Primary passkey | No longer controlled | Mark for revocation upon verification. |
| Backup passkey | Enrolled on a separate security key | Can be used for recovery/step-up authentication. |
| Recovery code | Present, unused | Fallback if security key unavailable per policy. |
| Account change action | Pending | Do not execute prior to new step-up. |

### Workflow

1. Application keeps the account change request in pending status, bound to principal and submitted data.
2. User chooses the registered backup passkey/security key.
3. Server creates a new challenge and verifies origin, RP ID, signature, and credential status.
4. If policy passes, system records a new authentication event; revokes the passkey on the lost phone upon confirmation.
5. Application rotates session ID, updates verified context, and requires re-confirming payroll details.
6. Authorization policy is re-checked prior to commit.
7. System sends notifications about the revoked factor and the backup factor used.

If no backup factor remains, the employee must go through helpdesk recovery. The system may enforce a waiting period and restrict sensitive transactions until a new passkey is enrolled and satisfies assurance policy. This introduces delay, yet prevents device loss from becoming an attacker opportunity.

## 16. Testing step-up recovery

| Scenario | Expected result |
| --- | --- |
| User has an active backup authenticator | Can verify and proceed with step-up per policy. |
| Valid, unused, unexpired recovery code | Consumed once; starts allowed factor replacement or recovery action. |
| Used or expired recovery code | Reject; make no credential/session changes. |
| Two requests use same recovery code concurrently | Only one request consumes successfully. |
| Client swaps principal/tenant/action ID | Server rejects due to transaction binding mismatch. |
| Expired recovery transaction | Reject and require starting over. |
| Session revoked while recovery is running | Do not complete recovery via old session; require re-verification per policy. |
| Helpdesk lacks sufficient evidence or missing approver | Do not issue recovery token/activate factor. |
| Recovery token replayed | Reject; token already consumed or expired. |
| New passkey registration incomplete | Do not mark active and fail step-up. |
| Recovery completed yet action changed | Require new confirmation/transaction; do not execute different action. |
| Account locked mid-recovery | Cancel or suspend transaction per policy. |
| Notification service error | Do not weaken controls; retry/log per policy and do not report complete if notification is mandatory. |
| Lost old credential revoked | Assertions/OTPs from old credential rejected. |
| Old sessions/tokens remain active post-recovery | Revoke or restrict per defined policy; never assume automatic invalidation. |

### Operational checks

- Verify notifications go to channels verified prior to recovery.
- Verify helpdesk dual control and auditing.
- Verify logs do not record recovery codes, OTPs, tokens, QRs, or private keys.
- Measure recovery completion time, failure rates, and suspected fraud cases.
- Verify users can cancel requests and know how to contact official support.
- Verify policy disallows fallbacks weaker than the assurance floor.

## 17. Step-up recovery design checklist

- [ ] Distinguish step-up, reauthentication, factor replacement, and account recovery.
- [ ] Keep sensitive actions in pending status; recovery does not auto-execute actions.
- [ ] Bind transactions to principal, tenant, session, purpose, action/resource, and expiry.
- [ ] Define assurance floor and allowed recovery methods per action category.
- [ ] Prioritize enrolled, active backup authenticators.
- [ ] Enforce high-entropy recovery codes, single-use, protected verifiers, and atomic consumption.
- [ ] Helpdesk uses independent verification, dual control, and least privilege by risk.
- [ ] Recovery tokens are short-lived, purpose-bound, account-bound, and omitted from URLs/logs.
- [ ] Notifications sent to previously verified channels with dispute capability.
- [ ] Revoke lost authenticators and related sessions/tokens per policy.
- [ ] New factors activate only after registration verification; never use pending factors for step-up.
- [ ] Post-recovery, generate new authentication context and re-evaluate freshness/assurance.
- [ ] Re-check authorization and action data right before commit.
- [ ] Never silently fall back to SMS/email or password when policy mandates strong methods.
- [ ] Test replay, CSRF, IDOR, race conditions, social engineering, and service failures.

## 18. Self-check questions

**Question 1.** Why must step-up recovery not automatically permit the pending action?

**Hint:** Recovery restores the ability to authenticate; the action still requires an authentication context meeting policy and re-verified authorization.

**Question 2.** Is a valid recovery code always equivalent to a phishing-resistant passkey?

**Hint:** No. A recovery code is a backup bearer secret; policy must define whether it permits factor recovery or what assurance it achieves.

**Question 3.** Why should helpdesk not rely solely on an email or phone number supplied by the caller?

**Hint:** Channels could be compromised or modified; independent verification sources, approvals, and auditing are required.

**Question 4.** Why notify via channels verified prior to recovery?

**Hint:** If an attacker just changed contact channels, notifying the new channel would not alert the account owner to unauthorized activity.

**Question 5.** When a passkey is lost, should systems automatically switch to SMS OTP?

**Hint:** Not if SMS fails the assurance floor. A backup factor or approved recovery workflow is required.

**Question 6.** Why must recovery transactions bind to action/resource?

**Hint:** Prevents transaction substitution, where recovery for one action is abused to carry out a different action.

**Question 7.** Does revoking a lost passkey automatically invalidate all previously created sessions?

**Hint:** No. Credentials, sessions, and tokens have independent lifecycles; linked revocation policies and verifier checks are needed.

## 19. Takeaways

**Step-up recovery restores the ability to reach required authentication levels when an authenticator is unavailable, yet it is never a shortcut bypassing step-up.** Systems must keep sensitive actions pending, bind recovery to the exact principal/session/action, rely on trustworthy backup factors or recovery evidence, defend against replay and social engineering, and enroll/verify new authenticators. Post-recovery, the application must receive a new authentication context, evaluate freshness/assurance, and re-check authorization prior to executing the action. Secure recovery also encompasses revoking lost credentials, managing related sessions/tokens, notifying via independent channels, and comprehensive auditing.
