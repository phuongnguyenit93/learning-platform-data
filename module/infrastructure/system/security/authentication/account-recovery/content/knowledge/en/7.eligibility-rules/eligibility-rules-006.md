# Pending Change Restrictions on Recovery

In the **Eligibility Rules** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **pending change restrictions** are the rules governing what a recovery request is permitted to do while an account has an incomplete sensitive change in progress.

That change might be changing a recovery email, replacing a phone number, adding a passkey, removing MFA, or another recovery request awaiting review. Users who lost a password, MFA, passkey, or authentication device may still need assistance during this period. However, a recovery path must not silently bypass the conditions of a pending change.

The core issue is distinguishing **change requested**, **partially verified**, and **in effect**. A new email that received a verification code does not automatically gain authority to reset the account. A new passkey proving it can sign does not automatically gain permission to approve its own enrollment.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish effective data from candidate data in a pending change.
- Identify which changes conflict with a recovery request.
- Explain why proof of controlling a new email, phone number, or authenticator is insufficient to grant full authority.
- Design scoped restrictions instead of locking all activity whenever any request exists.
- Handle waiting periods, approvals, cancellations, expirations, and concurrent modifications.
- Prevent using recovery to evade conditions or self-approve sensitive changes.

## 2. What Is a Pending Change?

A pending change is a transaction recorded by the system that has not yet met all conditions required to apply its final effect. "Pending" must carry concrete semantics, not merely a generic flag on the account.

| Illustrative State | Meaning | What Must Not Be Assumed |
| --- | --- | --- |
| Request created | A change proposal exists | The requester has been verified |
| Pending verification | Awaiting evidence or completion of checks | The new value may be used for recovery |
| Waiting for permitted time | Some conditions met, but execution time not yet reached | Timer expiry will apply the change even if other conditions fail |
| Pending approval | Requires a decision under a supported workflow | Any staff member may skip checks |
| Eligible to execute | Authorization conditions met within a defined scope and window | Every other action on the account is allowed |
| Applied | Change has been recorded as effective | Related sessions, caches, or tasks were updated unless guaranteed by the system |
| Canceled, expired, or rejected | Transaction may no longer be used to apply the change | Can proceed with an old token merely because its signature is still valid |

These names are an illustrative model for applications. Real systems must define transition conditions, who or which component may trigger transitions, and accompanying effects.

### A Code-Send Request Does Not Equal an Approved Change

Anyone who knows an email address can try initiating a password reset. Simply sending a code must not change the password, remove MFA, alter the email, or sign out all sessions.

If every public request creates a broad, long-lasting restriction, an adversary can repeatedly send requests to prevent the account owner from using the service. Restriction severity must depend on verification level, event trustworthiness, and impact type.

## 3. Effective Data and Candidate Data

Suppose an account currently uses recovery email A and has a request to switch to B.

A clean model keeps separate:

- **Effective value:** email A, along with its current state and trust scope.
- **Candidate value:** email B proposed within a specific transaction.
- **Evidence:** checks already completed for that transaction.
- **Missing conditions:** approval, waiting period, or extra verification.
- **Final outcome:** transaction applied, canceled, expired, or rejected.

Do not overwrite email A with B right away and merely set an "unverified" flag. Another component might read only the email field and accidentally send recovery links to B.

Even when the database separates them properly, UI, APIs, notification systems, and caches must all read the right source. One service treating a candidate value as the effective value can defeat the entire pending-change restriction.

### Proving Control of a New Value Has Limited Scope

Receiving a code at B verifies message receipt at B within the corresponding transaction. It does not prove that whoever controls B has authority to alter the account using A.

Similarly, verifying a candidate passkey can prove possession of that credential. Authority to attach the credential to the account must still come from another valid policy decision.

The principle is:

> A value proposed for change must never become the sole basis for approving that change itself or a recovery route that depends on it.

If the product has another workflow accepting the requester via independent evidence, that workflow can authorize the change. The grounds must be explicitly recorded; never rename "new-email verification" to "account-owner verification."

## 4. Changes That Commonly Affect Recovery

