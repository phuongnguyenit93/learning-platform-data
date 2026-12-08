# Cancellation affordance

In the **User Experience** chapter, cancellation affordance is how a product helps users recognize that an operation can be cancelled, understand what will be cancelled, and perform that action with clear feedback. It covers button labels, placement, availability status, consequence information, and how outcomes are tracked; it is not merely placing a "Cancel" button on the screen.

In business logic security, cancellation is a transition with its own permissions and conditions. If the interface says cancelled while the server is still processing, users might send additional commands or misunderstand refunds. If the API allows arbitrary cancellation, attackers can reclaim inventory, funds, reward points, or quotas multiple times.

This lesson focuses on connecting the cancellation experience with invariants, the state machine, object-level authorization, transactions, idempotency, and concurrency testing. The running example is order cancellation; the state rules in the lesson are design assumptions for learning, not policies applicable to every product.

## 1. "Cancel" can mean many different things

Before designing a button, determine what the user wants to stop.

| Action | Actual meaning | What must not be inferred |
|---|---|---|
| Close dialog | Leave a UI region | Server operation has been cancelled |
| Discard unsent changes | Clear local draft | A previously submitted command is also revoked |
| Go back to previous screen | Change navigation location | Order or payment no longer exists |
| Stop waiting for response | Client stops waiting locally | Server rolled back or halted effects |
| Request cancellation | Send a business command to server | Cancellation succeeded immediately |
| Confirmed cancellation | Server confirms cancel transition per contract | All external effects have been reversed |
| Refund or compensation | Execute a remediation workflow for existing effects | Original effect never occurred |

For example, a user closes the window while a payment is running. Closing the window does not cancel the payment. The interface needs a way to review status instead of displaying "Cancelled" just because the user stopped waiting.

A draft saved on the server also differs from a draft residing only in a form. Deleting a saved draft still requires object-level permissions and separate rules; it cannot be treated like clearing browser variables.

## 2. Define cancellability before designing the interface

Suppose the product has the following order states:

```text
CONFIRMED
RESERVED
DISPATCH_COMMITTED
SHIPPED
CANCELLED
```

In this illustrative model:

- Direct cancellation is allowed in `CONFIRMED` or `RESERVED` if permissions and conditions are met.
- `DISPATCH_COMMITTED` is the point where the system has committed authority to execute the delivery step under this workflow.
- Past that point, direct cancellation is no longer guaranteed; the product may provide separate support, recall, or return workflows if available.
- `CANCELLED` is the confirmed cancelled state for the order; it does not automatically mean funds have returned to the user's account.

```mermaid
stateDiagram-v2
    [*] --> CONFIRMED
    CONFIRMED --> RESERVED: Reserve inventory
    CONFIRMED --> CANCELLED: Valid cancellation
    RESERVED --> CANCELLED: Valid cancellation
    RESERVED --> DISPATCH_COMMITTED: Commit delivery execution authority
    DISPATCH_COMMITTED --> SHIPPED: Confirm handoff to shipping
```

The point after which direct cancellation is no longer possible must have durable meaning in the system. Do not use "the worker looks like it is about to run" or "the spinner has spun long enough" as criteria.

Cancellation conditions can be described as:

```text
canCancel(actor, order, now) =
    actor has permission to cancel this specific order
    AND order belongs to permitted tenant
    AND order.state is in cancellable set
    AND deadline condition is still valid
    AND no conflicting processing commitment has been applied
    AND additional business conditions are met
```

`now`, permissions, state, and policy must come from server-controlled sources. An active button on a long-open page does not prove these conditions still hold when the user clicks.

## 3. Invariants to protect

| Invariant | Abuse or misunderstanding to prevent |
|---|---|
| Only authorized users may cancel the specific object | Swapping `order ID` to cancel someone else's order |
| Cancellation respects tenant boundaries | Sending another tenant in body or header |
| A valid cancellation is not applied multiple times | Retries releasing inventory or creating refunds repeatedly |
| Cancellation and dispatch commit do not both win from one race | Two workers producing contradictory conclusions |
| Cancellation does not bypass refund controls | Using the cancel button to receive more funds than permitted |
| Resource release applies only to corresponding reserved portions | Cancelling multiple times inflating inventory or quotas |
| UI status reflects actual confirmation level | Showing "Cancelled" right after submitting the request |
| Order cancel outcome and refund outcome are distinct | Cancelled order presented as refund completed |
| Final events and notifications publish only from committed state | Email reports cancellation success while transaction rolled back |
| Rotating keys does not bypass business invariants | Creating multiple cancellation requests to reclaim promos repeatedly |

