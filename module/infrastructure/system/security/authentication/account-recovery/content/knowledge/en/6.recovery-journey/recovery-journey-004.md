# Interruptions in the Account Recovery Journey

One user starts account recovery, opens the confirmation email, and then closes the browser. Another submits the new password form but loses network connectivity before receiving a response. Someone else switches from a phone to a computer, or returns after a token has expired.

These situations are all **recovery journey interruptions**, yet they do not carry the same security meaning. The system must know what has already been done, which evidence remains valid, and how far a returning user is permitted to proceed.

In the **Recovery Journey** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson focuses on designing post-interruption continuation when recovering passwords, MFA, passkeys, or authenticators. The goal is to preserve valid progress for real users without creating paths for token replay, verification bypass, or granting permissions from stale state.

After this lesson, learners will be able to:

- Distinguish UI interruptions, continuation-right expiration, and security operation failures.
- Design server-side checkpoints and continuation conditions from each checkpoint.
- Handle connectivity loss when the outcome of an account change is unclear.
- Manage multiple tabs, devices, recovery cases, and competing security changes.
- Design appropriate notifications and recovery paths without lowering verification requirements.

## 1. Interruption Does Not Mean Failure or Cancellation

Suppose Mai receives a recovery link, verifies one piece of evidence, and then closes her browser. Closing the window only indicates that the UI is no longer active. The server should not automatically infer that Mai wants to cancel the case.

Conversely, if Mai clicks "Cancel request" after meeting necessary conditions, that is an intentional state transition. A cancelled case must not be reopened simply because an old tab still holds the form.

Distinctions to maintain:

| Situation | What is known | What must not be inferred |
|---|---|---|
| User closes tab | UI connection ended or is no longer observed | That the user cancelled recovery |
| Recovery context expires | Current continuation authority expired | That every checkpoint of the case must be deleted |
| Email token expires | That specific token is no longer accepted | That the user lost account ownership |
| POST times out | Browser has not received a definitive result | That the server did not execute the change |
| Case cancelled or rejected | Termination decision took effect | That old evidence can be reused to bypass the decision |
| Recovery completed | Change confirmed per server state | That all prior tokens and sessions remain usable |

A good design separates **journey state** from **connection state**. Losing connectivity must not automatically elevate or strip permissions.

## 2. Classifying Interruption Points Before Designing Continuation

Not every interruption is solved by a "Try again" button.

| Interruption point | Example | Primary handling direction |
|---|---|---|
| Before case creation | Unable to submit initiation request | Allow resubmission with appropriate deduplication and anti-abuse controls |
| After case creation, before receiving email | Email delayed or user leaves page | Check progress in authorized context; resend per policy |
| After opening link | Browser closed or scanner opened URL | Do not treat GET as recovery completion; validate token when user actively continues |
| After evidence acceptance | Token consumed but response lost | Rely on durable checkpoint and valid continuation rights, do not re-enable token |
| During waiting period | User returns after several hours | Maintain server-side wait schedule and re-check conditions |
| When submitting final change | Network lost after clicking confirm | Query operation result before requesting re-execution |
| After change, before notification | Account changed but email not yet sent | Retry notification via reliable mechanism, do not repeat account change |
| When switching devices | Email opened on phone, form on computer | Establish continuation rights for new device per policy |

It is also necessary to distinguish interruptions caused by errors from those caused by security changes. A case invalidated because the account was just recovered elsewhere is not the same as a page reloaded due to poor network.

## 3. The Server Is the Source of Truth for Progress and Permissions

The browser can display the current step, but it should not decide on its own that a verification step is complete.

Data such as `step=verified` in the URL, an `mfaPassed=true` flag in local storage, or hidden fields in forms can all be tampered with or become outdated.

A server-side recovery case might contain:

~~~text
recovery_attempt_id
account_id
requested_actions
state
created_at
overall_deadline
policy_version
security_version_at_evaluation
evidence_records
not_before
approved_plan_reference
current_operation_id
completed_at
cancelled_at
~~~

This is an illustrative model, not a mandatory schema.

### What Is a Checkpoint?

A checkpoint is a durable record indicating that a step was accepted by the server within the proper scope. For example:

