# Lost secondary factor — Recovering When the Second Authentication Factor Is Lost

## 1. Having the Password Is Not Sufficient Access Authority

A user still remembers their password yet just lost the phone containing their authenticator app. They enter the right password, reach the MFA screen, and cannot proceed. The system needs to help them regain access while still preventing someone who only stole the password from doing the same.

**Lost secondary factor** is a situation where the user loses the ability to use the additional authenticator required for the sign-in flow. In practice, what is lost is usually a device or authenticator: a TOTP-generating phone, a push-receiving device, a SIM receiving codes, or a security key. "Second factor" describes a role in the sign-in flow; it does not mean every authenticator offers the same level of protection.

This lesson belongs to the **MFA Recovery** chapter, within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`. Recovery must combine risk assessment, account ownership evidence, single-use secrets, abuse prevention, and session control. The desired outcome is that the user regains a valid authenticator and the lost authenticator no longer poses a risk.

After this lesson, learners should be able to:

- Classify authenticator loss, temporary disruption, and suspected account takeover.
- Select verification branches based on remaining methods and pre-prepared evidence.
- Design recovery sessions with narrow authority that do not drop the MFA requirement.
- Enroll and confirm a replacement factor before closing the case.
- Revoke old factors, handle sessions, and counter concurrent requests.

The states, APIs, expirations, and pseudocode in this lesson are an **application reference design**. They do not by themselves constitute NIST compliance certification or a specific authentication assurance level.

## 2. Properly Understanding What Was Lost

### 2.1. Factor, Method, and Device

Three concepts need to be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| Authentication factor | Category of authentication evidence | Something you know, something you have, biometric trait |
| Authenticator or method | Mechanism utilizing one or more factors | Password, TOTP authenticator, cryptographic key |
| Device | Where the method is held or used | Phone, computer, security key |

Two passwords do not constitute two different factor categories. Conversely, one authenticator can combine multiple factors in a single interaction. Do not conclude the number of factors merely by counting screens the user must step through.

Standard TOTP proves the ability to generate codes from a shared secret. Users type the code into a website, so OTP itself does not resist all forms of phishing. NIST describes this property in [Authenticator and Verifier Requirements — Single-Factor OTP](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#sfotp).

Passkeys can be used in an authentication model different from password plus OTP. When supporting a passkey as a remaining option, the server must evaluate actual authentication properties and UV policy, rather than labeling every registered key a "second factor".

### 2.2. Situations Requiring Branching

| User Description | What Needs Clarification | Appropriate Branch in This Design |
|---|---|---|
| Left phone at home | Can it be retrieved and is unauthorized access unsuspected? | Use registered backup method or wait to retrieve it |
| Authenticator codes always wrong | Are clock, selected account, and parameters right? | Limited diagnostic support; do not auto-reset MFA yet |
| Phone broken or wiped | Is there a trusted copy, backup key, or recovery code? | Verify then enroll replacement method |
| Lost phone or security key | Which credentials and sessions reside on the device? | Accept valid loss report, control risk, then replace |
| Lost phone number or suspected SIM swap | Is the SMS channel still trustworthy? | Switch to other evidence; evaluate takeover incident |
| Received push not initiated by self | Could password or session be exposed? | Investigate unauthorized access; do not send more bulk pushes |
| Lost both password and MFA | No suitable entry method remains? | Escalate to broader account recovery policy |

Do not instruct users to send TOTP seeds, QR images, or recovery codes to support staff for "checking". That data can hand authentication capability to the recipient.

## 3. Threat Model of the Lost Secondary Factor Flow

A weak recovery path can undermine the benefits of MFA. Consider the following actors:

| Actor | What They Already Have | What They Want to Exploit |
|---|---|---|
| Password thief | One valid factor | A "lost phone" button to bypass the remaining factor |
| Email hijacker | Access to read the inbox | MFA reset links or changing the recovery address |
| Holder of lost device | Seeds, keys, or sessions on the device | Continue authenticating while the victim recovers |
| Controller of stolen session | Cookies or refresh tokens | Add their own method to the account |
| Impersonator via support | Public information, persuasive story | Pressure staff into disabling MFA or changing phone number |
| Bot | Ability to send many requests | Guess codes, enumerate accounts, cause lockouts, or overload support |

**Entering the right password yet failing MFA can also be a sign the password was stolen.** The UI needs to give legitimate users a way forward, but the backend must not assume everyone at this screen is the account owner.

Protection targets include authority to bind new methods, MFA configuration, recovery channels, single-use secrets, and existing sessions. A flow that only swaps the authenticator while ignoring sessions on the lost phone may fail to evict unauthorized access.

## 4. Choosing Replacement Evidence by Policy

### 4.1. Prioritize Pre-Established Options

| Remaining Resource | Controlled Usage | Limitations to Remember |
|---|---|---|
| Registered backup MFA method | Re-authenticate with policy-compliant combination then unlock replacement | Check whether that method also resides on the lost device |
| Password and saved recovery code | Check password near request time; verify and consume code | Do not treat password alone as MFA reset authority |
| Established recovery channel | Use within policy-accepted evidence combinations | Reading email or receiving SMS does not automatically satisfy every assurance level |
| Identity re-verification workflow | Cross-check against identity already bound to the account | Do not just collect a new ID photo and assume the right account |
| Reviewed support | Record evidence and decision, grant narrow authority once met | Staff must not arbitrarily turn a phone call into full access |
| Only old session remains | Allow access to support functions or start a case per policy | Session may be stolen; needs further verification before changing MFA |

OWASP considers changing MFA methods a high-risk operation, recommending re-authentication rather than relying solely on an existing session. See [Multifactor Authentication Cheat Sheet — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

A "re-authentication" requirement must have a feasible path when a method is lost. A still-trusted backup authenticator can be used, or transition to recovery with replacement evidence; do not force users to prove ownership using the exact device they just reported lost in every branch.

### 4.2. When Applying NIST Requirements

For accounts with a maximum assurance level of AAL2, NIST lists three recovery options: two recovery codes from different methods; one recovery code combined with authentication via a single-factor authenticator already bound to the account; or identity re-proofing if the account was previously identity-proofed. Two codes from the same set of saved codes are not two different methods. See [NIST SP 800-63B-4 — Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b/events/#recover).

In a design applying the corresponding option, a still-valid password plus a recovery code is a feasible recovery path when TOTP is lost. However, do not generalize that example into "password plus email is always equivalent to prior MFA". One must verify code types, allowed combinations, account risk, and all applicable requirements.

### 4.3. Checking Shared Dependencies

A phone can simultaneously hold the TOTP app, a logged-in mailbox, the SIM, and a photo of recovery codes. Four options on the UI could then suffer from a single incident.

In risk assessment, record dependency domains: device, cloud account, phone number, mailbox, and support personnel. Prioritize backup options capable of surviving the primary incident, such as printed recovery codes kept safely separate from the phone. Do not claim independence merely because channels have different names.

## 5. Separating MFA Requirements from Authenticator State

A common design flaw is conflating two conditions:

```text
No active authenticators left
        => mfaEnabled = false
        => Allow password-only sign-in
