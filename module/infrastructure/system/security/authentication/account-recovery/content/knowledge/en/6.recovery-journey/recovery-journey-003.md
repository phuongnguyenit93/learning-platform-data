# Recovery Journey State Transitions: State Changes in the Account Recovery Journey

A recovery flow does not end when the user enters the right code. The system must also decide which permissions that evidence suffices for, apply the change exactly once, handle sessions, and report which results have actually taken effect.

**Recovery journey state transitions** are the state transition steps of an account recovery transaction, along with permitted transition conditions, side effects, and error-handling behavior. This model helps the backend distinguish an untrusted request from a granted recovery permission and an applied change.

This lesson belongs to the **Recovery Journey** topic, within the scope of secure recovery when users lose passwords, MFA, passkeys, or authenticators. The states below are an illustrative design model, not a mandatory naming scheme for every system.

## 1. Why Is a Backend State Model Needed?

Suppose a UI has three screens: enter email, enter OTP, set password. If the backend only checks the current screen or a `verified = true` flag, it struggles to answer critical questions:

- For which account, purpose, and transaction was the OTP verified?
- Does the requester have enough authority to set a password, or did they only prove they received an email?
- Did the transaction expire or get cancelled after the screen was opened?
- Can two concurrent requests both use the same recovery grant?
- If the password changed but session revocation failed, what state is the system in?
- If the user lost connectivity after clicking confirm, what should a retry do?

A state model forces every question to have a deterministic outcome. The browser displays progress; the backend decides state transitions.

### 1.1. State Is Not Authentication Evidence

If the browser sends `state = AUTHORIZED`, that is only data supplied by the requester. The backend must read the stored state and evidence itself.

Similarly, a screen titled "Verification successful" does not create permission to change credentials. Only policy decisions enforced on the backend grant that permission.

### 1.2. Invariants to Preserve

Some foundational invariants:

1. Do not grant permission to alter credentials before sufficient evidence is verified.
2. Recovery permissions bind to the exact account, tenant if applicable, purpose, and transaction.
3. A transaction that was cancelled, rejected, or expired before applying the change must not continue applying changes via an old request.
4. A single-use grant cannot produce multiple independent changes.
5. An unverified request does not automatically lock all sessions or delete valid factors.
6. An applied change is not misrepresented as never having happened just because notification failed.
7. Completing recovery does not by default imply a full sign-in session or full administrative privileges.

These invariants must hold across retries, multiple tabs, and multiple services processing the same transaction.

## 2. Separating State Layers

A journey often involves multiple objects with separate lifecycles. Using a single field for everything easily leads to wrong decisions.

| Object | Example states | Meaning |
| --- | --- | --- |
| Recovery transaction | VERIFYING, AUTHORIZED, CHANGE_APPLIED | Which stage the overall request is in |
| Verification challenge | ACTIVE, CONSUMED, EXPIRED | Whether a specific code or challenge is still usable |
| Message delivery job | QUEUED, SENT, DELIVERY_FAILED | How far delivery to a channel has progressed |
| Checked evidence | Verified, freshness expired, invalidated | Which verification results remain usable under policy |
| Recovery grant | ACTIVE, CONSUMED, REVOKED, EXPIRED | Whether a specific grant still permits a change |
| Account | Security version, factor states | Current security configuration of the account |
| Session | Active, revoked, restricted | What the principal can access |
| Post-change effects | PENDING, DONE, RETRY_REQUIRED | Whether revocations in related systems or notifications have completed |

For example, `SENT` only means the sending step succeeded according to the delivery mechanism; it does not prove the user received the message, let alone that they entered the right code.

A challenge can expire while the transaction still has time to use an alternative method. A consumed grant can accompany a transaction finishing post-change effects.

## 3. A Transaction State Model

The following primary states can be used:

| State | What is known | What must not be inferred |
| --- | --- | --- |
| CREATED | System accepted and created a structurally valid transaction | Requester's authority is not yet verified |
| VERIFYING | Collecting and checking evidence per permitted path | Not yet assumed sufficient to change factors |
| REVIEW_PENDING | Awaiting an appraisal or approval step specified by policy | Agents do not have authority to waive mandatory evidence |
| AUTHORIZED | Specific recovery grant decision issued and valid at issuance time | Change not yet applied; grant may expire or be invalidated |
| CHANGE_APPLIED | Core change recorded and corresponding grant consumed | Mandatory effects in related systems may not all be finished yet |
| COMPLETED | Completion conditions defined for the transaction are satisfied | Does not automatically confer access outside policy |
| CANCELLED | Transaction validly cancelled before applying changes | Does not mean all account sessions were revoked |
| EXPIRED | Transaction is no longer valid for applying changes | Does not mean the account is locked |
| REJECTED | Termination decision forbidding continuation under this transaction | Does not automatically mean the requester is an attacker |

In this model, CANCELLED, EXPIRED, and REJECTED are pre-change terminal states. After CHANGE_APPLIED, the system does not transition to those states to pretend the change never occurred.

```mermaid
flowchart TD
    A["CREATED"] --> B["VERIFYING"]
    B --> C["REVIEW_PENDING if policy requires"]
    C --> B
    B --> D["AUTHORIZED"]
    C --> D
    D --> E["CHANGE_APPLIED"]
    E --> F["COMPLETED"]
    B --> G["CANCELLED / EXPIRED / REJECTED"]
    C --> G
    D --> G
    D -. "Condition lost, revoke grant and re-evaluate" .-> B
```

The diagram omits terminal branches from CREATED for brevity. Each system must specify exactly which states may be cancelled, which deadlines apply, and which events have authority to trigger transitions.

### 3.1. Events Do Not Automatically Carry Transition Authority

Distinguish three things:

- **Command:** a user or service proposes executing an operation, such as checking an OTP or setting a password.
- **Transition condition:** the backend checks state, permissions, evidence, deadlines, and relevant versions.
- **Occurred event:** the system records the outcome after the operation actually succeeds.

A callback from a provider saying "email sent" cannot move the transaction to AUTHORIZED. An agent adding a note saying "contacted customer" also does not automatically create sufficient evidence to replace MFA.

## 4. Specifying Each Transition Step

Each step should have at least four components: source state, command or event, eligibility conditions, and effects.

| Transition | Primary conditions | Controlled effects |
| --- | --- | --- |
| No transaction → CREATED | Structurally valid request passing appropriate anti-abuse controls | Create transaction ID; account remains unchanged |
| CREATED → VERIFYING | Identify permitted path for purpose and policy | Create appropriate challenge or evidence-collection step |
| VERIFYING → VERIFYING | One piece of evidence checked, other conditions still missing | Store bound result; do not broaden permissions |
| VERIFYING → REVIEW_PENDING | Meets intake conditions for designed review path | Route case to proper authority; do not grant final permission |
| REVIEW_PENDING → VERIFYING | Additional evidence required per policy | Request supplement, keeping permission boundaries intact |
| VERIFYING or REVIEW_PENDING → AUTHORIZED | Evidence set still valid, fresh enough, passes policy and risk conditions | Issue grant with clear scope, deadline, and basis |
| AUTHORIZED → CHANGE_APPLIED | Grant still valid, matching operation; re-check security conditions at apply point | Apply change and consume grant consistently |
| CHANGE_APPLIED → COMPLETED | Mandatory effects in completion definition confirmed | Close transaction with an explainable outcome |
| Pre-CHANGE_APPLIED state → CANCELLED | Principal has cancellation authority and cancellation conditions hold | Invalidate transaction grants and challenges per policy |
| Pre-CHANGE_APPLIED state → EXPIRED | Relevant timestamp passed per server rules | Disallow applying changes via that transaction |
| Pre-CHANGE_APPLIED state → REJECTED | Valid rejection decision exists | Close transaction, record appropriate internal reason |

This is a decision table, not operations that a client can arbitrarily pick by sending a state name.

### 4.1. Wrong Attempts Do Not Necessarily End the Entire Journey

A wrong code entry might only increment the challenge's attempt counter. It does not necessarily move the transaction to REJECTED immediately.