- When a channel confirmation token was accepted.
- Which independent evidence was checked.
- Which waiting conditions currently apply.
- Which change plan was approved.
- Whether the completion operation is pending, succeeded, or ended unsuccessfully.

A checkpoint is not just a screen name. It must bind to the account, case, purpose, and validity conditions.

### Store Only What Is Needed to Make Decisions

For verified evidence, store the evidence type, reference, timestamp, assurance level, and validity period per policy. Do not store raw OTPs, reset tokens, backup codes, or newly entered passwords in a recovery draft.

A used backup code can leave a record stating "verified and consumed," but it must not return to an unused state to help returning users.

For a new password, do not store plaintext to pre-fill forms. If not yet applied, the user may have to re-enter it. If already applied, the system should report operation status rather than attempting to redisplay the secret.

## 4. State Model for Pausing and Resuming

A straightforward model can include the following states:

| State | Meaning | Behavior when user returns |
|---|---|---|
| `CREATED` | Case exists, insufficient evidence | Continue appropriate step if authorized and unexpired |
| `CHANNEL_PROVEN` | Reachability of one channel checked | Continue only within that scope; do not assume account owner verified |
| `EVIDENCE_VERIFIED` | Evidence met decision at check time | Evaluate freshness and baseline conditions before letting proceed |
| `WAITING` | Unfinished waiting condition exists | Show permitted progress; do not allow skipping wait time via reload |
| `READY` | Eligible and ready to apply change | Re-check immediately before execution |
| `APPLYING` | Operation accepted and being applied | Query result of same operation; do not create competing change |
| `COMPLETED` | Change completed per system definition | Proceed to post-recovery authentication or guidance |
| `EXPIRED`, `CANCELLED`, `REJECTED`, `SUPERSEDED` | Case ended and can no longer be resumed | Explain appropriate outcome and provide restart path if permitted |

There is no need to transition to a `PAUSED` state just because a tab was closed. If a paused state is used for business reasons, clearly define its effect on deadlines and permissions.

~~~mermaid
flowchart TD
    A["CREATED"] --> B["CHANNEL_PROVEN"]
    B --> C["EVIDENCE_VERIFIED"]
    C --> D["WAITING if policy requires"]
    C --> E["READY"]
    D --> E
    E --> F["APPLYING"]
    F --> G["COMPLETED"]
    H["User returns"] --> I["Check continuation rights and server state"]
    I --> J{"Conditions still valid?"}
    J -->|Yes| K["Display permitted step"]
    J -->|No| L["Re-verify or start appropriate case"]
~~~

The diagram omits some state transitions for readability. In implementation, cancellation, expiration, conflicts, or risk detection can terminate a case at many steps, unless an operation has already been accepted for application and must finish processing per separate rules.

## 5. Four Types of Deadlines to Keep Separate

Using one universal deadline for everything easily causes bugs: either users lose all progress too early, or weak permissions linger too long.

| Deadline | What does it govern? | Upon expiration |
|---|---|---|
| Token lifetime | A secret used to prove or continue a step | Stop accepting that token |
| Recovery context lifetime | Browser or device permission within the case | Continuation rights must be re-established appropriately |
| Evidence freshness | Is the evidence still valuable enough for the action under consideration? | May require re-verification or re-evaluation |
| Overall case deadline | How long the case is allowed to exist to complete | Close the case or transition to a new process per policy |

Additionally, `not_before` or the end of a waiting period is a **boundary before which action is disallowed**, not an authentication deadline.

Someone returning after a waiting period ends must still hold valid continuation rights and appropriate evidence. "Waited long enough" is not identity verification on its own.

### Do Not Extend Indefinitely Through Interaction

Distinguish inactivity limits from absolute deadlines. If every page load or email resend extends every permission, an adversary can keep a case alive indefinitely.

Intentional time extensions must follow policy and leave an audit trail. Never let the browser rewrite `created_at` or rely on the device clock to decide whether a token is still valid.

### Used Evidence and Fresh-Enough Evidence Are Different Questions

An OTP may be consumed exactly once and produce a checkpoint. That checkpoint can be used to continue the case within permitted scope, but it does not mean the OTP can be used a second time.

If the final action requires fresh authentication, the system requests appropriate new evidence. Do not ask users to re-enter an already-consumed backup code as though it were still valid, nor replay an old passkey challenge.

