# Meaning of Account Recovery Completion

## 1. Defining "Recovery Completion"

**Recovery completion is the milestone at which a recovery request has satisfied the mandatory policy conditions for the right account, the right authorized person, and the right change scope, and that outcome has been durably established by the system.**

In this lesson, the term applies to the product's entire recovery flow: the user has an appropriate post-change authentication path; old access is handled per scenario; temporary recovery permissions are terminated; and logging and notification obligations are fulfilled according to the defined contract.

Another product might use the word "recovery" only for the verification phase that permits attaching a new authenticator. Therefore, a status named `COMPLETED` must be accompanied by an exact description of its boundary. You cannot conclude two systems provide the same guarantees merely because both return a status named "completed."

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the recovery scope covers losing a password, MFA, passkey, or authentication device. Defining the completion milestone connects identity verification, single-use tokens, abuse prevention, and session control into an assessable outcome: the legitimate subject regains control of the account without leaving behind unauthorized access paths that fall within the handling scope.

For example, a user sets a new password yet still cannot pass a lost MFA factor. If the approved goal was solely to reset the password, that step may have finished. If the goal is regaining login ability after losing both password and MFA, the overall request is not yet complete. The meaning of success always depends on the scope defined from the start.

## 2. Related Milestones That Cannot Substitute for Each Other

| Milestone | What actually happened | Why it is insufficient to call the entire flow complete |
| --- | --- | --- |
| Request received | The system accepted the recovery submission | Unknown whether the claimant has rights to the account |
| Instructions sent | A message was dispatched over a contact channel | Does not prove the recipient meets policy |
| Evidence verified | Evidence was checked per one step's requirements | Assessment or authority checks may remain |
| Request approved | Permitted a specific set of changes | Changes may not have been executed yet |
| New credential saved | A password, MFA factor, or passkey was configured | Handling old authenticators, sessions, or temporary permissions may remain |
| Completion conditions met | All mandatory obligations within case scope have appropriate results | Only this forms the basis to transition the case to the defined completed state |
| New login succeeded | One post-recovery authentication succeeded | Does not by itself prove old access paths were revoked |
| Support case closed | Operational workflow no longer keeps that ticket open | Could have closed due to expiration, denial, or cancellation |

The word "success" at one step does not carry the meaning of success for all subsequent steps. An HTTP status reporting processing success only reflects the contract of the corresponding endpoint; it does not by itself prove the entire account has been securely recovered.

NIST describes recovery when losing the ability to use required authenticators at the desired assurance level; after that phase, the user can bind new authenticators. This division shows that design documentation must state explicitly whether "recovery" refers to the verification phase or the entire re-establishment flow. [Source: NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery).

## 3. Preconditions and Postconditions of the Completion Milestone

### 3.1. Precondition: Authorized to Perform the Change

Before recording a recovery result, the system needs to identify the right account, verify evidence, and decide which operations the claimant is allowed to perform. That decision must remain valid at the time the change is applied.

If a request was approved yet signs later emerge that a backup factor was compromised, the old approval state must not automatically guarantee all subsequent changes. Similarly, evidence intended for resetting a password does not automatically grant permission to replace MFA or change the recovery address.

### 3.2. Postcondition: Results Must Actually Exist

A completion contract for the whole flow can include the following groups of conditions. The system must concretize which groups apply to each request type and must not skip mandatory requirements of its applied policies or standards.

| Condition group | Meaning that must be guaranteed |
| --- | --- |
| Validity of decision | Right account, right scope, right authorized subject; evidence and approval still valid at time of use |
| Authenticator state | Approved change saved durably, required confirmation steps passed, and expected authentication path exists |
| Old access handling | Authenticators, sessions, tokens, or related access requiring revocation handled per scenario |
| Termination of temporary permissions | Reuse of the case's recovery permission blocked; no temporary permission exceeding necessary scope remains |
| Record consistency | State and change outcomes persisted durably; retried requests do not produce unintended extra effects |
| Operational accountability | Decision trail, handling results, and notification obligations executed at defined milestones |

The rule can be expressed as a conceptual expression:

```text
Allow case completion
    = decision still valid
      AND approved change has taken effect
      AND mandatory safeguards achieved
      AND temporary recovery permissions properly terminated
      AND mandatory logging and notification obligations met
```

This expression does not mandate a one-size-fits-all configuration for every account. It expresses that a mandatory condition whose result is unknown must be treated as unmet, rather than marked met merely because other steps succeeded.

### 3.3. Application Conditions Must Be Defined Upfront

Do not wait until a dependency fails to decide that a step is "unimportant." For instance, if revoking sessions on a lost device is a mandatory condition, a failure in the revocation service must not turn into a reason to complete the case while leaving sessions intact.

