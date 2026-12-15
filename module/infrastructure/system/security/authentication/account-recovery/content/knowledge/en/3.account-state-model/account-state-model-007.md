# Recovery Hold State in Account Recovery

## 1. What Is Recovery Hold State?

**Recovery hold is a temporary restriction applied under policy to defer performing certain changes or re-issuing access rights while recovery conditions remain incomplete.** The missing conditions may be a waiting period, additional evidence, review, or handling methods and sessions that may have been compromised.

For example, someone requests to replace MFA because they lost their phone. The system accepts part of the evidence yet does not permit removing the old factor and issuing a full session immediately. The request continues within a restricted context; sensitive related operations remain held until conditions are satisfied.

A waiting period can give the account owner time to spot unauthorized changes or give the service time for extra checks. However, waiting long enough does not by itself create proof of account ownership. If email control belongs to an attacker, waiting longer does not automatically make that channel trustworthy again.

The name and behavior of recovery holds vary across products. This lesson uses the term for a restrictive decision with a clear target, scope, and release condition, without assuming every service shares the exact same standard state.

This lesson belongs to the **Account State Model** chapter, within the scope of secure account recovery when losing a password, MFA, passkey, or authentication device. The focus is modeling hold states to help reduce takeover risk while still giving legitimate users a practical path forward.

After this lesson, you should be able to:

- Distinguish a recovery hold from a pending request, an unexpired token, a login lockout, and an account suspension.
- Identify when grounds suffice to apply the restriction and which operations are affected.
- Separate the minimum waiting period from a request's maximum expiration time.
- Describe release conditions without automatically opening full access rights.
- Handle state changes, repeated requests, and concurrent contention consistently.

## 2. Concepts That Should Not Be Used Interchangeably

| Concept | Question it answers | How does it differ from recovery hold? |
| --- | --- | --- |
| Recovery request pending | What step is the recovery request at? | A pending request has not necessarily placed restrictions on the account or sessions |
| Recovery hold | Which actions are temporarily disallowed and why? | Is an access-control decision in the recovery context |
| Token expiration | Is the value used for verification or authorization still within its lifetime? | An unexpired token does not make hold-release conditions complete automatically |
| Rate limiting | Is continuing to submit or attempt operations at the current rate allowed? | Abuse throttling differs from holding factor-change or session-issuance rights |
| Login lock | Is a sign-in path locked? | May relate only to failed attempts, not the recovery process |
| Suspended account | Is the account restricted from use by an administrative or security decision? | Can exist independently and must not be lifted automatically when recovery hold ends |
| Restricted recovery session | What can the party participating in recovery do within the limited session? | Is a permission-enforcement mechanism; not the entire hold decision |
| Recovery completed | Have the request's conditions and changes finished? | Does not mean all account restrictions disappear |

An account can simultaneously function normally for some features, have a recovery hold blocking MFA replacement, and have a recovery request awaiting review. These three descriptions do not conflict if scopes are clearly defined.

Conversely, if policy requires restricting all business permissions due to suspected compromise, that must be expressed and enforced as a broader decision. Do not use a generic hold label and leave readers to guess how much of the account is blocked.

## 3. Modeling a Hold as a Separate Decision

### 3.1. Binding Holds to Account, Request, and Actions

An `on_hold = true` flag does not say who may release it, what must be awaited, or which operations are blocked. Necessary information can be modeled as follows:

```text
hold_id: H-EXAMPLE-62
account_id: A-EXAMPLE-29
recovery_request_id: R-EXAMPLE-47
purpose: REPLACE_LOST_MFA
state: ACTIVE
reason: ADDITIONAL_RECOVERY_CONDITIONS_REQUIRED
blocked_actions:
  - COMMIT_MFA_REPLACEMENT
  - ISSUE_FULL_SESSION_FROM_RECOVERY
not_before: earliest time eligible for release consideration
request_expires_at: time when request is no longer valid to proceed
required_conditions:
  - ACCEPTED_EVIDENCE
  - REVIEW_APPROVAL
  - CURRENT_ACCOUNT_POLICY_ALLOWS_ACTION
policy_version: referenced policy version
```