| Pending Change | Risk to Recovery Request | Illustrative Restriction |
| --- | --- | --- |
| Change recovery email | Adversary may want reset links sent to candidate email | Do not use candidate email as an effective recovery channel before conditions pass |
| Change phone number | New number may be used to remove MFA or receive recovery codes | Do not assume receiving a code grants authority to alter security configuration |
| Add passkey or authenticator | Candidate credential may be used to approve its own enrollment | Do not grant full authentication rights before enrollment is authorized and applied |
| Remove MFA | Another request may try signing in as if MFA were already removed | Keep active requirements until the change takes effect, barring permitted incident actions |
| Reset password | Multiple tokens or transactions may compete to rotate the same credential | Bind authorization to transaction, control conflicts, and enforce single-use consumption |
| Recovery under review | Requester may try self-service routes to evade pending outcome | Enforce shared policy across same scope; disallow route switching to drop rules |
| Channel change after suspected compromise | Both old and new channels may be untrustworthy | Choose grounds per incident-handling flow; assume neither is safe solely by age or newness |

These restrictions are design examples. Each product must decide explicitly which routes may continue and which require extra evidence.

### Do Not Keep a Compromised Method Active Just Because Its Replacement Is Pending

Normally, a pending change request does not automatically invalidate existing methods. Yet if grounds and proper authority exist to revoke a compromised credential, revocation may need to execute via a separate incident-handling action.

Two decisions must be separated:

1. May the suspected or confirmed compromised method be disabled?
2. May the replacement method be activated and new access granted?

Authority to execute the first decision does not grant the second. Conversely, an untrustworthy channel should not remain usable merely because a channel-change transaction is pending.

## 5. Identifying Conflicts by Impact and Dependencies

Not every pending change must block every recovery request. Determine whether they modify the same security asset or depend on one another's outcomes.

For example:

- Two transactions both changing the recovery email conflict directly.
- A transaction adding a passkey and one removing MFA may both alter the login-factor set, requiring evaluation of their relationship.
- Resetting a password via email B depends on the transaction switching email to B.
- A routine display-name edit generally does not affect recovery eligibility.

Conflicts can be framed with three questions:

1. Do the two transactions modify the same credential, channel, or access condition?
2. Does one transaction rely on the unapplied result of the other as evidence?
3. Would applying the two transactions in different orders alter final privileges or skip checks?

If the answer is yes, the system needs an explicit handling rule: serialize, hold for evaluation, cancel one transaction under proper authority, or execute a pre-designed combined workflow.

### Do Not Check Only a UI Flag

Hiding a "change email" button while pending is insufficient if another API still permits it. Conflict checks must exist server-side, at authorization points and write points.

A single `hasPendingChange` flag is also too coarse if it fails to indicate what is changing, who initiated it, how far verification has progressed, and when it expires. That flag can both wrongly block valid actions and miss critical conflicts.

## 6. Scoping Privileges During the Wait

A design may allow some operations to proceed while holding others. That scope depends on account policy and incident context.

| Activity | Illustrative Evaluation Approach |
| --- | --- |
| View status of one's own transaction | May be permitted via appropriately scoped access mechanism |
| Supply additional evidence for the exact transaction | May be permitted if route is supported and does not silently alter target |
| Resend code | Subject to rate limits, lifetimes, and code validity rules |
| Cancel transaction | Requires proper cancellation authority; not merely knowing an account identifier |
| Use candidate email to reset account | Not allowed solely because the email received a candidate verification code |
| Add a method to approve a pending transaction | Disallow self-escalation via the very method not yet accepted |
| Use another route with independent evidence | Evaluate under the same conflict policy; never assume allowed or banned automatically |
| Use an existing session | Determine by session trust level and rights; do not assume all sessions are locked or safe |
| Out-of-scope sensitive changes | Require separate authority and check impact on pending transaction |

A session used to track recovery should not automatically hold full account privileges. If the system issues a limited grant, bind it to a specific account, transaction, action, and expiration.

Pre-incident sessions require separate evaluation. Holding a session does not prove the user intends to change email, and having a pending request does not entitle an outsider to revoke all of the owner's sessions.

