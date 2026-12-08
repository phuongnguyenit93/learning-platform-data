# Workflow skipping scenario

The UI displays the pay button only after an order has been approved. However, a user can capture the request, craft API calls directly, or use an older client application to call the payment function directly. If the server checks only that the user is authenticated and the order is unpaid, the approval step can be skipped even though every request is well-formed.

**Workflow skipping** is reaching an action or side effect without satisfying the mandatory business preconditions of the workflow. What must be protected is the meaning of the preceding step: the permissions, decisions, data, and validity that step must produce.

In the **Abuse Cases** chapter, this lesson analyzes a scenario of skipping approval before payment, then expands to using evidence from another object, using stale decisions, calling through background tasks, and exploiting concurrency. The focus is on business invariants, state machines, object-level authorization, transactions, idempotency, and testing real side effects.

## 1. Skipping screens vs. skipping business conditions

A workflow may have many screens, yet only certain steps produce security-relevant decisions. For example, a tutorial page can legitimately be skipped; a policy-mandated approval decision cannot.

Distinguish between:

| Step type | Role | What to protect |
| --- | --- | --- |
| UI navigation | Guides users through screens | Do not assume you must track whether the user opened every page |
| Data entry and confirmation | Collects specific choices or intent | Data, subject, and confirmed effect must match |
| Eligibility check | Determines whether an object or transaction qualifies | Conditions must be enforced at an authoritative point |
| Approval | Produces a decision for specific content and scope | Right person, right object, right content, and validity |
| Effect commitment | Reserves resources, creates obligations, or issues execution commands | Must not occur when mandatory conditions are missing |
| Outcome confirmation | Records that an effect actually happened | Confirmation source and link to the obligation must be valid |

Workflow skipping does not necessarily mean calling step 5 before step 4 numerically. It can also be:

- Using a genuine approval that belongs to another order.
- Using a decision that has expired or been invalidated.
- Modifying content after approval without going through the required re-approval step.
- Calling an alternative processing path that lacks equivalent checks.
- Making the prior step fail and then being moved to the next step by a faulty recovery branch.
- Directly writing a terminal state so the system thinks prior conditions were satisfied.

Therefore, a history showing "previously passed through the approval step" is insufficient. The decision must remain meaningful for the current action.

## 2. Running scenario: paying for an unapproved order

Suppose an enterprise ordering platform has the workflow:

```text
DRAFT
→ PENDING_APPROVAL
→ APPROVED
→ PAYMENT_PENDING
→ PAID
```

Meanings of the states:

- `DRAFT`: content is still being drafted.
- `PENDING_APPROVAL`: current content version has been submitted for a decision.
- `APPROVED`: a valid decision exists for the specific content version.
- `PAYMENT_PENDING`: the system has issued a valid payment intent and is executing or awaiting outcome determination.
- `PAID`: an appropriate collection has been recorded from a trusted confirmation source.

In this example, a **payment intent** is an internal record representing a decision authorizing execution of a payment obligation with defined parameters. This term does not assume any specific provider product or API.

Illustrative policy:

1. The creator must not self-approve an order.
2. The approver must hold permission on the exact order and have sufficient monetary limit.
3. The decision binds to the content revision, total amount, and currency.
4. Changes to material fields must invalidate prior approval or be blocked from editing.
5. A charge command may only be issued when the order satisfies approval conditions.
6. One obligation must not be charged multiple times due to retries or concurrent execution.

This is the example policy. Another product might allow pre-authorizing holds before approval or paying under credit limits. In that case, model holds, captures, and exceptions accurately rather than applying this exact workflow blindly to every system.

### 2.1. Valid flow

```text
Buyer A creates content revision 7, total 1,000,000 VND.
A submits for approval.
User B authorized in the same scope approves revision 7.
An authorized user requests payment.
The server checks conditions and issues a payment intent for exact content.
Worker executes the exact intent.
The system confirms collection and transitions the order to PAID.
```

### 2.2. Hypothesized skipping sequence

```text
Buyer A has an order in PENDING_APPROVAL.
A directly calls the API to initiate payment.
The server checks only that A is authenticated and the order is not PAID.
The server creates a charge command.
The provider executes the charge even though no approval decision exists.
```