Cancellation must also not become a backdoor to alter prices, erase approval decisions, or hide trails of completed actions. If adjustments or compensations are needed, they must have appropriate action types, permissions, and history.

## 4. Designing affordance by state and consequences

### 4.1. Action labels must state what will happen

Use context-specific labels:

- "Discard changes" for an unsent draft.
- "Close" for closing a dialog.
- "Request order cancellation" when the server must process the cancel request.
- "Cancel order" when the user is initiating a supported order cancellation flow.
- "Check cancellation status" when an operation already exists to track.

Avoid using the single word "Cancel" for both closing a confirmation screen and sending a business cancellation command. In an order cancellation confirmation dialog, the two options could be "Confirm order cancellation" and "Keep order." The dialog close button only closes the review step; it does not send a cancel command.

Links in emails or notifications should open the appropriate page for the user to review and take action. Never let previewing or opening a link automatically change order state. Cancel commands require an authenticated write path and appropriate request protections.

### 4.2. Placement and availability must be easy to recognize

Place the cancel action within the context of the specific order or operation. Users need to know which object they are cancelling, rather than clicking a generic button with no clear association.

If not yet cancellable or past the supported cutoff, hide the action or show an unavailable status with a permitted explanation. Choose an approach consistent with the product and avoid a disabled button with no explanation for the user to understand.

Do not present `DISPATCH_COMMITTED` as "shipped" if it is only the processing commitment milestone. Explain accurately: "The order has moved to a processing step that does not support direct cancellation." Only introduce support or return options when the product actually has those flows.

### 4.3. Review consequences before a significant action

For cancellations with significant impact, the review screen should display necessary and permitted information:

| Information | Purpose |
|---|---|
| Order or scope being cancelled | Avoid selecting the wrong object |
| Affected line items | Distinguish full from partial cancellation |
| Policy fees or adjustments, if any | Help confirm actual consequences |
| Expected refund and how to track it | Do not confuse expected with refunded |
| Impact on promos, points, or related resources | Avoid misunderstanding what will be restored |
| Recoverability of order after cancellation | Do not promise "undo" if no mechanism exists |

Values must come from the server, not be calculated by the client and treated as a commitment. If policy or amounts change before confirmation, require reviewing the changes per product rules instead of silently applying a different consequence.

There is no need to add a confirmation dialog for every dismissal of an empty draft. Confirmation level should match consequences, while permission and invariant protection always stay on the server.

## 5. API provides display capability while still checking at execution

An illustrative snapshot for someone permitted to view the order:

```json
{
  "orderId": "order-85",
  "state": "RESERVED",
  "version": 12,
  "cancellation": {
    "availability": "AVAILABLE",
    "policyVersion": "cancel-policy-3",
    "requiresReview": true
  },
  "availableActions": [
    "REQUEST_CANCELLATION"
  ]
}
```

`availableActions` helps the interface render accurately at the time the snapshot is created. It is not a permanent license. The user may lose permission, the order may transition state, or the deadline may expire before the command arrives.

The cancel command may contain:

```text
Target: order-85
Idempotency key: cancel-intent-62
Expected version: 12
Reason code: USER_CHANGED_MIND
Policy acknowledgement: cancel-policy-3 if contract requires
```

The server resolves tenant and actor from trusted context, verifying order, reason code, and all submitted fields. Reason describes motive and does not grant cancellation permission. A `force = true` field added by the client must not open a path to bypass policy.

If special administrative privileges exist, they require a separate action and policy. Administrative privileges also do not make an external effect vanish; the response must still accurately describe execution level and compensation workflows if any.

If the interface shows a cancellation deadline, the countdown clock is merely assistive information. The server decides time conditions at the application boundary. The client cannot extend cancellability by altering the clock or tampering with timestamps in the request.

## 6. Cancellation and further processing must share a decision boundary

### 6.1. Race between cancellation and delivery

Suppose two requests both read the `RESERVED` state:

```text
Request A: user cancels order.
Request B: worker commits delivery execution authority.
```

If both check first and write later without coordination, A might return cancelled while B still creates a delivery command.