## 7. Waiting Periods Do Not Replace Evidence

Some policies use a waiting period to create an opportunity to detect or respond before sensitive changes apply. This is an additional condition, not identity verification.

Define at minimum:

- Which event starts the waiting period.
- When the change becomes eligible for execution.
- When the transaction expires.
- Which conditions must remain true at execution time.
- When re-verification is needed because evidence went stale or context changed.
- How resend requests, target edits, or new transactions affect timing.

An illustrative expression:

```text
can_execute =
    transaction_is_active
    and now >= available_at
    and now < expires_at
    and evidence_satisfies_policy
    and required_approvals_met
    and no_unresolved_conflicts
    and account_remains_eligible
```

Timestamps are computed from server time sources. Browser countdown clocks only help users follow along; they are never grounds for authorizing APIs.

No single waiting duration fits every service. Choose based on change type, account value, detection capability, and user impact.

### Distinguishing Evidence Expiration from Transaction Expiration

A verification code may expire before the waiting period ends. The product must define how long that verification step yields a valid outcome and whether re-checking is needed at application time.

Avoid extending every token's lifetime simply so it survives the waiting period. Verification outcomes may be recorded within permitted scope, then fresh evidence requested when policy requires. This must be explicitly designed, not inferred automatically from a "verified" status.

### Avoiding Using Waiting Periods to Trap Users

If every new public request resets the waiting period of a valid request, an adversary can delay recovery indefinitely. If resending a code shortens the waiting period, an adversary can bypass the condition.

Rules must bind to the transaction and the privilege level of the event creator. Creating an unverified request should not gain power to replace or extend every in-progress transaction.

## 8. Cancellation, Expiration, and Target Modification

### 8.1. Canceling a Transaction

Cancellation rights need explicit scope and conditions. Knowing an email or a predictable case ID must not suffice to cancel another account's requests.

If using notifications that support contesting or canceling, determine whether the receiving channel remains trustworthy and how far that authority extends. It must never automatically become authority to alter credentials or sign in.

An objection from a suspected-compromised channel may require policy-based review rather than unilaterally deciding full account ownership.

### 8.2. Expiration

Once a transaction expires, grants belonging to that transaction can no longer apply changes. A validly signed token tied to an expired or canceled transaction must still be rejected.

If restarting is allowed, specify which steps must be repeated. Never silently carry over all prior outcomes to a new request without rules covering lifetimes, scope, and context.

### 8.3. Modifying the Candidate Value

Changing a candidate email from B to C alters the content being approved. Evidence verifying B is insufficient to activate C.

Transactions should bind decisions to exact change content and corresponding versions. Modifying the target must trigger re-evaluation of associated evidence or approvals under policy.

Old tokens must also be handled: they must not apply to the new target merely because they share a transaction ID.

### 8.4. Once Applied, It Is No Longer Request Cancellation

Once a change has taken effect, a "cancel" action cannot automatically reverse all impacts. A new transaction or incident-handling process may be needed.

If a cancellation request and an application request arrive nearly simultaneously, the system must produce one consistent final outcome. Never report cancellation succeeded while activating the candidate method without control.

## 9. Data Model and Server-Side Checks

A sensitive pending-change transaction may require these attributes:

| Attribute | Purpose |
| --- | --- |
| Account identifier and organization scope | Prevent grants from applying to another account or organization |
| Action type | Distinguish email change, MFA removal, passkey addition, or password reset |
| Effective value reference | Establish context and detect related security changes |
| Candidate value or protected reference | Pin change content; store only necessary data |
| Transaction state and version | Control state transitions and concurrency requirements |
| Evidence, approval source, and scope | Know which conditions were met for which change |
| Available-at and expiration timestamps | Enforce time conditions server-side |
| Related policy or security-state version | Support re-evaluation when conditions change |
| Cancellation, rejection, or application reason | Auditing without logging secrets |

This is a conceptual model, not a requirement to store everything in a single table. Tokens, codes, private keys, or authentication secrets must not be logged merely for convenience.

### Pseudocode for Applying a Change