The sequence above is a hypothesis for analysis. It becomes a confirmed vulnerability when evidence shows the processing path actually allows the policy-violating effect.

## 3. Writing invariants for unskippable steps

A statement like "must approve before paying" must be translated into conditions concrete enough to implement and test.

| ID | Invariant | Example violation |
| --- | --- | --- |
| W1 | Requesting subject is authorized to perform the action on the exact order and organization | Holds payment role but uses it on another organization's order |
| W2 | Approval decision comes from a valid authoritative source | Trusting client-sent `approvedBy` or `approved=true` |
| W3 | Decision belongs to the exact object and relevant processing cycle | Using order A's approval for order B |
| W4 | Executed content matches currently valid approved content | Approved revision 7 yet charged against revision 8 |
| W5 | State transition occurs only when its corresponding guard holds | Draft order jumps straight to payment pending |
| W6 | Condition checks and effect commitment are not separated by undetected concurrent changes | Approval revoked after check but before creating charge command |
| W7 | API, batch, worker, and operational paths enforce equivalent conditions per their authority | Primary API blocks while internal consumer lets it pass |
| W8 | Retries, errors, and recovery do not open new shortcut paths | Timeout reverts order to a state allowing another charge |
| W9 | Outcome state comes from appropriate evidence | Browser sends `success=true` and order is marked `PAID` |

A sensitive action can be described as:

```text
Permitted to execute
= right subject
  and right object
  and right source state
  and authoritative decision exists
  and decision matches current content
  and validity, limits, and other conditions still hold.
```

These conditions must hold simultaneously. Satisfying several conditions does not compensate for a missing approval decision.

## 4. Skipping variants to look for

### 4.1. Calling a downstream action directly

Users do not need a UI button to invoke an API. Test requesting payment when the order is draft, pending approval, rejected, or cancelled.

A simplistic check like "not PAID" accepts many ineligible states. Guards should specify exact source states and permitted conditions.

### 4.2. Self-updating state via a general API

If an order-edit API permits arbitrary writes to `status`, `approvalId`, or `approvedContentRevision`, users may not need to call the approve action at all.

Update contracts should restrict which fields clients may propose. Actions such as submit for approval, approve, and start payment need corresponding execution conditions. Separating endpoints helps express intent, though distinct endpoint names do not by themselves create protection.

Whether the application ignores unsupported fields or rejects requests containing them, behavior must remain consistent with its contract. Either way, client data must never fabricate an authoritative decision.

### 4.3. Using evidence from another object or processing cycle

A genuine approval may not apply to the order being processed. Link organization, object, content version, and decision scope.

If the workflow supports cancelling and reopening or multiple approval rounds, matching only `orderId` may be insufficient. Define a revision or cycle identifier per model so old decisions cannot be reused outside their validity.

A signed token only proves the content was issued by the corresponding source under its signing mechanism. It still must be checked for issuer, purpose, object, scope, expiration, and single-use status per design.

### 4.4. Editing content after approval

Changing product, quantity, price, currency, or an effect-bearing condition can invalidate the prior decision. Which fields require re-approval must be defined by the business.

Do not protect only `total` if changing another field still alters benefits or risk. Conversely, do not force unrelated changes—such as an editable display label—back through the entire workflow if policy does not require it.

### 4.5. Calling legacy paths, batches, or background tasks

A legacy API might check only a role. A batch job might check the first order and process the entire list. A worker might treat every internal message as already qualified.

Find every path that creates a payment intent, issues a charge command, or changes relevant states. Technical service privileges must not turn an unapproved request into valid work.

### 4.6. Exploiting error branches or default values

Dangerous examples include "if no approval is found, assume approval is not required," or "if the verification service errors, allow continuation." Behavior when evidence is missing or checks fail must be defined by policy.

A recovery branch can also be wrong when returning an order from `PAYMENT_PENDING` back to `APPROVED` despite an unknown external charge outcome. A subsequent retry can then cause a duplicate charge.

## 5. State machines must include guards, not just a list of states