This is an illustrative model, not a mandatory schema. Specific conditions depend on incident type and risk. The example contains no passwords, raw tokens, backup codes, or identity documents.

`blocked_actions` must carry meaning server-side. If the list is stored only for UI display, the hold has not created a real authorization boundary.

### 3.2. Distinguishing Hold State from Readiness Conditions

An `ACTIVE` hold may still be waiting on time, evidence, or review. These conditions should be stored or derived explicitly, rather than using a single vague "pending" state.

Depending on design, granular states or an active state paired with a condition set can be used. What matters is that the system knows exactly which conditions are satisfied and which remain missing.

### 3.3. Do Not Overwrite Other Restrictions

A recovery hold can coexist with an organization admin suspension or an incident-investigation restriction. Releasing the hold lifts only the restriction belonging to that exact decision.

Do not perform the sequence "hold ends, set account to ACTIVE." Effective access state must continue considering account lifecycle, other restrictions, and the policy of the requested action.

## 4. Conditions for Placing a Request on Recovery Hold

### 4.1. Apply Only with Appropriate Grounds

Situations that may warrant a hold include losing multiple methods at once, requesting to replace a critical factor, recent recovery channel changes, or evidence needing extra review. Accounts with administrative privileges may need stricter policies than low-impact accounts.

Risk signals are inputs to a decision, not automatic proof that the requester is an attacker. A new device and new network may be normal consequences of losing a phone. Workflows need handling paths for legitimate users rather than merely adding endless waiting steps.

Not every forgotten password needs a recovery hold. If the user still holds enrolled methods satisfying login or credential-change policies, they can take an appropriate ordinary path.

### 4.2. Unauthenticated Parties Must Not Control Account Restrictions

Someone knowing a victim's email can start a recovery request. If starting each request locked the whole account, stripped sessions, or blocked all security changes, attackers would have a denial-of-access tool.

Separate the stages:

1. **Intake:** record the request and apply appropriate anti-abuse controls.
2. **Eligibility check:** evaluate evidence, risk, and decision-mechanism authority.
3. **Apply hold:** create a properly scoped restriction when policy truly requires it.

A hold limiting only rights arising from an incomplete request has a different impact from a hold blocking existing valid account sessions. If existing rights are to be affected, separate grounds and policy commensurate with that impact are needed.

### 4.3. Preventing Prolongation via Repeated Requests

Rules for reissuance and request merging must be clear. Do not assume every new request from an unauthenticated party resets the waiting period of a request already underway by the real user.

The system may need to recognize the same workflow, cap request counts, and permit only sufficiently authorized actors to alter existing decisions. Choices must prevent both abuse and legitimate users getting stuck from clicking resend after network errors.

## 5. Action Scope While a Hold Is Active

The following example assumes the hold blocks finalizing MFA replacement and issuing a full session from the recovery request. Other rights remain governed by account policy.

| Action | Handling in example | Rationale |
| --- | --- | --- |
| View request progress | May allow via protected context | Helps user track progress without granting business rights |
| Submit additional evidence | May allow within request scope | Helps complete missing conditions |
| Finalize MFA replacement | Held until conditions met | This is an action protected by the hold |
| Create full access session from recovery flow | Held | Narrow rights are not yet permitted to widen |
| Change recovery email | Not automatically granted | Is a separate sensitive action capable of changing secret recipients |
| Enroll new passkey | Only with proper authorization and if policy allows | Key enrollment paths must not be used to evade factor-replacement holds |
| Use pre-existing sessions | Per session policy and related restrictions | A hold does not by itself state whether old sessions stay or get revoked |
| Report an unauthorized request | Controlled handling path | Enables abuse detection without letting outsiders cancel arbitrarily |
| Create API keys or export data via recovery session | Not granted in example | Avoids exceeding recovery permission scope |