Policy needs to define when retries are allowed, when a challenge becomes invalid, and when the transaction must end. Limits need to cover creating multiple challenges as well, not only guesses on a single code.

Network errors or delayed provider delivery are also not proof of an unauthorized user. Do not lump all errors into a single FAILED state and discard records of what already happened.

## 5. Challenge and Verification Result Lifecycle

A transaction can have multiple challenges: receiving an email code, proving use of a remaining passkey, entering a backup code, or completing a review step.

Each challenge's state needs to be independent of the transaction state.

| Challenge state | Meaning | Behavior upon receiving check request |
| --- | --- | --- |
| ACTIVE | Not expired, unused, within attempt limits | Check code or response per corresponding protocol |
| CONSUMED | Used to record a valid outcome | Do not generate new evidence or grants from the same challenge |
| EXPIRED | Past deadline | Reject reuse; direct to permitted next step |
| SUPERSEDED | Replaced by another challenge per policy | Do not accept old code even if within original window |
| INVALIDATED | Invalidated by transaction cancellation or related security change | Reject continuation |

Do not store the "correct code" state solely in the browser. Outcomes must be recorded on the backend and bound to the account, transaction, purpose, evidence type, verification time, and corresponding challenge.

### 5.1. Checking the Code and Consuming the Challenge Must Be Consistent

If two processes simultaneously see an unused code, both might accept it if checking and updating are separated without synchronization.

A verification operation must ensure that:

1. The transaction still permits that verification step.
2. The challenge matches the account, purpose, and current step.
3. The code is unexpired and within attempt limits.
4. The response is valid.
5. The challenge is consumed and evidence is recorded consistently.

Only one use may produce a new outcome. Retries of the same operation can receive the recorded outcome via an appropriate mechanism, without creating additional independent grants.

A challenge may already be consumed while the transaction remains in VERIFYING because other evidence is still missing. There is no need to revive the old code to continue the journey.

### 5.2. Resending a Code Must Not Reset All Anti-Abuse Controls

Suppose a product chooses to keep only one ACTIVE code per step. On resend, it must specify when the old code moves to SUPERSEDED and how the new code takes effect.

Situations to handle:

- Old email arrives after the new email.
- Old code-sending job is retried late.
- User enters a code from a delayed message.
- Two tabs simultaneously request a resend.
- An adversary creates another transaction trying to invalidate the victim's transaction.

Transaction continuation rights and resend policies must be checked on the backend. Do not let a new public request arbitrarily invalidate all challenges established by a legitimate user across the entire account.

Rate-limit counters may need to exist at multiple scopes such as challenge, transaction, account, channel, and request origin. Creating a new code should not clear accumulated limits.

### 5.3. Delivery Status Does Not Replace Verification Status

A provider may return a delivery result, report an error, or send a late callback. That information only updates the corresponding delivery job after source and binding checks.

They must not:

- Revive an expired challenge.
- Change the recipient after evidence was bound to another channel.
- Automatically transition the transaction to AUTHORIZED.
- Reset the code attempt counter.
- Remove CANCELLED or EXPIRED state.

If delivery fails, the system can retry or allow another policy-accepted path. It does not lower the evidence bar just to keep the journey succeeding.

## 6. From Evidence to Recovery Grant

A valid response is only one input to the authorization decision. Other conditions may be needed before moving to AUTHORIZED.

For example, a correct SMS code may prove the requester received the code at that number. Policy may still reject this basis as sufficient to remove MFA or replace a passkey.

### 6.1. Checks at Grant Issuance Time

The backend needs to examine:

- Does the evidence belong to the right account and transaction?
- Was it checked for the right purpose?
- Is it still fresh enough and not invalidated?
- Are separately counted pieces of evidence independent against the adversary under consideration?
- Are policy approval or review conditions satisfied?
- Are there signals or security changes requiring additional verification?
- Does the grant scope about to be issued exceed permitted outcomes?

A familiar IP does not substitute for mandatory evidence. An elapsed waiting period does not automatically manufacture account owner consent either.

