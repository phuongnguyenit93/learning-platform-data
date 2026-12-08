# Recovery from rejection

## 1. Lesson objectives

In business logic security, rejecting a request is only the first step. Users also need to know what happened, which part of their work was saved, and what valid next action exists. If the interface only shows "Failed, please try again," users may send multiple requests, create duplicate transactions, lose data, or look for ways to bypass the workflow.

**Recovery from rejection** is designing paths for users to continue their work after an operation is rejected while the system still preserves business rules and security checks. Recovery can mean fixing data and resubmitting, loading new state, re-authenticating, requesting permission through an official workflow, or stopping the operation if no valid continuation path exists.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, focusing on protecting business rules against approval bypass, price tampering, unauthorized operations, and duplicate requests. UX decisions are tied directly to business invariants, state machines, object-level permissions, transactions, idempotency, and logic attack scenario testing.

After this lesson, you will be able to:

- Distinguish a definitely rejected request from a processing request or one with an undetermined outcome.
- Design messages and next actions without leaking sensitive data.
- Preserve recoverable data without trusting stale price, permission, or approval data from the client.
- Build safe retries with idempotency and server-side state re-verification.
- Test recovery against duplicate submissions, permission changes, and concurrent contention.

## 2. Three distinct meanings of "rejected"

Do not lump all cases into a single `ERROR` state.

| Scenario | Meaning | Recovery direction |
|---|---|---|
| Data fails conditions | Server determines this request cannot execute, e.g., quantity exceeds limit | Clearly indicate editable fields and disclosable conditions |
| Insufficient permission or expired session | Current principal is not permitted to perform the action | Re-authenticate or follow permission request workflow; server still re-verifies object |
| Business state changed | Request is based on a stale version or workflow step | Load current state and let user choose a still-valid action |
| Record returned by reviewer | This is a valid business decision that can move the record to a revision-needed state | Display permitted reasons, create or edit draft per policy, then resubmit for approval |
| Connection lost after sending | Client does not know whether server executed | Look up outcome of prior operation; do not conclude rejection yet |

A response rejecting an operation does not necessarily change the object's state. Conversely, an authorized reviewer's "return record for additional info" action can be an accepted business state transition.

For example: a self-approval request is rejected and the record stays in `SUBMITTED`; a reviewer's request to return the record is accepted and the record transitions to `CHANGES_REQUESTED`. Both may appear under the label "rejected" in the UI, yet their recovery rules differ completely.

## 3. Invariants must remain true during recovery

A business invariant is a condition that must always hold true for recorded business state. Recovery flows must not become a silent exception.

Example in a purchase requisition system:

1. The creator must not self-approve their own record.
2. Only users with permission on the specific unit and specific record may approve.
3. Approval is bound to a specific content revision; modifying material fields must invalidate old approvals per policy.
4. Prices, discounts, and totals must be determined or verified using trusted server-side data.
5. One logical payment operation may create at most one corresponding financial effect.
6. Completed status must not be displayed before sufficiently reliable evidence exists from the processing system.

These invariants apply to the "Retry" button, recovery APIs, email links, mobile apps, and internal support tools. A less prominent button carries the exact same security responsibility as the primary button.

### Counter-example: recovering by skipping checks

```text
First time: submit(orderId) -> server rejects because not yet approved
Recovery:   forceSubmit(orderId, skipApproval=true) -> server accepts
```

This is a business rule bypass path. Calling it "recovery" or "user assistance" does not make this path any safer.

The valid path is returning the user to the required approval step, preserving permitted data, and allowing resubmission only when state and permissions satisfy conditions.

## 4. Outcome model: separate operation state from object state

A record may remain in `DRAFT` while the latest submission attempt was rejected. An order may be in `PAYMENT_PENDING` while the browser timed out. Therefore, two layers need tracking:

- **Object state**: draft, pending approval, changes requested, approved, cancelled.
- **Operation state**: not sent, awaiting response, definitely rejected, accepted for processing, completed, or outcome undetermined.

