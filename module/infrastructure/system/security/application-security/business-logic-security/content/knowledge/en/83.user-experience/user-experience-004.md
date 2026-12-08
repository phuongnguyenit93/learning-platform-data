# Confirmation for risky action

## 1. Goal and scope

**Confirmation for risky action** is a step that helps users review an important action, understand its target and consequences, and actively decide whether to proceed. Examples include approving a refund, making an exceptional price change, revoking admin privileges, or deleting a large dataset.

In the **User Experience** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, the confirmation step must connect with business invariants, the state machine, object-level permissions, transactions, and idempotency. A nice dialog or a `confirmed=true` field does not stop callers from calling the API directly, altering payloads, or sending duplicate requests.

The goal is to combine a clear experience with sound backend decisions: users view exactly what is about to happen; the system executes only what is permitted and still valid; and undetermined outcomes do not trigger an unfounded replacement execution.

After this lesson, you should be able to:

- Choose a confirmation level proportional to the action's consequences.
- Distinguish intent confirmation, authentication, permission checks, and approval.
- Bind viewed content to the object, actor, version, and operation scope.
- Design flows resistant to post-view payload tampering, step skipping, and duplicate execution.
- Accurately display recorded, processing, and undetermined states.
- Test both the interface and backend invariants.

## 2. What problems does confirmation solve?

### 2.1. Reducing mistakes before a consequential decision

Users may pick the wrong order, be in the wrong organization, misread an amount, or click a button out of habit. A review step is useful when it clarifies facts the user is capable of checking before acting.

Conversely, an "Are you sure?" dialog appearing on every operation can train users to click through reflexively. Adding clicks does not automatically improve decision quality.

A confirmation step should answer concrete questions:

```text
What action am I performing?
On which object, and in which organization or scope?
What is the value and recipient/impact scope?
What will happen after I submit?
At which step can I stop or edit?
```

### 2.2. Controls serve different roles

| Control | Primary question | Cannot replace |
|---|---|---|
| Authentication | Which identity is the caller bound to? | Permission on a specific object |
| Object-level permission | Is the actor allowed to perform this action on this object? | Validity of state or amount |
| Intent confirmation | What is the user asked to review and submit? | Authorization, invariants, or someone else's approval |
| Step-up authentication | Does it meet authentication strength/freshness per policy? | Correct business decision or content semantics |
| Approval | Does the decision satisfy approver, content, and sequence policies? | Integrity of execution step and deduplication |
| Transaction and idempotency | Is the decision recorded consistently without out-of-contract replay? | User clearly seeing the content |

A validly logged-in user who clicks confirm may still be barred from self-approving a request they created. An authorized user also cannot approve a cancelled request or one exceeding business limits.

### 2.3. Do not elevate technical trails into absolute proof

The backend can record that a valid request referenced the right confirmation context. That alone does not prove the user read every line, understood all consequences, or that the device was uncompromised.

Re-typing an object name, checking a box, or step-up authentication can support a specific goal. They are not absolute anti-automation mechanisms, nor do they turn every operation into an indisputable decision.

## 3. Choosing confirmation level by risk

### 3.1. Assessing consequences and recoverability

Factors that can influence design include:

- Degree of impact on money, access privileges, data, or others' operations.
- Scope of a single object versus bulk objects.
- Practical reversibility and the point where stopping is no longer possible.
- Likelihood of users selecting the wrong item or struggling to tell objects apart.
- Context sensitivity and applicable authentication/approval policies.

These are design criteria, not a mandatory universal scoring scale for every product. Rules deciding control levels must be enforced by the system, never letting the caller send `risk=low` to skip steps.

### 3.2. Confirmation patterns and their limits