If REVIEW_PENDING is involved, reviewers must use properly designed authority and grounds. An arbitrary note cannot turn into a command to bypass policy.

### 6.2. Issued Grants Need Scope

An illustrative grant can contain or reference:

```text
recovery_grant:
  grant_id
  transaction_id
  account_id
  tenant_id_if_applicable
  allowed_operation
  evidence_references
  policy_version
  account_security_version
  issued_at
  expires_at
  consumed_at
  status
```

This is an internal model. There is no need to return all fields to the client, and evidence secrets must not be stored in reference fields.

A grant to set a new password does not by default permit changing email, replacing MFA, adding a passkey, or creating a full session.

If the user changes the target mid-journey, the backend must re-evaluate for the new operation. Do not carry a verified flag from a lower-privilege step to a higher-privilege step.

### 6.3. New Evidence Does Not Automatically Connect the Requester to the Old Account

Receiving a code at a newly entered email only proves the requester controls the new email. Creating a new passkey only proves they can use the new key.

Permission to attach a new channel or key to the target account must come from appropriate recovery evidence and decisions. Do not use the new registration itself as the sole basis for that registration permission.

## 7. Applying the Change Exactly Once

The AUTHORIZED → CHANGE_APPLIED transition is the most sensitive boundary. Here, the system actually alters credentials or security settings.

Do not implement it like this:

```text
check if grant is still usable
change password
mark grant as used
```

If steps are not protected by a transaction or equivalent synchronization, two requests can both pass the check before the grant is marked used.

### 7.1. Pseudocode for Change Within the Same Transaction Boundary

```text
applyRecoveryChange(context, transactionId, grantId, operation, input, requestKey):
    require context may continue this transaction
    require input is valid for the requested operation

    begin atomic transaction:
        tx = lockRecoveryTransaction(transactionId)

        previous = findIdempotentResult(
            context, tx.id, operation, requestKey
        )
        if previous exists:
            require request content matches previous request
            return previous safe result

        require tx.state == AUTHORIZED

        grant = lockRecoveryGrant(grantId)
        account = lockAccountSecurityState(tx.accountId)

        require grant belongs to tx and account
        require grant is active, unused and not expired
        require operation is within grant.allowedOperation
        require transaction deadline is still satisfied
        require account security state matches the authorized decision
        require applicable policy still permits this change

        result = applyValidatedCredentialChange(account, operation, input)

        consume grant
        update account security version as required
        record required local session or token changes
        set tx.state = CHANGE_APPLIED
        record safe idempotent result
        append durable events for remaining effects

    commit atomic transaction
    return result
```

This is pseudocode, not runnable code. Lock names and transaction structures depend on the data store and architecture.

Locking, version checks, or conditional updates must genuinely prevent competing modifications from passing the same decision. A stored `version` field that is never checked on write provides no such guarantee.

### 7.2. Security Versions Help Detect Stale Decisions

Between issuing the grant and applying the change, the account may have:

- Changed or revoked the relevant recovery channel.
- Revoked the factor being used as evidence.
- Completed another recovery transaction.
- Had restrictions placed by an authorized incident-handling decision.
- Changed roles or organizational conditions affecting the granted permission.

The backend must verify conditions remain applicable at the point of application. When they no longer hold, old grants must be invalidated or the transaction re-evaluated per clear rules.

If allowing AUTHORIZED to transition back to VERIFYING, old grants and invalidated results must be revoked. Do not just rename the state while leaving earlier tokens accepted by another API.

### 7.3. Idempotency Differs from Single-Use

**Single-use** prevents the same grant from producing multiple independent changes.

**Idempotency** ensures a retry of the same operation receives a consistent result, such as when a response is lost after the backend already changed the password.

An idempotency key must bind to the corresponding transaction, operation, and request content. It is not authentication evidence and is insufficient to view someone else's result.

If the same key is used with a different password or factor, the backend must not silently treat it as the same request. It needs to handle the conflict per the designed protocol.

Stored results for retries should not contain passwords, backup codes, or unnecessary sensitive tokens. A safe response can indicate the operation completed without replaying secrets.