The UI-side model can be represented as follows:

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> AwaitingResult: Submit operation
    AwaitingResult --> Rejected: Server confirms rejection
    AwaitingResult --> Processing: Server accepted and processing
    AwaitingResult --> Succeeded: Server confirms completion
    AwaitingResult --> OutcomeUnknown: Connection lost or timeout
    OutcomeUnknown --> Processing: Lookup shows processing
    OutcomeUnknown --> Succeeded: Lookup shows completed
    OutcomeUnknown --> Rejected: Lookup shows final rejection
    Rejected --> Editing: Valid edit path exists
    Processing --> Succeeded: Confirm completion
    Processing --> Rejected: Confirm final rejection outcome
```

`OutcomeUnknown` is a client observation, not proof that the transaction failed. A lookup finding no record yet does not always prove the request never reached the server: there may be latency or an unfinished ingestion process. The handling contract must define when a final conclusion can be drawn and when reconciliation must continue.

If an operation can partially succeed—for instance, creating a reservation without capturing funds—a dedicated state and corresponding resolution action are needed. Do not report "no changes made" when side effects still exist.

## 5. Designing actionable messages without leaking data

A good message answers four questions within the scope of information the recipient is permitted to know:

1. Which operation could not complete?
2. Which state has been confirmed?
3. Which data was saved or not saved?
4. What can the user do next?

### 5.1. Message examples

| Case | Illustrative message | Primary action |
|---|---|---|
| Record not yet approved | "Cannot place order yet because record is pending approval. Draft has been saved." | View approval progress |
| Quote changed | "Quote has changed. Please review the new total before confirming." | View new quote |
| Stale data | "Record has been updated. Load the new version to continue." | Load new version |
| Session expired | "Session has expired. Log in again to continue from your saved draft." | Log in again |
| Access not permitted | "Cannot perform operation on this resource." | Return to viewable list |
| Payment outcome unknown | "Payment outcome could not be determined. The system is checking the submitted transaction." | View transaction status |

Only use "Draft has been saved" if save confirmation was received. If the draft only resides in page memory, the message must accurately describe that retention level; do not lead users to believe switching devices will still recover the data.

### 5.2. Do not over-disclose

A message like "Record 815 belongs to Company B and requires Director Nguyen X's approval" can leak the record's existence, organization, and approver to someone without view permissions. For resources outside access scope, use public messages matching the resource-hiding policy; log detailed reasons in access-controlled internal systems.

Detailed error codes can also leak information. If the UI uses a generic sentence while the API returns `RESOURCE_EXISTS_IN_OTHER_TENANT`, the system still leaks what should be hidden. Disclosure policies must apply across error codes, data fields, status lookup paths, and support channels.

Do not return stack traces, internal authorization expressions, tokens, table names, or anti-fraud scoring rules. A support lookup reference may be provided for operations teams to trace; that code does not replace permission checks.

### 5.3. Do not instruct editing fields users cannot edit

When the server detects `unitPrice` was altered, the UI should not instruct "Enter a valid unit price" if the current role lacks price-setting authority. Recovery means loading the price from the server and requiring re-confirmation of editable content, such as quantity.

Similarly, if approval permission is lacking, the next action may be viewing the permission request workflow. Do not display options to self-assign roles or pick an approver outside policy scope.

## 6. Choosing recovery paths by root cause

### 6.1. Data violates editable conditions

Retain valid values the user entered; highlight fields needing adjustment; explain disclosable limits. Upon resubmission, the server must evaluate all relevant invariants, not just the field that previously failed.

For example, purchase quantity exceeded remaining quota. After the user adjusts the quantity, the quota may already have been consumed by another transaction. Displayed limits are point-in-time assistive information, not a guarantee that the next submission will be accepted.

### 6.2. Session expired or additional authentication required

Save the draft using an appropriate mechanism before redirecting to the authentication screen, if save conditions are still met. After logging back in:

1. Re-identify the current user and organization scope.
2. Re-verify permissions to read the draft and perform the operation.
3. Load currently effective state, prices, and conditions.
4. Let the user re-confirm the sensitive action when needed.

If the user logs in with a different account, do not automatically open the previous account's private draft. Additional authentication also does not grant permission on an object; it only satisfies an authentication condition in the policy.

### 6.3. Insufficient permission on the object

Hiding or disabling buttons reduces accidental actions, but the server must still reject invalid requests. If a permission request mechanism exists, clearly separate **requesting permission** from **having been granted permission**.

After permission is granted, the original operation must be re-evaluated using current state. Do not blindly replay an old command with stale prices, recipients, or content.

### 6.4. State or version changed

Display changes the user is permitted to view, load the new version, and determine which input parts can be reapplied. Do not overwrite the entire object with the old version merely to avoid losing input.

For example, a record was cancelled while the user had the approval page open. The "Reload" button takes them to the cancelled state; do not restore the approve button by reusing the old version.

### 6.5. Business rejection requiring revision

Show the submitter disclosable reasons and fields needing fixes. If editing content alters the approval basis, create a new revision or route the record back to the required approval step per rules.

Not every rejection decision allows resubmission. Permanently closed records may only be viewable or allow opening a new request per policy. The UI must accurately reflect supported paths.

### 6.6. Outcome unknown or processing

Prioritize looking up the submitted operation. Show users tracking codes within their access scope and meaningful statuses. If periodic polling is needed, apply appropriate intervals and bounds to avoid heavy load.

Do not place a "New payment" button as the default action immediately after a timeout. Only open a new operation once the old outcome is resolved per handling contract or a strictly controlled duplicate-handling workflow exists.

## 7. Walkthrough example: purchase requisition returned

Suppose the system has the following states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Creator submits for approval
    SUBMITTED --> CHANGES_REQUESTED: Approver requests additional info
    CHANGES_REQUESTED --> DRAFT: Creator opens edit copy
    DRAFT --> SUBMITTED: Resubmit new revision
    SUBMITTED --> APPROVED: Authorized person approves current revision
    APPROVED --> ORDERED: Place order under still-valid conditions
```