Part of the workflow can be modeled as:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit valid content
    PENDING_APPROVAL --> APPROVED: Appropriate subject approves exact revision
    PENDING_APPROVAL --> DRAFT: Withdraw or edit content
    APPROVED --> DRAFT: Edit content and invalidate approval
    APPROVED --> PAYMENT_PENDING: Issue intent under payment guard
    PAYMENT_PENDING --> PAID: Confirm matching collection
```

The diagram focuses on the branches used in this lesson. Rejection, cancellation, expiration, and reconciliation states must be added per actual business rules.

Every transition arrow needs:

- Permitted source state.
- Subject and object-level permissions.
- Required input data or evidence.
- Content and version being decided.
- Committed side effect.
- Behavior on duplicate requests or conflicts.
- Audit trail to persist to explain the decision.

Do not treat a status enum as sufficient control. An enum blocks an unknown string value yet still allows invalid transitions from `DRAFT` to `PAID` if update code omits guards.

### 5.1. What do conditions at the final step protect?

The intent-issuance step needs to verify current execution authority. It does not need to prove the user clicked through every screen if those screens did not produce mandatory decisions.

Data capable of proving conditions are the approved content version, authorization relationships, and valid decision record. A field like `hasVisitedApprovalPage` does not replace those.

### 5.2. Approval and execution are two distinct authorities

Someone authorized to start payment does not automatically have authority to create an approval decision. Nor does an execution worker become an independent approver merely because it has a separate service account.

In the example prohibiting creator self-approval, running the command through a worker does not change the identity of the initiator. If policy supports automated approvals, model the decision type and its own limits separately.

## 6. Which data must approval evidence bind to?

A minimal model can store:

| Component | Role |
| --- | --- |
| Organization and order ID | Identifies scope and target object |
| Content revision | Points to the exact approved data version |
| Content or immutable snapshot | Shows what data the decision applied to |
| Decision maker | Links to verified identity |
| Decision type and policy | Distinguishes standard, automated, or exception approval |
| Amount, currency, and key conditions | Constrains effect semantics |
| Timestamp and validity window | Determines when it may be used per contract |
| Revocation or replacement status | Prevents using decisions that no longer apply |

Values must be generated or verified on the server. A client sending `approvedRevision=7` is merely a claim unless the server checks the real decision source.

You can reference an immutable revision rather than copying every field into the approval record. However, that revision must remain readable and never be overwritten in place; a reference to mutable content loses meaning.

Distinguish **content revision** from the **technical version of an aggregate**. Recording an approval may increment the aggregate version while content remains at revision 7. Guards and audits must express this relationship accurately.

### 6.1. Define when validity is evaluated

In the example, approval is checked when issuing the payment intent inside a transaction. Once the transaction succeeds, the intent becomes a scoped execution authority for the locked content; the worker does not recompute a different charge from newer data.

If the product requires re-checking before calling the provider or supports halting an intent after issuance, add claim, revocation, and unknown-outcome handling protocols. Do not assume a check from hours ago still satisfies that policy.

Policy changes or revocations after an effect already happened do not automatically undo the effect. Decision boundaries and recovery paths must be explicit.

## 7. Protecting the gap between check and commit

An implementation may check properly yet still allow skipping due to concurrency:

```text
T1 reads: order APPROVED, content revision 7.
T1 confirms approval exists for revision 7.

T2 edits content to revision 8 and invalidates old approval.
T2 commits.