In the illustrative model, both write paths must lock the same record or use an equivalently effective version mechanism:

```text
Cancellation transaction:
    lock order
    require order.state in {CONFIRMED, RESERVED}
    require cancellation permissions and conditions still valid
    order.state = CANCELLED
    write required events, receipt, and outbox
    commit

Dispatch transaction:
    lock order
    require order.state == RESERVED
    require no blocking cancellation request exists
    order.state = DISPATCH_COMMITTED
    create unique dispatch intent and outbox
    commit
```

If cancellation wins first, the dispatch path is no longer eligible to create a new delivery commitment. If dispatch wins first, direct cancellation under this model must be rejected or routed to another clearly defined flow.

The `DISPATCH_COMMITTED` milestone is a chosen rule to establish a durable boundary. It does not prove goods have actually left the warehouse. The interface must explain according to the true meaning of that milestone.

Correctness depends on all write paths honoring the boundary: workers, support tools, data-fix jobs, and internal APIs. Locking only at the cancel endpoint while a worker writes directly fails to protect the invariant.

### 6.2. Checking before calling external systems still has a race window

A worker that reads "not cancelled" and then calls an external system is not automatically protected from a cancellation occurring between the two steps. An appropriate processing commitment protocol is needed: for instance, the dispatch intent receives durable authorization under the same lock boundary, after which cancellation is no longer reported as having stopped that step.

If using version tokens or fencing, the component creating the effect must actually enforce the corresponding check. Merely attaching a version to a message does not stop a stale worker or external party from processing an already-emitted command.

For effects already accepted externally, determine whether they can still be halted or require compensation. Do not return "fully cancelled" merely because the internal database changed state.

## 7. Cancellation transaction and preventing duplicate effects

A local cancellation algorithm can be designed as follows:

```text
cancelOrder(command, trustedContext):
    resolve and verify trusted access scope
    normalize command and compute server-side fingerprint

    begin transaction
        claim idempotency key via unique constraint

        if corresponding receipt already exists:
            verify fingerprint and current read permission for outcome
            return old outcome without cancelling again

        order = lock order within right tenant
        verify current cancel permission on order
        verify expected version
        verify state, deadline, and policy
        protect business cancellation identity from duplicate application

        order.state = CANCELLED
        increment version
        release local reservation exactly once
        create unique refund intent if refund needed
        write cancellation event
        store outcome receipt
        write outbox for out-of-transaction steps
    commit transaction

    return outcome after commit is confirmed
```

This is pseudocode, not complete Java code. Releasing the reservation only belongs in the same transaction if that resource truly resides within the same transaction scope. For separate inventory or external services, dedicated states and coordination protocols are needed; do not assume a database rollback reverses everything.

The receipt for the same key must be recognized before reapplying conditions meant only for a new execution. Once cancelled successfully, the old expected version is naturally no longer the current version; that should not break the ability to return the outcome of the original command.

Current permissions must still be checked on replay. Knowing a key or operation ID does not authorize viewing someone else's order details.

### 7.1. Changing keys must not yield extra benefits

An idempotency key blocks replaying the same identifier. Attackers can rotate keys, so business-level constraints are also needed:

- An already-cancelled order does not have the same reservation released again.
- One cancellation intent does not create multiple equivalent refund intents.
- Total refunded amount does not exceed the permitted amount after accounting for prior refunds.
- Points, promos, and quotas are restored strictly according to usage and policy, not inflated indefinitely through cancellation loops.

If the order is already cancelled and the caller has view permission, the system can return the cancelled state or related outcome without re-running cleanup. If the same key has a meaningfully different payload, return a conflict per contract rather than applying the new payload.

### 7.2. Do not send final notifications before commit

Emails, push notifications, or UI success must be based on committed state per design. Writing events and outbox in the same transaction prevents losing notification intent after database success.

Publishers can deliver duplicates, so consumers must handle them appropriately. Receiving a duplicate cancellation message must not create another refund or update inventory again.

## 8. Asynchronous cancellation requests have their own lifecycle

Some operations require querying a processor or waiting to stop at a checkpoint. In such cases, separate the cancellation request state from the order state.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> CONFIRMED: Confirm cancellation per contract
    REQUESTED --> REJECTED: No longer eligible for cancellation
    REQUESTED --> RECONCILING: Effect undetermined
    RECONCILING --> CONFIRMED: Reconciliation confirms cancellation
    RECONCILING --> REJECTED: Reconciliation confirms cannot cancel