| Approach | When useful | Limits to understand |
|---|---|---|
| Review and button with specific action name | Decision has clear content, needs fewer misclicks | Does not verify permissions or current data by itself |
| Dedicated review screen | Many facts to read, before/after comparison, or large scope | Navigation must not be used as proof of confirmation |
| Re-typing object name | High-consequence deletion or change needing exact target focus | Can be autofilled; not a secret or permission |
| Step-up authentication | Policy requires fresher or stronger authentication | Does not replace approval, invariants, or content binding |
| Independent approval | Policy requires another person or multi-level approval | Still must bind decision to content and revision |
| Undo with appropriate guarantees | Operation truly has a safe recovery window | Must not promise undo if external effects are irrevocable |

Do not force users to type a generic word like "AGREE" for every action and treat it as primary protection. If typing a name is needed, clarify that step's purpose and support appropriate input methods; avoid turning typos or motor accessibility issues into unnecessary barriers.

### 3.3. Keep decision control clear

The primary button must state the action, never using a vague label like "OK" when the user is approving a specific amount. The back button must allow inspection without causing effects.

Avoid exaggerated or high-pressure warnings meant to force clicking through. State real consequences, stopping conditions, and next steps. Do not promise "can undo anytime" if the product's contract lacks that guarantee.

## 4. Example: approving a refund request

### 4.1. Business context

Suppose a product has illustrative rules:

- The staff member who created a request cannot self-approve it.
- The approving actor must have permission for the specific request, order, and tenant.
- Requests can only be approved from the appropriate pending-review state.
- Amount must be positive, match the currency, and not exceed the refundable balance under related commitments.
- Approval is recorded first; sending the external refund request is the next step.
- Each request has only valid approval transitions per state machine; retries create no extra effects.

This is the example's policy, not a conclusion that every product must share the exact workflow. The confirmation step must present the content that actual policy requires the approver to review.

### 4.2. Content the user needs to see

A review area can display:

```text
Approve refund

Unit: Store A
Order: DH-731
Refund request: HT-318
Amount: 1,500,000 VND
Destination: Original payment method of order, ending in 4821

After approval, the request will move to refund execution.
Closing this screen after submitting does not cancel the recorded request.

[Back]   [Approve 1,500,000 VND refund]
```

Object names, organization scope, amount, and destination all reduce confusion. Do not display only cryptic internal IDs or a generic warning sentence.

Masked data must still be distinguishable within permitted context. Two methods sharing the same last few digits are not automatically the same recipient; the system needs exact backend references and clear display so users are not misled.

### 4.3. Displayed value must match executed value

In the example, the UI displays `1,500,000 VND`, while canonical data might be decimal string `1500000` with currency code `VND`. Units, precision, and formatting must stay consistent.

Do not round an important value to the point where the user confirms a number that appears different from what executes. Do not omit currency codes or format separators in ways that mislead users about magnitude.

If the screen allows editing amount or destination, editing must lead to validation and a new confirmation context per contract. Do not keep an old summary while the outgoing payload changed.

## 5. Binding confirmation to a specific intent

### 5.1. Server-generated confirmation context

The server can issue a confirmation context containing:

- Tenant, actor, or permitted delegation relationship.
- Action type and target object.
- Revision/generation of the object and critical dependencies.
- Normalized amount, currency, recipient, or impact scope.
- Policy/content version affecting the decision.
- Expiration deadline and usage status of the confirmation context.

This data is stored or bound under the designed trust model. The client does not self-declare all content and merely append `confirmed=true` to ask the server to believe a valid review occurred.

### 5.2. Example preparation response

```json
{
  "confirmation_ref": "confirmation-904",
  "action": "APPROVE_REFUND",
  "expires_at": "2026-10-05T09:10:00Z",
  "summary": {
    "organization_display": "Store A",
    "refund_ref": "refund-318",
    "refund_display": "HT-318",
    "order_display": "DH-731",
    "refund_revision": 12,
    "refund_state": "PENDING_REVIEW",
    "amount": {
      "value": "1500000",
      "currency": "VND"
    },
    "recipient_display": "Original payment method of order, ending in 4821",
    "effect": "APPROVAL_THEN_REFUND_PROCESSING"
  }
}
```