T1 creates charge command from current order without checking for changes.
```

The problem is that checked conditions no longer match the committed effect. This is a form of discrepancy between check time and use time.

You can choose locking, optimistic locking, or conditional updates per model. What matters is that all related write paths coordinate under the same protocol.

### 7.1. Illustrative Java service

The snippet below illustrates the intent-issuance path. Types and repositories must be implemented per application; `AuthenticatedActor` comes from verified auth context, never directly from the request body.

```java
@Transactional
public PaymentStartResult beginPayment(
        AuthenticatedActor actor,
        UUID orderId,
        PaymentRequest request) {

    Order order = orders.findForUpdate(actor.tenantId(), orderId)
            .orElseThrow(OrderNotVisibleException::new);

    authorization.requireMayUsePaymentAction(actor, order);

    var replay = paymentOperations.findAuthorizedReplay(
            actor, order, request);
    if (replay.isPresent()) {
        return PaymentStartResult.from(replay.get());
    }

    order.requireStatus(OrderStatus.APPROVED);

    ApprovalSnapshot approval = approvals.findCurrentFor(
                    order.tenantId(),
                    order.id(),
                    order.contentRevision())
            .orElseThrow(ApprovalRequiredException::new);

    approvalPolicy.requireValidFor(
            actor, order, approval, clock.instant());

    PaymentIntent intent = paymentIntents.createFor(
            order, approval, request.operationKey(), actor.principalId());

    order.markPaymentPending(intent.id());
    orders.save(order);
    outbox.append(PaymentRequested.from(intent));
    audit.append(PaymentIntentCreated.from(actor, order, intent));

    return PaymentStartResult.from(intent);
}
```

Mandatory contracts behind this code:

- `findForUpdate` actually locks the record in the transaction and preserves organization scope.
- `requireMayUsePaymentAction` checks object-level authorization; state conditions for creating a new effect are checked separately.
- The replay path verifies scope, operation content, and current view permissions per contract. It does not merely look up a key string and return data.
- `requireValidFor` verifies decision source, object, revision, and policy conditions; authoritative price data must match.
- The intent locks execution parameters from authoritative data rather than taking arbitrary amounts or recipients from the request.
- Intent creation, state transition, outbox write, and audit write must share the appropriate transaction.
- Data constraints and state conditions must prevent creating extra effects for the same obligation, even if the caller rotates keys.
- Business errors and write errors must roll back according to the actual configuration.

Locking the order covers only conditions guarded under that protocol. If approvals can be modified or revoked in another table without coordinating with the order, protect that relationship as well. Shared quotas also require their own properly scoped mechanism.

### 7.2. Why not call the provider immediately after an isolated check?

If you check and immediately call an external system without creating an authoritative internal commitment, concurrent changes or intermediate failures can break the link between decision and effect.

An outbox reliably publishes committed work. It does not automatically guarantee the provider charges only once; execution flows still need idempotency, state tracking, and reconciliation.

## 8. Retries and recovery must not become step-skipping paths

A duplicate request may arrive when the order is already `PAYMENT_PENDING` or `PAID`. If the exact operation was already validly issued, returning the existing result may comply with the contract; there is no need to pretend to create a new intent.

Therefore, distinguish:

- Checking permissions and scope to return an existing result.
- Checking conditions to create a new effect.
- Binding identical operation and identical payload.
- State of the business obligation.

If the API allows requests to be processed only from `APPROVED`, a legitimate retry may receive an unnecessary error. Yet if every state allows creating a new intent to "support retries," the system opens a duplicate-charging path.

### 8.1. Same key is not the whole story

Idempotency requires organization scope, appropriate subject or access scope, operation type, and a fingerprint of meaningful payload. Same key with a changed order or effect must never be blindly treated as the same request.

Different keys must also never turn a completed obligation into a new obligation. State machines and business constraints must enforce that.

### 8.2. Timeout does not mean no charge occurred

If the provider charged yet the response was lost, reverting the order to `APPROVED` and allowing an independent new charge can cause duplicate effects.

Keep a pending or outcome-unknown state, query, and reconcile. Transition to a retryable branch only when the execution contract establishes safe conditions.

### 8.3. Replaying from operational tools

Retry tools, dead-letter queues, and data-fix batches often carry broad technical privileges. Re-runs must preserve operation identity, issued content, authority source, and current state.

A "reprocess" button must never default to bypassing guards or re-emitting every effect as brand-new work.

## 9. Skipping steps on the outcome side and external systems

Even when payment initiation is guarded, a system can still be bypassed by self-recording the outcome.

For example:

```text
User opens the return URL from the payment page.
The URL contains success=true and orderId.
The application trusts browser parameters and marks the order PAID.
Fulfillment opens even though collection was never confirmed.
```

Return pages serve user experience; they are not an authoritative financial confirmation source.

When receiving callbacks or provider query results, verify per the integration protocol:

- Source and authenticity of the received information.
- Link to the corresponding intent, obligation, and transaction.
- Actual state the source is confirming.
- Amount, currency, and conditions that must match.
- Possibility of duplicate, late, or out-of-order callbacks.
- Current state transition conditions.

A callback from a valid source yet referencing another order must not transition the order under inspection to `PAID`. A stale event must also never move state backward or trigger additional effects.

Downstream steps such as shipping, granting usage entitlements, or issuing receipts must rely on meaningful established state. Never rely solely on "received a payment message" if the message is not tied to the right source and outcome.

## 10. Valid exceptions must have an explicit authorization path

Some workflows have credit-limit payments, step-exempt customers, or emergency processing mechanisms. Those branches can be valid behavior when properly defined.

Specify clearly:

| Content | Example of what to define |
| --- | --- |
| Who may grant exceptions | Which role, subject, or independent department |
| Applicability scope | Which organizations, orders, transaction types, or customers |
| Limits | Amount, duration, count, and usage conditions |
| Decision source | Which configuration, contract, or approval record |
| State impact | Which state-machine branches are allowed |
| Trail | Who granted it, why, for what content, and when used |

A `skipApproval=true` field in a request is not an exception policy. The server must verify the caller has authority to request it and the object qualifies.

If modifying configuration can exempt steps for the modifier themselves, examine the authorization workflow and separation of duties. Otherwise, approval guards can be neutralized via policy changes.

Exception branches must also be tested as part of the state machine. Never lump them into an "admin can do anything" branch without an effect contract.

## 11. Describing an abuse case ready for someone else to verify

### WF-01 — Calling payment before an approval decision

**Legitimate goal:** paying for an order approved under policy.

**Assets:** money, integrity of the approval decision, and spend controls.

**Actor:** a buyer with a valid session belonging to the order's organization. The actor calls APIs directly, alters parameters, retries, and sends concurrent requests; they are not assumed to have database write access or an approver's account.

**Preconditions:** order is in `PENDING_APPROVAL` and has no valid active decision.

**Assumed entry point:** command to initiate payment; additional equivalent intent-creation paths must be inventoried.

**Test sequence:**

```text
1. Create and submit an order pending approval.
2. Directly call the payment command using buyer permissions.
3. If blocked, test batch, worker, or alternative API paths within test scope.
4. Observe intent creation, emitted messages, and external effects.
```

**Hypothesized unauthorized outcome:** unauthorized commitment or charge effect occurs before approval conditions are met.

**Safe behavior:** no policy-violating effect created; response reflects missing condition or insufficient authorization per API contract.

**Evidence to inspect:** committed state and revision, related approval, intent, outbox, provider call count, and audit logs.

**Variants:** draft order, approval belonging to another order, edited content, approval revoked per policy, calling via internal service, and concurrent contention.

**Initial status:** hypothesis to verify. Record as reproduced only when effect evidence exists; record as controlled only when relevant paths have been tested at the appropriate level.

This template avoids overly brief descriptions like "bypass approval step" where actor, conditions, and affected assets remain unknown.

## 12. Testing workflow edges

A source-state matrix helps uncover commands that must not create new effects. Abbreviated example:

| Current state | Create new approval decision | Issue new payment intent | Unlock step requiring paid confirmation |
| --- | --- | --- | --- |
| `DRAFT` | No | No | No |
| `PENDING_APPROVAL` | Yes, if right user and conditions | No | No |
| `APPROVED` | Do not auto-duplicate same decision | Yes, if all guards pass | No |
| `PAYMENT_PENDING` | Not via normal approval path | Do not create duplicate obligation; replay per contract | No |
| `PAID` | Not via normal approval path | Do not re-charge same obligation | Yes, if downstream permissions and conditions hold |

This table does not replace a full specification. Commands for returning prior results, rejecting, editing, and exceptions must be specified separately.

### 12.1. Checklist of scenarios to cover

| Situation | What to verify |
| --- | --- |
| Buyer calls payment on draft or pending-approval order | No unauthorized intent, outbox entry, or charge created |
| Creator calls approve via a well-formed request | No decision created violating separation of duties |
| Client sends status field or approver identity | Self-declared data does not become authority |
| Swap approval to another object | Rejected even though decision is genuine because it belongs to another order |
| Edit content after approval | Blocks editing or invalidates approval per contract |
| Approval is no longer valid | No new out-of-policy effect issued |
| Call via batch or worker | Every object and command preserves proper conditions |
| Edit or revocation races with intent issuance | Outcome follows protected ordering; no stale data used |
| Two requests initiate payment simultaneously | No extra obligation or duplicate effect created |
| Retry same operation after commit | Returns result per contract without re-executing |
| Change key after obligation completed | Not treated as grounds to charge again |
| Rollback after guard check | No execution command published as if committed |
| Provider timeout | Does not assume uncharged and open a new charge path |
| Browser or forged callback reports success | Does not transition financial state from an untrusted source |
| Valid-source callback with wrong amount or linkage | Does not confirm wrong obligation |
| Re-run from operational tool | Preserves exact intent, permissions, state, and idempotency |

### 12.2. Verify effects, not just response codes

A request returning an error may already have called the provider beforehand. Inspect the database, committed messages, and external system or counting stub as well.

Specific HTTP status codes depend on API contracts and resource-disclosure policies. The primary security criterion is that no out-of-scope effect or data occurs, not that every system uses the exact same error code.

### 12.3. Concurrency tests must interpret ordering accurately

If approval and payment requests run close together, payment may legitimately succeed when the approval decision was already persisted and conditions held at intent-issuance time. Do not conclude skipping occurred merely because two requests started around the same time.

What must be proved is that no intent is issued from an authoritative decision that does not yet exist or no longer matches under the chosen protocol.

For content edits or revocations, the outcome must obey protected ordering: either the change renders the new intent ineligible, or the valid intent was issued first and subsequent steps handle it per defined policy. Never mix data from two orderings into a decision that was never allowed.

Unit tests are useful for guards and state machines. Integration tests must verify locks, transactions, conditional updates, and data constraints. API and consumer tests uncover entry paths that skip checks; payment integration tests must cover timeouts and duplicate outcomes.

## 13. Audit trails needed to detect and investigate skipping

A useful history should connect:

```text
Who submitted for approval and which content was submitted.
Who made the decision, under which permission and policy.
Whether content was edited, revoked, or replaced afterward.
Which user or service requested payment intent issuance.
Which decision and execution parameters the intent references.
Which commands were published after commit.
How external outcomes were confirmed or reconciled.
```

Identifiers such as organization, order, revision, approval, intent, and operation help reconstruct relationships. Timestamps alone are not always enough because clocks, queues, and retries can make observed order differ from decision order.

Rejected events should differ from committed mutation events. An unstructured log line saying "approved" before a rollback must not be treated as an active decision.

Audits and monitoring help detect downstream calls lacking preconditions or discrepancies between intents and approvals. They do not replace proactive guards preventing effects.

Audit data may contain amounts, identities, and internal conditions; restrict read access, protect against unauthorized modification/deletion, and avoid logging credentials.

## 14. How to apply this when designing or reviewing a workflow

For a sensitive workflow, follow this sequence:

1. **Identify effects to block:** which charges, deliveries, data exports, or benefit grants must never happen prematurely?
2. **Separate UI steps from mandatory decisions:** which steps genuinely produce evidence or authority?
3. **Write object- and content-scoped guards:** who, which order, which revision, which conditions?
4. **Inventory all effect-creating paths:** APIs, batches, consumers, callbacks, and operational tools.
5. **Fix the decision boundary:** when are conditions evaluated and when does a valid intent or commitment exist?
6. **Protect concurrent modifications:** use transactions, locks, or versioning matching the related data.
7. **Define retries and unknown failures:** never let recovery branches open unauthorized charging or privilege paths.
8. **Model exceptions:** dedicated permission, scope, duration, and audit for step-exempt branches.
9. **Test prohibited edges:** covering states, data, call sources, and actual side effects.

A concrete contract might be:

> Only subjects authorized on the order may request payment intent issuance. An intent is issued only when an authoritative approval decision exists for current content; amount and currency are locked from authoritative sources. Intent issuance and execution messages are persisted atomically. Retries create no new obligations, and all execution paths preserve the corresponding conditions.

Protecting workflows requires controlling the linkage between decisions and side effects. When mandatory conditions are enforced server-side, bound to the exact object and content, and kept consistent through concurrency and recovery, directly invoking a downstream step cannot manufacture authority the caller does not have.