## 8. Applied Changes and Remaining Effects

CHANGE_APPLIED indicates the core change has been recorded. Several effects may still need execution in other components:

- Revoking sessions or refresh tokens per policy.
- Making access enforcement points aware of the new security version.
- Invalidating related remaining recovery grants.
- Updating post-recovery restrictions.
- Sending notifications and recording operational outcomes.

Which effects are mandatory prerequisites before COMPLETED and which are tracked separately must be defined. For instance, a failed notification email should not make the system claim the password did not change; however, an unexecuted mandatory revocation should not be reported as completed.

### 8.1. Do Not Promise an Atomic Transaction Across Systems If the Architecture Lacks One

If changing a password resides in one data store while revoking tokens happens in another service, there must be a way to guarantee remaining work is not forgotten.

One design option is writing an **outbox** in the same transaction as the core update: records describing downstream events are durably saved, then workers deliver them to execution points.

An outbox does not automatically guarantee every downstream site has processed it. Receiving components still need to:

- Recognize already-processed events to avoid repeating effects.
- Verify relevant identifiers, versions, and scopes.
- Handle late or out-of-order events.
- Retry transient failures and provide reconciliation paths when completion fails.

Do not push raw recovery tokens or factor secrets into events solely for debugging convenience.

### 8.2. Post-Change Errors Do Not Mean Reverting to Unchanged State

If the password changed but a mandatory effect still fails, retain CHANGE_APPLIED along with the status of remaining work. The system can retry, restrict access, or escalate to reconciliation per policy.

Do not transition the transaction to EXPIRED and mislead the user into thinking the old password still works.

If reverting or correcting a change is needed, that is a new operation with its own authority and audit trail. A failure event from the notification system must not automatically restore an old, potentially compromised factor.

## 9. Expiration, Cancellation, and Transition Race Conditions

Terminal branches require the same concurrency controls as the change-application branch. They cannot be treated as low-priority cleanup jobs.

### 9.1. Expiration Must Be Checked Even If Cleanup Has Not Run

A background job may mark overdue transactions. However, the change-applying API must still check deadlines using the server's authoritative clock.

Do not accept an expired grant just because a status field has not yet been updated by a background job.

Deadlines to distinguish:

| Deadline | What does expiration mean? |
| --- | --- |
| Challenge | Responses to that challenge are no longer accepted |
| Evidence freshness | Check results may no longer be fresh enough to issue grants |
| Recovery grant | That grant may no longer be used to apply a new change |
| Transaction | Do not continue that transaction outside designed rules |
| Restricted session | Do not keep access merely because a transaction once succeeded |

The product needs to specify deadline evaluation timing for the apply step. The rule must execute together with the write operation so no gap exists between checking time and consuming the grant.

A transaction already in CHANGE_APPLIED must not be switched to EXPIRED by a cleanup job simply because the old grant's usage deadline passed.

### 9.2. Cancelling a Transaction Requires Proper Authority

Knowing a transaction ID does not by default grant cancellation authority. The system must check continuation context or separately issued cancellation rights as designed.

If using a cancel link in a notification, that permission needs clear scope and limits. It must not turn into permission to change passwords or lock the whole account.

A GET when opening a link should only display the appropriate step; it should not automatically apply sensitive changes just because a page loaded. Previewers or link scanners can open URLs without reflecting the account owner's intent.

Confirmation actions must run through mechanisms with authorization checks and anti-CSRF protection suited to the architecture.

### 9.3. Cancellation and Change Application Arriving Simultaneously

Suppose two processes handle the same transaction:

```text
Process A: requests applying the change
Process B: requests cancellation
```

Both must not return conflicting outcomes. Locking or conditional updates must establish a consistent ordering:

- If cancel wins first, the grant is invalidated and the apply operation must not succeed.
- If apply wins first, the transaction is CHANGE_APPLIED; cancel must not claim to have prevented the change.
- If the user subsequently reports an unauthorized request, open the appropriate incident-handling path.

A successful cancellation notice must not mislead users into thinking an already-applied change was reverted.

### 9.4. Other Transactions Have No Inherent Right to Disrupt the Current One