The diagram only illustrates paths related to recovery. A real system may add cancellation, expiration, or final rejection, but every path must have clear conditions.

A valid recovery sequence:

1. Lan submits record revision 3 with items, quantities, and quote reference.
2. The approver requests an added purchase justification; the server records the decision along with the reviewed revision.
3. Lan opens permitted editing; revision 3 content is kept for reference.
4. Lan adds the justification, changes quantities, and submits revision 4.
5. The server recalculates or re-verifies prices, totals, and approval route based on new content.
6. An authorized person approves revision 4; the prior revision's approval result cannot be substituted.
7. When placing the order, the server re-verifies state, approved revision, and still-valid conditions.

Attack attempts that must be blocked:

- Calling the place-order API directly while the record is in `CHANGES_REQUESTED`.
- Changing `status` in payload to `APPROVED`.
- Sending a client-fabricated `approvedRevision=4` to reuse an old approval.
- Swapping `requestId` to another person's or organization's record.
- Placing old prices in the draft and resubmitting after the quote changed.

UX may allow "Reuse content," but the API must accept only fields users are permitted to edit. Fields for state, approval, verified pricing, and ownership must be server-controlled.

## 8. Error and recovery action contract between server and client

The client needs structured information to pick the right screen and action. Do not infer from message strings, because text can be translated or changed.

Example response for a user with permission to view the record who is acting on a stale version:

```json
{
  "code": "REVISION_CONFLICT",
  "operationOutcome": "REJECTED",
  "message": "Record has been updated. Please load the new version to continue.",
  "supportReference": "sup_7b5c1e",
  "recovery": {
    "action": "REFRESH_RESOURCE",
    "preserveEditableDraft": true
  }
}
```

Meaning of fields:

- `code`: stable code in the application contract, disclosed per recipient permissions.
- `operationOutcome`: determined outcome for the operation; do not use `REJECTED` solely because the client lost connection.
- `message`: safe text to display, never injected into HTML without proper handling.
- `supportReference`: diagnostic support code; not a secret granting access.
- `recovery.action`: hint for UI to select an action from a permitted list.
- `preserveEditableDraft`: hint to retain editable fields; does not permit retaining all sensitive data.

The values above are an illustrative application contract, not a pre-existing standard code set. HTTP codes and business codes must coordinate per API design; looking solely at HTTP codes is insufficient to determine whether to resend a transaction.

Do not have the server return an arbitrary URL that the client automatically redirects to or calls with current tokens. Map `recovery.action` to controlled routes or functions. If recovery links or tokens are used, restrict purpose, expiration, and principal; the target endpoint still checks permissions, state, and business conditions.

A recovery hint is not a license to perform an action. Between the server returning the hint and the user clicking the button, permissions and state may have changed.

## 9. Retry and idempotency: same operation or new operation?

A "Retry" button must answer a business question: is the user asking again for the outcome of an old operation, or proposing to execute a new operation?

| Scenario | How to handle idempotency key |
|---|---|
| Resending same intent and same payload because outcome not received | Reuse key of old operation per API contract |
| Server recorded operation as processing | Look up or continue using that operation identifier; create no new transaction |
| Server recorded final outcome and supports replay | Return old operation's outcome after checking outcome access permission |
| User edits content and confirms a new proposal | Use a new key per contract; still verify invariants on same object |
| Same key but meaningfully different payload | Reject conflict; do not alter registered operation's content |

### 9.1. Required properties

- Key is generated and persisted before sending so lost responses still allow locating the operation.
- Key is bound to an appropriate scope, such as organization, principal, and action type; do not use a global keyspace lacking access control.
- Server stores a fingerprint of meaningful parameters using a well-defined canonicalization method, rather than arbitrarily comparing JSON strings.
- Claiming key execution handles two concurrent requests safely, typically relying on unique constraints or an equivalent atomic mechanism.
- Retention policies for keys, outcomes, and expiration align with the retry window. Key retention expiration does not prove old effects disappeared.
- Lookup and outcome replay APIs must check current permissions; knowing the key is insufficient to read a transaction.

If the application also stores final rejection outcomes for a key, replaying that key may continue returning the same outcome. After the user fixes data or receives permission and wants to start a new evaluation, a new operation is needed per contract. Therefore, the UI must distinguish "Check submitted outcome" from "Resubmit after editing."

### 9.2. Idempotency does not replace transactions or permissions

Two different keys can still target the same record. The server must block placing a second order using state, data constraints, or appropriate business identifiers. A new key must not disable the invariant "this record creates only one order per policy."

Idempotency on an internal API also does not guarantee an external payment service charges only once. Pass appropriate identifiers to external services if supported, track outcomes, and reconcile timeouts. Do not treat an internal database rollback as having undone a charge in another system.

## 10. Server must re-verify during recovery

The pseudocode below illustrates a pure-database command to submit a purchase requisition. It focuses on a new submission and excludes idempotency mechanics or external service integration.

```java
SubmitResult submitPurchase(Actor actor, SubmitCommand command) {
    return transaction.execute(() -> {
        // Query within organization scope determined from authentication context.
        Purchase purchase = repository.loadForUpdate(
            actor.tenantId(), command.purchaseId()
        );

        // Missing object and missing permission map per disclosure policy.
        access.requireCanSubmit(actor, purchase);

        // Disclose version details only after confirming appropriate read permission.
        purchase.requireRevision(command.expectedRevision());
        purchase.requireState(DRAFT);

        // Apply only fields user is permitted to edit.
        EditablePurchase edit = allowlistedEdit(command);
        VerifiedQuote quote = pricing.verifyCurrentQuote(
            purchase, edit.quoteReference(), edit.items()
        );

        businessRules.requireWithinLimits(actor, purchase, edit, quote);
        ApprovalRoute route = approvalPolicy.resolve(actor, edit, quote);

        // Transition state only after all conditions are met.
        purchase.submit(edit, quote, route);
        repository.save(purchase);
        outbox.append(PurchaseSubmitted.from(purchase));

        return SubmitResult.accepted(purchase.id(), purchase.revision());
    });
}
```