This is illustrative data for a client permitted to view it. The server holds the real recipient reference and conditions to verify; masked strings must never be used as execution keys.

`confirmation_ref` is merely a protocol reference. Knowing the reference does not grant approval or read permission. Designs using signed tokens must also define binding, expiration, and replay prevention; signatures do not replace current-state checks.

Technical fields like nonces, digests, or authentication details need not become main content on the user screen. Present only what helps them decide and trace appropriately.

### 5.3. Confirmation request only selects the verified context

A request can send:

```json
{
  "command_ref": "command-772",
  "confirmation_ref": "confirmation-904"
}
```

The server resolves intent from the bound context and authoritative data, never accepting a new amount to silently swap the viewed amount. If the API needs extra fields, reconcile them against context and change contracts rather than letting them expand scope.

Command/reference idempotency must have appropriate scope and fingerprinting. A reference known or chosen by the client does not entitle the client to control someone else's saved outcome.

### 5.4. Material content or condition changes require re-review

If the amount changes from 1,500,000 to 15,000,000, the old confirmation must not be used to approve the new amount. If the actor loses permission, the object is cancelled, or applicable policy changes, the backend must re-evaluate under current rules.

Revision is one way to detect changed data, but understand what it covers. If the recipient lives on another object and the request's revision did not change, checking only the request revision may be insufficient.

Dependent versions or critical canonical content can be bound additionally per design. Do not automatically regenerate the latest summary and apply it while the user was still confirming the old summary.

## 6. Preparation and execution workflow in the backend

### 6.1. Preparation step does not execute the action

The preparation endpoint checks the caller, object-level permissions, and eligibility to present choices. It pulls data from trusted sources and issues the confirmation context.

In the example, preparation neither approves nor sends a refund. Opening a dialog or loading a page must not be treated as confirmation. If the product temporarily reserves resources during preparation, that is a separate behavior requiring explicit scope, timeout, and cleanup.

Checks during preparation ensure accurate UX, but do not freeze permissions or state until execution. Execution must still re-verify.

### 6.2. Pseudocode for the confirmation step

```text
Authenticate caller and determine tenant from trusted context
Validate structure of command and confirmation reference

BEGIN TRANSACTION
    Coordinate on confirmation, refund request, and related budget data
    Read object within server-determined scope and relationships
    Verify current actor permission on the object

    Look up command idempotency and verify fingerprint
    If valid outcome already exists:
        return saved decision without executing again

    Verify confirmation belongs to right actor/scope/action
    Verify usage state, deadline, and generation
    Verify revision and dependencies of viewed content
    Verify step-up authentication if policy requires
    Verify actor does not violate creator/approver rule
    Verify state machine and amount/budget invariants

    Record budget/commitment portion to protect per policy
    Transition request to accepted approval state
    Mark confirmation consumed, linked to command
    Write command outcome, audit, and job outbox
COMMIT

Return saved acceptance outcome and status lookup path
```

Pseudocode describes responsibilities. Locking/versioning mechanisms and data constraints must genuinely coordinate concurrent updates. Reading remaining refundable amounts outside the transaction and assuming they stay unchanged can let two requests over-allocate one budget.

### 6.3. Every call path must uphold invariants

Web UIs, mobile apps, background jobs, internal APIs, and admin tools must have no path bypassing checks for the same action type. Showing buttons only to certain roles does not protect endpoints from direct callers.

In the refund example, accepted commitments—not just completed refunds—must be counted if that is the product's limit basis. Do not let execution wait windows open room for multiple approvals exceeding the allowed total.

The confirmation step does not permit exceeding limits, self-approving, or skipping higher-level approvals. If content requires re-approval, route it through the proper workflow instead of turning the confirm button into a special privilege.

### 6.4. Announce outcomes only after appropriate persistence boundary

If the transaction rolls back, do not return an approval-recorded notice and do not emit jobs as committed. If commit succeeds but the response is lost, the backend must provide a way to look up the command to avoid replacement execution.

