# Secure default action

## 1. Which defaults help users avoid unintended impacts?

In the **User Experience** chapter, a secure default action is a design approach ensuring that the initial state, pre-selected options, and behavior when no explicit decision has been made do not automatically trigger a sensitive business change. Users need to understand what they are doing, on which object, and with what scope of impact before performing that action.

For example, opening a refund screen should not pre-select "full refund," check "skip approval," or immediately submit the transaction when the user presses Enter in a notes field. An option like "Review request" or "Save draft" is usually more appropriate during the input step, if aligned with the product workflow.

In business logic security, this design has two related goals:

- Reduce legitimate users accidentally choosing an action with greater consequences than intended.
- Ensure attackers cannot turn missing values, default choices, or error-handling paths into ways to bypass permissions and business rules.

**A safe default in the interface must be accompanied by server-side controls.** Hidden buttons, unchecked checkboxes, or a confirmation screen do not stop direct API calls.

### 1.1. Safety must be evaluated in context

| Scenario | Risk-prone default | More suitable option in illustrative context |
|---|---|---|
| Entering refund request | Pre-selecting full refund and submitting immediately | Choose explicit scope, review data before submitting |
| Editing price | Applying new price to all related orders | Apply only to selected objects and within permitted authority |
| Opening approval dialog | Pre-focusing irreversible approve button | Prioritize reading info or a lower-consequence action |
| Closing pending processing screen | Auto-cancelling or auto-resubmitting transaction | Close display; preserve true state and provide lookup |
| Failed to load policy | Allowing so user is not interrupted | Do not execute unsupported action; preserve needed data and state status clearly |
| Missing `mode` field in API | Implicitly treating as `APPROVE_ALL` | Reject ambiguous command or only accept an endpoint with fixed semantics |

"Safe default" does not mean every system must always choose Cancel. Cancelling an already-effective command can also be a sensitive action. Holding reservations indefinitely can also cause operational issues. Determine which states may remain unchanged, which actions require an authorized principal, and which expirations belong to designed automated workflows.

## 2. Distinguish UX defaults from permission decisions

### 2.1. The interface suggests, the server decides

The interface may pre-select a lower-risk option to assist usability. The server must still independently determine:

- The authenticated principal and actual working tenant/scope.
- Permission to perform the action on the specific object.
- State and version permitting the transition.
- Prices, amounts, currency, limits, and related invariants.
- Valid approval or delegation basis, if the workflow requires it.
- Whether the intent has already been processed, per the idempotency contract.

A default-sent `approved=false` field does not prove the approval flow is safe. If an attacker changes it to `true` and the server trusts that value, the flaw lies in delegating permission decisions to the client.

Similarly, an "I confirm" checkbox is merely input data. It does not prove the sender is authorized, read the content, or is permitted to change prices. If the product requires stronger confirmation, there must be a mechanism matching the threat model, not just adding a boolean.

### 2.2. Missing data must not be inferred as broader permission

The following values must be distinguished by the API contract:

```text
Absent field
Field with null value
Empty string
Value false or 0
An explicitly specified valid choice
```

For example, a missing `amount` must not be interpreted as "refund entire remaining balance." A missing `approval_required` must not be interpreted as "no approval needed." This field should be computed by the server per policy rather than letting the client decide.

A draft may allow omitting certain fields because it has not been submitted yet. That does not mean the submission or execution endpoint may accept the same missing fields. Each step should have explicit actions and schemas, rather than one endpoint guessing intent using numerous defaults.

If partial updates are supported, define whether an absent field means keep unchanged or error, and whether `null` is used for clearing. Do not let framework binding mechanisms inadvertently wipe out control scopes or trigger another action.

## 3. Walkthrough example: submitting a refund request for approval

Suppose the product has an illustrative workflow:

1. Staff creates a draft for an order within their assigned scope.
2. Staff enters amount, reason, and evidence per policy.
3. Server provides normalized review data.
4. Staff actively submits the request; state transitions to pending approval.
5. Refunds of `200,000 VND` or more require approval by another authorized person. The requester cannot self-approve.
6. Only an eligible execution step may reserve limits and send the refund command through the payment workflow.