~~~text
applyPendingChange(transactionId, presentedAuthorization, now):
    begin consistent update

    change = loadAndProtectChange(transactionId)
    account = loadAndProtectRelevantAccountState(change.accountId)

    require change.state allows execution
    require now >= change.availableAt
    require now < change.expiresAt

    require presentedAuthorization:
        is bound to change.id
        is bound to account.id and account.tenantId
        is bound to change.action and change.payloadVersion
        is still valid and not consumed

    require account is currently eligible for change.action
    require current policy accepts the evidence and approvals
    require no unresolved conflicting change
    require no required restriction has been bypassed

    consume execution authorization once
    apply the exact approved change
    mark change as applied
    record required follow-up work consistently

    commit consistent update
~~~

This pseudocode describes consistency requirements without dictating a specific storage mechanism. Implementations may use locks, versions, or equivalent mechanisms to prevent concurrent requests from bypassing conditions.

For an already-completed operation, a retry may return the existing outcome if design permits, yet must never re-execute the effect using an already-consumed single-use grant.

Pre-checks in the UI or at flow start are insufficient. Conditions affecting authorization must be checked at change-execution time.

## 10. Illustrative State Flow

~~~mermaid
flowchart TD
    A[Change request] --> B[Pending verification within scope]
    B --> C{Sufficient initial evidence?}
    C -- Not yet --> B
    C -- Yes --> D[Wait for time or approval if policy requires]
    D --> E{All current conditions met?}
    E -- Not yet and eligible to continue --> D
    E -- Yes --> F[Eligible to execute]
    F --> G[Re-check and update consistently]
    G --> H[Applied]
    B --> I[Canceled or expired]
    D --> I
    F --> I
    D --> J[Rejected or routed to incident handling]
~~~

An "eligible to execute" node may exist only briefly or be represented by a time-limited grant. It is not a state that ignores new account changes.

State transitions such as cancel, expire, and apply must be resolved with authoritative server-side data. A browser holding an old tab open does not decide whether a transaction is still pending or completed.

## 11. Recovery While Changes Are Pending: Three Scenarios

### Scenario A: New Email Verified but Not Yet Effective

An requests an email change from A to B. An verifies receiving a code at B, yet the transaction remains pending approval under the service's illustrative policy.

A password-reset request arrives wanting to receive a link at B.

The system must not treat B as an effective recovery channel merely because B received a code. It evaluates recovery routes based on current state and permitted channels.

If A is reported as no longer safe, returning to A as the sole basis is not always appropriate. Select an incident-handling route with suitable evidence. The outcome must never be auto-activating B as a "quick fix."

### Scenario B: MFA Removal Pending, User Tries Another Route

Binh reports a lost phone and has a TOTP-removal transaction pending review. Later, Binh initiates a password reset via email.

Under illustrative policy, password reset may be permitted while keeping the existing MFA requirement intact. The new route must not automatically complete TOTP removal or issue a full-access session simply because the password changed.

If Binh still holds an accepted independent authenticator, the system can evaluate that route per policy. Switching routes is not automatically fraud, yet it must not be used to bypass conflicts or pending-change conditions.

### Scenario C: Apply and Cancel Arrive Concurrently

Chi has a passkey-addition transaction that met its conditions. An apply request and an appropriately authorized cancel request arrive nearly at the same time.

The server must decide consistently according to state and update rules. If cancellation took effect before apply was accepted, the grant is no longer usable. If the change already applied, the interface must reflect that result and direct to next handling steps.

One service must not report "canceled" while another still activates the candidate credential from stale data.

## 12. Exceptions and Incident Handling

Cases may arise where a user needs urgent recovery while a transaction is pending. If the product supports exceptions, an exception must be a route with explicit conditions and authority.

An exception should define:

- Who or which component makes the decision.
- What evidence authorizes altering normal handling.
- Which conditions remain mandatory.
- How old transactions are kept, canceled, or replaced.
- Which privileges are granted and which restrictions persist.
- How the decision is recorded and communicated appropriately.