An outbox can keep execution intent within the source transaction, while external refund steps still need dedicated idempotency and reconciliation. "Approval recorded" does not mean the provider finished refunding.

## 7. Versioning, expiration, and single use

### 7.1. Confirmation context has its own lifecycle

A confirmation can have states like `ISSUED`, `CONSUMED`, `EXPIRED`, `CANCELLED`, or `INVALIDATED`. This lifecycle differs from the refund request lifecycle.

`CONSUMED` must link to the command that used it. A caller retrying the same command may receive the saved outcome, not permission to reuse the confirmation for a new approval.

Do not treat "signature verified on token" as sufficient. The backend must also know whether the context is still usable and belongs to the right actor, action, and object.

### 7.2. Expiration does not negate an already-recorded decision

Confirmation deadlines are evaluated using server time at the defined decision point under proper coordination. Client-sent countdowns or timestamps have no authority to keep a context valid.

If a command was already accepted and the response was lost, retrying after the deadline must still look up the old outcome before concluding about a new call. Do not return a message leading users to believe nothing happened merely because the confirmation has since expired.

If the context genuinely expired and the command was never accepted, require re-preparing per policy. Re-preparing neither auto-approves nor blindly keeps old content if authoritative data changed.

### 7.3. Two tabs and two confirmations cannot jointly break invariants

Two tabs can open two confirmations for the same request at revision 12. Disabling the button in the first tab does not lock the second tab or another caller.

The state machine and version/locking mechanisms must ensure only valid transitions succeed. If the request was already approved by command A, command B must not create another execution merely by using a different key or confirmation.

Budget scope can also span wider than one request. Two distinct refund requests for the same order must coordinate on the data protecting refundable balance, not just lock individual confirmations.

### 7.4. Which changes require re-confirmation?

Clearly define changes affecting semantics or decision conditions. For instance, amount, destination, target set, delegation authority, or approval level may be material; an unrelated technical change may be handled differently if the contract allows.

Do not assume all revision differences can be ignored, nor assume every revision change proves intent changed. Versioning models and policies must let the backend evaluate accurately while preserving what the user confirmed.

If re-review is needed, return a clear outcome and issue a new context. Do not mutate the old confirmation's content as if the user had viewed the new version.

## 8. Step-up authentication and protecting interactive flows

### 8.1. Step-up authentication is not approval authority

Policy may require fresher or stronger authentication before a risky action. The backend must verify identity, timestamp, purpose, and scope of authentication evidence per the chosen trust model.

A successful step-up authentication does not allow an actor to self-approve if rules forbid it, does not expand tenant scope, and does not replace verifying amounts or state.

If binding authentication evidence to a specific transaction or context is required, design and verify that binding. Do not infer from a "recently authenticated" flag that all content across all tabs has been confirmed.

### 8.2. Returning after login does not auto-execute

When a login session expires mid-flow, re-authentication must preserve current data scope and identity. If the user logs in with a different account, the prior account's confirmation does not transfer ownership.

After restoring access, check the status of any submitted command, then return the user to the required review step. Do not auto-submit an old payload right after login redirect merely because the button had been clicked earlier.

Extending login does not extend business confirmations. Expiration and generation of each control must be evaluated independently.

### 8.3. Protecting requests and displayed content

Web flows need appropriate defenses against forged requests via user sessions and misleading UI framing. Specific mechanisms must fit the application's session management and architecture.

Object names, notes, and inputs must be displayed as data, never executed as arbitrary content. A string can spoof labels or obscure information if the interface renders unsafely.

Server-generated summaries maintain protocol consistency, though they do not guarantee a tampered client displays honestly. Preserve corresponding application and session protections; confirmation does not solve all device or browser risks on its own.

### 8.4. Do not leak secrets for navigation convenience

Do not place session tokens, step-up authentication evidence, or secret confirmation tokens in URLs, analytics, or error messages. References used for lookup still require permission checks on every endpoint.

Data retained to restore screens needs appropriate scope, expiration, and protection. Do not store full sensitive payloads just so users can reopen a dialog.