The threshold and roles above are assumptions for this lesson. Another system may use different rules.

For a `450,000 VND` request, the button at the end of the review screen should state the exact step being performed, such as **"Submit approval request for 450,000 VND"**. Do not use "Refund succeeded" when the server has only received a request pending approval.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Actively submit valid request
    PENDING_APPROVAL --> APPROVED: Authorized person approves
    PENDING_APPROVAL --> REJECTED: Reject per workflow
    APPROVED --> SUBMISSION_PENDING: Re-verify and reserve validly
    SUBMISSION_PENDING --> PROCESSING: Send to payment system
    PROCESSING --> CONFIRMED: Outcome confirmed
    PROCESSING --> FAILED_FINAL: Verified failure
    REJECTED --> [*]
    CONFIRMED --> [*]
    FAILED_FINAL --> [*]
```

The "Review" screen is a user experience state; it is not necessarily a business state in the diagram. Simply opening that screen does not transition the draft to submitted, create an approval, or reserve funds.

If the payment gateway's outcome is unclear due to a timeout, do not automatically treat it as a final failure and create a new refund. The UI default at that moment must support lookup and status clarification per contract, not mask uncertainty with a retry button that causes new side effects.

## 4. Designing initial values, scope, and action labels

### 4.1. Do not pre-select exceptions as the easiest path

Options like "bypass limit," "apply to all," "no approval needed," or "use admin account" should not be automatic fallbacks when the user has not yet chosen a valid option.

If legitimate business exceptions exist, they require dedicated actions with corresponding permissions, conditions, reasons, and audit trails. Do not use a checkbox to turn a normal workflow into a privileged workflow without server-side re-evaluation.

Automation according to a defined policy is not synonymous with an unsafe default. For instance, the server may automatically route approvers to an appropriate group. What must be avoided is auto-approving or escalating privileges because no approver was found, data was missing, or a dependent service was down.

### 4.2. Choose suggested values based on sensitivity

| Component | Design approach in example |
|---|---|
| Refund amount | Do not use an empty field to implicitly request full refund; suggested values must be explained and server-checked |
| Currency | Display clearly alongside amount; verify match with order server-side |
| Reason | Provide choices matching the action; do not pre-fill `OTHER` to bypass required fields |
| Approver | Determined by server per permissions and approval route; never default to creator |
| Object list | Explicit scope; do not auto-select hidden rows or items outside filters |
| Saved prior selections | Reuse only when context still matches; do not carry privileges or amounts across tenants |
| Primary action | Express exact outcome at current step, such as save draft, review, or submit for approval |

Not every field must be left blank. A safe, accurately server-determined default presented transparently can reduce input errors. Decisions should be based on consequences if the user skips that field, rather than a formalistic rule that "everything must always be re-selected."

### 4.3. Labels must describe action and consequence

"OK," "Continue," or "Confirm" are easily ambiguous when the same interaction might be saving a draft, submitting for approval, or executing payment. For sensitive actions, show verb and object, along with count or value when needed.

Example:

```text
Save draft
Review request
Submit 450,000 VND for approval
Approve 3 selected requests
Back to edit
```

Do not unexpectedly swap a button from "Review" to "Execute" due to slow data loading or a popup closing while the cursor remains in the same position. Significant changes in action require sufficient context to avoid accidental activation.

## 5. Keyboard, focus, and accessibility

### 5.1. Enter must not accidentally become a sensitive execution command

HTML has implicit form submission, such as when pressing Enter in certain input fields; the default submit button relates to button order in the form. Therefore, do not test only mouse clicks. See [HTML Standard — Implicit submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#implicit-submission).

An illustrative button structure for the request entry step:

```html
<form method="post" action="/refund-requests/RFD-42/review">
  <input type="hidden" name="csrf_token" value="SERVER_CSRF_TOKEN">
  <input type="hidden" name="expected_version" value="3">

  <label for="amount">Proposed refund amount, in VND</label>
  <input id="amount" name="amount_minor" inputmode="numeric" required>

  <label for="reason">Reason</label>
  <select id="reason" name="reason_code" required>
    <option value="" selected disabled>Select an appropriate reason</option>
    <option value="DAMAGED_ITEM">Damaged item</option>
    <option value="MISSING_ITEM">Missing item</option>
  </select>

  <button type="submit">Review request</button>
  <button type="button" id="save-draft">Save draft</button>