## 6. Continuation Authority: Knowing a Case ID Is Not Enough

A case ID helps look up an object. It should not by default grant permission to change credentials or view account details.

Distinguish:

- **Case identifier:** specifies which case is being referenced.
- **Continuation authority:** specifies what the current context is allowed to do with the case.
- **Verification evidence:** specifies which conditions have been proven and remain valid.
- **Completion permission:** specifies whether a specific change may be executed right now.

A recovery context can be stored via an appropriately protected cookie linked to server state. It needs narrow scope, expiration, and revocation mechanisms; it should not be a full account session.

Do not store long-lived bearer tokens in local storage just for return convenience. XSS scripts or third-party code could expose them. If using cookies, appropriate protective attributes and anti-CSRF controls per the flow's design are still needed.

### Same Browser

If the recovery context remains valid, the server can return the current step based on checkpoints. The browser does not need to retain secrets from already-completed steps.

If the context expired while the case remains valid, continuation rights can be re-established per policy. This does not turn a fresh email confirmation into permission to bypass independent evidence whose validity already lapsed.

### Different Device

An email link is often opened on a different device from where initiation happened. Hand-off can be supported, provided it is clearly designed:

1. The new device receives narrow-scoped rights for the exact case.
2. The token or hand-off mechanism is checked for proper purpose and expiration.
3. The server determines which evidence can continue to be used and which must be re-checked.
4. Sensitive actions still obey corresponding authentication requirements.

Full permissions should not be transferred solely because the new device can read email. If the mailbox is compromised, an adversary can perform that step too.

If a product intentionally requires the same device for a particular step, explain why and provide a path when the user no longer has that device. Do not replace the requirement with a bypass button.

### Token Pre-Opened by Email Scanners

A GET from a scanner or previewer must not change passwords, remove MFA, or complete recovery. Verification tokens should not be consumed solely due to an automated URL open.

Pages can require an appropriate active confirmation via POST before accepting evidence. URLs containing tokens also need protection against leaking into logs, analytics, referrers, or third-party resources.

## 7. Token Consumed Yet User Did Not See the Next Step

This scenario is frequently mishandled:

1. User submits a valid token.
2. Server consumes the token and records a checkpoint.
3. Connection drops before the browser receives the response.
4. User re-opens the same link.
5. System merely says "token already used," making them think the whole recovery failed.

Do not fix this by letting a used token work again. An adversary holding a copy of the token would also benefit from that replay path.

Handling depends on remaining authority:

| Condition upon return | Handling direction |
|---|---|
| Valid recovery context remains, bound to the exact case | Read checkpoint and move to current step |
| Valid status-check permission remains, no change permission | Return only permitted progress; re-establish operation rights if needed |
| No continuation rights remain, approved re-verification path exists | Establish new context and evaluate which checkpoints may be kept |
| Case or evidence is invalidated | Require new verification step or new case per policy |
| Token presented from unauthorized context | Do not disclose sensitive progress merely because presenter knows an old token |

If continuation rights were only sent in the lost response, the system needs a path to validly re-establish rights. A purpose-built continuation mechanism or re-initiating the needed step can be used, but a consumed token must never be treated as a live credential.

### Resending a Token Does Not Necessarily Recreate Every Step

A new token can be issued for the same case or replace the case per policy. What matters is keeping the purpose clear: the new token re-proves a channel or establishes continuation rights, rather than implicitly re-granting every permission held in a previous context.

Resend limits and token replacement policies must avoid two risks:

- Leaving too many tokens valid at once.
- Letting unverified users continuously resend and invalidate a victim's active progress.

A resend request should not automatically reset wait periods or extend the overall deadline indefinitely.

## 8. Network Loss at the Final Step: Query Result Before Retrying

When the browser times out, there are at least three possibilities:

1. The request never reached the server.
2. The request arrived but has not finished yet.
3. The change finished, and only the response was lost.

The UI cannot tell these apart from a network error message alone.

### Tracking One Logical Operation

There should be an operation identifier and a safe replay mechanism. For example, the operation "apply this recovery plan" carries an idempotency key bound to the exact case and authorized context.

Upon receiving the same operation again, the system:

- Returns the stored status or outcome if already processed.
- Returns processing status if still running.
- Rejects if the same key carries different action content.
- Does not treat the idempotency key as authentication evidence.