An account may have multiple requests from user retries or adversary submissions. Rules must specify which transaction may continue, whether evidence is shared, and when related grants are invalidated.

One option is that after a valid security change completes, increment the security version and invalidate old transactions whose decisions no longer apply. This differs from cancelling everything simply because a new public request arrived.

Do not automatically combine evidence across different transactions without explicit linking mechanisms and policy decisions.

## 10. Continuing the Journey Across Multiple Tabs or Devices

A user might start on a computer, receive an email on a phone, and then return to the computer. The system needs to support legitimate scenarios without letting anyone who knows a transaction ID hijack continuation.

### 10.1. Continuation Context Is Not Just an ID

A transaction ID helps route requests, but it should not act as the sole evidence for every step.

Depending on design, continuation rights can rely on a protected context, scoped token, or freshly verified evidence. These secrets need expiration and protection from leaking via logs, history, or unintended forwarding.

A link containing a bearer token actually carries a right for whoever holds it. Do not call it "just an ID" if that token suffices to continue.

### 10.2. Multi-Tab Rules Must Be Decided by the Backend

Tab A may still show AUTHORIZED while tab B already completed or cancelled. When A sends a request, the backend reads the current state and returns the appropriate outcome.

Do not update server state based on stale data in local storage.

For code resends, the UI should explain which code remains usable per policy, while the backend remains the decider. If the user loses necessary context, the product should guide toward safe continuation or starting over.

### 10.3. Device Switching Needs Clear Design

If opening a link on another device is permitted, specify how far permissions transfer, which account is being processed, and which steps remain mandatory.

Do not automatically create a full sign-in session on a device simply because it opened a link intended for a narrow recovery grant.

Hard-binding to IP can block users changing networks; IP is also not proof of account ownership. Device or network signals should be used in a risk role alongside a controlled context-transfer mechanism.

## 11. Data and API Design Supporting the State Model

An illustrative transaction can store:

```text
recovery_transaction:
  id
  account_id
  tenant_id_if_applicable
  purpose
  state
  revision
  policy_version
  account_security_version_at_decision
  created_at
  expires_at
  authorized_at
  change_applied_at
  completed_at
  termination_reason_if_applicable
```

Challenges, evidence, grants, idempotency results, and post-change jobs can live in separate records linked by internal identifiers.

There is no need to put everything into a client-modifiable JSON object. Nor should plaintext OTPs, passwords, or backup codes be stored to serve status reads. How verification values are stored must fit the secret type; for short codes, simple hashing alone does not prevent exhausting the code space if data leaks.

### 11.1. APIs Describe Actions, Not Client-Arbitrary State Setting

Conceptual command examples:

```text
POST /recovery/requests
POST /recovery/requests/{id}/evidence
POST /recovery/requests/{id}/apply
POST /recovery/requests/{id}/cancel
GET  /recovery/requests/{id}/status
```

The backend determines target states itself after checking conditions. Avoid endpoints letting clients send an arbitrary state name and save it straight to the database.

Mutation requests require authorization checks on the exact transaction. Status read paths also need protection because results can reveal account existence, channels, or verification progress.

### 11.2. Internal States and Public Messages May Differ

For unverified outsiders, responses need to limit disclosing whether the account exists, which factors are enrolled, or whether the transaction reached sensitive verification steps.

Within valid context for the person performing recovery, the UI should give helpful next steps:

| Actual situation | Message usable in an authorized context |
| --- | --- |
| Still missing one piece of evidence | "The next verification step needs to be completed." |
| Challenge no longer usable | "This code is no longer valid. Please proceed with the displayed option." |
| Change applied, mandatory steps remain | "The change has been recorded; some security steps are still completing." |
| Transaction ended before change | "This request cannot continue. You can start again per the instructions." |
| Completed without opening session | "Change completed. Please sign in according to current requirements." |

Messaging must match execution state. Do not say "all devices signed out" if only a revocation request event has been dispatched.

## 12. End-to-End Example: Lost MFA App