## 9. Designing UI states accurate to outcomes

### 9.1. An illustrative UI model

| UI state | Appropriate content and actions |
|---|---|
| Preparing | Indicate loading data; disallow confirmation until valid content arrives |
| Reviewing | Show object, scope, value, and consequences; clear back path |
| Submitting | Immediate feedback that request was sent; restrict repeated UI clicks |
| Recorded, executing | Show saved decision and tracking path; do not call external effect completed |
| Verified complete | Show outcome matching scope confirmed by authoritative source |
| Re-review needed | Explain changed data/conditions within permitted scope and fetch new content |
| Expired unaccepted | End old context; allow re-preparing per contract |
| Outcome unknown | Retain reference, check status; discourage replacement command |
| Rejected | State next handling aligned with permissions and failed condition type |

The UI model is not the source of truth for backend state. Reloading, opening another tab, or navigating history must not create a new business outcome.

### 9.2. Success feedback must state the right layer

In the example, after commit, display:

```text
Approval recorded for request HT-318.
The refund request is pending execution.
You can view status in the request record.
```

Do not show "Refund succeeded" if only an outbox entry was created or an internal approval decision was recorded. When the provider confirms the final outcome, the UI can update based on corresponding evidence.

If partial outcomes or compensation steps occur, accurately reflect scope. A generic message must not hide which objects changed and which did not.

### 9.3. Timeouts need a lookup path

Client timeout or closing the tab does not prove the request rolled back. When outcome is unknown, show a message like "Outcome could not be determined. Checking status" with an appropriate lookup action.

Use the command reference to retrieve outcomes per permission. If the contract permits resending the same command and key to fetch results, preserve that mapping; never generate a new key on every network error.

An access error during lookup also does not prove the command never happened. Do not let the UI turn every error into an invitation to "do it again" without checking the old outcome.

### 9.4. Closing dialog and business cancellation differ

Before submission, going back can simply mean taking no action. After submission, closing the dialog changes only the UI, unless a separate cancel command is accepted by the backend.

If the product supports cancellation, explain when cancellation is possible and whether the cancel outcome is recorded or still pending. Do not promise halting an effect that an external system already accepted and no longer allows revoking.

Do not trap users inside a modal solely because a request is running. Allow leaving the screen while keeping a way to monitor the processing command within permitted scope.

### 9.5. Keyboard, screen reader, and touch support

Important content needs clear labels and text, not just red color or icons. State action name, amount, and object in ways readable by assistive technologies.

Manage focus properly when opening and closing modals; keep navigation order intuitive and allow going back. Avoid focus placement or key handling where an unintended Enter immediately triggers a dangerous action.

Submitting, re-review needed, and unknown outcome notices need recognition beyond visual-only changes. Avoid emitting continuous repeated announcements that disrupt tracking. Button size and spacing should reduce misclicks, especially on touch screens.

If typing an object name is required, support suitable input methods and explain clearly what value to enter. This is an attention check, not a secret to authenticate the user.

## 10. Confirmation for bulk actions

### 10.1. Displayed numbers must bind to the actual target set

A dialog saying "Delete 128 documents" must not lead to the backend applying to all documents matching the filter later, once that set has grown to 250.

Use a selection reference bound to a specific target set or server-managed versioned selection semantics. If the contract uses a dynamic set, present that accurately and check change conditions, rather than treating a preview count as a promise of the final set.

Client-sent `count=128` does not prove the execution set has 128 items. The backend must determine targets and permissions over the necessary scope per policy.

### 10.2. State clearly whether atomic or partial

If a batch permits partial success, inform users and provide accurate post-execution results. Do not use an "already deleted" message for the whole set when only part was accepted.

If the product requires all-or-nothing, the implementation must carry corresponding guarantees. A confirmation dialog does not automatically create a transaction across multiple systems.

For background jobs, "task accepted" and "all items completed" are two different states. Job cancellation must also match real capability, not merely stop a progress bar.