The key must not be a single global value reusable across all accounts. It needs to bind to the account, case, action type, and appropriate check scope.

If sensitive content needs to be compared across submissions, use appropriate protection mechanisms. Never log or store plaintext passwords, nor generate a public hash of the password just to validate retries.

### Pseudocode for Core Change Within a Single Transaction

~~~text
function submitFinalChange(context, attemptId, operationKey, request):
    require validSubmissionContext(context)

    transaction:
        attempt = lockRecoveryAttempt(attemptId)
        require context is authorized for attempt

        operation = findOperation(attemptId, operationKey)

        if operation exists:
            require requestMatchesSafely(operation, request)
            return permittedOperationStatus(operation, context)

        require context may submit final change
        account = lockAccount(attempt.accountId)

        require attempt.state == "READY"
        require attempt.overallDeadline > now
        require requiredEvidenceStillValid(attempt, account)
        require now >= attempt.notBefore
        require account.securityVersion ==
                attempt.approvedSecurityVersion

        plan = validateRequestedActionAgainstApprovedPlan(
            request, attempt, account
        )

        operation = createOperation(attemptId, operationKey, plan)
        applyCredentialChangeAndLocalEnforcement(account, plan)

        account.securityVersion += 1
        attempt.state = "COMPLETED"
        operation.state = "SUCCEEDED"

        narrowContinuationRightsToStatusOnly(context)
        recordOutcomeWithoutSecrets(operation)
        enqueueNotification(operation)

    return permittedOperationStatus(operation, context)
~~~

This pseudocode illustrates the case where the core change and related revocation boundary can execute within the same transaction. It is not an atomicity guarantee across multiple independent services.

Post-completion status-checking permission can be very short-lived and read-only. It helps handle lost responses, but it must not be used to add factors, obtain new tokens, or access account data.

### When the Outcome Is Still Unclear

The UI can inform the user:

> Unable to confirm outcome due to interrupted connection. Checking the status of the operation just submitted.

If the server returns "processing," wait or re-check at a rate-limited cadence. If it returns "completed," transition to appropriate guidance. If it reliably returns "not received," allow resubmitting the same operation within valid scope.

Do not encourage users to immediately start another recovery request or keep clicking confirm while the previous operation might still be running.

## 9. Multiple Tabs, Multiple Devices, and Competing Cases

### Two Tabs of the Same Case

Tab A and tab B both display the new password entry step. Tab A completes first. When tab B submits the stale form, the server needs to recognize the case has ended or the operation already has an outcome.

A disabled button in tab A does not protect tab B. State and conditions must be verified at the mutation endpoint.

If two tabs send the same operation key, return the outcome of that same operation per permitted rights. If they send two different operations, concurrency rules must ensure two independent completions do not occur from the same approval.

### Two Cases for the Same Account

The system needs a clear policy: allow one active case, multiple separately scoped cases, or controlled replacement.

Do not automatically cancel all old cases just because an unverified party creates a new request. That can become a way to disrupt recovery for legitimate users.

At the moment of applying changes, prevent two cases from both relying on stale security state and sequentially removing or adding factors under different plans.

An account's security version can be used to detect stale decisions. Relevant changes such as credentials, recovery channels, or critical permissions increment the version; older cases should be re-evaluated or terminated per policy.

### Do Not Assume Every Conflict Is a Takeover

Users may open a link twice or use both a phone and a computer. Clearly communicate when state was merely updated, when re-verification is needed, and when ownership disputes require handling.

Switching tabs or changing networks also does not create a reason to skip checks. Device and network signals can aid risk assessment, but they do not substitute for ownership evidence.

## 10. Interruptions Mid-Way Through Security Changes

Recovery can involve multiple effects:

- Changing password.
- Disabling or replacing authenticators.
- Revoking sessions and refresh tokens.
- Handling backup codes, device trust markers, or app permissions.
- Sending notifications.
- Recording audit trails.

If execution stops mid-way, do not look solely at email status to conclude whether the whole recovery succeeded or failed.

### Separating Core Effects from Retryable Tasks

Changing credentials and enforcing grant boundaries are core effects. Notifications can be queued and retried on failure, while avoiding falsely recording that the user received or read the message.