Suppose Minh lost his TOTP app but still has his password and a backup code. The hypothetical service accepts this combination for replacing MFA, alongside defined transaction and risk checks.

| Milestone | Event | State and outcome |
| --- | --- | --- |
| T0 | Minh starts an MFA replacement request | CREATED; account unchanged |
| T1 | System selects backup-option path | VERIFYING |
| T2 | Minh passes password check | Still VERIFYING as full condition set is not yet met |
| T3 | Valid backup code checked and consumed, outcome bound to transaction | Evidence set evaluated against policy |
| T4 | Eligible to grant MFA replacement permission | AUTHORIZED; grant scoped solely to that operation |
| T5 | Minh configures new factor in temporary context and proves usability | Does not open other permissions; backend prepares permitted change |
| T6 | Backend re-checks grant and security state, applies MFA replacement consistently | CHANGE_APPLIED; corresponding grant consumed |
| T7 | Mandatory post-change effects confirmed | COMPLETED per service definition |

Confirming the new factor at T5 proves the new factor works. Permission to bind that factor to the account comes from the recovery decision, not from the newly created key or secret itself.

### 12.1. Response Lost at T6

Minh does not receive a response and clicks confirm again. With the same idempotency key and payload, the backend returns the recorded outcome after checking context, instead of replacing MFA a second time.

Without a corresponding retry mechanism, the backend must still reject reusing the consumed grant and provide a safe result-reading path. This cannot be solved by letting a used grant become active again.

### 12.2. Outsider Requests Another Recovery Between T4 and T6

An outsider's public request has no authority to delete MFA or invalidate all of Minh's sessions.

If another authorized security change actually occurs in the meantime, the backend checks the current version at T6. When the old decision is no longer valid, it does not apply under the old grant.

### 12.3. Revocation in a Related Service Temporarily Fails

If that revocation is a mandatory condition for completion, the transaction stays in CHANGE_APPLIED with pending work. The system retries or escalates to reconciliation; it does not claim MFA was not replaced.

Minh does not need to re-enter the consumed backup code just for the system to finish post-change tasks. Nor is a new MFA replacement grant issued merely because a downstream effect is failing.

## 13. Logging and Scenarios Requiring Specification

Logs should allow reconstructing the transition chain, including transaction ID, before and after states, revision, command type, acting principal or service, policy version, evidence references, and effect outcomes.

Distinguish commands received from completed events. "Session revocation requested" differs from "enforcement point confirmed revocation effective."

Do not log OTPs, raw recovery tokens, passwords, or backup code secrets. Contact details and review records also require proper access controls.

| Scenario | Guarantee to specify |
| --- | --- |
| Client self-submits AUTHORIZED state | No transition authority if backend conditions are unmet |
| Correct code but wrong purpose or account | Produces no evidence usable for target operation |
| Two processes check the same challenge | Does not produce multiple fresh usage outcomes |
| Resend code then old callback arrives late | Does not revive superseded challenge |
| Code expired while cleanup has not run | API still rejects overdue code |
| Cancel and apply happen concurrently | Only one consistent outcome is recorded |
| Transaction or grant expires before apply | No credentials modified via that grant |
| Security change after grant issuance | Re-evaluate; do not rely on stale decision |
| Two applications of the same grant | Do not produce two independent changes |
| Retry after lost response | Return consistent result or safe result-reading path |
| Error after change already applied | Preserve trace of completed parts and pending parts |
| Expiration job runs after CHANGE_APPLIED | Does not turn a real change into an unhappened transaction |
| Outsider knows transaction ID | Cannot automatically read sensitive data, cancel, or resume every step |
| Link opened by scanner | Does not automatically complete sensitive changes via page load |
| Recovery completed while lacking sign-in criteria | Does not automatically grant full session or admin privileges |

This serves as input for implementation specifications and testing. A state model is useful only when transition rules are genuinely enforced on the backend, including under errors, retries, and concurrent processing.

The recovery journey needs to keep three boundaries clear: **evidence verified**, **grant issued for an operation**, and **change applied along with required effects**. Preserving these three boundaries enables the system to support users who lost authentication factors without turning a single verification step into unintended account control.