```

This model does not claim all external effects were reverted upon request acceptance. If effects already occurred and require compensation, represent the compensation part separately.

If the product commits to halting new processing authorizations immediately upon accepting a cancel request, that blocking state must be stored under the same coordination mechanism checked by workers. Merely pushing a "user wants to cancel" message onto a queue does not guarantee a worker has not already created new effects.

For batches or multi-part jobs, cancellation might only stop parts not yet started. The UI needs to distinguish completed parts, stopped parts, and parts with undetermined outcomes. Do not describe the entire batch as never executed.

### Acceptance response differs from completion response

An acceptance response may include:

```json
{
  "operationId": "cancel-op-62",
  "orderId": "order-85",
  "cancellationState": "REQUESTED",
  "orderState": "RESERVED",
  "recovery": {
    "action": "CHECK_CANCELLATION_STATUS"
  }
}
```

An appropriate UI message is "Cancellation request received. Checking if processing can be stopped." Do not switch to "Order cancelled" solely because the response has a successful acceptance code.

If the response is lost, look up or resend the same key per the idempotency contract. A timeout does not prove the cancel command failed; creating a new key and running cleanup again is not safe recovery.

## 9. Order cancelled does not mean refund completed

A locally committed outcome may be:

```json
{
  "operationId": "cancel-op-62",
  "orderId": "order-85",
  "orderState": "CANCELLED",
  "cancellationState": "CONFIRMED",
  "refundState": "PENDING",
  "statusVersion": 4,
  "delivery": "CREATED"
}
```

This state allows the message: "Order cancelled. Refund is being processed." Do not use the message "Refunded" when only a refund intent has been created.

Each dimension needs to be tracked distinctly:

| State dimension | Question |
|---|---|
| Order | Will the order still be fulfilled? |
| Cancellation request | Has the request been accepted, confirmed, or rejected? |
| Inventory or resource hold | To what scope has the reservation been released? |
| Payment or refund | Is money pending processing, refunded, or needing reconciliation? |

Do not force one generic status column to carry every meaning and cause contradictory messages. At the same time, there is no need to expose every technical state to users; the UI can summarize in text, provided it does not assert more than is known.

If the refund fails after the order is cancelled, do not revert the order back to processing just to make columns align. Handle and track the refund under its own state machine. Investigations must preserve linkage between the order, cancellation operation, and refund intent.

## 10. Concurrency, multiple tabs, and late responses

One screen may display a cancel button while another tab has just confirmed a processing step. When the user clicks, the API must return a conflict or the new state within permitted scope. The UI should reload and explain, not automatically send `forceCancel` to turn a stale button into current authority.

If the user clicks multiple times, the UI can lock submission of the same pending command and provide a status-check path. That mechanism reduces confusion but does not replace server constraints when multiple devices send concurrently.

Responses must be bound to the right order, cancellation operation, and account context. Do not let a response from a previous account write data to the screen after switching accounts or tenants.

For out-of-order responses:

- Do not downgrade a confirmed cancellation outcome to undetermined merely because an old timeout arrived late.
- If the server provides a state version, apply it according to published ordering guarantees.
- Distinguish the cancellation operation outcome from the current order snapshot and refund status.
- Do not apply a stale delivery callback to silently overwrite `CANCELLED` outside the state machine.

If external data contradicts the published state, route it into appropriate reconciliation and incident handling. Do not mask contradictions merely by changing UI wording.

## 11. Messages, accessibility, and support paths

| Scenario | Illustrative message | Appropriate action |
|---|---|---|
| Unsent draft | "Discard unsaved changes?" | Discard changes or continue editing |
| Cancellation request received | "Cancellation request has been received." | View cancellation status |
| Cancellation outcome unknown | "Outcome could not be determined. Please check status before sending another request." | Check status |
| Order cancelled, refund pending | "Order cancelled. Refund is being processed." | View refund progress |
| Past direct cancellation cutoff | "Order has moved to a step that does not support direct cancellation." | View options actually supported by product |
| Access permission lost | "You cannot continue this action right now." | Support guidance within appropriate scope |

Do not reveal approver names, amounts, or internal states of resources that the caller is not permitted to know. Detailed reasons can stay in access-controlled logs, while public messages remain at an appropriate level.

Button labels, statuses, and outcomes must be understandable via text, not color alone. Support keyboard navigation, sensible focus, and meaningful status change announcements. While polling, avoid repeatedly stealing focus or re-reading the exact same unchanged message.

Do not force users to dismiss multiple unrelated dialogs to find a supported cancel action. Also avoid placing a business cancel button where it is easily confused with everyday navigation buttons.

If self-reconciliation is impossible, provide an appropriate support reference. Do not ask users to send tokens, cookies, or passwords. Operation IDs are references for authorized staff to investigate, not licenses to view data.

A user leaving the page while pending does not mean cancelled or failed. Observability must preserve this distinction. Funnel metrics for cancellation started, confirmed cancellation, state-based rejections, and reconciliation duration can be measured with bounded labels; identifying details belong in access-controlled traces.

## 12. Testing UX alongside abuse scenarios

| Scenario | UI expectation | What the system must prove |
|---|---|---|
| Close dialog before submitting | Only closes review step | Creates no cancel command |
| Close page while command running | Does not assert business cancellation | Operation can continue and lookup path remains |
| Preview notification link | Does not auto-cancel order | Read request causes no state change |
| Swap `order ID` to someone else's order | Message leaks no unauthorized data | Object-level and tenant permission checks hold |
| Add `force` flag or fake actor | Opens no unauthorized actions | Server distrusts client privilege fields |
| Stale page still shows cancel button | Loads new state and explains conflict | Does not treat stale snapshot as execution authority |
| Client alters clock or deadline | Does not extend actual cancellability | Server evaluates time conditions |
| Cancellation and dispatch run concurrently | One valid conclusion per defined milestone | Does not both claim delivery blocked and issue new delivery commit |
| Double-click or multi-tab cancellation | Tracks same intent appropriately | Does not release inventory or create refunds repeatedly |
| Same key with altered payload | Shows conflict, does not auto-rotate key | Does not execute new payload under bound key |
| Rotate key to cancel again | Shows existing state per permission | Invariant prevents reclaiming benefits multiple times |
| Prior partial refund exists | Reflects remaining processable amount per policy | Total refunded does not exceed permitted amount |
| Policy or fee changes before confirmation | Prompts review of required changes | Does not silently apply different consequences |
| Cancellation commits but response lost | Undetermined then replay or reconcile | Does not create second cancellation effect |
| External system has not confirmed halt | Shows request processing or reconciling | Does not declare full cancellation without basis |
| Order cancelled but refund incomplete | Displays both states accurately | Does not mark fake refund success |
| Notification generated during transaction rollback | No false final cancellation notice | Final events and outbox match commit |
| Stale callback arrives after cancellation | Does not overwrite state arbitrarily | Transitions controlled and reconciled on contradiction |
| Switch account while polling | Leaks no outcomes into new context | Lookup endpoint checks current permission |
| Using keyboard or assistive tech | Accurately identifies buttons and states | No unintended cancellation from ambiguous focus or labels |

Race tests must make two execution paths genuinely contend on the same initial condition, then verify order, version, reservation, refund intent, receipt, and outbox. Checking only for a "Cancelled" message does not prove invariants held.

With fault injection, test before commit, when commit outcome is unclear, after commit before response, and after external acceptance. These boundaries require different messages and recovery behaviors.

For asynchronous workflows, test duplicate message delivery, stale workers resuming after lease expiration, and out-of-order events. Any deduplication or fencing mechanism must be verified at the exact place effects are created, not just in the presentation layer.

## 13. Design completion criteria

A safe cancellation affordance must clearly answer:

- Is the user closing a UI, discarding a draft, requesting cancellation, or tracking a confirmed cancellation?
- Which object does the action apply to, in which states is it available, and past which milestone is it no longer guaranteed?
- Have consequences regarding inventory, funds, promos, and data been explained accurately?
- Are permissions and state re-verified when the command actually applies?
- Do cancellation, further processing, and retries preserve the same invariants under concurrency?
- Are order, cancellation operation, and refund outcomes separated when needed?
- Do final messages, receipts, and events align with commit boundaries and actual external effects?

A trustworthy cancel button helps users understand their control, execute the right intent, and track outcomes unambiguously. Promises on the interface must be backed by the very state machine, object-level permissions, and transactions governing the business logic.
