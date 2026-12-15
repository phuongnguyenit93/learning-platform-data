# Step-Up Assurance Levels

## 1. The Problem: Sufficient Evidence for What?

In the **Step Up Verification** chapter of the account recovery module, step-up is the requirement for additional evidence when existing evidence does not meet the conditions of an operation. The goal is not to increase the number of verification screens, but to prevent someone holding partial access from turning that access into full control of the account.

For example, Lan loses the phone containing her TOTP app but still remembers her password. The person entering the right password might be Lan, or it might be someone who obtained the password via phishing. If the system allows disabling MFA immediately after entering the password, the recovery mechanism has opened a bypass around the lost factor. If the system always requires the TOTP code from the lost phone, the legitimate user cannot complete the flow.

The design must answer three questions simultaneously:

1. What does the existing evidence confirm, and how could it have been compromised?
2. What assurance level does the upcoming operation require?
3. If normal evidence cannot be provided, which recovery branch still satisfies policy?

After this lesson, learners can distinguish authentication assurance from recovery authorization, define operation-specific step-up conditions, and design the transition from a recovery session to a regular usage session.

## 2. Separating Four Commonly Conflated Concepts

| Concept | Question to Answer | Example in Recovery |
| --- | --- | --- |
| Authentication assurance | To what extent does this authentication prove control over an authenticator? | A bound passkey is used to sign a challenge and verify the user |
| Identity proofing | Through what process was the claimed identity verified? | Re-matching against records verified when the account was opened |
| Risk | Are there signs of impersonation, fraud, or takeover? | Changing the phone number and immediately requesting MFA replacement from a new device |
| Authorization | Is this subject permitted to perform this specific operation in the current state? | Permitted to add a replacement factor, but not yet to export data or transfer funds |

These pillars can support one another, but they do not replace one another. A strongly authenticated session can still be restricted because the account is under takeover investigation. An identity-proofed record also does not prove that the person holding a cookie is the account owner.

**Contextual signals are not authentication factors.** Familiar IPs, device-recognition cookies, and access history can influence branch selection; they do not by themselves prove the requester controls an authenticator.

One way to express the application's decision is:

~~~text
ALLOW(operation) =
    correct_account_and_scope
    AND accepted_evidence
    AND fresh_evidence
    AND trustworthy_binding_origin
    AND recovery_state_permits
    AND risk_constraints_satisfied
~~~

This is a lesson design model, not a scoring formula or a standard's definition of an AAL.

## 3. Reading AAL1, AAL2, and AAL3 Correctly

NIST SP 800-63B-4 distinguishes AALs as follows:

| Level | Condensed Meaning |
| --- | --- |
| AAL1 | Basic assurance of authenticator control; single-factor allowed |
| AAL2 | Two different factor types, using a protocol meeting this level's requirements |
| AAL3 | Phishing-resistant cryptographic authentication, non-exportable private key, combined with an activation factor or password |