When device compromise is suspected, keeping all old sessions can be dangerous. Yet session revocation must be a policy-enforced decision, not inferred from the word "hold." Revoking refresh tokens also does not guarantee already-issued access tokens become invalid immediately.

Limited recovery sessions must bind to account, request, and purpose. Every relevant API must check current permissions and state; hiding buttons in the UI does not prevent direct calls.

## 6. Minimum Wait Time and Maximum Expiration Time

### 6.1. `not_before`: No Earlier Release

`not_before` is the earliest point at which policy allows considering release or executing the action. It can create a window for notifications, anomaly detection, or finishing a processing step.

Once this milestone arrives, the system still needs to check other conditions. A periodic job must not merely compare clocks and issue a full session if evidence, approval, or account state falls short of requirements.

### 6.2. `expires_at`: Grant or Request Cannot Continue After This Milestone

Maximum lifetime of a request or token serves a different purpose. It limits how long a pending right remains usable. Expiration typically leads to denying continuation or requiring an appropriate new workflow, not letting it pass.

| Milestone or condition | When reached | What must not be inferred |
| --- | --- | --- |
| `not_before` reached | Remaining release conditions can be evaluated | Requester has sufficient evidence |
| Token expired | Token is no longer accepted per policy | Hold is released and account reopened |
| Request expired | Request cannot finish under old grant | Pending factor replacement auto-finalizes |
| Review date reached | Evaluation must proceed per workflow | Approval decision already exists |
| No objection received | No objection recorded via monitored mechanism | Account owner read and agreed |

There is no fixed waiting period suitable for all accounts. Consider risk, asset value, responsiveness, and impact on users who lost access. Intervals are meaningful only when enforced via server-controlled time, alongside clear rules for processing failures and latency.

## 7. Lifecycle and Ways a Hold Ends

### 7.1. Conceptual Branches

```mermaid
flowchart TD
    R[Request received] --> P{Does policy require hold?}
    P -->|No| N[Continue along allowed flow]
    P -->|Yes and grounds suffice| H[Hold active]
    H --> E[Evaluate current conditions]
    E -->|Insufficient| H
    E -->|Release conditions met| L[Release hold within exact scope]
    E -->|Signs needing other handling| S[Route to review or appropriate security restriction]
    H -->|Request cancelled or expired| C[Close pending recovery permission]
    C --> Q[Separately evaluate restrictions that must remain]
```

The diagram shows the difference between releasing a hold to continue an operation and closing a request no longer permitted to run. Specific stored states may vary.

### 7.2. Releasing Under Defined Conditions

An illustrative policy may require all of the following concurrently:

```text
release_permitted =
    hold_is_active
    AND request_still_valid
    AND minimum_wait_milestone_reached
    AND evidence_meets_current_policy
    AND valid_approval_exists_if_policy_requires
    AND no_current_condition_blocks_action
```

This is an example for one policy, not an assertion that every flow requires human review or a waiting period. Conditions must be checked at execution points. Approvals must match the target account, purpose, and related state; do not reuse an old decision for a new out-of-scope change.

Releasing a hold may permit only the next step, such as enrolling a new MFA factor. It is not necessarily completing recovery or issuing a normal session. If the design splits steps, post-release permissions still need suitable expirations and scopes.

### 7.3. Cancellation or Expiration Is Not Approval

When a request is cancelled, pending credential-change permissions must be closed per policy. Never mark it completed just to clean up state.

Whether to lift account-level restrictions must be evaluated separately. If the hold protected only an unapplied change, closing the request may end the need to hold that change. If compromise was detected, security restrictions may still need to stay or be replaced by another decision. Never create an access gap between dropping an old hold and applying a new control.

"This wasn't me" reporting links also must not grant permissions broader than designed. Prevent outsiders from infinitely cancelling an account owner's flow or automatically removing protective restrictions on the account.

## 8. Consistent Enforcement and Concurrency Handling

### 8.1. Check at the Moment the Action Takes Effect

A request may qualify when a screen renders, yet immediately afterward a new restriction appears or evidence is invalidated. The change-committing step must re-evaluate authoritative state rather than trusting a "checked" flag from the start of the flow.