For example, using an outbox in the same transaction as the core change preserves events to send. Workers retrying notifications must not re-apply the password change.

### When Session Revocation Is in Another Service

If credentials changed yet another service still accepts old refresh tokens, an adversary can retain access. Recording only "revocation requested" does not prove the account has been cleaned up.

Clearly define:

1. When does the revocation boundary take effect?
2. Which permissions remain restricted while waiting?
3. How does the system detect and handle revocation failures?
4. What conditions allow declaring completion?
5. Who owns stuck tasks?

Authority versions checked at access time, centralized revocation mechanisms, or another orchestration model suited to the architecture can be used. There is no single choice for every system; the requirement is that old permissions do not continue being accepted beyond defined risk tolerance.

### Cases Currently Applying Must Not Be Abandoned on UI Timeout

If an operation was validly accepted, subsequent expiration of the user's cookie does not mean the system should abandon changes mid-flight.

Conversely, a newly queued task should not hold apply permission forever. Execution deadlines, pre-change re-checks of critical conditions, and a clear terminal state if continuation is impossible are needed.

User connectivity loss does not dictate these rules. Durable state and server-side orchestration decide them.

### Idempotency of Background Tasks

A worker may restart after being stopped. It needs to know which effects were already applied so it does not create extra factors or sessions outside the plan.

If a newer security change already occurred from another legitimate flow, the worker must not go back and apply an obsolete plan just because an unprocessed message sat in the queue.

Never automatically restore a factor suspected of compromise to "roll back completely." With security changes, rolling back requires a safe plan, not blindly reversing every action taken.

## 11. Designing Continuation UI Without Information Disclosure

The UI should answer four questions:

- Where is the process currently?
- What has already been confirmed?
- What needs to be done next?
- If continuation is impossible, what permitted handling path exists?

Messages must fit the viewer's permission level. Before holding permission to view the case, do not return authenticator details, full addresses, or recovery history simply because a user entered an email.

### Example Messages

| State | Illustrative phrasing |
|---|---|
| Context expired, case still resumable | "Your continuation session expired. Please complete the verification step to resume this request." |
| Token no longer valid | "This link is no longer usable. You can request an appropriate link if the request is still active." |
| Processing change | "The operation is being processed. Please check status before submitting another request." |
| Case completed, viewer permitted to see result | "Request completed. Please proceed with the next sign-in or authentication step." |
| Account conditions changed | "Unable to continue from prior state. The request needs to be checked again." |
| Insufficient evidence | "Criteria to re-grant access are not yet met. You can review supported verification options." |

Do not display "recovery failed, create a new account" when only a token expired. Nor promise that every case will succeed after a waiting period.

### Accessibility and Practical Usability

- Allow pasting codes and keyboard input per secure design.
- Display error states with readable text, not solely by color.
- Explain when a link must be opened on another device or when returning to the original browser is required.
- Show waiting times from server data and avoid timers resetting on every page load.
- Do not force users to memorize an already-used secret just to identify the next step.

If re-entering data is necessary because sensitive drafts are not saved, explain briefly. Convenience should not rely on keeping passwords or recovery codes in browser storage.

### Customer Support When Progress Is Stuck

Agents can view case IDs, states, and technical outcomes per their permissions. They should not ask users to send tokens, OTPs, or backup codes into tickets.

Support tools must distinguish "response not received," "not yet applied," "applying," and "applied." Having only a "reset everything" button makes it easy for support to lose tracks or create further conflicts.

When an exception is genuinely needed, handle it through the corresponding approval mechanism. "The user tried many times" is not by itself a reason to waive MFA or switch to a weaker channel.

## 12. Defending Continuation Mechanisms Against Abuse

Adversaries can actively induce interruptions or exploit how the system handles interruptions.

| Abuse behavior | Control needed |
|---|---|
| Replaying a consumed token | Single-use tokens; continue via separate rights, never revive tokens |
| Tampering with browser step | Server verifies state and permissions for every action |
| Using case IDs to probe progress | Authenticate lookup rights, minimal responses, and appropriate rate limits |
| Repeatedly resending to prolong a case | Absolute deadlines and re-issuance policy |
| Creating new requests to disrupt a victim's flow | Do not let unverified requests arbitrarily invalidate all cases |
| Switching devices to evade checks | Establish properly scoped new context and re-evaluate necessary conditions |
| Repeating operations after timeout | Idempotency, durable result storage, and authorization checks |
| Triggering old flows after account changes | Security versions or mechanisms detecting stale decisions |
| Calling APIs directly from weak contexts | Server-side authorization, not just UI controls |
| Using service errors to demand waiving controls | Approved fallback paths, never lower evidence bar automatically |