```

This branch can open access right when the account is most vulnerable to takeover. In the reference model, policy and method data are separated:

```text
account.authenticationPolicy.mfaRequired = true

authenticator.old.state = SUSPENDED or REVOKED
authenticator.new.state = PENDING_CONFIRMATION

recoverySession.scope = ENROLL_REPLACEMENT_FACTOR
```

If no authenticator combination remains that satisfies policy, the account must go through recovery; do not automatically fall back to password-only sign-in. Seeing the new MFA enrollment screen does not mean that session is allowed to read data or call regular APIs.

### 5.1. Three Session Privilege Levels in the Example

| Session/Context Type | What Has Been Established? | What Is Permitted? |
|---|---|---|
| `FIRST_FACTOR_VERIFIED` | Password was just verified | Proceed with MFA or start a bounded recovery case |
| `RECOVERY_ONLY` | Recovery evidence met policy | Enroll and confirm exactly one replacement method |
| `AUTHENTICATED` | Sign-in met policy after recovery | Access app, subject to remaining security restrictions |

The names above are application choices. The backend must check actual privilege levels at every endpoint, including data-loading APIs, WebSockets, and refresh token issuance flows. Do not merely hide menus on the frontend.

NIST requires that a session must not have a higher assurance level than the authentication event that created it, and restricts using remember-me cookies in place of authentication. Reference [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

## 6. End-to-End Recovery Flow

End-to-end example: Huy still has his password, lost the phone containing TOTP, and has a recovery code stored separately. Account policy accepts this evidence combination for recovery.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Auth Service
    participant R as Recovery Service
    participant D as Security State Store
    participant N as Notification Service

    U->>B: Enter password, choose lost MFA method
    B->>A: Verify remaining factor
    A-->>B: Restricted context, no app access yet
    B->>R: Open case and submit recovery code
    R->>D: Verify evidence, consume code, and save decision
    R->>D: Handle suspected exposed method per verified loss report
    R-->>B: Grant recovery authority scoped to replacement enrollment
    B->>R: Request new TOTP enrollment
    R->>D: Store encrypted new seed, pending state
    R-->>B: Provisioning data over protected channel
    U->>B: Enter code from new authenticator
    B->>R: Confirm new method
    R->>D: Commit new activation, revoke old, close recovery authority
    D-->>N: Notification event to send
    R-->>B: Complete, transition to normal sign-in
    N-->>U: Alert via pre-established addresses
```

