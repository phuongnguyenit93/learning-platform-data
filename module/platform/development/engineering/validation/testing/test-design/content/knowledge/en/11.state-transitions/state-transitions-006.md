# Designing Tests for Invalid Events in Each State

An event may be valid in one state yet invalid in another. For example, `ShipOrder` should only be accepted when an order is ready for handover; that same event must be rejected if the order is still awaiting payment, already delivered, or cancelled. If a team only tests a few happy paths, they can miss bugs where the system permits an action in the wrong state, alters data, or emits unintended side effects.

Designing tests for invalid events requires examining **each pair of current state and event**, then determining why the event is invalid, how the system must respond, and what must strictly never happen. This approach tests state transition rules, protects data, and verifies safe handling when messages arrive repeatedly, late, or out of order.

Within `VALIDATION_TESTING_TEST_DESIGN`, the goal is to turn requirements and business rules into test cases with clear inputs, expectations, and traceability. This lesson presents a method for building a state–event matrix, selecting meaningful negative cases, defining expected results, and collecting evidence.

## 1. What Is an Invalid Event in a State?

An invalid event in a state is an event that the system is not permitted to process in a way that transitions the object or produces business effects violating active rules.

For example, an order may have a simplified lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: SubmitOrder
    PENDING_PAYMENT --> PAID: PaymentSucceeded
    PENDING_PAYMENT --> CANCELLED: PaymentFailed / Expired
    PAID --> PACKING: StartPacking
    PACKING --> SHIPPED: ShipOrder
    SHIPPED --> DELIVERED: DeliveryConfirmed
    PAID --> REFUNDED: RefundApproved
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
```

Per this illustrative model, `DeliveryConfirmed` makes sense when the order is `SHIPPED`. Receiving this event while the order is still `PENDING_PAYMENT` requires the system to handle it under invalid-event policies. Likewise, `PaymentSucceeded` arriving after the order is already `CANCELLED` must be tested separately because the transaction may genuinely have occurred at the payment gateway while the notification arrived late.

Not all state-mismatched events are alike. Some events must be rejected immediately; duplicate events must be acknowledged as already processed without causing a second effect; out-of-order events may need to be held for later processing; late financial events may need routing to reconciliation. Expectations must be grounded in business and integration contracts, not inferred solely from event names.

## 2. Distinguishing Invalid Events from Undefined Transitions

In a state model, a transition is typically described by current state, event, guard, and next state. If no transition is defined for a state–event pair, you cannot automatically conclude that the system must ignore it, return an error, or place the message in a retry queue.

The team must define the policy for each category:

- **Not permitted in current state:** the event does not belong to valid transitions of that state, e.g., `ShipOrder` while the order is `PENDING_PAYMENT`.
- **Right event type but guard fails:** e.g., `PaymentSucceeded` arrives with a mismatched amount or currency.
- **Malformed or incomplete event:** payload lacks order ID, event ID, or mandatory fields.
- **Unauthenticated event:** invalid signature, untrusted sender, or unauthorized actor.
- **Duplicate event:** same event ID or idempotency key already processed.
- **Stale or out-of-order event:** version, sequence number, or timestamp incompatible with the current state.
- **Event referencing wrong object:** order ID, account, or transaction does not match the object being processed.
- **Competing events:** two individually valid events arriving concurrently when only one processing order is allowed.

Categorizing avoids lumping every case into a single "send wrong event" test case. Each category may have different response codes, retry policies, audits, and expected effects.

## 3. Building a State–Event Matrix

A state–event matrix lists states in rows and event types in columns. Each cell indicates whether the event is allowed, disallowed, conditional, or not applicable in the corresponding state.

Suggested notation:

- `A`: allowed when corresponding guards pass.
- `C`: conditional; requires verifying guards or additional policy.
- `I`: invalid in this state per confirmed rules.
- `D`: duplicate; idempotent handling per contract.
- `N/A`: not applicable or cannot occur within the model domain.

Example for an order lifecycle:

| State | SubmitOrder | PaymentSucceeded | PaymentFailed | StartPacking | ShipOrder | DeliveryConfirmed | CancelOrder | RefundApproved |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `DRAFT` | A | I | I | I | I | I | C | I |
| `PENDING_PAYMENT` | I | A | A | I | I | I | C | I |
| `PAID` | I | D | I | A | I | I | C | A |
| `PACKING` | I | D | I | D | A | I | C | C |
| `SHIPPED` | I | D | I | I | D | A | I | C |
| `DELIVERED` | I | D | I | I | I | D | I | C |
| `CANCELLED` | I | C | C | I | I | I | D | C |
| `REFUNDED` | I | D | I | I | I | I | I | D |

This is an illustrative matrix, not a universal policy for all systems. For instance, some products allow cancellation during `PACKING`, some do not allow refunds after delivery, and some payment gateways send duplicate confirmation notifications. `C` cells must be explicitly confirmed by the business owner; do not turn them into `A` or `I` on your own.

### How to Read a Cell in the Matrix

For each cell, answer:

1. Can this event occur in the current state?
2. If allowed, which guards must pass?
3. If disallowed, does the system reject, ignore, store for reconciliation, or hold for later processing?
4. What must the post-processing state be?
5. Which data, resources, and output events must stay unchanged or be updated?
6. Is auditing, retry, quarantine, or alerting required?

An `I` cell should be turned into at least one test condition with a defined prior state and event. If multiple types of bad data are handled differently, create separate test cases for each type.

### Distinguishing `I`, `D`, and `C`

Do not treat a duplicate event (`D`) the same as a standard invalid event (`I`). For duplicate events, the system typically needs to recognize prior processing and avoid repeating effects. The response may be an idempotent success or an already-processed acknowledgment.

A `C` cell means the decision depends on additional conditions. For example, `RefundApproved` may only be valid when the transaction is paid, the refund request is approved, and the refund amount does not exceed the remaining refundable amount. Model the guard, then test both passing and failing guard cases.

## 4. Defining Policy When Receiving an Invalid Event

Before writing expected results, define what the system must do with the event. Common policies include:

| Policy | Meaning | Evidence to Verify |
|---|---|---|
| Synchronous rejection | Return error immediately to sender | Response status/code, object state unchanged |
| Controlled ignore | Do not apply event and optionally log reason | No transition/side effect; log or metric per contract |
| Idempotent acknowledgment | Confirm event was already processed previously | No duplicate effects; response fits contract |
| Route to retry queue | Temporarily defer processing because condition or dependency is unready | Retry policy, attempt count, message status, and time limit |
| Quarantine or dead-letter | Stop automatic retries for unprocessable messages | Message stored, reason, and traceability |
| Route to reconciliation | Event may reflect a real transaction conflicting with internal state | Reconciliation record, alert, no auto-application of prohibited transition |

No single policy fits all event types. A malformed payload may be rejected immediately; a payment message arriving after order cancellation may require reconciliation; a duplicate message may be acknowledged without reprocessing.

### Expected Results When an Event Is Rejected

If policy mandates rejection without business changes, the test case must typically verify simultaneously:

- Object post-state equals prior state.
- Business attributes are not unintentionally updated.
- No unauthorized new records or transactions are created.
- No resources are erroneously reserved, released, or consumed.
- No output events signaling a successful transition are emitted.
- Response or message status matches the contract.
- Audit/logs record sufficient info if policy requires.

Do not assume "no changes at all" for every case. A rejected event may still create an audit record, increment a security counter, or enter a reconciliation queue. Distinguish the object's business data from operational trails allowed to be created.

## 5. Designing Tests by Individual State

Instead of only listing invalid events globally, walk through each reachable state one by one and ask which events are disallowed there. This uncovers gaps such as an action prohibited in most states yet accidentally accepted in a rare state.

### `DRAFT` State

The order is being drafted and has not been submitted for payment. Under the illustrative model, events such as `PaymentSucceeded`, `StartPacking`, `ShipOrder`, and `DeliveryConfirmed` are all invalid.

Test cases should verify:

- Shipping events cannot move an unpaid order to `DELIVERED`.
- Payment messages not tied to a valid payment session cannot confirm the order.
- No `OrderPaid`, `ShipmentCreated`, or corresponding effects are emitted.
- Draft data remains intact, except for specified audit or trail records.

### `PENDING_PAYMENT` State

The order is awaiting payment. Events such as `StartPacking`, `ShipOrder`, and `DeliveryConfirmed` are invalid. `PaymentSucceeded` and `PaymentFailed` are valid only when transaction data is verified and matches the order.

Test cases should check:

- Sending `ShipOrder` while unpaid: rejected, no waybill created.
- Sending `DeliveryConfirmed`: rejected, not marked delivered.
- Sending `PaymentSucceeded` with wrong amount or currency: guard fails, does not transition to `PAID`.
- Sending payment event with invalid signature: payment not recorded.

### `PAID` State

The order is paid and awaiting further processing. Duplicate `PaymentSucceeded` events must be handled idempotently. `ShipOrder` may still be invalid if the order has not gone through packing.

Test cases should check:

- Duplicate payment events do not increase logical transaction count or collected amount.
- `DeliveryConfirmed` before shipping is rejected.
- `ShipOrder` before `StartPacking` is rejected if the model requires packing first.
- Refund events are accepted only when refund guards pass.

### `PACKING` State

The order is being prepared. In the example model, duplicate `StartPacking` may be a duplicate event or invalid action depending on the contract; `DeliveryConfirmed` is disallowed because handover has not happened.

Test cases should verify:

- Two packing sessions or picking orders are not created on receiving a duplicate command.
- Delivery cannot be confirmed without handover information.
- Reserved inventory is not released merely due to receiving a duplicate payment event.
- If cancellation is allowed during packing, verify guards and the dedicated packing-stop workflow.

### `SHIPPED` State

The order has been handed over to the carrier. Duplicate `StartPacking` or `ShipOrder` events must be handled per idempotency policy; payment confirmation events must not alter shipping state.

Test cases should verify:

- No second waybill is created by a duplicate handover event.
- No reversion to `PACKING` due to a stale, late event.
- Only `DeliveryConfirmed` with valid delivery data moves the order to `DELIVERED`.
- Cancellation events are disallowed if the contract forbids cancelling after handover; if an interception or return workflow exists, test according to that workflow.

### `DELIVERED` State

The order has been delivered. Duplicate `ShipOrder`, `StartPacking`, or `DeliveryConfirmed` events must not cause shipping effects again. Refund or return requests may be separate workflows.

Test cases should verify:

- No second delivery is created.
- Confirmed delivery timestamp is not changed when receiving stale events.
- Normal-flow cancellation is disallowed if policy forbids it.
- Refund requests go strictly through approved guards and workflows.

### `CANCELLED` State

The order is cancelled. Late packing, shipping, or payment success events must be handled per confirmed policy. In particular, an order must not automatically revive without a permitting rule.

Test cases should verify:

- `ShipOrder` does not create a waybill for a cancelled order.
- Late `PaymentSucceeded` does not automatically move the order back to `PAID`; if a real transaction succeeded, create a reconciliation item or refund workflow per contract.
- Duplicate `PaymentFailed` does not release inventory or update balances again.
- Duplicate `CancelOrder` does not repeat resource-release effects.

### `REFUNDED` State

The order has been refunded per workflow. Duplicate refund events must be handled idempotently; stale shipping or payment events must not produce effects conflicting with the terminal state.

Test cases should verify:

- The same transaction is not refunded twice.
- No new payment is recorded from old messages without a valid new transaction.
- No shipping commands are issued after refund if policy forbids it.
- Audits and refund amounts reflect exactly one execution.

## 6. Creating Concrete Test Cases from Invalid Cells

Each negative test case should isolate the state–event pair under test. Preconditions must prove the object is in the right state before sending the event. Failing multiple conditions simultaneously may hide which rule the system actually enforced.

Examples:

| ID | Prior State | Invalid Event | Primary Expected Result | Effects to Verify |
|---|---|---|---|---|
| INV-ST-01 | `DRAFT` | `ShipOrder` | Reject per contract | No waybill created; state stays `DRAFT` |
| INV-ST-02 | `PENDING_PAYMENT` | `DeliveryConfirmed` | Reject | No delivery time recorded; state unchanged |
| INV-ST-03 | `PAID` | `DeliveryConfirmed` before packing/handover | Reject | No delivery success event emitted |
| INV-ST-04 | `PACKING` | `DeliveryConfirmed` | Reject | Not marked `DELIVERED`; no delivery receipt created |
| INV-ST-05 | `SHIPPED` | Stale `StartPacking` | Reject or ack duplicate per contract | No new packing session opened |
| INV-ST-06 | `DELIVERED` | `ShipOrder` | Reject or ack idempotently if duplicate already processed | No new waybill created |
| INV-ST-07 | `CANCELLED` | `ShipOrder` | Reject | No handover; no waybill created |
| INV-ST-08 | `REFUNDED` | Duplicate `RefundApproved` same transaction | Ack already processed or reject duplicate per contract | Total refunded amount does not increase; no second refund transaction |

Detailed expectations such as error codes, message statuses, audit types, or reconciliation workflows must come from the product contract. The table above only illustrates structure and isolating objectives.

### Given–When–Then Template for Wrong-State Events

```gherkin
Scenario: Do not hand over order when still awaiting payment
  Given order order-204 is in PENDING_PAYMENT state
  And the order has no waybill
  When the system receives ShipOrder event for order-204
  Then the event is rejected per contract
  And the order state remains PENDING_PAYMENT
  And no new waybill is created