Support staff should not edit effective data directly to bypass pending states. When permitted to intervene, the action must pass through corresponding enforcement and logging mechanisms.

Waiting long enough, telling a convincing story, or receiving no objections does not prove ownership. A new email may receive case correspondence without thereby becoming a trusted recovery channel for the account.

If the policy-evaluation or transaction-state component is failing, the system should hold back sensitive grants and treat the state as unable-to-evaluate. Never treat missing data as meaning no pending changes exist.

## 13. UI, Notifications, and Operational Observability

Users need to know what they are waiting for, what they can do, and which outcomes have not happened yet. Displayed copy should describe actual impact.

| Avoid Wording | More Accurate State-Matched Wording |
| --- | --- |
| "Email changed" when only candidate email is verified | "New email verified; email change request is still pending completion." |
| "MFA disabled" while pending review | "MFA change request is being processed; current sign-in requirements still apply per policy." |
| "Once timer ends you get right in" when evidence is missing | "After this time, you can continue if remaining conditions are met." |
| "All devices signed out" while revocation task is incomplete | Report only executed scope; show remaining state if needed |
| "Canceled successfully" when the change already applied earlier | State actual outcome and guide next steps |

Public entry points should not disclose whether an account exists, what email it is waiting to change to, or which authenticators it holds. Viewing detailed status requires appropriately scoped access mechanisms.

Notifications help detect unauthorized changes. Yet avoid embedding secrets, broad authentication tokens, or unnecessary sensitive details in notification payloads.

Operational monitoring may track:

- Waiting durations by transaction type.
- Number of requests held due to conflicts.
- Attempts to use tokens of canceled or completed transactions.
- Cases where authorization was issued but account conditions changed before application.
- Latency of session-revocation tasks and updates across related components.
- Signs of one source repeatedly creating requests to delay or disrupt recovery.

Never write OTPs, backup codes, cookies, or usable tokens into logs. Audit data must suffice to explain decisions, with proper access controls and retention limits.

## 14. Mistakes to Avoid

| Mistake | Why It Is Dangerous | Handling Direction |
| --- | --- | --- |
| Overwriting active channel with candidate channel too early | Other components may use an unauthorized channel | Separate effective data from proposed data |
| Letting candidate email self-approve email change | Requester manufactures their own evidence source to take over account | Require policy-accepted ownership grounds beyond receiving a code at the new channel |
| Checking only the waiting period | May skip approvals, evidence, or changed states | Check all conditions together |
| Letting every public request lock the account broadly | Adversary can cause denial of service | Scope restrictions by verification level and risk scope |
| Password reset auto-completes pending MFA removal | Weaker branch defeats controls | Keep password-reset and MFA-change authority separate |
| Blocking only in the UI | Other APIs or stale tabs can still execute | Enforce conditions server-side |
| Editing target while keeping evidence and tokens | Approval for B could be used to activate C | Bind to exact change content and version |
| Trusting validly signed token after cancellation | Revoked grant remains usable | Check authoritative state and enforce single-use consumption |
| Inconsistent cancel and apply handling | Reported state diverges from credential state | Protect concurrent updates and reflect accurate outcome |
| Support bypasses conditions via direct data edits | Creates uncontrolled policy-bypass path | Design exceptions with scope, authority, and auditing |

## 15. Checklist When Designing Restrictions

A clear specification should answer:

- Which change types are considered sensitive and carry a pending state?
- Is candidate data separated from effective data across all related components?
- Which evidence proves control of the new value, and which grants authority to modify the account?
- By what criteria does a recovery request conflict with a pending transaction?
- During the wait, which activities are permitted and which must be held?
- Which event starts the waiting period, when does it expire, and when is re-verification required?
- Can creating a new request or resending a code extend, shorten, or replace a transaction?
- How are cancellation, application, expiration, and target modification handled consistently?
- If the active method is suspected compromised, are revocation and granting a new method decided separately?
- Do UI and notifications accurately describe what happened and what remains pending?

Pending-change restrictions protect the interval while security configuration is still in flux. The goal is letting users proceed along a justified path, keeping privilege boundaries intact, and applying changes only when all current conditions are satisfied.