Points to preserve in an actual implementation:

1. `tenantId` and principal come from trusted authentication context; do not trust client-supplied values directly.
2. Check-then-update on the object must be protected from races using a consistent strategy, such as appropriate locking or version-conditioned updates.
3. If an invariant depends on a shared quota in another record, locking only the purchase requisition is insufficient. Protect the quota update with an appropriate mechanism as well.
4. The pseudocode assumes quotes can be verified safely from data within this processing boundary. Calling external services while holding locks requires a different design to handle latency and undetermined outcomes.
5. Failures before commit must leave no partial business changes. Outbox events written in the same transaction ensure subsequent notifications can be processed reliably; consumers still need to tolerate duplicate deliveries.
6. Only report success after the transaction has committed. An `accepted` value constructed inside the callback is insufficient if the commit subsequently fails.

With idempotency-enabled commands, the workflow also requires authentication, read permission checks on old outcomes, atomic operation registration or lookup, and storing outcomes per contract. The replay path for a completed operation only returns viewable outcomes; it does not re-execute state transitions. The path starting a new operation must fully verify all current conditions.

## 11. Retaining input without retaining old permissions or trust

The goal is reducing re-entry effort while separating user-proposed data from server-confirmed data.

| Data type | How to recover |
|---|---|
| Permitted descriptions, notes, item selections | Can be kept in draft per data retention policy |
| Prices, fees, remaining limits | Reload or re-verify before confirming |
| Approval status, roles, owning organization | Re-read from trusted source; do not restore from old payload |
| Passwords, one-time codes, sensitive payment data | Do not store in general drafts; use dedicated mechanisms when needed |
| Attachments | Reuse only if access permission, validity, and required checks still hold |

Do not default to saving every form in `localStorage`. Storage mechanisms must fit sensitivity, expiration, and risks on shared devices. Server-side drafts also need object-level and organization permissions, retention limits, and clear behavior when users lose permission.

Upon logout or account switch, clear private data from the UI and caches per policy. If users lose permission, do not let a "Restore draft" prompt become a backdoor to read revoked data.

When applying a draft onto a new version, merge only permitted fields. If conflicts appear on important fields, let users view and decide within their permission scope; never silently overwrite approval decisions or new prices.

## 12. Accessibility and behavior controls in the interface

Good recovery must be usable with a keyboard or assistive technologies:

- Display an error summary in an easy-to-find location linking to fields needing fixes.
- Preserve field labels and entered content; do not use color alone to report errors.
- Announce state changes in ways assistive technologies recognize, avoiding continuous repeated announcements during status polling.
- Manage focus sensibly after errors; do not trap users on a disabled button.
- For form-wide errors, place errors in an appropriate area instead of misattaching them to an unrelated field.
- When disabling the submit button while waiting, show status and a path to view outcomes so users understand what the system is doing.

Disabling the button after the first click helps reduce accidental sends, but it does not stop two tabs, two devices, or direct API calls. Protection against duplicate requests must reside on the server.

Do not automatically retry permission errors, business rule errors, or final rejection decisions in a loop. For transient errors where retry is permitted, bound attempt counts, wait intervals, and stopping conditions; if operation outcome is unclear, go through the designed tracking or idempotency mechanism.

## 13. Testing both recovery paths and how they might be abused

Recovery testing must observe final state, number of effects generated, and disclosed information. Checking only UI error messages is not enough.