```

The scenario states prior state, triggering event, and three independent expectations: response, state, and side effects. If the system processes asynchronously, add wait conditions and observation windows per contract.

## 7. Testing Failing Guards in a State That Permits the Event

Not every rejected event is in the wrong state. An event may be valid in type yet fail a guard. For example, `PaymentSucceeded` is an allowed event type in `PENDING_PAYMENT`, but the payload may have a wrong amount, currency, order ID, or signature.

Separate two objectives:

- **State compatibility check:** is the event permitted in the current state?
- **Guard check:** when the event type is permitted, do accompanying conditions pass?

Example with `PENDING_PAYMENT`:

| ID | Prior State | Event | Intentionally Failing Guard | Expectation |
|---|---|---|---|---|
| GUARD-01 | `PENDING_PAYMENT` | `PaymentSucceeded` | Order ID mismatch | Do not confirm order; log/reject per contract |
| GUARD-02 | `PENDING_PAYMENT` | `PaymentSucceeded` | Amount lower than amount due | Do not transition to `PAID` |
| GUARD-03 | `PENDING_PAYMENT` | `PaymentSucceeded` | Currency mismatch | Do not record valid payment |
| GUARD-04 | `PENDING_PAYMENT` | `PaymentSucceeded` | Invalid signature or sender | Do not update state; handle per security policy |
| GUARD-05 | `PENDING_PAYMENT` | `PaymentSucceeded` | Transaction already voided or invalid | Do not confirm order; possibly route to reconciliation |

When testing one guard, keep other conditions valid to isolate the cause. For example, when testing wrong currency, order ID, signature, and amount must be valid per system definitions so the test does not fail earlier on another guard.

## 8. Duplicate, Stale, and Out-of-Order Events

### Duplicate Events

A resent message may carry the same event ID, transaction ID, or idempotency key. Identify which key the system uses to detect duplicates. Tests should send the same message multiple times and check:

- State does not transition repeatedly.
- Logical transaction is recorded only once.
- Resources are not reserved or released multiple times.
- No duplicate notifications or output events are emitted outside the contract.
- Response to resends follows policy.

Two identical payloads with different event IDs are not necessarily considered duplicates. Conversely, the same event ID with an altered payload may need to be rejected or alerted. Explicitly record the idempotency key and conflict handling.

### Stale or Out-of-Order Events

Events may carry `occurred_at`, a sequence number, or an object version. If an older event arrives after a newer event, the system must prevent unintended state regression.

For example, after an order is `SHIPPED`, an old `PackingStarted` message is redelivered. Tests need to verify it does not move the order back to `PACKING`. If the system stores the event for auditing, that record does not imply the state transition was accepted.

### Late Events Reflecting Real Occurrences

This case demands caution. For example, an order moved to `CANCELLED` due to timeout, yet the payment gateway actually captured funds earlier; the success notification simply arrived late. The event does not fit internal state, yet the external transaction may be real.

Expectations must not simply delete or ignore the message. The contract may require creating a reconciliation item, refund, ops alert, or exception state. Tests must verify the system does not auto-resume shipping while still preserving the ability to handle financial obligations.

## 9. Testing Concurrent Events and Transition Contention

Two events may be processed nearly simultaneously. For example, `CancelOrder` and `PaymentSucceeded` arrive together while the order is `PENDING_PAYMENT`. Each event alone may be valid under one condition, yet the final outcome depends on processing order or arbitration rules.

Before writing tests, determine:

- Does the system process sequentially per order or allow multiple workers to process concurrently?
- Which mechanism protects state updates: transactions, optimistic locking, versions, or distributed locks?
- If two events compete, which wins or which workflow resolves conflicts?
- Can an inconsistent final state arise across order, payment, and inventory?

Concurrency tests need to verify invariants, such as:

- An order cannot be both cancelled and confirmed paid across two conflicting flows without a reconciliation process.
- An inventory slot is released or consumed strictly per one final outcome.
- No two logical transaction records exist for the same payment.
- The final state conforms to arbitration rules and related data is consistent.

Do not demand a specific winner order if the contract does not define ordering. In that case, verify the set of allowed outcomes and invariants that must always hold.

## 10. Verifying Unchanged State and Absence of Side Effects

A negative test often fails in spirit if it checks only the rejection response. The system might return an error yet still partially update data before detecting the invalid event. Therefore, snapshot before and after states and compare attributes in scope.

### What to Compare

| Category | Before Event | Expectation After Rejected Event |
|---|---|---|
| Primary state | `PENDING_PAYMENT` | Still `PENDING_PAYMENT` |
| Business attributes | Total amount, payment timestamp, address | Unchanged outside allowed rules |
| Related records | Transactions, waybills, transition history | No unauthorized or duplicate records created |
| Resources | Slots, inventory, quota, balance | Not wrongly reserved/released/consumed |
| Output events | Previously emitted events | No events emitted indicating a prohibited transition |
| Operational trail | Prior audit/logs | Rejection audit/log may be added if contract requires |

Do not compare entire records byte-for-byte if the system has operational fields such as `updated_at`, retry counter, or audit timestamp permitted to change. Clearly distinguish business attributes that must stay unchanged from operational attributes allowed to update.

### Testing Atomicity

If event handling consists of multiple steps, an error at a late step can leave partial changes. Tests should verify transaction rollback or compensation works as designed. For example, if the system reserved stock then rejected payment, stock must be released exactly once if rules require.

For asynchronous event handlers, check message status as well: ACKed, retried, or moved to dead-letter. A business-rejected event should not retry infinitely if the error is unrecoverable; a transient dependency error may need retry. The two cases must be distinguished.

## 11. Identifying Observation Points and Evidence

To conclude an event was handled properly, identify authoritative observation points and store enough trail to reproduce.

| Objective | Appropriate Evidence |
|---|---|
| Before/after state | Source-of-truth API or approved state record |
| Rejection response | HTTP/status code, business error code, and response body per contract |
| No transaction or waybill created | Query by aggregate ID and transaction/event ID |
| No output event emitted | Event probe, test broker, or event log with correlation ID |
| Duplicate handling | Event ID, idempotency key, and logical effect count |
| Retry/quarantine | Message status, attempt count, dead-letter record, and reason |
| Reconciliation | Case ID, external transaction, order, and handling status |
| Auditing | Actor, source, timestamp, event type, and processing outcome |

Store at minimum aggregate ID, event ID, correlation ID, secret-scrubbed payload, receive timestamp, and process timestamp. Do not record tokens, passwords, secret keys, or unnecessary sensitive data in test reports.

## 12. Selecting Coverage for Invalid Events

A model can have many states and event types; testing every combination can be costly. Choose coverage based on risk and rules.

- **State–event coverage:** every important pair in the matrix has been tested per its valid/invalid classification.
- **Negative transition coverage:** every important prohibited transition type has tests proving rejection.
- **Guard coverage:** each important guard is tested both passing and failing.
- **Duplicate and ordering coverage:** duplicate, stale, late, and out-of-order events are tested in risky states.
- **Side-effect coverage:** invariants on money, resources, data, and notifications are verified.
- **Concurrency coverage:** important competing event pairs are tested when parallel processing is supported.

You do not need tests for every `I` cell if many cells are equivalent in handling mechanism and low risk, though pruning decisions need justification. For actions affecting money, access permissions, irreversible data, or finite resources, test more deeply and do not rely on a single representative test if states have different impacts.

## 13. Process for Designing Matrix-Based Negative Tests

1. **Finalize the state model.** Identify reachable states, terminal states, and entry conditions for each state.
2. **Catalog events.** List commands, external events, internal events, and time events that can affect the object.
3. **Create the state–event matrix.** Mark allowed, conditional, invalid, duplicate, or not applicable.
4. **Confirm policy per cell type.** Clarify reject, ignore, retry, quarantine, idempotent, or reconcile.
5. **Select meaningful negative cells.** Prioritize state–event pairs with high impact, likelihood, or defect history.
6. **Isolate causes.** Keep state and other conditions valid; vary only one factor when testing a specific guard.
7. **Write concrete test cases.** Document prior state, event/payload, actor, guard, result, and side effects.
8. **Verify no unauthorized changes.** Compare before/after state and data; check output events, resources, and audits.
9. **Test retries and async behavior.** Set clear timeouts, wait conditions, and message policies.
10. **Add duplicate, stale, out-of-order, and concurrent cases.** Select based on integration mechanics and risk.
11. **Establish traceability.** Link test cases to rules, matrix cells, and evidence.
12. **Review when the model changes.** Update affected state–event pairs and rerun relevant tests.

### Template for Invalid-Event Test Cases

| Field | Content to Record |
|---|---|
| ID | Unique test case ID |
| Requirement / rule | Link to transition rule or event policy |
| Prior state | Observable state before sending event |
| State confirmation source | Authoritative API, record, or observation point |
| Event | Name, event ID, aggregate ID, and relevant payload |
| Actor / source | User, external service, scheduler, or message broker |
| Invalidity type | Wrong state, failing guard, bad payload, duplicate, stale, out of order, or unauthenticated |
| Operation | How to emit or send the event |
| Handling policy | Reject, ignore, idempotent, retry, quarantine, or reconcile |
| Expected result | Response, post-state, data, and side effects |
| Observation window | Synchronous or asynchronous; timeout or retry limit |
| Evidence | Request/event/correlation ID, logs, state, and related records |

### Review Matrix Template

| State | Event | Classification | Handling Policy | Test Case ID | Key Evidence |
|---|---|---|---|---|---|
| `STATE_A` | `EVENT_X` | Invalid | Reject, state unchanged | `INV-001` | Response and before/after snapshot |
| `STATE_B` | `EVENT_Y` | Duplicate | Idempotent | `INV-002` | Event ID and effect count |
| `STATE_C` | `EVENT_Z` | Late arrival | Reconcile | `INV-003` | Case ID and reconciliation status |

## 14. Common Mistakes

- **Testing only valid events:** missing prohibited cells in each state.
- **Using one "wrong event" test for all states:** fails to prove each state–event pair is protected.
- **Treating all cells without transitions as the same error type:** duplicate, late, and bad-payload events may need different policies.
- **Not verifying prior state:** tests may fail because the object was not in the expected state.
- **Checking only the error code:** misses partial data updates or side effects.
- **Assuming rejected events leave no trace:** audits, retries, or reconciliation may be mandatory behavior.
- **Not isolating guards:** multiple failing conditions hide which rule was tested.
- **Confusing accepted event with applied event:** an ACK does not necessarily mean the state transition succeeded.
- **Ignoring event IDs and idempotency keys:** misses duplicate effects.
- **Not testing ordering and contention:** two events can create inconsistent state when processed in parallel.
- **Infinite retries on unrecoverable business errors:** clogs queues and masks data errors.
- **Not updating the matrix when adding states or events:** leaves unclassified and untested cells.

## 15. Self-Review Before Handing Off

Before moving test cases to preparation and execution, confirm:

- The list of states and events reflects the confirmed model.
- The matrix distinguishes allowed, conditional, invalid, duplicate, and not applicable.
- Every conditional cell with unclear rules has been clarified or logged for owner decision.
- Negative tests confirm prior state matches preconditions.
- Events specify source, target object, event ID, and necessary payload.
- Expected results explicitly state reject, idempotent, retry, quarantine, or reconciliation policy.
- State and business data undergo no unauthorized changes.
- Side effects, output events, resources, and audits are verified per contract.
- Tests exist for failing guards, duplicates, late arrivals, out-of-order, and concurrent events where applicable.
- Async tests have clear timeouts and completion criteria.
- Test cases trace back to rules and matrix cells.

Designing tests for invalid events in each state proves the system properly protects the boundaries of the business lifecycle. When the state–event matrix, handling policies, and evidence are clearly defined, the team can uncover wrong-state actions, prevent unauthorized updates, and safely handle anomalous messages while preserving traceability to source requirements.