### 6.1. Request Intake

The MFA screen provides a "No longer have access to this method" option and explains available options once the caller is authorized to view them. Opening a case must not immediately invalidate all keys on the account.

For public entrypoints, avoid disclosing whether an account exists, the number of MFA methods, or full contact addresses. OWASP outlines principles for consistent responses, expiring tokens, and anti-flooding in the [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). When applied to MFA recovery, a separate evidence policy for changing methods is still needed.

### 6.2. Verification and Locking the Decision

The case stores the server-determined target account, lost method type, verified evidence, re-authentication timestamp, risk decision, and set of authenticators to handle. Do not take `accountId` from the completion form and use it as the subject of change.

If evidence is insufficient, stop in a pending state or reject and provide an appropriate support path. A waiting period can aid fraud detection but does not by itself turn insufficient evidence into valid evidence.

### 6.3. Loss Reporting and Revocation Are Authorized Decisions

Allowing a loss report to suspend an authenticator may use a different policy than authority to bind a new authenticator. Evaluate the two decisions separately, recording who requested and what evidence supports it.

When a loss report is verified and the method is determined to be at risk, suspend or revoke early per incident policy. Do not require waiting for a new TOTP setup. At the same time, do not let an anonymous request knowing only an email delete the victim's methods.

If suspending the old method changes the security configuration, increment the configuration version and store the expected version on the case after that decision. Subsequent enrollment steps must rely on the updated state.

### 6.4. Grant Only Narrow Authority

A recovery grant can be a random opaque secret, stored hashed server-side, expiring, and bound to a single case and recovery session. Example attributes:

```text
caseId                   = mfr_52
accountId                = u_107
purpose                  = REPLACE_LOST_SECONDARY_AUTHENTICATOR
allowedAuthenticatorType = TOTP
scope                    = recovery:enroll, recovery:confirm
expectedSecurityVersion  = 8
proofRef                 = proof_208
expiresAt                = expiration timestamp
consumedAt               = null
revokedAt                = null
```

The grant must not be able to call APIs to change password, change email, disable MFA requirements, or create API keys. If an incident requires changing the password, that is a step with its own policy and grant, not silently expanding the grant's scope.

"Single-use" means the grant can only complete one replacement. It may permit multiple requests needed within the case, but each regeneration of enrollment data must invalidate old candidates and share a common attempt budget.

## 7. Recovery Code: Single-Use Consumption

A saved recovery code is a pre-prepared secret, distinct from a short time-varying TOTP code. Do not design saved codes as an indefinitely valid six-digit string.