</form>
```

This is an illustrative structure and does not cover full form handling. Tokens must be issued and verified by the application's appropriate CSRF protection when using cookie-based authentication. `expected_version` remains untrusted input that must be checked against server data. Non-submitting buttons need dedicated handlers if functional.

The key design point is that submitting this form only requests **review**, not refunding or self-approving. The review endpoint still authenticates, authorizes, validates, and normalizes data; altering HTML attributes or calling the endpoint directly does not bypass those steps.

On the review section, the actual submit action can be a separate button with a specific label. Do not bind a page-wide Enter key to call the execution API in every context. At the same time, do not block all keyboard interactions: keyboard and assistive technology users must still be able to actively trigger valid buttons.

Explicitly declare `type` on buttons and test behavior when JavaScript fails to run or partially loads. A form losing its handler must not accidentally submit to a more sensitive endpoint. Server paths must remain safe even when the browser fails to follow the intended UX flow.

### 5.2. Focus and close buttons must align with consequences

For hard-to-reverse final steps, W3C dialog guidelines suggest initial focus can be placed on a less destructive action. It also describes Tab, Escape, and returning focus when closing a dialog. See [W3C WAI — Dialog (Modal) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Applied to the example, an information-rich dialog may prioritize the heading/summary region or a "Back to edit" button instead of auto-focusing the sensitive submit button. Focus placement must consider content structure and be tested with assistive technologies, rather than mechanically applying one spot to every dialog.

Closing a dialog usually only closes the review view. Do not automatically turn it into a server-side refund cancellation command. If cancelling a submitted request is genuinely desired, a separate cancel action with proper permissions and state is needed.

Message content should be readable by assistive technologies, not conveyed solely by color. When an action cannot yet be performed, show the cause and next step within the scope of information the user is permitted to know. Do not leave users guessing why a button is disabled without explanation.

## 6. Review the exact data that will be submitted

### 6.1. Summary must suffice to understand the decision

At the refund request review step, the following can be displayed:

```text
Order: ORD-105
Proposed amount: 450,000 VND
Reason: Damaged item
Evidence: Return record RET-204, version 2
Next step: Submit request, pending authorized approval
Current impact: No refund executed yet
```

Display only data the user is permitted to view; do not include full account details or sensitive records unnecessarily. The server must provide consistent interpretation of currency, amount, scope, and next steps.

OWASP emphasizes user awareness of critical transaction data, along with server-side control enforcement and protecting data from alteration between steps. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). An application review screen is an assistive layer; it does not inherently carry all assurances of an independent transaction authorization mechanism.

### 6.2. Bind review to content and version

One implementation approach is for the server to create a `review_ref` pointing to a snapshot of normalized content. In the example, the snapshot holds the proposed submission data tied to the draft at the evaluated version. It does not yet transition the draft to pending approval.

The reference can bind to:

- Principal and tenant from authentication context.
- Specific action, here submitting an approval request.
- Draft ID and version that must match upon submission.
- Reviewed amount, currency, reason, and evidence version.
- Policy or pricing data used for interpretation, along with handling rules if they change.
- Expiration time and consumed status per design.

The final submission command may carry only `review_ref`, draft ID, expected version, and idempotency key. The server retrieves content from the stored snapshot, re-verifies current conditions, and commits only content matching that exact scope. Do not read a new amount from the request body and apply it when the previous screen confirmed a different amount.

If critical data changes, require re-review or apply an explicit re-confirmation policy. Do not silently update the amount on the server and let the old confirmation button execute a larger amount unexplained to the user.

### 6.3. Review does not prove human intent and does not grant permission

An attacker can call the review-creation endpoint and then call the submit endpoint without ever viewing the screen. Therefore, `review_ref` primarily binds content across steps in the protocol; it does not prove a human read, understood, or was granted privileges.

The server must still verify object-level permissions, policies, state, and approval steps. If step-up authentication or stronger transaction confirmation is needed, design it specifically for the risk level. Do not treat a review token, a click event, or `confirmed=true` as a substitute for permission.

A review reference is also not a shortcut to access someone else's data. When switching accounts or tenants, do not reuse old snapshots if they no longer fit the scope. Do not write tokens or sensitive content into shareable URLs or arbitrary logs.

## 7. Keeping safe defaults in server-side transactions

### 7.1. Endpoints should have specific semantics

Actions in the example can be separated into:

```text
Save draft
Create review content
Submit reviewed draft for approval
Approve request
Execute eligible request
Cancel per rules of each stage
```

Each action has its own permissions, schema, and state transitions. Do not use an optional `mode` field that defaults to the highest-impact action. If a multi-action endpoint is still used, require specifying a valid action explicitly and evaluate corresponding permissions on the server.

### 7.2. Java-style pseudocode

The snippet below only illustrates validation boundaries of the approval-submission step; it is not complete standalone runnable code.

```java
Receipt submitReviewedRefund(SubmitReviewedRefund command, Principal principal) {
    return tx.required(() -> {
        RefundDraft draft = drafts.lockVisibleFor(
            principal, command.draftId()
        );
        authorization.requireCommandAccess(principal, draft, "REFUND_SUBMIT");

        IdempotencyEntry entry = idempotency.lockOrCreate(
            principal.scope(), "REFUND_SUBMIT", command.key(),
            fingerprints.forReviewedSubmit(command)
        );
        entry.requireSameSemanticRequest(command);
        if (entry.isCompleted()) {
            authorization.requireMayReadReceipt(principal, entry);
            return entry.receipt();
        }

        ReviewSnapshot review = reviews.lockOwnedBy(
            command.reviewRef(), principal
        );
        review.requireAction("REFUND_SUBMIT");
        review.requireTarget(draft.id(), command.expectedVersion());
        review.requireActiveAndUnused(clock.instant());
        draft.requireVersion(review.targetVersion());
        draft.requireState(DraftState.DRAFT);

        SubmissionPolicy policy = policies.forSubmission(principal, draft);
        policy.validate(principal, draft, review.contents());
        RefundRequest request = draft.submitForApproval(
            review.contents(), policy.requiredApprovals(review.contents())
        );

        drafts.save(draft);
        requests.save(request);
        reviews.consume(review, request.id());
        audit.appendSubmittedRequest(principal, request, review);
        outbox.enqueueApprovalRequest(request);

        Receipt receipt = Receipt.pendingApproval(request.id(), request.version());
        idempotency.complete(entry, receipt);
        return receipt;
    });
}
```

Components in the pseudocode must be implemented with the following guarantees:

- Principal scope comes from trusted authentication. Scoped lookups do not replace all action permission and object relationship checks.
- Idempotency key has appropriate scope and uniqueness constraint; server computes fingerprint from command content per canonicalization rules. Resubmitting the same key with a different semantic meaning must be detected.
- Checking command access does not silently grant execution rights; policy checks eligibility of a new submission. Completed replays must still verify current permission to read the receipt per contract.
- Snapshot binds to the exact principal, tenant, object, version, and action. Do not merely check that the reference string exists.
- Policy validates positive amount, currency, order scope, reason, evidence, and approval route from authoritative data. Do not accept `approved_by`, `skip_approval`, or client-asserted permissions.
- Saving the request, consuming the review, mandatory audit, outbox, and idempotency result all participate in the same transaction. Lock ordering and contention handling rules must be consistent across flows.
- Submission only transitions to pending approval. Do not disburse funds just because the method returned a receipt.

If policy or required data cannot be verified, do not fall back to a looser default route. The transaction must abort per contract, and the UI displays accurate recovery options without falsely claiming submission succeeded.

The submission step may check remaining refundable amount without reserving funds under this model. Because other requests can arise, the later reserve/execution step must still protect total limits inside its own transaction while verifying version-matched approvals. The review screen does not freeze all business data until payout.

## 8. Duplicate submissions, multiple tabs, and undetermined outcomes

### 8.1. Disabling buttons aids UX, idempotency protects business logic

After the user actively submits, the UI can disable the button and display "Submitting request." This reduces accidental clicks but does not block duplicate requests from multiple tabs, network retries, or direct API calls.

For the same submitted intent, keep the same idempotency key within the defined scope. Do not generate a new key on each retry solely because the previous promise timed out. If the user changes material content, a new intent protocol and appropriate re-review are needed.

When a review reference is single-use, the server must recognize a completed idempotency outcome before rejecting a retry due to the review being used or expired. Meanwhile, a new key must not be able to re-consume the snapshot and create a second request violating the state machine.

Do not share one global key across all users or all objects. When restoring screens, bind the intent identifier to the right account, tenant, and draft; avoid accidentally reusing data saved from another session.

### 8.2. Versions protect concurrently open screens

If tab A edits content moving the draft from version 3 to 4, tab B must not use the old version 3 review to submit content conflicting with the new state. The server must detect conflicts, keep true data consistent, and allow the user to re-read within permitted scope.

The UI may retain unsubmitted input to assist editing, but must not silently mix a new amount, an old reason, and evidence from a different version and treat that as confirmed content.

### 8.3. Timeout is not a failure default

When response is lost after submitting, the server may have committed. The UI should inform the user that the outcome is undetermined and provide lookup or same-intent retry per contract.

Do not display "No changes made" merely because a network error occurred. Do not automatically send a new command, auto-cancel, or revert on the server just to make the UI look consistent. State must come from the business source within valid permission scope.

Closing the browser, navigating back, or closing the dialog does not prove the request was cancelled. If a "Cancel request" button is needed, it must accurately describe the cancellable stage and have its own permission, state, concurrency, and side-effect checks.

## 9. Bulk operations and remembered selections

### 9.1. Default scope must not silently expand

In a refund requests table, "3 selected rows," "50 rows on this page," and "all requests matching filter" are three different scopes. Do not pre-select the broadest scope while showing only a few rows, leading users to think they are approving a small set.

For bulk operations, the review section should state:

- Number of objects and the action to be applied.
- Total value per currency, if meaningful; do not sum different currencies as a single unit.
- How the object set and data snapshot point are determined.
- Rules when an item loses permission, changes state, or no longer meets conditions.
- All-or-nothing versus partial behavior per product contract.

If filters change or new data arrives after review, do not automatically expand the execution set without an explicit policy. The server may use a frozen set of IDs/versions or a controlled selection set reference. Either way, per-object permissions must still be checked at the appropriate execution point.

Do not silently skip unauthorized items and then display "Approved all." For partial outcomes, accurately show what was processed within disclosable scope and guide retrying without repeating completed items. For all-or-nothing actions, never commit a partial set while reporting as if nothing changed.

### 9.2. Remembering preferences must not remember privileges

A display preference such as rows per page can be remembered for convenience. An option like "always skip approver," "use full limit," or "apply to all tenants" should never become a permission merely because it sits in user settings.

When reusing prior selections, check:

```text
Does it still match account, tenant, and action type?
Does it still match object scope and policy?
Can the user visibly see the restored selection?
Does that selection only affect display or alter permissions and side effects?
```

Browser autofill, caches, and post-re-login app state may no longer be valid. The server does not trust those values because they were "selected previously." Do not automatically resubmit sensitive commands just because a page was restored from history.

Saving a draft is also a data-saving operation, not inherently harmless in every context. It still requires object-level permissions, version handling, and appropriate data policies. What makes it lower risk in the example is not transitioning to approval/payment yet, not permission to store arbitrary content.

## 10. Useful confirmations, clear feedback, and real recovery

### 10.1. Focus friction where consequences lie

If every small click opens an "Are you sure?" dialog, users easily form a habit of dismissing or confirming without reading. When reaching a genuinely sensitive action, identical dialogs may no longer help them distinguish risk.

Consider confirmation based on irreversibility, object count, value, scope changes, and action rarity. Actions like opening pages, filtering lists, or editing drafts usually need direct feedback rather than multiple generic confirmation layers.

For sensitive actions, useful information includes action, object, amount/scope, and next step. An "I have read" phrase does not replace this info. A long warning that fails to state how much money is being refunded also does not aid better decisions.

Do not design layouts that make the risky choice the only prominent path while hiding the back option or giving it misleading labels. At the same time, valid options must work effectively via mouse, keyboard, and assistive technologies.

### 10.2. Messages reflect true server state

| Known state | Suitable message in example | Phrasing to avoid |
|---|---|---|
| Draft saved | "Draft saved, not yet submitted for approval." | "Refund succeeded." |
| Request submitted | "Request submitted, pending approval." | "Funds have been refunded." |
| Approved but payment not yet processed | "Approved, pending next processing step." | "Transaction completed." |
| Lost response, commit unknown | "Outcome undetermined. Please look up request status." | "No changes made, please create a new request." |
| Data changed after review | "Information has changed. Please review before submitting." | Silently applying new content with old confirmation |
| Insufficient permission | Message matching disclosable info level | Listing someone else's object data or privileges |
| Unable to verify mandatory conditions | "Unable to process right now" with appropriate guidance | Silently skipping checks or reporting submitted |

An optimistic display state may suit easily reversible edits, but should not make users believe money was refunded just because a request was sent. For async tasks, authoritative receipts and states must determine the final message.

### 10.3. Do not promise undo if only compensation is possible

An "Undo" button may only be valid before the command is processed. Once side effects occur, reversing them may require a different workflow, different permission checks, and may not even be feasible in the same way.

Therefore, accurately describe cancellable milestones, check state on the server, and handle races between cancellation and execution. Do not let the UI promise "can undo anytime" and use that promise to justify a default that sends funds immediately.

Automated expiration or reservation-release jobs may be a necessary part of the workflow. They must be defined in the state machine and operational policy, never triggered simply because a user closed a page or a UI timer hit 0.

## 11. Testing safe defaults and abuse scenarios

Testing must cover initial behavior, error behavior, and calls bypassing the interface. Looking at screenshots to see right button colors or unchecked checkboxes is insufficient.

| Scenario | Outcome to preserve | Evidence to verify |
|---|---|---|
| Opening screen first time | Does not auto-submit, self-approve, or execute | No sensitive business state transitions/outbox beyond defined actions |
| Pressing Enter while typing | Goes only to published default action, e.g., review | Does not accidentally call payment or approval endpoints |
| Navigating via keyboard/assistive tech | Can understand info and actively select valid action | Focus, button names, and announcements meaningful; no traps or forced mouse use |
| Closing review via close button or Escape | Closes display per design | Does not auto-cancel submitted requests or create new requests |
| JavaScript disabled or partially loaded | Does not fall into other sensitive side effects | Form fallback, action, and server validation preserve guarantees |
| Modifying DOM to enable disabled button or select `skip_approval` | Cannot bypass permissions/rules | Server ignores or rejects client-asserted privileges |
| Sending missing, null, or empty action/amount fields | Handled per specific schema | Does not infer full refund or approve all |
| Calling submit or execute steps directly | Does not skip conditions of that step | Permissions, state, mandatory review, and approval verified server-side |
| Modifying amount, reason, or evidence after review | Does not apply old confirmation to different content | Snapshot, version, and re-review policies enforced |
| Using someone else's or another tenant's review | Cannot apply or read unauthorized content | Principal, object, tenant, and action bindings enforced |
| Two tabs submit same draft | Only one valid state transition | Version, submitted marker, and unique constraint prevent duplicate requests |
| Double-click or retrying same intent | No duplicate business changes | Key, fingerprint, receipt, and events reflect single processing |
| Retry after review used or expired when prior command committed | Returns old result if still permitted per contract | Does not re-execute, does not force creating new key to recover outcome |
| Using new key with already-consumed review | Does not create unintended second request | State machine and review state still block duplication |
| Response lost after commit | Does not default to assuming nothing happened | Lookup or same-intent retry; UI does not blindly suggest new command |
| Policy or approval route fails to load | Does not silently lower control conditions | Does not fall back to self-approval, admin rights, or no-approval route |
| Batch filter/selection changes after review | Does not silently expand scope | Object set, versions, and totals match contract |
| Restoring selection after switching account/tenant | Does not carry stale sensitive scope into new context | UI state and server data re-determined by permissions |
| Cookie-authenticated request missing mandatory CSRF protection | Does not perform protected action | Does not treat review or confirm button as CSRF replacement |
| Price or approval changes before execution | Does not execute on stale basis violating policy | Execution step re-evaluates rather than relying solely on old screen |

Evidence must include data state, external system call counts, outbox, audit, and displayed outcomes. When testing multiple tabs or concurrent submissions, create real contention at read/write time, not just two sequential requests.

In the illustrative server design, marking the draft as submitted and creating the new request must be saved in the same transaction. A unique constraint between draft and request can be added per product model to protect other execution paths too. Consuming the review without saving draft state is insufficient to stop another review from creating a duplicate request.

Authorization tests need multiple principals and simulated tenants, not just one admin account that can do everything. Display tests also need authorized and unauthorized viewers to ensure help text does not become a leak channel.

## 12. Evaluating effectiveness of defaults

A UX change should be evaluated on both experience and business correctness. Useful signals include prevented duplicate submissions, version errors, content changed after review, requests needing fixes from wrong scope selection, and valid completion rates.

Do not evaluate defaults solely by "more people clicking confirm." Higher confirmation rates may reflect better user comprehension, or they may result from the UI dropping the review step or pre-selecting broader actions.

Logs/metrics must distinguish attempts from real changes. Many retries do not mean many refunds; many re-reviews do not by themselves prove an attack. When investigating root causes, cross-reference business data and audits under authorization, rather than arbitrarily collecting sensitive content or every user keystroke.

A pre-deployment design checklist could be:

1. If a user opens the page and selects nothing, does the system automatically create a sensitive impact?
2. If they press Enter, close the dialog, go back, or reload the page, which action actually happens?
3. Do button labels, scope, and review data match the command the server will execute?
4. Can missing fields, network errors, or dependency failures escalate permissions, increase amounts, or skip a step?
5. Can the UI be bypassed via direct API calls and still be properly blocked on the server?
6. Can retries, multiple tabs, caches, and old selections alter intent or create duplicate commands?
7. Can keyboard and assistive technology users understand and execute the workflow safely?
8. If the outcome is unknown, does the interface state so accurately and offer a recovery path without new side effects?

## 13. Principles to uphold

Secure default actions help users follow a clear, scoped path with minimal unintended consequences. In business logic security, that path is only trustworthy when the server protects the exact same meaning via object-level authorization, state machines, invariants, transactions, and idempotency.

- Choose defaults based on the actual consequences of each step, not a mechanical rule to always submit or always cancel.
- Never turn missing data, remembered selections, or dependency failures into broader permissions.
- Require reviewing important data and bind content across steps, but do not treat review as self-granting permission evidence.
- Distinguish closing the interface from business cancellation; distinguish acceptance from completion; distinguish timeout from definite failure.
- Test both UX and direct calls to prove there are no unauthorized changes, unintended repetitions, or silently expanded scopes.