Checkpoints may include finalizing factor replacement, changing channels, issuing sessions, refreshing tokens, and calling sensitive APIs. If policy also restricts previously granted permissions, permission-consuming points must recognize that restriction too.

### 8.2. Two Requests Must Not Both Consume a Single-Use Permission

Once a hold is released, a user might click retry after a network error or another party might send concurrent requests. Checking, transitioning state, and consuming tokens must be structured to avoid producing two unauthorized changes.

```text
begin transaction
    read account, request, hold, and recovery grant
    protect consistency using an appropriate mechanism
    check target account, purpose, and current state
    check timing, evidence, approvals, and remaining active restrictions
    if criteria not met: do not issue grant or commit change
    if criteria met:
        transition exact hold to permitted state per design
        execute exact action authorized in this step
        consume single-use permission if action requires
        persist outcome, event, and follow-up work durably
commit
```

The pseudocode describes a consistency boundary and does not force every system to use the same transaction type. If releasing a hold and committing credentials are two separate steps, the latter must re-verify the granted permission and current conditions.

### 8.3. Background Jobs and Events May Be Reprocessed

Hold-evaluation jobs must handle retries idempotently. Receiving the same event twice must not issue two independent grants or reopen a cancelled request. Stale events also must not overwrite newer decisions.

If state is replicated across multiple services, define the authoritative source, how stale versions are detected, and latency bounds. When criteria for a sensitive operation cannot be determined, do not escalate privileges merely to let the flow continue; use a pending state or designed error handling.

## 9. Notifications, Evidence, and Support Capabilities

### 9.1. Letting Users Know What Is Awaited

Once eligible to view progress, the UI should distinguish:

- Waiting until the earliest review milestone.
- Needing the user to complete a specific step.
- Waiting for review or system processing.
- Request expired, cancelled, or unable to continue.

Avoid showing a countdown ending in a promise like "access will be restored" if other conditions remain. Phrase as "eligible for review no earlier than..." and state the next step per policy.

Before authentication, messages must avoid over-confirming account existence, enrolled factors, or recipient addresses. Progress screen convenience must not leak info to anyone knowing a public request ID.

### 9.2. Notifications Do Not Substitute for Evidence

Sending alerts to an established channel can help the account owner spot strange requests. However, successful delivery does not prove the recipient read it, and no objection does not necessarily mean consent. The old channel may also already be compromised or inaccessible due to the very incident being handled.

Decisions must define the exact role of responses, if any. Never turn waiting on an unanswered email into sufficient evidence for all account types.

### 9.3. Support Is Not a Bypass Around Holds

Staff need clear permissions and workflows for viewing progress, appending info, escalating for review, or releasing a hold. Urgent calls and easily known personal info do not automatically create authority to bypass criteria.

If a product allows exceptions, exceptions must have criteria, authority, and a decision audit trail. Logs should record who did what, on which request, and with what outcome; do not log tokens, backup codes, or identifying data beyond need.

## 10. End-to-End Example: Holding MFA Replacement After Losing a Device

### 10.1. Context and Assumed Policy

Tu loses a phone containing an OTP app and a passkey. Tu still remembers their password and has a backup evidence path that the service accepts to start MFA replacement. The service determines this situation requires extra checks and a waiting milestone before committing the factor replacement.

In this example's policy, grants from the recovery request allow only submitting evidence and viewing progress. Changing MFA, changing channels, and issuing normal sessions are not yet automatically allowed.

### 10.2. State Progression

| Milestone | Progression | Expected behavior |
| --- | --- | --- |
| T0 | Request received | No full access rights created yet; abuse controls remain active |
| T1 | Grounds suffice to put flow on hold | Create hold for exact purpose, recording criteria and scope |
| T2 | Tu completes additional evidence | Mark matching result; if wait milestone not reached, keep action blocked |
| T3 | Wait milestone reached yet approval incomplete | Do not finalize MFA and do not issue normal session |
| T4 | Valid approval exists, request unexpired, and current policy allows | Release exact hold or issue limited grant for finalization step per design |
| T5 | Enroll new factor and handle related factors and sessions per policy | Complete within exact scope; do not revive revoked credentials |
| T6 | Evaluate post-recovery access rights | Grant access only when other account restrictions also permit |