### 10.3. Do not disclose unauthorized data in reviews

Previews, counts, and sample items can leak information if filters span multiple tenants or unauthorized scopes. Enforce permission checks at the review step as well, not only at execution.

Target IDs and revisions must be stored appropriately for verification. Do not put the entire sensitive dataset into logs or confirmation screen URLs.

## 11. Case study: content changes between review and confirmation

### 11.1. Timeline

Suppose request `refund-318` is at revision 12, amount `1,500,000 VND`, created by a different actor than the approver. Related budget limits must still be checked at execution time.

| Step | Event | Correct outcome |
|---|---|---|
| 1 | Approver opens review | Creates confirmation A bound to revision 12 and 1,500,000 VND |
| 2 | A valid edit raises amount to 1,800,000 VND, revision 13 | Confirmation A's content does not auto-update |
| 3 | Approver submits confirmation A | Reject using stale context; do not approve new amount with old confirmation |
| 4 | UI fetches updated data | Displays change, creates confirmation B, and prompts review |
| 5 | Approver actively confirms B with command C | Backend checks permissions, approver rule, state, and current budget |
| 6 | Command C commits decision at revision 14 | Consumes B, records C outcome and outbox in same transaction contract |
| 7 | Response lost, client retries C | Returns saved decision, creates no second approval or effect |
| 8 | Worker executes refund | Uses dedicated deduplication/reconciliation; UI tracks real outcome |

If the backend read the latest amount at step 3 and approved it, it might pass some data checks yet break the meaning of confirmation. The user never reviewed the 1,800,000 VND decision in that context.

### 11.2. Other branches to keep right

If the approver's permission is revoked after review, the backend must reject per current permissions. Confirmation A or B does not keep permissions alive forever.

If another tab already approved first, the remaining tab must receive the appropriate outcome/conflict. Never recreate effects by rotating keys or ignoring the new state.

If refundable budget was already claimed by another request first, an unexpired confirmation still cannot exceed the total. The review step does not freeze invariants unless an explicitly designed reservation mechanism exists.

### 11.3. Limits to communicate to users

A re-review notice can state "Request details have changed. Please verify the amount before approving," within what the caller is still permitted to view.

Do not render a new dialog with a subtly changed amount in a hard-to-notice spot and auto-resubmit. The goal is giving a decision opportunity over new content, not merely minting another valid backend token.

## 12. Testing abuse scenarios and UX failures

| Scenario | What to verify |
|---|---|
| Direct API call bypassing screen | Risky endpoint still enforces confirmation contract and all invariants |
| Self-sending `confirmed=true` or invalid reference | Not treated as valid confirmation evidence |
| Modifying amount, recipient, or object after review | Does not execute different content with old confirmation |
| Using confirmation from another tenant/actor | Rejected; leaks no summary or receipt beyond permissions |
| Caller has role but lacks permission on object | Blocked at prepare and execute per policy |
| Creator self-approves despite step-up auth | Creator/approver rule still enforced |
| Permission lost after prepare | Does not approve using stale permission |
| Object or dependency changes version | Accurately evaluates content and prompts re-review when needed |
| Confirmation expired or invalidated | Not auto-extended or reused via new key |
| Two tabs use two confirmations for same request | State machine and version block invalid approvals |
| Two requests contend for one order's refund budget | Total commitments do not exceed policy invariant |
| Double-click, repeated Enter, or network retry | Creates no duplicate business effects |
| Same command with altered material payload | Idempotency conflict handled; does not apply new intent |
| Transaction rolls back after consume step | No partial state announced as committed |
| Commit succeeds but response lost | Look up command; UI does not assert definitely not executed |
| Closing tab or aborting client request | Not mistaken for backend cancellation |
| Provider slow or times out | Does not show refund complete, does not auto-send replacement effect |
| Re-authenticate with different account | Does not continue prior actor's confirmation |
| Session exploited for forged requests or UI framing | Session/request and UI protections enforced appropriately |
| Object name contains button-like text or HTML | Rendered as data, does not spoof confirmation flow |
| Different currency formats and locales | Users see exact value, unit, and consequences executed |
| Using keyboard, screen reader, or touch screen | Content, navigation, and statuses readable; unintended activation avoided |
| Batch target set changes after preview | Does not silently expand reviewed targets |
| Batch partially succeeds | Outcome and recovery shown accurately by scope |
| Telemetry or serializer fails | Leaks no secrets, does not re-execute command |