This is only an orientation; proper evaluation requires checking the full requirements for authenticators, verifiers, and sessions. AAL2 must offer a phishing-resistant option; not every AAL2 authentication method is phishing-resistant. Fraud signals do not change the AAL. See [NIST: Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

Do not infer an AAL from UI labels. An "enhanced verification" button, three OTP entries, or a "secure device" badge are not sufficient to conclude a specific level. If a product has not been fully evaluated, record the exact verified properties—such as "passkey with user verification"—rather than self-labeling it AAL3.

In this lesson's policy, when using a passkey as MFA evidence, the backend must verify user verification; a touch confirming user presence does not by itself add a second factor. Using a PIN or biometrics at the authenticator does not mean the backend needs to collect that PIN or biometric template. Reference [OWASP: Passkeys in MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#passkeys).

## 4. Recovery Conditions Are Not the Login's AAL

There are two paths to distinguish:

- **An authenticator meeting the requirements is still available:** perform authentication or reauthentication with that authenticator to authorize the operation.
- **Required authenticators are lost:** apply the pre-designed recovery policy to decide whether to allow binding a replacement authenticator.

According to NIST, account recovery with authentication capability up to AAL2 requires one of three options: two recovery codes from two different methods; one recovery code combined with a bound single-factor authenticator; or repeated identity proofing if the account was previously identity-proofed. Two codes from the same saved code set are not two different methods. An account without prior identity proofing does not have a repeated identity proofing branch as a substitute. See [NIST: Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery).

An application may build its own policy after risk analysis, but it must describe that policy accurately for what it is. Do not call every email-sending step "achieving AAL2," and do not claim NIST compliance simply for adopting part of the example above.

Key point in the implementation flow:

~~~text
Accepted recovery evidence
    → restricted grant to bind a replacement factor
    → authenticate using the newly bound factor as required
    → evaluate remaining active restrictions
    → issue corresponding session and permissions
~~~

Successfully binding a new key only proves the actor controls the new key. The validity of attaching that key to the account still depends on the prior recovery decision.

## 5. Building Requirement Profiles per Operation

The names below are **illustrative internal policy profiles**, not new NIST levels and not one-to-one mappings to AAL1–AAL3.

| Profile | When Used | Key Conditions | Grantable Permissions |
| --- | --- | --- | --- |
| RECOVERY_START | Intake request | Traffic controls and non-enumerating responses | Initialize transaction, view general instructions |
| RECOVERY_EVIDENCE | Collect evidence | Evidence bound to right transaction, right account, unexpired | Add evidence or view limited progress |
| AUTHENTICATOR_REBIND | Replace lost factor | An acceptable policy recovery combination or reauth with a usable factor | Bind the exact approved factor type |
| RECOVERY_EXIT | Exit recovery state | Recovery completed, appropriate authentication, revocation and remaining conditions handled | Issue usage session with permitted scope |
| SENSITIVE_ACTION | Perform sensitive task post-recovery | Fresh evidence meeting separate requirements; no relevant active restrictions | Perform the exact requested task |

Do not compare these names with greater-than or less-than operators. A grant for AUTHENTICATOR_REBIND does not imply SENSITIVE_ACTION permission. Someone permitted to re-enroll MFA is not automatically permitted to change contact email, export data, or create API keys.

### 5.1. Illustrative Operation Matrix

| Operation | Evidence or Conditions to Consider | What the System Must Avoid |
| --- | --- | --- |
| Submit forgot-password request | Bulk-submission protection, generic response | Locking the account merely because someone submitted a request |
| Set new password | Valid reset token, account policy, MFA if still applicable | Assuming changing password simultaneously allows dropping MFA |
| Replace lost TOTP | Eligible recovery branch or suitable backup authenticator | Using password alone as authorization to delete TOTP |
| Add replacement passkey | Granted binding permission, registration verification, account scope | Using the newly added passkey to retroactively justify that same recovery |
| Change recovery email or number | Separate grant for channel change, check change history and risk | Allowing channel change and immediately using that same channel to prove prior ownership |
| Export data or change admin roles | Fresh step-up commensurate with impact and role | Reusing the MFA-replacement grant for another operation |

This is a matrix for a hypothetical application. Real products must specify accepted combinations instead of vague phrases like "verify further."

### 5.2. Distinguishing Baseline Requirements from Risk Handling

Policy can require baseline evidence for an operation and add conditions when suspicious signals appear. For example:

~~~text
Baseline requirement: approved recovery branch for MFA replacement.
New device: require an additional check or route to controlled review.
Recently changed recovery channel: do not use that channel as independent historical evidence.
No anomalous signals: must still satisfy the baseline requirement.
~~~

Do not use a "low risk" score to compensate for missing mandatory evidence. Conversely, high-risk signals may lead to review rather than automatically increasing OTP counts, because adding OTPs on an already compromised channel does not address the root cause.

## 6. Evaluating Evidence Quality

An evaluation engine should not merely count successful verifications. Each piece of evidence needs concrete semantics.

| Attribute | What Must Be Known? | Example Failure If Ignored |
| --- | --- | --- |
| Evidence type | Password, passkey assertion, recovery code, or identity-proofing decision? | Calling every result "OTP succeeded" |
| Binding origin | Was the authenticator bound beforehand or newly added during recovery? | Attacker creates a new factor and uses it as prior evidence |
| Scope | Which account, tenant, transaction, and operation does it belong to? | Using evidence from transaction A for transaction B |
| Freshness | When was it verified, and is it still valid for the current request? | Session is alive, but strong authentication is too stale |
| Reusability | Single-use, multi-use, or valid only for one challenge? | Replaying a code to request multiple grants |
| Dependency domain | Do pieces of evidence share dependence on one mailbox, phone, or sync vault? | Two channels look different but are both lost when one cloud account is compromised |
| Revocation state | Was it reported lost, replaced, or disabled after verification? | Using evidence revoked before commit |

**Factor-type independence** and **compromise-point independence** are two distinct checks. Two steps that both rely on a mailbox do not create two factor types merely because they use two separate codes. Conversely, even a combination with different factor types still requires analyzing whether they can be lost or stolen together.

For instance, a password just reset via email and another code sent to that same mailbox share a common authority source in the transaction. Policy must not treat the presence of two input boxes as independent evidence.

### 6.1. Do Not Substitute Waiting for Evidence

A waiting period can create an opportunity to detect and dispute a change. It does not prove the waiting party is the account owner. In this model, a request lacking evidence still lacks evidence after waiting long enough.

When applying a waiting period, clearly define start conditions, cancellation events, restricted permissions, and how to handle a user reporting they did not initiate the request. A timer in the browser is insufficient; state must be managed by the backend.

## 7. Designing Recovery Transactions and Step-Up Grants

In the following model, the backend manages three distinct objects:

- **Recovery transaction:** state of the entire recovery request.
- **Verified evidence:** verification result recorded by a trusted verifier.
- **Step-up grant:** short-lived permission to perform a specific operation.

A grant is the output of a policy decision, not an input piece of evidence. The client cannot self-issue a grant by submitting the count of completed factors.

### 7.1. Evidence Record

The example data below is created by the backend after the verifier validates an assertion; values are illustrative only:

~~~json
{
  "evidenceId": "ev-51",
  "tenantId": "tenant-a",
  "accountId": "account-42",
  "recoveryTransactionId": "rec-8",
  "kind": "EXISTING_PASSKEY_ASSERTION",
  "authenticatorId": "credential-7",
  "bindingOrigin": "PREEXISTING",
  "verifiedAt": "2026-11-23T02:00:00Z",
  "userVerification": true,
  "challengeId": "challenge-16",
  "verifier": "webauthn-service",
  "policyVersion": "recovery-v3"
}
~~~

Do not let the browser self-report fields like userVerification, bindingOrigin, or verifiedAt and persist them as truth. The verifier must validate the protocol outcome and link it to the issued challenge before recording evidence.

An authenticator added right before the transaction started is also not automatically trustworthy. Evaluating origin requires event history, suspected compromise timestamps, and the decision chain that authorized the binding, rather than merely checking "created a few seconds before the transaction."

### 7.2. Grant Record

A grant permitting factor replacement may include:

~~~json
{
  "grantId": "grant-19",
  "tenantId": "tenant-a",
  "accountId": "account-42",
  "recoveryTransactionId": "rec-8",
  "recoverySessionBinding": "binding-12",
  "action": "BIND_REPLACEMENT_AUTHENTICATOR",
  "parametersDigest": "digest-of-immutable-prepared-operation",
  "evidenceIds": ["ev-51"],
  "policyVersion": "recovery-v3",
  "securityVersion": 17,
  "issuedAt": "2026-11-23T02:00:05Z",
  "expiresAt": "2026-11-23T02:03:05Z",
  "state": "ISSUED"
}
~~~

This record is held on the backend. The browser receives only a random reference with sufficient entropy, protected like a secret if anyone holding the code can submit a usage request. When storing secret codes, an appropriate hash value can be stored instead of plaintext.

parametersDigest is computed by the backend over a canonical representation of the prepared operation, such as factor type, verified credential, and the old factor to be replaced. Do not accept an arbitrary digest sent by the client and treat it as a binding. For low-entropy data like phone numbers, a digest alone does not provide confidentiality; do not place such data in public tokens.

The three-minute lifetime in the example is a hypothetical choice. Lifetimes for recovery tokens, challenges, evidence, grants, and sessions should be configured separately; each serves a different purpose.

### 7.3. Freshness Must Not Be Extended by Refresh Operations

Suppose a hypothetical policy requires evidence no older than five minutes to grant MFA replacement:

- The user authenticates at 09:00.
- The access token is refreshed at 09:04.
- At 09:07, the application must not treat the refresh as a new authentication at 09:04.

Actual authentication timestamps and token issuance timestamps must be kept separate. When policy requires multiple pieces of evidence, the freshness of each relevant piece must be evaluated; one fresh piece of evidence does not automatically refresh other pieces.

If a grant has not yet expired but the source factor has been revoked or the account has been flagged for compromise, the grant must be rejected under the new state.

## 8. Controlled State Transition Flow

~~~mermaid
flowchart TD
    A["Initialize recovery"] --> B["Restricted recovery session"]
    B --> C["Collect verified evidence"]
    C --> D{"Satisfies policy for operation?"}
    D -->|"Insufficient, options remain"| C
    D -->|"No self-service options remain"| E["Controlled handling or stop"]
    E -->|"Appropriate decision and evidence"| C
    D -->|"Sufficient"| F["Issue grant for exact operation"]
    F --> G{"Grant and state still valid?"}
    G -->|"No"| C
    G -->|"Yes"| H["Consume grant and commit change"]
    H --> I["Revoke old factor and handle sessions"]
    I --> J["Authenticate with bound authenticator"]
    J --> K{"Eligible to exit recovery?"}
    K -->|"Not yet"| L["Keep active restrictions"]
    K -->|"Eligible"| M["Issue session per approved permissions"]
~~~

Beyond the main branches, the transaction needs expired, cancelled, or rejected states. Those terminal states must not continue accepting evidence or using leftover grants.

If the user has no self-service options left, "controlled handling" must be a process with explicit criteria and authority. Support staff should not have a button to bypass all conditions merely because a caller recites a few profile details.

If the system has never verified legal identity and the account has no trusted link to that identity, a newly submitted ID photo does not prove the document belongs to the account owner. A path designed specifically for this account type is needed; in some cases, safe recovery is not possible with the available data.

## 9. Authorization and Execution Must Both Protect the Operation

A common mistake is checking policy when rendering a form, while the commit endpoint only checks that the user is logged in. Every entry point to a sensitive operation—including web apps, mobile apps, legacy APIs, and support tools—must enforce the same conditions on the backend.

The Java-style pseudocode below demonstrates responsibility boundaries. Services, types, and hash functions are illustrative contracts, not a complete application.

~~~java
public void bindReplacement(
        RecoveryPrincipal principal,
        BindReplacementCommand command) {

    transaction.required(() -> {
        // Lock by tenant/account to serialize security changes.
        var account = accounts.lock(
                principal.tenantId(), principal.accountId());

        var recovery = recoveries.lock(
                principal.recoveryTransactionId());

        // Grant secret is confidential; repository looks up by hash.
        var grant = grants.lockBySecretHash(
                hash(command.grantSecret()));

        var now = clock.instant();

        requireRecoveryPrincipalStillActive(principal);
        requireAccountAndTenantMatch(account, recovery, grant, principal);
        requireRecoveryOpen(recovery, now);
        requireGrantIssuedAndUnexpired(grant, now);
        requireSameRecoverySession(grant, principal);
        requireAction(grant, Action.BIND_REPLACEMENT_AUTHENTICATOR);
        requireSecurityVersion(grant, account.securityVersion());

        // Verified, immutable record, not yet permanently bound to the account.
        var prepared = enrollments.lockPrepared(
                command.preparedEnrollmentId());

        requirePreparedEnrollmentOwnedBy(prepared, recovery);
        requirePreparedEnrollmentUnexpiredAndUnused(prepared, now);
        requireParametersMatch(grant, prepared.canonicalDigest());

        // Read evidence from trusted store; do not take assurance labels from request.
        var evidence = evidenceStore.lockBoundTo(
                grant.evidenceIds(), recovery.id(), account.id());

        var decision = policy.evaluateCurrent(
                account, recovery, prepared, evidence, risk.current(), now);

        requirePolicyCompatible(grant.policyVersion(), decision);
        requireAllowed(decision);

        evidenceStore.commitSingleUseEvidence(evidence, recovery.id(), now);
        grant.consume(now);
        authenticators.applyApprovedReplacement(account, prepared, decision);
        prepared.markUsed(now);
        account.incrementSecurityVersion();

        // Same transaction; services check version when accepting tokens.
        sessions.revokeAccordingTo(decision, account);
        recoveries.recordCommittedChange(recovery, grant, decision);
        outbox.appendSecurityNotification(account, recovery, decision);
    });
}
~~~

Key invariants to preserve in implementation:

1. **Single commit:** consuming the grant, marking the prepared enrollment used, and updating the authenticator must succeed together or roll back together.
2. **Concurrency protection:** lock records or perform conditional updates so two requests cannot both consume the grant. Related security-changing operations must follow consistent locking rules.
3. **Re-check at execution time:** expiration, revocation, securityVersion, and policy may change between grant issuance and commit.
4. **Backend-determined data:** accountId, tenantId, permission scope, and evidence attributes must come from the authenticated context or trusted store.
5. **Notification via outbox:** write the notification event in the same transaction and dispatch after commit. Retry and monitor delivery to avoid modifying the account while losing notifications due to network errors.

In the example, commitSingleUseEvidence must consume single-use inputs or confirm an exclusive reservation already established for that exact transaction; it must not accept evidence already used in another transaction.

Merely annotating `@Transactional` does not by itself make a grant single-use; locking or conditional update mechanisms must still be designed. If data resides across multiple services, the transaction in the example does not automatically span them; intermediate states, idempotency, and mechanisms to deny access until mandatory steps complete must be designed separately.

A request that fails before commit should not consume the grant if all changes roll back. A repeated request after commit must not perform the change a second time; returning the completed result is acceptable if returning it still checks the right subject and scope.

## 10. Post-Recovery Sessions: Verified Does Not Mean All-Powerful

An active session cookie does not by itself prove the requester still controls the original factor. OWASP recommends requiring re-authentication for sensitive changes and after risk events like account recovery. See [OWASP: Re-authentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#re-authentication-after-risk-events).

In this illustrative design, the recovery session only has access to endpoints of the corresponding transaction. While the user awaits review, the session must not be used to read personal data, create API keys, authorize other apps, or export data.

After a security change is accepted:

- Disable authenticators identified as lost or compromised per the approved decision.
- Cancel obsolete grants and challenges; close competing recovery transactions if policy requires.
- Process sessions, refresh tokens, and remembered devices within the revocation scope.
- Require re-authentication through an appropriate login path before issuing a usage session.
- Continue enforcing active restrictions on sensitive tasks.

When transitioning to a higher-privilege state, rotate the session ID and invalidate the old ID to reduce session fixation risk. Reference [OWASP: Renew the Session ID After Any Privilege Level Change](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

With self-contained access tokens, deleting cookies or revoking only refresh tokens does not immediately invalidate already issued access tokens. If the design uses securityVersion to block old tokens, every token-accepting service must check the version and have a caching policy matching the desired revocation latency. Without such a state check, one must acknowledge the window during which old tokens remain usable until expiration.

Waiting periods and signing in again serve different purposes. Reaching the end of a waiting period does not by itself prove identity; signing in with a newly bound factor also does not erase the provenance history of how that factor was bound.

## 11. Selecting Branches When Specific Authenticator Types Are Lost

### 11.1. Password Lost, Bound Passkey Remains

Minh forgets his password but still has a valid passkey. Policy may use passkey authentication meeting requirements to grant permission to set a new password.

The system still checks whether the passkey belongs to the right account, whether it is revoked, and whether the verification result has the properties required by policy. Permission to set a new password does not simultaneously permit changing recovery channels or deleting all remaining factors.

### 11.2. TOTP Phone Lost, Password and Saved Recovery Code Remain

Lan provides her password and a previously issued recovery code. If this combination satisfies the chosen policy, the system issues a grant to replace the exact lost TOTP.

The recovery code is consumed safely, the new TOTP must be verified before completing the binding, and the old TOTP is handled per the replacement decision. A grant for replacing TOTP must not be used to change email. If signs indicate the password may have been compromised, handle that indicator rather than merely adding a new factor.

### 11.3. All Devices Lost, Only Email Access Remains

An email link proves mailbox control per the implemented mechanism; it does not automatically satisfy MFA replacement requirements for every account. The system must look for a recovery branch designed for the account, such as combining other pre-registered evidence or an appropriate re-proofing process.

If the minimum combination cannot be completed, the UI should guide toward remaining available paths and clearly state which permissions remain restricted. Do not lower requirements solely because the user no longer has a strong factor.

### 11.4. Passkey Lost, Synced Copy Remains on Another Device

Before opening a full-factor replacement flow, the system can let the user try a bound passkey that still works on another device. The backend must verify the assertion normally rather than treating the statement "I synced it" as evidence.

At the same time, distinguish device loss from suspected compromise of the sync account. The latter requires evaluating authenticators that share dependence on that sync account, rather than assuming they are independent backup paths.

### 11.5. Privileged Accounts

In a hypothetical administrative system, replacing an administrator's authenticator may require a separate approval branch and stronger evidence than regular accounts. If two-person approval is applied, ensure they have independent accounts, sessions, and roles per policy.

Two clicks from the same person or two staff members relying on the same caller's statement do not create two independent sources of evidence. Completing approval also must not grant permissions beyond the account's role.

## 12. Protecting the Step-Up Process Itself

A flow with good verification conditions can still be abused at the code-sending, code-guessing, or user-support stages.

For recovery tokens, use a secure random generator, appropriate length, secure storage, time limits, and single-use enforcement. Request-intake endpoints must avoid leaking account existence via messages or exploitable timing differences, while limiting bulk submissions. See [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

In this lesson's model, controls are attached to each object:

| Control Point | How to Apply |
| --- | --- |
| Send challenge | Limit by account, recipient channel, source, and transaction; avoid harassing users with back-to-back codes |
| Attempt evidence | Limit attempts and total resend budget; do not allow resetting counters via new transactions |
| Use grant | Verify recovery session, operation, account, parameters, and single-use state |
| Escalate to support | Maintain evidence criteria and decision history when switching handling channels |
| Prevent unintended requests | CSRF protection for cookie-based operations and explicit confirmation of the change about to commit |
| Logging | Record event code, decision reason, and internal references; omit OTPs, secret tokens, cookies, and unnecessary identity data |

Balance attempt limits against denial-of-service potential: do not let outsiders permanently lock an account simply by submitting many requests. Throttling decisions should distinguish blocking a single transaction, a single source, and the entire account.

When changing an MFA factor, notify through established channels and treat it as a high-risk change; do not rely solely on the current session to permit replacement. See [OWASP: Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

Notifications need a way to report unrecognized activity via a protected process. If an email contains a one-click link that can replace or recover all factors, that feedback link itself becomes a new authorization path that must be controlled.

## 13. Mistakes That Inflate Apparent Assurance

| Mistake | Why It Is Dangerous | Required Design |
| --- | --- | --- |
| assurance = number of completed steps | Steps may share the same factor type or control source | Evaluate evidence type, provenance, and combination |
| Low risk score substitutes for mandatory MFA | Contextual data can be spoofed or mimicked | Separate evidence conditions from risk conditions |
| New passkey self-validates prior recovery | An attacker can also enroll a new key of their own | Preserve binding provenance and recovery decisions |
| Automatically treating every passkey as AAL3 | Product labels do not confirm all required properties | Properly assess protocol, key, verifier, and applicable requirements |
| Grant unbound to operation or parameters | Purpose can be altered after approval | Bind prepared content on the backend |
| Frontend holds `stepUpComplete` flag | Client can tamper or call API directly | Decide and verify on the backend |
| Grant expires only in the browser | Client can send requests directly | Backend checks time at commit |
| Token refresh updates "strong auth time" | Makes stale evidence appear freshly supplied | Store actual verification timestamp separately |
| Granting full access after waiting long enough | An attacker can wait too | Maintain evidence conditions and permission bindings |
| Checking only at grant issuance | Misses subsequent revocation or policy changes | Re-evaluate relevant states when consuming the grant |
| Only deleting cookies after recovery | Stolen tokens may still remain valid | Revoke at session and token acceptance layers |

## 14. Comprehensive Example: Replacing MFA Without Expanding Scope

Suppose a document storage application permits recovery using a still-valid password combined with a previously saved recovery code. This is a hypothetical policy to illustrate operation, not a claim that the application fully meets an AAL.

Processing flow for a user who lost their phone:

1. The user initiates recovery and receives a restricted session bound to the transaction.
2. The backend verifies the password and recovery code, recording provenance, timestamp, and scope for each piece of evidence.
3. Policy determines the combination is eligible to prepare TOTP replacement; the transaction still does not have permission to commit changes.
4. The user configures a new TOTP within the recovery session scope. The backend verifies a code from the new secret and creates a prepared enrollment record, without binding the new factor to the account yet.
5. The backend fixes the change content and issues a grant solely for replacing TOTP with that prepared record.
6. In a single commit, the backend re-checks conditions, consumes the grant and handles single-use evidence, binds the new TOTP, processes the old TOTP, and updates security state.
7. The system processes sessions within the revocation scope, emits notifications, and requires signing in with the newly bound authenticator.
8. If the user subsequently requests exporting all documents, the data export endpoint evaluates its own policy; the TOTP-replacement grant cannot be used in place of that permission.

The TOTP secret in the preparation step must be protected at rest, time-limited, and accessible only within that exact transaction. A cancelled or expired prepared record must not become an active login authenticator.

The recovery code can be consumed when the backend accepts it as single-use evidence for the transaction, or at change commit, depending on design. If consumed early, the evidence must be exclusively bound to the transaction without creating multiple competing grants. If consumed at commit, marking it used must lie within the same atomic boundary as the change. Never mark it only in the UI or leave the code unlocked across parallel flows.

The key point is an explainable authorization chain: which evidence permitted TOTP replacement, which grant approved the specific change, which sessions were revoked, and which conditions permit issuing a new usage session.

## 15. Principles to Remember

Assurance levels must be tied to verified evidence, verification timestamps, and specific operations. Never express them by the number of screens a user clicked through.

A recovery flow needs an independent decision authorizing replacement authenticator binding. After that decision, authenticating with the new authenticator and restoring usage privileges remain steps with their own conditions.

A solid design clearly answers: **Who is permitted to do what, based on which evidence, for how long, and what events will invalidate that permission?**