NIST specifies that saved recovery codes have at least 64 bits of randomness, are stored hashed, and are invalidated after use; replacement codes should be issued per corresponding procedures. Reference [NIST SP 800-63B-4 — Saved Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b/events/#savedrecovery). Those requirements cannot be inferred solely from the number of displayed characters if code generation lacks entropy.

### 7.1. Preventing Two Requests from Using One Code

After verifying the code value and account authorization, the consumption operation needs a conditional update. The SQL below illustrates only the state update, not replacing the secret matching step:

```sql
UPDATE recovery_code
SET consumed_at = :now,
    consumed_by_case_id = :case_id
WHERE id = :verified_code_id
  AND account_id = :server_selected_account_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;
```

Only when the updated row count equals one can the request use the code to record accepted evidence. Within the same transaction, save the case decision and corresponding recovery authority. Even if two verifiers match the right code beforehand, only one request succeeds in consuming it.

If the workflow already accepted the code and the user abandons enrollment, the code remains used. The case can allow continuing within valid duration and authority; do not resurrect the code to "undo" abandonment. If the acceptance transaction did not commit, no successful decision was saved.

### 7.2. Managing the Code Set After an Incident

Used codes must not reappear in the remaining-codes list. When issuing replacement codes or sets, do so through an appropriately authorized screen, display secrets only as designed, and explicitly specify which old codes are revoked.

If the code set was also on the lost phone or a suspected compromised cloud account, consider revoking the entire set per incident conclusions. One separately kept safe code does not prove all other codes are safe.

If applying NIST requirements on issuing replacement codes after use, the product workflow must include a step to execute and track this; do not just mark used and forget preparing subsequent recovery capability. Do not send new codes to an address just changed within the same insufficiently verified case.

## 8. Enrolling a Replacement Factor: TOTP Example

### 8.1. Generating a New Seed and Keeping It Pending

The server generates a new shared secret for the replacement authenticator, stores it encrypted, and binds it to the case. Provisioning data is transferred over a protected channel; QR codes should be generated within an application-controlled component without sending secrets to external QR services.

Internal configuration example, containing no real secret:

```text
authenticatorId  = auth_new_71
caseId           = mfr_52
type             = TOTP
state            = PENDING_CONFIRMATION
secretRef        = reference to encrypted seed
algorithm        = application-permitted algorithm
digits           = client-agreed digit count
period           = agreed time-step duration
lastAcceptedStep = none
```

Do not re-display the old seed from the lost phone for the user to re-scan. If that seed was exposed, every copy can still generate codes. Renaming the device, changing the password, or generating another QR from the same seed does not revoke that ability.

TOTP requires a usable shared secret to verify codes; storing a one-way hash instead of the seed will not support this verification method. Protect the seed with encryption and restrict decryption. RFC 6238 describes key generation, key protection, and validation windows in [TOTP — Security Considerations](https://www.rfc-editor.org/rfc/rfc6238.html#section-5).

Provisioning pages must prevent caching and leakage via telemetry, log screenshots, or third-party resources. Do not put the seed in application URLs, browser history, or HTTP logs. If using a provisioning URI inside a QR code, treat that entire URI as a secret.

### 8.2. Confirming with a Code from the New Authenticator

The user scans the enrollment data and enters a TOTP code. The server checks against the exact candidate of the case and returns the matched time step, rather than just a contextless `true` flag.

Business conditions that must be checked alongside confirmation:

1. Case, grant, and recovery session are still valid.
2. Candidate has not been replaced, expired, or revoked.
3. Input authority and policy decision are not stale.
4. Code satisfies the system's TOTP verification rules.
5. The accepted time step has not already been used for this authenticator.
6. Target account and security version still match the approved state.

Record the used time step immediately upon accepting confirmation, consistently with activation. Afterward, forbid reusing that step for sign-in. The user can be guided to wait for the next code. Do not permanently ban a digit string because identical strings can appear at different times.

NIST requires OTPs to be accepted only once while valid and with appropriate attempt limits. See [Single-Factor OTP Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#sfotpver). Time windows must be well-defined; do not expand them arbitrarily to mask clock errors.

### 8.3. A Valid New Code Does Not Re-Verify Identity

Someone mistakenly issued a grant can scan the new seed themselves and enter a valid code. Thus, confirming TOTP only proves the operator can generate codes from the new seed; authority to replace the method still rests on prior evidence.

If multiple devices hold the same seed, the server cannot tell which device generated the same code. To remove the authority of a suspected exposed copy, revoke the old seed and bind a new one; do not merely rename the phone in the list.

### 8.4. Different Methods Require Different Revocation Targets

| Lost Method | Replacement and Revocation to Consider |
|---|---|
| TOTP | Old seed, all copies sharing that seed, verifier configuration |
| HOTP | Shared secret and counter state of old authenticator |
| Push | Device registration and app authentication key; push address is only a routing channel |
| SMS or voice call | Registered number, SIM swap/porting, and number-change authority |
| Security key or passkey | Credential ID and public key accepted by the RP; verify per corresponding protocol |

If policy requires a phishing-resistant method, do not silently replace it with TOTP or SMS because it is easier to finish. The new method must meet post-recovery policy, or go through an explicitly approved exception.

## 9. Case States and Data to Manage

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VERIFYING: Start checking evidence
    VERIFYING --> REVIEW_REQUIRED: Needs further evaluation
    REVIEW_REQUIRED --> AUTHORIZED: Valid approval
    VERIFYING --> AUTHORIZED: Evidence meets policy
    VERIFYING --> REJECTED: Failed
    REVIEW_REQUIRED --> REJECTED: Rejected
    AUTHORIZED --> ENROLLING: Create pending method
    ENROLLING --> COMPLETED: Confirm and commit
    AUTHORIZED --> EXPIRED: Authority expired
    ENROLLING --> EXPIRED: Authority expired
    AUTHORIZED --> CANCELLED: Valid cancellation
    ENROLLING --> CANCELLED: Valid cancellation
    COMPLETED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

Cases awaiting verification or review also need operational deadlines, retry limits, and termination paths; the diagram focuses on states holding replacement authority. Expiration must be checked at request processing time, regardless of whether cleanup jobs have run.

| Entity | Key Data in the Example |
|---|---|
| Account | `id`, `tenantId`, `mfaRequired`, `securityVersion`, `sessionEpoch` |
| RecoveryCase | Subject, state, evidence refs, policy, deadline, expected version, old methods handled |
| RecoveryGrant | Hash value, case, scope, session binding, deadline, consumption/revocation state |
| Authenticator | Type, state, account, config version, verifier data, creating case |
| RecoveryCode | Hash, account, code set, usage timestamp, and case where used |
| CompletionReceipt | Outcome, commit timestamp, secret-free references |
| OutboxEvent | Event to send, established recipients, delivery state |

Separate authenticator states into `PENDING_CONFIRMATION`, `ACTIVE`, `SUSPENDED`, `REVOKED`, and `ABANDONED`, or an equivalent model. Normal sign-in paths only accept active methods that still satisfy policy.

`securityVersion` must be updated by all relevant security change paths, not just recovery. If the user or another staff member changes an MFA factor or recovery channel mid-way, a case relying on the old configuration must be rejected or re-evaluated.

## 10. Committing the Replacement via Transaction

Completion must remain consistent: confirm the new method, revoke the right old methods, terminate recovery authority, and update sessions. Do not split into independent commands where partial success suffices to open access.

### 10.1. Java Pseudocode for TOTP Confirmation

The following snippet illustrates processing boundaries, not a specific library API or runnable code. Code checking, failure logging, data locking, and policy handling must be fully implemented in the application.

```java
CompletionReceipt confirmReplacementTotp(
        RecoveryCaseId caseId,
        String submittedCode,
        RecoveryContext context) {

    // Check authority and budget before consuming verifier/KMS resources.
    attemptLimiter.checkAndRecordAttempt(context, caseId);
    EnrollmentSnapshot snapshot = repository.loadAuthorizedEnrollment(
            caseId, context);

    // Verifier uses server-managed seed and parameters from snapshot.
    // Result holds candidate/version and matched time step.
    VerifiedTotp verified = totpVerifier.verify(
            snapshot.verificationParameters(),
            submittedCode,
            clock.instant());

    return transactions.required(() -> {
        // All related update paths follow the same lock order.
        Account account = accounts.lock(snapshot.accountId());
        RecoveryCase recoveryCase = cases.lock(caseId);
        RecoveryGrant grant = grants.lock(snapshot.grantId());
        Authenticator candidate = authenticators.lock(snapshot.candidateId());
        Instant now = clock.instant();

        requireAccountAndTenant(account, recoveryCase, context);
        requireState(recoveryCase, ENROLLING);
        requireCaseAuthorizationCurrent(recoveryCase, now);
        requireGrantActiveAndBound(grant, recoveryCase, context, now);
        requireScope(grant, "recovery:confirm");
        requireSecurityVersion(
                account, recoveryCase.expectedSecurityVersion());
        requireCandidateUnchanged(candidate, recoveryCase, snapshot);
        requireState(candidate, PENDING_CONFIRMATION);
        requireVerifiedResultBoundTo(verified, candidate, snapshot);
        requireMatchedStepStillAllowed(verified, candidate, now);

        // Single-use condition is checked/updated atomically.
        candidate.acceptTimeStepOnce(verified.matchedStep());
        candidate.activate(now);
        authenticators.revokeApprovedLostAuthenticators(
                account.id(),
                recoveryCase.approvedLostAuthenticatorIds(),
                candidate.id(),
                now);

        // Preserve MFA policy; do not set mfaRequired=false.
        requireResultingConfigurationMeetsPolicy(account);
        grant.consume(now);
        recoverySessions.terminateReplacementAuthority(caseId, now);
        account.incrementSecurityVersion();
        account.incrementSessionEpoch();

        CompletionReceipt receipt = recoveryCase.complete(candidate.id(), now);
        receipts.save(receipt);
        audit.recordFactorRecovery(account, recoveryCase, now);
        outbox.appendFactorRecoveryNotification(account, recoveryCase, now);
        return receipt;
    });
}
```

Snapshots avoid holding database locks while calling key services or handling user interaction. Re-checking the candidate, expiration, and versions inside the transaction prevents using a verification result after the case was cancelled or configuration changed.

`VerifiedTotp` is an internal verifier result; the request must not send a "verified" flag. Attempt budgets must record failures too. If incrementing a counter inside a transaction that then throws and rolls back, the counter may never increment; failure state persistence must be handled at the proper boundary.

The example assumes decision changes reside in the same transaction domain. A Java annotation does not automatically create atomicity across SQL, Redis, and an external session service. In distributed architectures, an authoritative decision store and explicit state propagation, retry, and error handling mechanisms are needed.

### 10.2. Two Cases or Two Requests Completing Concurrently

Suppose two cases are both approved at `securityVersion=8`. The first case completes and increments to 9; the second case must not proceed based on version 8. Locking or compare-and-swap must ensure only one decision commits on the expected state.

When a client sends duplicate completion requests, the consumed grant and completed case must prevent a second effect. Instructions to read the saved receipt may be returned, without issuing another seed or reissuing a secret session. If supporting idempotency keys, bind them to caller, case, operation, and payload.

## 11. Sessions, Trusted Devices, and Re-Sign-In

### 11.1. Revoking the Authenticator Is Not Enough

The lost device may hold a session cookie or refresh token that previously passed MFA. Revoking the TOTP seed does not automatically invalidate those tokens.

In the reference design, the incident decision can invalidate risky sessions as soon as a loss report is verified. Upon completing recovery, increment `sessionEpoch` and revoke refresh tokens per policy scope; terminate recovery authority. The user then signs in again using a policy-compliant method combination, receiving a new session ID.

`sessionEpoch` only works if request handlers check it. Self-contained JWTs may still be accepted until expiry if resource servers only verify signatures. Revocation check points, cache latency, and measures for sensitive actions must be defined; a version column in a database does not automatically sign out all apps.

### 11.2. Do Not Overlook Remembered Trust

Inventory "remember this device" cookies, MFA-skip grants, mobile app sessions, refresh tokens, and app passwords if supported by the product. Decisions to keep or revoke must rely on device evidence and risk, not solely on the visible authenticator list.

If signing in via an external IdP, the application and IdP have separate session states. Revoking on one side does not implicitly end all sessions on the other. The recovery feature needs to clarify which system owns the MFA configuration and which update paths are authoritative.

### 11.3. Keep a Recovery Trail After Sign-In

A successful sign-in with the new MFA does not erase risk from the workflow that authorized replacing it. Appropriate restrictions may be maintained on a recently recovered account, such as requiring extra review before changing recovery addresses or performing bulk data exports.

Waiting periods and restriction-lifting conditions must be clear. Do not block users indefinitely via a flag with no resolution path. Also do not automatically tag an account "phishing-resistant" merely because they went through two confirmation screens.

## 12. APIs, Support, and Abuse Prevention

### 12.1. APIs with Clear Authority

| Illustrative Endpoint | Authority and Behavior |
|---|---|
| `POST /mfa-recovery/cases` | Bounded initiation; does not alter MFA configuration yet |
| `POST /mfa-recovery/cases/{id}/proofs` | Verifies evidence for the exact case and account |
| `POST /mfa-recovery/cases/{id}/enrollments` | Only an authorized grant creates a candidate |
| `POST /mfa-recovery/cases/{id}/enrollments/{candidateId}/confirm` | Confirms the case's candidate then commits |
| `POST /mfa-recovery/cases/{id}/cancel` | Cancels with proper authority; does not reactivate old method |
| `GET /mfa-recovery/cases/{id}/status` | Returns status or receipt to an authorized reader |

`caseId` and `candidateId` are identifiers, not access credentials. Check account, tenant, case, session, and scope bindings on the backend. For cookies, use HTTPS and appropriate protective attributes, and check CSRF on state-changing requests.

### 12.2. Attempt Limits Must Not Be Easily Reset

Apply limits at multiple levels: account, case, session, request source, and system-wide. Separate budgets are needed for password checks, recovery codes, TOTP candidates, notifications, and support requests.

Do not reset wrong-attempt counts when swapping candidates, requesting a new code, reloading the page, or opening another case. Limiting solely by IP allows attackers to distribute sources; limiting solely by account with long hard locks lets attackers cause denial of service to victims. Post-limit recovery paths must be designed alongside anti-abuse controls.

Example for discussion: grant valid for 10 minutes, candidate valid no longer than the grant, and case requires re-evaluation after 5 failed confirmations. These are illustrative parameters to balance risk and UX, not mandatory standard thresholds.

### 12.3. Support Has No Override-All Button

Staff should record evidence, perform role-authorized actions, and generate auditable decisions. For privileged accounts or high-risk cases, organizations may require an independent approver or a pre-defined stepped-up workflow.

Do not use company name, date of birth, job title, familiar voice, or urgency as sole evidence. Do not ask users to read codes to staff over a call. If an emergency exception exists, its scope, expiration, accountable person, and revocation must be clearly recorded.

For accounts never bound to a real-world identity, a new ID document may not suffice to link the requester to the account. Support workflows must resolve that linkage via defined evidence, rather than merely completing a document-upload screen.

## 13. Mid-Flow Errors and Recovery

| Situation | Required Behavior in This Design |
|---|---|
| Correct password but no policy-compliant replacement evidence | Do not grant app access; provide appropriate support branch |
| User enters an already-used recovery code | Reject; allow continuing old case only if context remains permitted |
| Page reloaded after code consumption | Read case state; do not consume another code or resurrect old code |
| Scanned QR but not yet confirmed | Candidate stays pending; cannot be used for normal sign-in |
| New candidate created | Previous candidate and enrollment data invalidated per defined rules |
| TOTP code just used for confirmation is reused to sign in | Reject used time step; instruct to wait for next code |
| Case expires or is cancelled | Close grant; discard candidate; keep decisions handling suspected exposed methods |
| Security configuration changes mid-way | Version check fails; re-evaluate |
| Commit succeeded but client lost response | Query receipt under authorization; do not repeat side effects |
| Alert delivery failed | Retry via outbox; do not restore revoked authenticators |
| User finds phone again after seed was replaced | Old seed remains invalid; do not automatically rebind |

If a phone was lost, guidance to remotely lock or wipe the device can help reduce device-level risk. However, service-side method and session revocation must still be executed; do not rely on a promise that the phone was wiped as the sole condition.

## 14. Complete Example: Huy Loses His Phone Containing TOTP

Huy uses a password plus TOTP for his learning account. He remembers his password and keeps recovery codes on a separate printout. The lost phone holds the authenticator app and an active signed-in session.

1. Huy enters his password on a suitable device and chooses lost TOTP method. The server creates only a restricted context, not issuing an app session.
2. Huy submits a recovery code. The server verifies the evidence combination against policy, atomically consumes the code, and records the case as approved.
3. The loss report is handled per policy: the old TOTP authenticator is suspended, risky sessions are invalidated. The case saves the configuration version after these changes.
4. A grant allows Huy to enroll a new TOTP. The server generates a new seed, protects it, and saves the candidate in pending state. `mfaRequired` remains `true`.
5. Huy scans the enrollment data and enters a code from the new app. The server verifies the code, records the used time step, activates the candidate, and revokes the old authenticator in the completion decision.
6. The grant is consumed, recovery authority ends, session epoch is updated, and notifications are queued to pre-established addresses.
7. Huy signs in with his password and a TOTP code from an unused time step. The workflow guides him to prepare replacement recovery codes per policy, while displaying post-recovery restrictions if any.

If the recovery codes were also stored only on the lost phone, Huy lacks that evidence. The system needs another permitted recovery branch; do not fall back to disabling MFA because he entered the right password multiple times.

If Huy sees recovery history he did not initiate, this is an incident signal. The system needs to support suspending risky access, reviewing methods and recovery channels, checking sessions, and re-establishing control via an appropriate workflow.

## 15. Audit, Notifications, and Completion Criteria

### 15.1. Record Decisions Instead of Secrets

Events can include:

```text
SECONDARY_AUTHENTICATOR_LOSS_REPORTED
RECOVERY_EVIDENCE_ACCEPTED
RECOVERY_CODE_CONSUMED
LOST_AUTHENTICATOR_SUSPENDED
FACTOR_REPLACEMENT_AUTHORIZED
REPLACEMENT_AUTHENTICATOR_STAGED
REPLACEMENT_AUTHENTICATOR_CONFIRMED
MFA_RECOVERY_COMPLETED
RECOVERY_AUTHORITY_TERMINATED
RECOVERY_NOTIFICATION_QUEUED
```

Events need timestamps, actor, internal account ID, case, outcome, reason code, policy version, and correlation ID. Avoid raw passwords, OTPs, recovery codes, grants, cookies, seeds, and provisioning URIs. Network or device data should only be collected to the extent needed for evaluation and investigation, with access control and retention limits.

Notifications describe the changed method, timestamp, session handling scope, and how to report "I did not request this". Send via established addresses, not solely to an address newly entered in the case. The dispute path must lead to controlled handling, not a button that auto-reactivates the old authenticator.

Writing outbox events in the completion transaction helps avoid losing notifications if the process crashes after commit. The sender needs retries and deduplication. Do not interpret a provider-accepted status as proof the account owner read and agreed.

### 15.2. Conditions for a Case to Be Truly Complete

| Question | State That Must Be Explainable |
|---|---|
| Who was authorized to replace the method? | Evidence, policy decision, and appropriate recovery authority exist |
| Was the MFA requirement dropped? | Policy was preserved; sign-in flow checks fully |
| Is the new method usable? | Candidate was confirmed and activated consistently |
| Can the old method still create access? | Lost bindings or secrets were handled per incident conclusions |
| Are sessions on the lost device still valid? | Revocation decision and enforcement mechanism exist at resource accessors |
| Can used codes and grants be replayed? | Consumption is stored and checked atomically |
| Can the user recover next time? | Issuance of backup codes or backup method handled per policy |
| Can it be investigated or disputed? | Clear audit, notifications, and incident response paths exist |

Losing a second factor must lead to a bounded re-establishment of control. The security of the workflow depends on authorizing evidence, how the method is replaced, and the effectiveness of session revocation; the user merely seeing the sign-in screen again is not enough to consider the incident handled.