Backend tests must verify final data, revisions, command results, confirmation states, and related audits/outboxes. For external steps, verify actual effect counts in an appropriate mock environment.

UI tests must observe whether users can distinguish object, value, back step, and unknown outcome. Merely asserting a modal appeared or a button became disabled is insufficient to prove flow safety.

For concurrency, use synchronization points to create the exact prepare, data mutation, and commit ordering to verify. For timeouts, separately test pre-commit failures, post-commit failures, and post-external-send failures; they do not share the same recovery.

## 13. Auditing and observability of confirmation

### 13.1. Record accurately what the system observed

Dedicated trails may be needed for:

- Issued review context, along with content version and scope.
- Confirmation attempts, actor, and policy verification outcome.
- Committed decision, command, revision, and consumed confirmation.
- External execution jobs and related reconciliation outcomes.

Do not record "user read and understood" solely because the summary loaded. Do not take client-side analytics as sole proof that a decision was accepted.

If saving a decision content snapshot, select sufficient explanatory data with clear access and retention policies. Never store session secrets, step-up auth codes, or raw confirmation tokens in general audits.

### 13.2. Measuring friction and errors without weakening controls

Attempt counts by bounded operation/result/reason, expiration rates, re-review rates, and undetermined outcome rates can be tracked. Detailed investigative references stay in access-controlled stores, not unbounded metric labels.

Many users going back might indicate confusing content, or that the review step is helping catch mistakes. Many stale errors might stem from a slow UI, concurrent edits, or attempts to reuse old context. Investigate root causes rather than assuming every signal is an attack or unnecessary friction.

Never reduce errors by dropping revision checks, allowing self-approval, or turning timeouts into successes. Operational metrics only improve genuinely when UX gets clearer while invariants remain intact.

### 13.3. Telemetry failures must not alter outcomes

Do not re-execute commands merely because operational metrics or logs failed to emit. If an audit type is a mandatory durable requirement, keep it within its own transaction contract rather than mixing it with best-effort analytics or counters.

Post-incident support should rely on references and authoritative source outcomes. Do not ask users to send token screenshots or full sensitive payloads to prove they clicked a button.

## 14. Self-check questions

**Is a confirmation checkbox enough to protect a risky API?**

No. The backend must still verify permissions, state, content, expiration, invariants, and the confirmation usage contract. Callers can bypass the UI.

**Does step-up authentication allow the creator to self-approve?**

No, if policy forbids self-approval. Authentication and approval serve different roles.

**Why bind amount and recipient to the confirmation context?**

So a choice made on viewed content cannot be applied to different content. The backend must verify both the object and dependencies affecting decision semantics.

**Does disabling the button prevent all duplicate requests?**

No. Multiple tabs, direct callers, and network retries can still send additional requests. State machines, transactions, and idempotency preserve invariants at the source.

**Does a timeout after clicking confirm mean the operation failed?**

No. The command may have committed. Look up by reference and contract rather than auto-creating a replacement execution.

**Does closing the modal after submitting cancel the backend?**

Not by default. Business cancellation requires its own command and conditions; closing the UI does not undo a saved decision.

**If confirmation expires after the command committed, what should a retry do?**

Look up and return the old command's outcome per permissions, instead of denying history or re-executing. Deadlines do not erase an already-accepted decision.

**When does a confirmation step add value to business logic security?**

When users get a chance to see the exact object, value, and consequences; the backend only executes bound content that remains valid; and all outcomes, retries, or recoveries preserve permissions, approvals, and invariants.