| Scenario | UX expectation | Security and data expectation |
|---|---|---|
| Adjust quantity after rejection due to limit | Keep notes, clearly indicate quantity needing fix | Re-evaluate limit at submission time, do not trust old limit |
| Submit record pending approval via recovery endpoint | Route back to pending approval state | Does not create order, does not jump straight to approved |
| Open two tabs and both place orders with two different keys | Display clear outcome or conflict | Invariant on record blocks second order |
| Timeout after server committed | Display outcome undetermined then look up | Creates no additional effects when replaying same operation |
| Two concurrent requests using same key and payload | Both track one operation | At most one business execution per contract |
| Same key but changed recipient or amount | Report conflict per contract | Does not alter old transaction's content |
| Lost permission before clicking retry | Safe message and return path | Does not execute new command; leaks no old outcome beyond current permission |
| Swap object ID or organization in payload | Policy-appropriate message | Does not read or modify out-of-scope resources |
| Log in with different account to continue | Does not auto-open previous account's draft | Isolates data by principal and access scope |
| Edit content after approval | Shows re-approval needed when policy requires | Old approval does not apply to new revision |
| Error inside transaction before commit | Preserves recoverable input | Does not leave record state, limits, and events misaligned |
| External payment service responds slowly | Shows processing or undetermined status | Reconciles external effect, does not conclude solely from internal rollback |
| Replay after key retention expired | Guides checking old transaction | Does not allow duplicate effect by default |
| Guess someone else's tracking code | Leaks no details | Lookup API still verifies object-level permissions |

Tests should be written at meaningful layers: rule and state transition tests, integration tests with transactions and data constraints, and key UI flows. Add direct API requests to confirm bypassing the UI cannot defeat policies.

To test timeout after commit, create a scenario in the test environment where the server saves successfully but the response does not reach the client. The expectation is that the client recovers the old outcome and the business effect count stays one. This is stronger evidence than just clicking submit twice on a single page.

## 14. Operational observability and user support

Tracking recovery helps detect both poor UX and probing behaviors. Action types, internal rejection codes, before/after states, revisions, principals, organization scope, operation identifiers, and recovery outcomes can be logged per data protection policies.

Do not log passwords, tokens, authentication codes, or full sensitive payloads. Publicly displayed info may be less than internal diagnostic info; internal records still need access control and retention limits.

Useful metrics:

- Rate at which users complete work after fixable errors.
- Retries per operation and idempotency conflict rates.
- Duration operations remain in undetermined outcome state.
- Rate of lost drafts or restarting from scratch after re-authentication.
- Attempts at out-of-order state transitions or accessing unauthorized objects.
- Actual duplicate effect counts, rather than just duplicate request counts.

Do not optimize by driving down rejection rates at all costs. The system might reject more because it is accurately blocking abuse. Analyze input errors, normal conflicts, and policy violations separately to improve the right places.

Support staff can help verify outcomes, explain disclosable reasons, or guide resubmission. If exception operations exist, they must have dedicated permissions, clear scope, and audit trails; do not use support accounts as an invariant bypass path.

## 15. Applied exercise

Design a flow for the scenario: a user confirms payment for an approved order; the connection drops immediately after sending. While they reload the page, the quote expires and order access permission is revoked.

Determine:

1. Does the client have sufficient evidence to report "Payment failed"?
2. Which identifier allows finding the submitted operation without creating a new transaction?
3. Who is permitted to read the outcome after order permissions have changed?
4. If the old operation was never accepted, what conditions must a new operation check?
5. What message helps the user know the next step without leaking unauthorized information?

Solution outline: preserve undetermined state until sufficiently reliable outcome exists; use old operation identifier per contract; verify permissions on lookup; do not use keys or support codes to substitute for permissions. If a new operation is needed, re-evaluate permissions, state, quote, and approval validity per policy. When the user no longer has read permission, the UI provides a safe message and appropriate support channel; internal reconciliation must still resolve any hanging transaction.

## 16. Key takeaways

- A rejected request, a business decision returning a record, and an undetermined outcome need different recovery paths.
- Messages must state what has been confirmed and the next action within disclosable scope.
- Retaining input does not mean retaining old prices, permissions, state, or approvals.
- Every new operation is re-verified by the server against current object, version, and invariants.
- Safe retry requires distinguishing old operations from new intents, combining idempotency, transactions, and business constraints.
- Recovery quality shows in users continuing validly, data staying consistent, and zero duplicate effects occurring.