Rate limiting needs to consider accounts, cases, request origins, and behaviors. Limiting along a single dimension can be bypassed or used to block victims.

Also reduce load from status polling: reasonable intervals, backoff on errors, and stopping once the case terminates. Do not let a waiting UI generate infinite query traffic.

## 13. Monitoring Interruptions Without Collecting Secrets

Useful events include:

- Case creation, evidence acceptance, and checkpoint recording.
- Issuance or expiration of recovery contexts.
- Successful continuation, re-verification prompts, or continuation denials.
- Operations accepted, processing, and terminated.
- Security version conflicts or competing cases.
- Revocation or notification tasks failing and retried.

Logs should use internal identifiers and appropriate reason codes. Do not log tokens, OTPs, backup codes, cookies, passwords, or full recovery URLs.

### Reading Metrics in the Right Units

One can measure successful return rates per checkpoint, operations with lost responses that still completed, time spent in processing state, and cases forced to restart.

Distinguish one person with multiple reloads, one case with multiple emails sent, and one operation with multiple retries. Counting every retry as a failed recovery distorts reports.

A high continuation rate does not by itself prove safety. It could rise because the system lets evidence persist too long. A high restart rate could also stem from UI design, slow mail providers, or users lacking backup options.

Monitoring needs to combine takeover incidents, user feedback, and support outcomes. Having no immediate complaints does not prove there is no abuse, because incident detection often has lag.

## 14. Scenarios for Design Verification

The following table lists review scenarios for this lesson, not test results of a specific system.

| Scenario | Expected outcome |
|---|---|
| Closing tab after creating case | Not automatically cancelled; returning requires proper authority |
| Reloading after verifying evidence | Use valid checkpoint; do not require replaying consumed token |
| Losing response right after consuming token | Path exists to re-establish continuation rights; do not re-enable old token |
| Token expired while case remains valid | Re-issue or re-verify per policy; do not blindly wipe all progress |
| Context expired during waiting period | Re-establish continuation rights; do not treat wait expiry as verification |
| Switching to another device | Transfer only permitted rights; do not auto-waive independent evidence |
| Scanner opens email link | Perform no security change or recovery completion via GET |
| Timeout at new-password apply step | Query outcome of same operation before retrying |
| Two tabs submit same operation | One logical outcome; do not apply twice |
| Two competing cases | Must not both complete based on stale security decision |
| Real user changes factor while old case waits | Old case is re-evaluated or closed per policy |
| Worker stops and restarts | Do not repeat effects or apply invalidated plan |
| Session revocation fails | Do not report account is safe just because revocation command was sent |
| Notification email fails after change succeeded | Retry notification; do not repeat credential change |
| Case ID leaked | Insufficient to query sensitive details or execute recovery |
| User repeatedly clicks resend | Do not extend rights indefinitely or arbitrarily invalidate legitimate cases |

## 15. Re-applying to Mai's Journey

Mai starts recovery on her computer but opens the email on her phone. After completing the channel confirmation step, she returns to her computer and receives a notice that her continuation session expired.

An appropriate journey could proceed as:

1. The case and checkpoints still exist on the server within permitted deadlines.
2. The computer re-establishes continuation rights through the designed process, not merely based on Mai entering the right email.
3. The system determines which evidence remains valid and re-requests what is required.
4. Once eligible, Mai submits the final change with a bound operation identifier.
5. If network drops, the UI queries the outcome of the same operation rather than creating another modification.
6. Once completed, Mai is guided to the next authentication step; the recovery context does not become full account access.
7. Notifications and existing-permission handling tasks are tracked by actual state.

If while Mai was away another flow changed factors or compromise signals appeared, the system does not mechanically continue from old checkpoints. It re-evaluates against the new state.

Safe continuation rests on three things: **progress is durably recorded, permissions are re-checked, and change outcomes are clearly determined**. Keeping a screen open or letting an old token work one more time satisfies none of those three.