Conversely, an auxiliary task such as operational metric aggregation does not necessarily need to block the user if it is not part of the flow's security conditions. Distinguish tasks mandatory prior to completion from follow-up tasks continuing afterward.

## 4. Meaning of Change Completion by Scenario

### 4.1. Password Reset

When the scope is solely password reset, the outcome must include the new password processed and stored per policy, the case's reset permission no longer reusable, and session handling executed as required by contract. Inherent MFA requirements still apply on login.

OWASP recommends that after a password reset, the user logs in through the normal mechanism rather than being automatically logged in from the reset flow. Therefore, "password reset" and "having an application session" are two distinct events. [Source: OWASP, User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

If the user also lost MFA, an appropriate request scope is needed to handle that factor. Do not treat a password reset token as a license to automatically delete MFA just to create the appearance that recovery is complete.

### 4.2. Replacing a Lost MFA Factor

Completing an MFA factor replacement must distinguish "registration data generated" from "protocol confirmation completed." For example, displaying a QR code for an OTP app does not prove the user configured and can use the new factor.

The flow must complete the required confirmation step, handle the lost factor per policy, and maintain appropriate authentication requirements for subsequent logins. Related backup options must also be managed across their lifecycle, ensuring consumed codes cannot keep granting permissions.

### 4.3. Recovering to Enroll a New Passkey

Allowing the passkey registration screen to open only grants permission to begin setup. Completion must tie to a server-verified valid registration result, bound to the exact account, and meeting requirements applicable to the new authenticator.

Confirming usage of the new authenticator may be a policy step or tracked as a subsequent login. State this boundary clearly. Never mark success simply because the browser showed a key-created message while the backend has not yet accepted the result.

### 4.4. Recovering After Suspected Compromise

This scope is broader than changing a single secret. It requires checking access paths an adversary might retain, such as active sessions, unauthorizedly added authenticators, or altered recovery details.

OWASP notes that simply changing a password may not regain control of a compromised account; guidance requires handling sessions, lingering recovery links or codes, and related unauthorized changes. [Source: OWASP, Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

Thus, do not apply the same label "compromised-account recovery completed" to a flow that in reality only changed a password. Outcome names must reflect the scope executed and remaining obligations.

## 5. Completing a Case Does Not Mean Unlocking All Permissions

### 5.1. Case State and Access State Must Be Separated

A case can complete replacing an authenticator while the user has not yet started a new login. An account might also be subject to post-recovery transaction limits under published policy.

For example, a user replaced MFA and logged in with the new authenticator, yet cannot change billing info until meeting supplementary conditions. If that restriction is the expected post-recovery access state, it does not necessarily keep the case permanently pending. However, the UI must clearly state what finished and which permissions remain restricted.

```text
recovery_case_status = COMPLETED
login_status         = NOT_STARTED
access_profile       = REAUTHENTICATION_REQUIRED
```

This is a conceptual example. Values are not mandatory field names or states. The key point is that a single `success=true` variable cannot express case outcome, authentication state, and usable permissions.

### 5.2. Do Not Automatically Elevate Authentication Assurance Level

The fact that a combination of evidence sufficed to bind a new authenticator does not mean the current session satisfies all authentication requirements of the account. The system must check the actual authentication level and conditions of the next operation.

For example, verifying via a recovery channel does not make a session count as authenticated with a phishing-resistant passkey. What properties the new authenticator has and which authentication the user actually performed must be tracked separately.

### 5.3. Recovery Sessions Must End Their Role Properly

A scoped session used to set a password or enroll a new factor should not retain configuration-change permissions after the case completes. If an application-usage session needs to be opened, it must result from an appropriate authentication and authorization process.

Consumed single-use tokens must also stop permitting new security changes. Allowing controlled viewing of old results is a different capability from allowing recovery operations to execute again.

## 6. "Revocation Requested" Differs from "Revocation in Effect"

### 6.1. Consider Where Access Control Is Enforced

In multi-service systems, storing a revocation flag in the account service may not immediately stop every endpoint from accepting old credentials. The completion definition must account for where access decisions are actually enforced.

For example, if APIs only verify the signature and expiration of an access token, revoking a refresh token only prevents issuing new tokens. Already-issued access tokens can continue working until another mechanism blocks them or they expire.

Similarly, publishing a "delete session" event to a queue only proves the request was recorded. If workers have not processed it yet, session deletion is not guaranteed.

### 6.2. Completion Must Tie to the Chosen Guarantee

A design can use centralized state checks, security versions, revoked-token denylists, or another suitable mechanism. The specific technology matters less than proving that access paths within the revocation scope have been blocked as required.

If policy permits a transition window, that window must be part of the risk model and product messaging. Do not state "all devices were logged out immediately" when the system only ensures old tokens expire after a period of time.

When terminating old access is a mandatory condition prior to completion, the case must wait until that condition is guaranteed. Access restrictions can be held while waiting so permissions are not reopened prematurely.

### 6.3. Do Not Revoke Everything by Default in Every Case

Handling scope depends on the request type. An account with only a forgotten password, an account missing one key, and an account under suspected compromise may need different actions.

What must be avoided is missing mandatory targets or wiping valid backup options without reason. Policy must distinguish authenticators that are lost, compromised, unauthorizedly added, and still safe.

## 7. State Models Help Express Results Accurately

```mermaid
stateDiagram-v2
    [*] --> Requested: Request intake
    Requested --> Verifying: Check evidence
    Verifying --> Approved: Eligible for chosen scope
    Verifying --> Rejected: Failed policy
    Approved --> Applying: Apply permitted change
    Applying --> Securing: Change saved, mandatory safeguards remain
    Applying --> Reconciliation: Application result uncertain
    Reconciliation --> Securing: Confirmed change took effect
    Reconciliation --> Applying: Confirmed not applied, execution permission remains
    Securing --> Completed: All completion conditions met
    Requested --> Expired: Expired before change
    Verifying --> Expired: Verification expired
    Approved --> Expired: Execution permission expired
    Completed --> [*]
    Rejected --> [*]
    Expired --> [*]
```

This is an illustrative diagram for an end-to-end completion contract. A real system also needs request cancellation, supplementary reviews, conflict handling, and other dependency failures.

The state names describe critical distinctions:

- `Approved`: authorized to execute, not yet proven executed.
- `Applying`: applying change; final outcome should not yet be asserted.
- `Reconciliation`: needs reconciliation because operation outcome is unclear, e.g., response lost after writing data.
- `Securing`: primary change took effect yet mandatory security conditions remain.
- `Completed`: all conditions of the completion contract met.

`Rejected`, `Expired`, and `Cancelled` can all be terminal case states, yet are not successes. If an umbrella term is needed, they can be called finalized non-success outcomes, with the termination reason stored separately.

If part of a change already took effect, token expiration does not roll the system back to its initial state. The case must track what changed and remaining obligations, rather than marking "expired" and forgetting to revoke old access.

## 8. Mid-Way Failures and Retried Requests

### 8.1. Nothing Changed Yet While Verification Fails

The system can keep the case ineligible, guide retries, or route to appropriate handling. Never lower evidence requirements just to push a case to completion.

An unverified recovery request should also not disable valid authenticators of the account owner. Separating case state from account state reduces the risk of using recovery forms to disrupt access.

### 8.2. Authenticator Changed Yet Safeguards Incomplete

If the new password is saved yet mandatory session revocation fails, do not claim nothing changed. The accurate outcome is that the password changed and remaining conditions await processing.

The system must durably record remaining work, provide retry mechanisms, and control access while waiting. Do not reopen an already-used token for the user to retry the whole flow from the start, as that can create additional uncontrolled changes.

### 8.3. Response Lost After Backend Completed

The user may see a network error even though the backend succeeded. When they resubmit the request, the system must recognize the same operation and return an appropriate result, rather than creating extra authenticators or changing the password again.

That is the meaning of safe idempotent handling in this context: the same approved request does not produce additional security side effects just from being retransmitted. However, permission to look up results must also be protected; guessable case IDs must not leak account information to outsiders.

### 8.4. Two Concurrent Requests

Two tabs or two devices might try to use one recovery permission simultaneously. Checking "unused" and updating in separate steps can let both be accepted.

The completion milestone must be protected by appropriate consistency mechanisms: only the policy-permitted number of changes occur, results do not conflict, and consumed permissions cannot be reused. Status names in a database do not by themselves guarantee these properties.

## 9. Example: Replacing MFA After Losing a Phone

Suppose An still has a password and suitable backup evidence yet lost the phone used for MFA. Policy allows replacing the MFA factor upon sufficient evidence, requires handling sessions tied to the lost device, and requires sending notifications.

| Time | Event | Accurate description |
| --- | --- | --- |
| T1 | Case opened | Request received |
| T2 | Evidence passes and MFA replacement is approved | Specific factor replacement permitted |
| T3 | New factor configured, mandatory confirmation succeeds | New factor configured; remaining conditions must be checked |
| T4 | Backend sends revocation request yet has not ensured APIs stopped accepting old access | Completing safeguards, completion conditions not yet met |
| T5 | Old access in mandatory scope blocked, temporary recovery permission terminated, and notification obligation reached required milestone | Grounds exist to transition case to completed |
| T6 | An logs in with password and new MFA | Post-recovery login succeeded |

At T4, calling the case completed masks a real risk: the lost device may still use old access. At T5, there is no need to pretend the user already performed login T6 if that has not happened.

If policy requires an authentication using the new authenticator before completion, that step must precede the case's completion milestone. The table above applies only to the stated policy, where setup confirmation at T3 passed and application login is tracked separately.

The example also shows that recovery duration has multiple meanings: verification time ends at T2, setup time ends at T3, overall case completion time ends at T5, and user return-to-usage time ends at T6. Operational reports must specify which milestone is being measured.

## 10. Notifications, Logs, and User Messaging

### 10.1. Separating Send Obligation from Receipt Outcome

NIST requires recovery events to trigger notifications to the user or designated party to support fraud detection. This obligation must appear in the workflow and must not be skipped simply because replacing the authenticator succeeded. [Source: NIST SP 800-63B-4, Account Recovery Notification](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery).

Operationally, distinguish a notification queued, accepted by the sending service, delivery-confirmed if supported by the channel, and read by the user. These milestones are not synonymous.

The completion contract must state where the send obligation counts as met and how failures are tracked. If a mandatory step is only queued, it cannot yet be recorded as executed. When a design separates "change completion" from pending send obligations, display and store both states separately rather than claiming all obligations finished.

Receiving no objection also does not prove recovery was valid. The user may have lost their device, not received the mail, or not read it in time. Notifications aid detection; they do not substitute for authorization evidence.

### 10.2. Recording Sufficient Basis for the Outcome

An illustrative record might log the following information:

```text
recovery_case_id          : case identifier
target_account_id        : target account
recovery_purpose         : approved purpose and scope
policy_version           : policy used for the decision
verification_decision    : verification and approval result
authenticator_change     : authenticator change result
access_cleanup_status    : old access handling result
temporary_grant_status   : temporary recovery permission status
notification_status      : notification obligation execution status
completed_at             : timestamp completion contract was met
```

Field names only illustrate distinctions that must be kept. Do not put passwords, raw tokens, OTPs, or full sensitive evidence into logs to prove completion. Controlled case references and check results are better suited for auditability.

### 10.3. Stating Exactly What the System Knows

| Actual outcome | Appropriate message |
| --- | --- |
| Only request received | Request received; please complete the next verification step |
| Password changed and obligations of this scope met, not yet logged in | Password has been reset; please log in using the regular mechanism |
| New factor configured, mandatory safeguards remain | New factor configured; the system is finishing remaining protection steps |
| Entire case met conditions, user has not re-authenticated | Recovery completed within the chosen scope; re-login required to use |
| Insufficient evidence | Request did not meet recovery conditions; provide appropriate next option |
| Case expired before change | Request expired; restart per instructions if still needed |

Public messages prior to verification must still avoid disclosing whether an account exists. Progress details for a specific account should only be provided in an appropriately authorized context.

## 11. Recovery Completion and Incident Closure

Restoring account control does not automatically reverse unauthorized transactions, retrieve copied data, or make a compromised device safe. Those tasks may belong to a broader incident response process.

Therefore, a system can have a completed recovery case while a security incident remains under investigation. State the achieved scope clearly so users are not led to believe every consequence of the incident has been remediated.

If new evidence of a compromised authenticator emerges after completion, the system must handle the new event and apply appropriate measures. Do not silently rewrite history to pretend the prior completion milestone never occurred. If an old milestone was marked erroneously, record an adjustment and rationale so decisions remain auditable.

Similarly, closing a support ticket is an operational decision. A ticket closed due to user non-response must not be counted as a successful recovery. Reporting must separate completed, rejected, expired, canceled, and pending-remainder cases.

## 12. Using the Term in Specifications and Evaluations

A completion definition can be tested using the following behavioral criteria:

| Situation | Conclusion to uphold |
| --- | --- |
| Verification passed yet change not applied | Authorized, entire flow not yet complete |
| Authenticator replaced yet mandatory safeguards not met | Pending conditions remain; must not unlock permissions beyond scope |
| Backend result saved yet client lost response | Reconcile and safely return result; do not create extra changes |
| Two concurrent requests use the same single-use permission | No two independent effects beyond permitted count |
| Case completed yet no new login | Must not record that the user re-authenticated |
| Notification still in queue | Must not record that notification was sent or received |
| Case expired or rejected | Terminate handling with corresponding reason; do not count as success |
| Recovery finished yet damage investigation ongoing | Distinguish recovery result from incident handling status |

When writing a requirement like "mark recovery completed," include the target account, purpose, mandatory conditions, subsequent permission scope, and evidence the backend uses to confirm the outcome. A status has meaning when parties share a consistent understanding of what was guaranteed at the moment of state transition.

A solid completion milestone tells users the next step, helps support describe outcomes accurately, and prevents the system from granting access prematurely. The value of this milestone lies in the conditions that have taken effect, not in a form finishing or a UI turning green.