If at T3 a new request arrives from an outsider, the system should not automatically reset Tu's entire waiting period. If at T4 an administrative suspension appears disallowing the action, having passed the waiting milestone is insufficient to continue.

### 10.3. Two Other Termination Branches

If the request expires before T4, old grants must not be used to complete. The system explains next steps per policy while separately evaluating which restrictions must stay.

If the account owner reports the request as unauthorized through a sufficiently trusted mechanism, the system closes or escalates the request per workflow. Signs of account compromise may require another protective decision; do not simply drop all holds and reopen all sessions.

## 11. Common Design Mistakes

| Mistake | Risk | Design principle |
| --- | --- | --- |
| Timeout automatically opens the account | Time treated as proof of ownership | Combine time with evidence and current policy |
| Creating a request locks all sessions | Outsiders cause loss of access for victims | Separate intake from decisions restricting existing rights |
| Every resend resets the waiting time | Users can be held indefinitely due to abuse or network errors | Have policies for repeated requests and authority to alter timers |
| Only hiding the replace-MFA button | API can still commit changes directly | Enforce holds where permissions are checked and state updated |
| Releasing hold sets all states to active | Accidentally drops suspensions or other restrictions | Release only the exact decision and evaluate effective state |
| Expired requests handled as approved | Stale permissions continue to be used | Close pending permissions; do not auto-commit changes |
| Trusting an approval unbound to purpose | Reusing old decision for another account or action | Bind approval to exact request and scope |
| Background jobs using stale state | Reopens cancelled requests or skips new restrictions | Check current version and state at execution time |
| Staff can drop holds without grounds | Social engineering bypasses technical controls | Restrict authority and record decisions |

## 12. Self-Check

### Scenario 1: Countdown Reached Zero

The user waited until the earliest milestone, yet the review step has no outcome yet. May the system automatically allow replacing MFA?

**Suggested answer:** No, if policy requires review. Reaching a time milestone satisfies only one condition; remaining conditions must be met before executing the action.

### Scenario 2: Token Unexpired Yet Account Was Just Suspended

A token for a recovery step is still unexpired. Before committing, a new restriction appears disallowing factor changes. Can you rely on the token to proceed?

**Suggested answer:** Not automatically. An unexpired token does not replace current account policy. You must check exact permissions and state at the moment changes take effect.

### Scenario 3: Outsider Resends Requests Continuously

Every new request extends the account owner's hold duration. What is wrong with this design?

**Suggested answer:** An unauthenticated party can cause loss of availability or keep recovery from ever completing. Abuse limits and clear rules for merging requests, resends, and modifying existing holds are required.

### Scenario 4: Cancelled Request

A late-arriving old event reports that wait time has elapsed, while the request has already been cancelled. Should the hold transition to released and issue permissions?

**Suggested answer:** No. Current state and version must be checked. A stale job must not reopen closed permissions.

### Scenario 5: Hold Ends Yet Another Restriction Remains

The recovery hold was released, while the organization's suspension decision remains active. Should the user with a new MFA get full access?

**Suggested answer:** Not yet. Releasing a hold and completing an authenticator does not automatically lift another party's decision. Access state still depends on all active conditions.

## 13. Key Takeaways

- A recovery hold is a scoped restrictive decision during recovery, not a generic label for every pending state.
- Target, reason, blocked actions, release conditions, and release authority must be specified clearly.
- Waiting long enough does not prove account control; expiration is not approval either.
- Unauthenticated requests must not become tools to lock accounts or extend holds indefinitely.
- Releasing a hold drops only that exact restriction and may enable only a narrowly privileged next step.
- All sensitive steps must check current state and handle retries, concurrency, and late-arriving events consistently.
- Notifications and support help users finish workflows, yet do not replace verification grounds and authorization.
