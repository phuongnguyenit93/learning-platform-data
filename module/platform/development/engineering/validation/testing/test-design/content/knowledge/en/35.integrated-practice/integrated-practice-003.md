# Modeling the Order Lifecycle and Generating State Transition Tests

In **VALIDATION_TESTING_TEST_DESIGN**, state transition test design starts by describing which states the system is allowed to move from and to, by which events or actions, under which conditions, and producing which side effects. When the model is clearly defined, teams can systematically generate test cases, trace every test back to business rules, and catch both valid transitions and forbidden transitions.

This hands-on exercise builds an illustrative model for the order lifecycle. From the model, we create a state transition matrix, define guards and invariants, generate tests for each transition, test state sequences, handle asynchronous events, duplicates, retries, and concurrency, and organize evidence by requirements and risks.

The state model below is an educational example. Before applying it to a product, confirm actual policies for payments, cancellations, refunds, inventory, shipping, and actor permissions.

## 1. Problem Statement and Model Scope

An ordering system needs to track orders from the moment a user creates a cart/order until delivery or cancellation. Along the way, payment providers, inventory services, fulfillment services, and carriers may send asynchronous events.

Risks to test:
- Order transitions into an invalid state.
- Payment is recorded twice when an event is redelivered.
- Order is cancelled after delivery.
- Inventory is deducted or released incorrectly.
- Shipping begins before payment succeeds.
- Refund succeeds yet the order state is not updated.
- Two concurrent operations overwrite each other's state.
- Stale events or events for a different order mutate the aggregate.

The goal of the model is to define:
- The set of valid states.
- Triggers or commands.
- Guards/preconditions for each transition.
- Target states.
- Side effects and domain events.
- Invariants that must hold before and after transitions.
- Test cases required to cover the model.

## 2. Distinguishing State, Event, and Action

Three concepts should not be conflated:

| Concept | Meaning | Example |
|---|---|---|
| State | Current state of the order | PENDING_PAYMENT |
| Command/action | Intentional request from an actor or system | CancelOrder |
| Event | Fact that has happened, possibly emitted by another component | PaymentCaptured |

A command can be rejected because a guard is not satisfied. An event represents something that occurred at the source; the consumer must verify whether the event matches the aggregate, matches the version, and can be applied in the current state.

For example, a buyer sending CancelOrder is a request. PaymentCaptured is a notification from a payment provider. The two input types have different trust sources, authorities, and handling rules.

## 3. Defining the State Set

The illustrative model uses the following states:

| State | Meaning |
|---|---|
| DRAFT | Order is being created, payment not yet submitted |
| PENDING_PAYMENT | Order submitted, awaiting payment outcome |
| PAYMENT_FAILED | Most recent payment attempt was declined or failed |
| PAID | Payment has been confirmed |
| PROCESSING | Order is being prepared for fulfillment |
| SHIPPED | Order has been handed over to the carrier |
| DELIVERED | Order has been confirmed delivered |
| CANCELLED | Order cancelled before any refund obligation existed |
| REFUND_PENDING | Refund is currently being processed |
| REFUND_FAILED | Most recent refund attempt failed, requires handling/retry |
| REFUNDED | Refund has been confirmed |

Do not create states just to reflect every technical step. For instance, sending a confirmation email is typically a side effect or a separate notification state rather than a change to the order lifecycle.

## 4. Defining Initial and Terminal States

In the illustrative model:
- DRAFT is the initial state.
- DELIVERED, CANCELLED, and REFUNDED are terminal states of their respective branches.
- REFUND_FAILED is not terminal because refunds can be retried.
- PAYMENT_FAILED is not terminal because payment can be retried or cancelled.

A terminal state does not mean data can never change. Metadata updates, audit logging, or support requests may still occur. What matters is disallowing lifecycle transitions that violate policy.

If the product supports disputes, chargebacks, returns, or exchanges, extend the model with dedicated states or aggregates after clarifying ownership and rules.

## 5. Order Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: SubmitOrder
    DRAFT --> CANCELLED: AbandonDraft
    PENDING_PAYMENT --> PAID: PaymentCaptured
    PENDING_PAYMENT --> PAYMENT_FAILED: PaymentDeclined
    PENDING_PAYMENT --> CANCELLED: CancelOrExpire
    PAYMENT_FAILED --> PENDING_PAYMENT: RetryPayment
    PAYMENT_FAILED --> CANCELLED: CancelOrder
    PAID --> PROCESSING: StartFulfillment
    PAID --> REFUND_PENDING: CancelBeforeFulfillment
    PROCESSING --> SHIPPED: DispatchOrder
    PROCESSING --> REFUND_PENDING: CancelBeforeDispatch
    SHIPPED --> DELIVERED: ConfirmDelivery
    REFUND_PENDING --> REFUNDED: RefundSucceeded
    REFUND_PENDING --> REFUND_FAILED: RefundFailed
    REFUND_FAILED --> REFUND_PENDING: RetryRefund
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
~~~

The diagram shows the primary transitions. It does not yet capture all guards, actors, side effects, data versions, or duplicate events. Those details must be documented in the transition specification and test cases.

## 6. Transition Specification

Each transition requires at minimum:
- Transition ID.
- Source state.
- Trigger/command/event.
- Actor or event source.
- Guard.
- Target state.
- Side effect.
- Emitted domain event.
- Expected result when the guard is not satisfied.

Template:

~~~text
Transition ID: ORD-TR-004
From: PENDING_PAYMENT
Trigger: PaymentCaptured
Guard: orderId, currency, amount and payment reference match
To: PAID
Effects: confirm payment, retain stock reservation
Emitted event: OrderPaid
Rejected when: event is invalid, stale or already processed
~~~

Do not leave guards solely inside code. Documenting guards explicitly tells test designers which inputs to construct to test both valid and invalid cases.

## 7. Main State Transition Matrix

| From | Trigger | Primary Guard | To | Primary Side Effect |
|---|---|---|---|---|
| DRAFT | SubmitOrder | Has line items, valid address and data; inventory reserved | PENDING_PAYMENT | Create payment intent, hold reservation |
| DRAFT | AbandonDraft | Creator has permission | CANCELLED | Release temporary data |
| PENDING_PAYMENT | PaymentCaptured | Payment matches order, amount, currency, and operation | PAID | Record payment, emit OrderPaid |
| PENDING_PAYMENT | PaymentDeclined | Valid event matching payment attempt | PAYMENT_FAILED | Record failure result |
| PENDING_PAYMENT | CancelOrder/Expire | Not yet captured; valid permission and deadline | CANCELLED | Cancel payment intent, release reservation |
| PAYMENT_FAILED | RetryPayment | Within window, allowed retry attempts | PENDING_PAYMENT | Create new attempt |
| PAYMENT_FAILED | CancelOrder | Authorized actor | CANCELLED | Release reservation |
| PAID | StartFulfillment | Payment confirmed, reservation valid | PROCESSING | Create fulfillment request |
| PAID | CancelBeforeFulfillment | Fulfillment not started, policy allows | REFUND_PENDING | Create refund request |
| PROCESSING | DispatchOrder | Goods packed, valid carrier/tracking | SHIPPED | Record shipment, emit OrderShipped |
| PROCESSING | CancelBeforeDispatch | Not handed to carrier, fulfillment can stop | REFUND_PENDING | Stop fulfillment, create refund request |
| SHIPPED | ConfirmDelivery | Valid delivery event, matching shipment | DELIVERED | Record delivery timestamp |
| REFUND_PENDING | RefundSucceeded | Provider confirms refund matching operation | REFUNDED | Record refund, emit OrderRefunded |
| REFUND_PENDING | RefundFailed | Verified failure result | REFUND_FAILED | Record error and retry history |
| REFUND_FAILED | RetryRefund | Retry policy still allows | REFUND_PENDING | Create new refund attempt |

The matrix is a contract to review with the business. If policy allows cancellation after SHIPPED or includes a return flow, add a dedicated branch rather than arbitrarily allowing SHIPPED to revert to CANCELLED.

## 8. Invalid Transitions

Not every pair of states has a transition. For example:
- DRAFT cannot transition directly to SHIPPED.
- PENDING_PAYMENT cannot transition to DELIVERED.
- PAYMENT_FAILED cannot transition directly to PAID without a valid PaymentCaptured.
- SHIPPED cannot revert to CANCELLED via a normal cancel command.
- DELIVERED cannot transition to CANCELLED.
- REFUNDED cannot send another refund for the same operation.
- CANCELLED cannot return to PENDING_PAYMENT.

Invalid transition tests must verify:
- The command/event is rejected or ignored per contract.
- State does not change.
- No unauthorized side effects are created.
- No wrong domain events are emitted.
- Errors have stable codes or classifications.

Simply asserting that a function throws an exception is insufficient if code mutates state or emits events before throwing.

## 9. Guards and Transition Conditions

A guard is a condition that must hold for a transition to be accepted.

Example guards for SubmitOrder:
- At least one order line.
- Each line quantity greater than 0.
- Product is sellable.
- Valid shipping address.
- Price and currency are defined.
- Reservation succeeded.

Guards for PaymentCaptured:
- Event belongs to the right order.
- Payment operation ID matches the pending attempt.
- Amount and currency match the total due.
- Provider reference is valid.
- Event has not already been applied.
- Event is not older than the recorded state/sequence.

Guards for DispatchOrder:
- Current state is PROCESSING.
- Fulfillment preparation is complete.
- Shipment has valid carrier and tracking ID.
- No active shipment already exists for the same delivery.

Each guard should have true, false, and boundary tests where applicable.

## 10. Distinguishing Guards, Invariants, and Side Effects

| Component | Role | Example |
|---|---|---|
| Guard | Condition required to allow a specific transition | Dispatch only when fulfillment is ready |
| Invariant | Condition that must always hold for the aggregate or system | Never record two payments for the same operation |
| Side effect | Action triggered when a transition succeeds | Record shipment and emit OrderShipped |

A guard may apply to a single transition. Invariants must hold across transitions. Side effects can succeed, fail, or need retries; thus transaction boundaries and separate processing states must be defined.

## 11. Order Lifecycle Invariants

Illustrative invariants:

1. DELIVERED is reachable only after a valid shipment exists.
2. PAID or post-PAID states must have a valid payment capture.
3. Each payment operation can be applied at most once.
4. CANCELLED has no handed-over shipment.
5. REFUNDED has a valid refund confirmation.
6. Total reservations never exceed available stock per inventory rules.
7. Order state version increments only on accepted transitions.
8. All emitted domain events reflect committed state.
9. An already-processed event is never reapplied.
10. No transition from a terminal state to another lifecycle state unless a published special process exists.

Invariants must align with actual policy. For instance, a system may support partial shipments or partial refunds; in that case, model quantities and amounts per fulfillment/refund rather than applying a simplified order-wide invariant.

## 12. Actor Rules and Execution Permissions

Transitions can be triggered by different actors:

| Trigger | Actor/Source | Permission Rule |
|---|---|---|
| SubmitOrder | Buyer | Create orders only for own account/tenant |
| CancelOrder | Buyer or support role | Check ownership and cancellation policy |
| PaymentCaptured | Payment provider event | Verify signature/source and operation |
| StartFulfillment | Fulfillment service | Process only eligible orders |
| DispatchOrder | Warehouse/fulfillment | Authorized actor for handover |
| ConfirmDelivery | Carrier event or support | Verify shipment and event source |
| RefundSucceeded | Payment provider event | Verify refund operation |

State transition tests must check both permissions and state guards. A buyer who owns an order still cannot cancel if state forbids it. A validly signed event can still be rejected if the payment operation does not belong to the order.

## 13. State Version and Optimistic Concurrency

When multiple requests update the same order concurrently, a version or equivalent concurrency control should exist.

Example:

~~~text
Order ID: ORD-100
State: PENDING_PAYMENT
Version: 7

Request A reads version 7 and attempts CancelOrder.
Request B reads version 7 and applies PaymentCaptured.

Only one transition may commit against version 7.
The other request must reload and evaluate the new state.
~~~

The outcome depends on policy and commit order, yet the system must never silently overwrite a valid transition with stale state. Tests must specify valid outcomes for each interleaving and verify final invariants.

## 14. Building an Independent Test Model

A test model is a reference model used to compute expected state after a sequence of commands/events. The model should be simple and independent of the production implementation.

Do not import production's state transition function directly to compute expectations. If the model invokes the same logic, a defect can appear on both sides.

A model can represent:
- Current state.
- State version.
- Applied payment operations.
- Shipment/refund references.
- Invariants to uphold.
- Valid transition decision function.

The model does not need to simulate the entire database or network. It focuses on the semantics under test.

## 15. Pseudocode for a Transition Model

~~~ts
type OrderState =
  | "DRAFT"
  | "PENDING_PAYMENT"
  | "PAYMENT_FAILED"
  | "PAID"
  | "PROCESSING"
  | "SHIPPED"
  | "DELIVERED"
  | "CANCELLED"
  | "REFUND_PENDING"
  | "REFUND_FAILED"
  | "REFUNDED";

type Command =
  | { type: "SUBMIT" }
  | { type: "PAYMENT_CAPTURED"; operationId: string }
  | { type: "PAYMENT_DECLINED"; operationId: string }
  | { type: "RETRY_PAYMENT" }
  | { type: "CANCEL" }
  | { type: "START_FULFILLMENT" }
  | { type: "DISPATCH"; trackingId: string }
  | { type: "DELIVERED"; trackingId: string }
  | { type: "REQUEST_REFUND" }
  | { type: "REFUND_SUCCEEDED"; refundId: string }
  | { type: "REFUND_FAILED"; refundId: string }
  | { type: "RETRY_REFUND" };

type Model = {
  state: OrderState;
  processedPaymentOperations: Set<string>;
  shipmentTrackingId?: string;
  refundId?: string;
};

function modelStep(model: Model, command: Command): Model {
  switch (command.type) {
    case "SUBMIT":
      if (model.state !== "DRAFT") return model;
      return { ...model, state: "PENDING_PAYMENT" };

    case "PAYMENT_CAPTURED":
      if (model.state !== "PENDING_PAYMENT") return model;
      if (model.processedPaymentOperations.has(command.operationId)) return model;
      return {
        ...model,
        state: "PAID",
        processedPaymentOperations: new Set([
          ...model.processedPaymentOperations,
          command.operationId
        ])
      };

    case "PAYMENT_DECLINED":
      if (model.state !== "PENDING_PAYMENT") return model;
      return { ...model, state: "PAYMENT_FAILED" };

    case "RETRY_PAYMENT":
      if (model.state !== "PAYMENT_FAILED") return model;
      return { ...model, state: "PENDING_PAYMENT" };

    case "CANCEL":
      if (!["DRAFT", "PENDING_PAYMENT", "PAYMENT_FAILED"].includes(model.state)) return model;
      return { ...model, state: "CANCELLED" };

    case "START_FULFILLMENT":
      if (model.state !== "PAID") return model;
      return { ...model, state: "PROCESSING" };

    case "DISPATCH":
      if (model.state !== "PROCESSING" || !command.trackingId) return model;
      return {
        ...model,
        state: "SHIPPED",
        shipmentTrackingId: command.trackingId
      };

    case "DELIVERED":
      if (model.state !== "SHIPPED") return model;
      if (model.shipmentTrackingId !== command.trackingId) return model;
      return { ...model, state: "DELIVERED" };

    case "REQUEST_REFUND":
      if (model.state !== "PAID" && model.state !== "PROCESSING") return model;
      return { ...model, state: "REFUND_PENDING" };

    case "REFUND_SUCCEEDED":
      if (model.state !== "REFUND_PENDING") return model;
      return { ...model, state: "REFUNDED", refundId: command.refundId };

    case "REFUND_FAILED":
      if (model.state !== "REFUND_PENDING") return model;
      return { ...model, state: "REFUND_FAILED", refundId: command.refundId };

    case "RETRY_REFUND":
      if (model.state !== "REFUND_FAILED") return model;
      return { ...model, state: "REFUND_PENDING" };
  }
}
~~~

This is a simplified model to illustrate the technique. Production policies may require adding actors, amounts, currencies, payment attempts, inventory reservations, partial fulfillment, refund amounts, and versions. The model must be independently reviewed before being used as an oracle.

## 16. Generating Tests from the Transition Specification

For each row in the transition table:

1. Set initial state to the source state.
2. Prepare data satisfying the guard.
3. Execute the trigger.
4. Verify target state.
5. Verify side effects and events.
6. Verify invariants.
7. Create variants where guards fail.

One transition typically generates multiple tests:
- Happy path: all guards satisfied.
- Each critical guard false.
- Guard boundaries.
- Unauthorized actor.
- Event for wrong aggregate or operation.
- Duplicate or stale events if triggered asynchronously.

Do not restrict a transition to a single test. The goal is to cover the decision conditions and risks of that transition.

## 17. Transition Coverage

Transition coverage measures the proportion of valid transitions executed in tests.

~~~text
Transition coverage =
  valid transitions executed by tests
  ----------------------------------- x 100%
  total transitions in the model
~~~

For example, if the model has 15 transitions and tests execute 12 transitions, transition coverage is 80%.

This coverage metric does not reveal whether guards were adequately tested or whether side effects are right. One happy-path test per transition can achieve transition coverage while missing invalid transitions and boundaries.

## 18. State Coverage

State coverage measures the proportion of states reached and observed by tests.

~~~text
State coverage =
  states observed in tests
  ------------------------ x 100%
  total states in the model
~~~

State coverage is helpful for spotting neglected states. However, a state can be constructed directly in a fixture without any transition leading to it. In that case, state coverage is achieved while the transition remains untested.

Document explicitly whether tests entered a state via real transitions or direct fixture setup.

## 19. Transition Pair and Path Coverage

Transition pair coverage checks adjacent transition pairs that can occur:
- SubmitOrder → PaymentCaptured.
- PaymentDeclined → RetryPayment.
- PaymentCaptured → StartFulfillment.
- StartFulfillment → DispatchOrder.
- DispatchOrder → ConfirmDelivery.
- RefundFailed → RetryRefund → RefundSucceeded.

Full path coverage is usually infeasible because sequences can be long with retry loops and many combinations. Instead, choose:
- Transition coverage.
- Transition pair coverage for critical sequences.
- Bounded path coverage with a capped length.
- Risk-based paths for flows with major side effects.

Do not treat every command permutation as a valid path. The model must filter sequences by transitions and guards.

## 20. Invalid Transition Coverage

Invalid transition coverage checks commands/events forbidden in the current state.

Examples:
- DRAFT + DispatchOrder.
- PENDING_PAYMENT + ConfirmDelivery.
- PAYMENT_FAILED + StartFulfillment.
- SHIPPED + normal CancelOrder.
- DELIVERED + CancelOrder.
- CANCELLED + PaymentCaptured.
- REFUNDED + RetryRefund.

You do not need to test every state × every command pair if the count is huge. Prioritize pairs likely to occur from retries, stale UI, late events, or actor permissions.

## 21. Guard Coverage

For every critical guard, include:
- Guard-true case where transition is accepted.
- Guard-false case where transition is rejected.
- Boundary or special values if the guard uses thresholds.

Example amount/currency guard for PaymentCaptured:

| Case | Amount | Currency | Expected |
|---|---:|---|---|
| Exact match | 125000 | VND | Accept |
| Lower amount | 124999 | VND | Reject/quarantine event |
| Higher amount | 125001 | VND | Reject/quarantine event |
| Wrong currency | 125000 | USD | Reject/quarantine event |
| Missing operation ID | 125000 | VND | Reject/quarantine event |

The specific rule for invalid events may be reject, quarantine, or manual review. Do not silently drop events if doing so prevents payment investigation.

## 22. Decision Table for the Cancel Command

Illustrative policy example:
- Only the buyer who owns the order or a support role may send a cancel request.
- Orders in DRAFT, PENDING_PAYMENT, or PAYMENT_FAILED can be cancelled.
- PAID orders can transition to REFUND_PENDING only if fulfillment has not started.
- PROCESSING orders can be cancelled only if fulfillment confirms not yet dispatched.
- SHIPPED/DELIVERED cannot use normal cancellation.

| State | Actor Authorized | Fulfillment Started | Shipped | Expected |
|---|---|---|---|---|
| DRAFT | Yes | No | No | CANCELLED |
| PENDING_PAYMENT | Yes | No | No | CANCELLED |
| PAYMENT_FAILED | Yes | No | No | CANCELLED |
| PAID | Yes | No | No | REFUND_PENDING |
| PROCESSING | Yes | Yes, not dispatched | No | REFUND_PENDING if stop confirmed |
| PROCESSING | Yes | Unknown | No | Reject or manual review |
| SHIPPED | Yes | Yes | Yes | Reject normal cancellation |
| DELIVERED | Yes | Yes | Yes | Reject normal cancellation |
| PAID | No | No | No | Authorization failure |

A decision table helps separate actor permissions from state and fulfillment conditions. Testing only a single "buyer cancels order" case leaves many key branches untested.

## 23. Test Cases for Valid Transitions

| Test ID | Initial State | Trigger | Expected State | Primary Assertion |
|---|---|---|---|---|
| ORD-SUB-001 | DRAFT | Valid SubmitOrder | PENDING_PAYMENT | Payment intent and reservation created properly |
| ORD-PAY-002 | PENDING_PAYMENT | Valid PaymentCaptured | PAID | One payment record and OrderPaid event |
| ORD-PAY-003 | PENDING_PAYMENT | PaymentDeclined | PAYMENT_FAILED | No successful payment record created |
| ORD-RETRY-004 | PAYMENT_FAILED | RetryPayment | PENDING_PAYMENT | New payment attempt created |
| ORD-FUL-005 | PAID | StartFulfillment | PROCESSING | Fulfillment request created once |
| ORD-SHIP-006 | PROCESSING | Valid DispatchOrder | SHIPPED | Shipment and tracking saved |
| ORD-DEL-007 | SHIPPED | Valid ConfirmDelivery | DELIVERED | Delivered timestamp and event recorded |
| ORD-REF-008 | PAID | CancelBeforeFulfillment | REFUND_PENDING | Refund request created |
| ORD-REF-009 | REFUND_PENDING | RefundSucceeded | REFUNDED | Refund record and OrderRefunded event |
| ORD-REF-010 | REFUND_PENDING | RefundFailed | REFUND_FAILED | Failure metadata saved |
| ORD-REF-011 | REFUND_FAILED | RetryRefund | REFUND_PENDING | New refund attempt created |

Each test case in the table is a starting point. Add tests for guards, permissions, boundaries, and side effects based on risk.

## 24. Test Cases for Forbidden Transitions

| Test ID | Initial State | Invalid Trigger | Expected |
|---|---|---|---|
| ORD-INV-001 | DRAFT | DispatchOrder | State remains DRAFT, no shipment created |
| ORD-INV-002 | PENDING_PAYMENT | ConfirmDelivery | State unchanged, not marked delivered |
| ORD-INV-003 | PAYMENT_FAILED | StartFulfillment | No fulfillment created |
| ORD-INV-004 | SHIPPED | CancelOrder | Does not transition to CANCELLED |
| ORD-INV-005 | DELIVERED | CancelOrder | State remains DELIVERED |
| ORD-INV-006 | CANCELLED | PaymentCaptured | Does not record payment for cancelled order |
| ORD-INV-007 | REFUNDED | RetryRefund | Does not create new refund operation |

For asynchronous events, "state unchanged" may accompany logging the rejected event or sending it to quarantine. Expectations must include this operational behavior if required by contract.

## 25. Generating Tests from SubmitOrder Guards

Suppose SubmitOrder requires:
- At least one order line.
- Each quantity 1 or higher.
- Product is sellable.
- Valid address.
- Sufficient inventory to reserve.

Test matrix:

| Test ID | Data | Expected |
|---|---|---|
| ORD-SUB-G01 | One valid line, sufficient stock | PENDING_PAYMENT |
| ORD-SUB-G02 | No lines | Validation error, no order created |
| ORD-SUB-G03 | Quantity = 0 | INVALID_QUANTITY |
| ORD-SUB-G04 | Negative quantity | INVALID_QUANTITY |
| ORD-SUB-G05 | Discontinued product | PRODUCT_UNAVAILABLE |
| ORD-SUB-G06 | Stock lower than quantity | INSUFFICIENT_STOCK |
| ORD-SUB-G07 | Address missing required field | INVALID_ADDRESS |

Each negative test should violate only one condition if the goal is to test a specific guard. Testing multiple invalid conditions at once is appropriate only when verifying error aggregation or precedence.

## 26. Generating Tests for PaymentCaptured

PaymentCaptured carries high risk because it involves money and asynchronous events.

Dimensions to check:
- Matching/mismatching Order ID.
- Matching/mismatching Payment operation ID.
- Matching/lower/higher Amount.
- Matching/mismatching Currency.
- New/duplicate/stale Event.
- Valid/invalid source signature.
- Current state pending/cancelled/already paid.

Tests must verify:
- State transitions to PAID only when the event is valid.
- Payment record is created exactly once.
- OrderPaid is emitted after the transaction commits.
- Reservation is not mistakenly released.
- Invalid events are rejected/quarantined per policy.

## 27. Generating Tests for RetryPayment

Retry is a transition that can create loops. Guards usually include:
- Order is in PAYMENT_FAILED.
- Retry limit not exceeded.
- Payment window still active.
- No payment attempt currently pending.
- Authorized actor or scheduler.

Tests:
- First retry is accepted.
- Retry when state is not PAYMENT_FAILED is rejected.
- Retry exceeding limit is rejected.
- Retry past deadline is rejected or routed to expiry handling policy.
- Two concurrent retries create only one valid attempt.
- Retry does not reuse operation IDs in a way that causes duplicate charges if policy requires a new attempt.

Do not check only the provider call count. Check attempt ID, operation ID, and order state.

## 28. Generating Tests for DispatchOrder and ConfirmDelivery

DispatchOrder:
- Only from PROCESSING.
- Valid tracking ID and carrier.
- Do not dispatch twice for the same shipment.
- Do not dispatch if fulfillment is incomplete.

ConfirmDelivery:
- Only from SHIPPED.
- Event must reference the right tracking/shipment.
- Event must belong to the right order.
- Duplicate delivery events create no additional side effects.
- Stale events do not mutate state after a newer transition.

Negative tests should inspect both state and shipment records. A mismatched tracking ID must never mark another order as DELIVERED.

## 29. Generating Tests for the Refund Lifecycle

Refunds can fail independently of the order. The model should separate:
- Refund request.
- Provider receives refund operation.
- Refund succeeds.
- Refund fails.
- Refund retry.

Tests:
- Refund can be requested only when state and policy allow.
- Refund amount does not exceed captured amount minus prior refunds.
- RefundSucceeded must match the refund operation.
- RefundFailed records the error category.
- RetryRefund creates a new attempt per policy.
- Duplicate RefundSucceeded does not record two refunds.
- Order is not marked REFUNDED before provider confirmation.

If partial refunds are supported, the model should track cumulative refund amount and enforce the invariant that total refunded never exceeds captured amount.

## 30. Duplicate Events and Idempotency

Event delivery can often repeat. For every critical event, identify its idempotency key or event ID.

Duplicate tests should:
1. Create order in the source state.
2. Send valid event the first time.
3. Verify transition and side effects.
4. Resend the exact same event ID and payload.
5. Verify state does not change further and side effects are not duplicated.

Additional variants:
- Same event ID but different payload.
- Same payment operation ID but different event ID.
- New event ID with old operation ID.
- Duplicates arriving concurrently.

These variants may require conflict/quarantine handling rather than treating them as valid duplicates. Expectations must follow the idempotency contract.

## 31. Out-of-Order or Late Events

Events can arrive after the aggregate has already transitioned:
- PaymentDeclined arrives after PaymentCaptured.
- PaymentCaptured arrives after order is CANCELLED.
- ConfirmDelivery arrives before DispatchOrder due to out-of-order delivery.
- RefundSucceeded arrives after refund was already recorded.

Tests must verify:
- Is there a sequence/version to detect stale events?
- Is the event ignored, retried, quarantined, or sent for manual review?
- Is state preserved?
- Is an audit record created for investigation?
- Are forbidden side effects prevented?

Never assume the broker always delivers events in order if the system does not guarantee it.

## 32. Timeouts and Unknown Payment Outcomes

A timeout does not prove payment failed. The provider may have captured funds while the response was lost.

Test scenario:
- Order is in PENDING_PAYMENT.
- Client sends capture request.
- Provider performs capture.
- Response times out before the application receives it.
- Client retries with the same idempotency key or the system reconciles.

Expected:
- Do not capture a second time.
- Order records only one payment.
- System queries or reconciles provider status.
- Order does not transition to CANCELLED simply because of an unknown timeout outcome.

This is a critical test for unknown outcomes and idempotency. Simulate the provider realistically with state rather than simply returning a timeout before any side effect occurs.

## 33. Race Between PaymentCaptured and CancelOrder

Two operations can arrive nearly simultaneously:
- Buyer requests cancellation while order is PENDING_PAYMENT.
- Provider sends PaymentCaptured for the same order.

The outcome must obey serialization/version policies. Possible outcomes:
- Cancel commits first, subsequent payment event is reconciled/refunded per policy.
- PaymentCaptured commits first, cancel must route to refund flow or be rejected.

Must never happen:
- Order CANCELLED while payment is captured without a refund workflow.
- Payment record created twice.
- Inventory reservation both released and used by fulfillment.

Tests must control both operations reading the same version and produce repeatable interleavings. Verify final invariants, not merely one request's HTTP result.

## 34. Transactions, Outbox, and Domain Events

State transitions and domain events usually must be consistent:
- Update order state.
- Write payment/refund/shipment record.
- Write outbox event in the same transaction.
- Commit.
- Publisher dispatches event after commit.

Tests should simulate failures:
- Transaction rolls back before commit.
- Commit succeeds but publisher has not run yet.
- Publisher sends event then crashes before marking it sent.
- Consumer receives duplicate event.

Expected:
- No event published for uncommitted state.
- Outbox loses no events after commit.
- Republishing causes no duplicate consumer side effects.
- State and event payload reflect the same version/amount.

Do not assert only that a mock publisher was called. Integration tests must exercise real transactions and outbox when those are the system's semantics.

## 35. Verifying Inventory Across the Lifecycle

The order lifecycle can affect inventory:
- SubmitOrder holds a reservation.
- Cancelling before fulfillment releases the reservation.
- PaymentDeclined retains or releases reservation per policy.
- StartFulfillment converts reservation to allocated.
- Dispatch reduces allocated/on-hand per warehouse rules.
- Refund does not automatically restock inventory if goods have not been returned and inspected.

Do not assume REFUNDED implies inventory is restored. Monetary refund and inventory restocking are two distinct processes with different conditions.

Tests must verify quantities and reservation ledgers after every transition with inventory side effects. Use invariants such as total reserved never exceeding available and a reservation being released at most once.

## 36. Testing Valid State Paths

An end-to-end happy path:

~~~text
DRAFT
  --SubmitOrder-->
PENDING_PAYMENT
  --PaymentCaptured-->
PAID
  --StartFulfillment-->
PROCESSING
  --DispatchOrder-->
SHIPPED
  --ConfirmDelivery-->
DELIVERED
~~~

This path test verifies integrated components, but does not replace per-transition tests. When it fails, record a state trace to pinpoint the first diverging step.

Another path:

~~~text
DRAFT
  --SubmitOrder-->
PENDING_PAYMENT
  --PaymentDeclined-->
PAYMENT_FAILED
  --RetryPayment-->
PENDING_PAYMENT
  --PaymentCaptured-->
PAID
~~~

Refund path:

~~~text
PAID
  --CancelBeforeFulfillment-->
REFUND_PENDING
  --RefundFailed-->
REFUND_FAILED
  --RetryRefund-->
REFUND_PENDING
  --RefundSucceeded-->
REFUNDED
~~~

## 37. Controlled Command Sequence Generation

Model-based testing can generate command sequences:
- SubmitOrder.
- PaymentCaptured.
- PaymentDeclined.
- RetryPayment.
- CancelOrder.
- StartFulfillment.
- DispatchOrder.
- ConfirmDelivery.
- RequestRefund.
- RetryRefund.

After each command:
1. Apply command to the reference model.
2. Send corresponding command to the system under test.
3. Read actual state.
4. Compare model state and actual state.
5. Verify invariants.
6. Record the sequence on divergence.

The generator must produce both valid and invalid commands. Generating only valid commands fails to test rejection of invalid transitions.

## 38. Shrinking Failing Sequences

When a long sequence fails, reduce it to find a minimal sequence:
- Remove commands that have no effect.
- Reduce retry counts.
- Remove unrelated entities.
- Preserve required event ordering/concurrency.
- Preserve state and version triggering the bug.

For example, a 20-command sequence can shrink to:

~~~text
SubmitOrder
PaymentCaptured(eventId=E1)
PaymentCaptured(eventId=E1)
~~~

If a duplicate event increases payment records to two, this minimal sequence suffices to describe the defect. Do not drop the second event or change the ID while shrinking.

## 39. Summary Test Table by Transition and Risk

| Group | Representative Tests | Risk Detected |
|---|---|---|
| Submit | Valid/invalid inputs, stock boundary | Creating invalid orders or over-reserving |
| Payment | Capture, decline, amount/currency mismatch | Recording wrong funds |
| Retry | Retry limit, concurrent retry | Creating multiple payment attempts |
| Cancel | Cancel by state/actor | Cancelling fulfilled or delivered orders |
| Fulfillment | Start, dispatch guards | Shipping before payment |
| Delivery | Tracking mismatch, duplicate, stale event | Marking wrong order as delivered |
| Refund | Success/failure/retry/duplicate | Wrong or duplicate refunds |
| Concurrency | Concurrent capture and cancel | Inconsistent state/payment/inventory |
| Messaging | Outbox, redelivery, out-of-order | Lost or multiply applied events |

## 40. Traceability from Requirements to Tests

Every test should be linked:

| Requirement | Transition/Invariant | Test ID | Evidence |
|---|---|---|---|
| ORD-LIFE-01 | DRAFT → PENDING_PAYMENT | ORD-SUB-001 | Order state + reservation |
| PAY-IDEMP-02 | PaymentCaptured idempotent | ORD-PAY-012 | Payment count + outbox |
| ORD-CANCEL-04 | DELIVERED cannot be cancelled | ORD-INV-005 | State remains DELIVERED |
| SHIP-STATE-03 | Only PROCESSING can dispatch | ORD-SHIP-INV-002 | No shipment |
| REFUND-05 | Refund success confirms REFUNDED | ORD-REF-009 | Refund ledger + event |
| ORD-CONC-02 | No lost transition under contention | ORD-RACE-001 | Version + final invariants |

Traceability must show both tested transitions and missing transitions/guards. Never use total test count as a proxy for coverage.

## 41. Risk-Based Test Selection

High priority:
- Payment capture and refund.
- Idempotency and unknown outcomes.
- Authorization and tenant ownership.
- Cancel/payment race.
- Inventory reservation/release.
- Outbox/transaction consistency.
- Dispatch/delivery events with wrong order or wrong order of arrival.

Next priority:
- Retry limits.
- Field validations.
- State transitions with minimal side effects.
- Metadata and notifications.

Risk should be assessed by impact, likelihood, difficulty of detection, and recoverability. A rare transition that can cause a double charge may still warrant high priority.

## 42. Layering Tests by Objective

| Layer | Appropriate Tests |
|---|---|
| Unit | Pure transition functions, guards, state models, and invariants |
| Component | Order service, authorization, orchestration, and side effects via fakes |
| Integration | Database transactions, optimistic locking, outbox, broker, and provider adapters |
| Contract | Payment, carrier, fulfillment events, and API schemas/semantics |
| End-to-end | Critical submit, pay, fulfill, ship, deliver, and refund paths |

Unit tests should cover many state/guard variants quickly. Integration tests verify persistence and messaging semantics. E2E focuses on a small number of critical paths.

## 43. Test Data and Fixtures for the Lifecycle

Fixtures should make explicit:
- Order ID and tenant/customer.
- Current state and version.
- Order lines, total, and currency.
- Inventory reservation.
- Payment attempt/operation.
- Shipment/tracking.
- Refund operation.
- Processed event IDs.

Do not let builders silently create a payment or shipment when a test does not need one. Fixture defaults should be valid, while critical states must be declared explicitly in the test.

For duplicate-event tests, fix the event ID. For race tests, set the same initial version and control a barrier. For deadline tests, inject a clock.

## 44. Expected Results and Oracles

Expected results need to verify more than a state label:
- Target state.
- State version.
- Recorded records/ledgers.
- Inventory quantities/reservations.
- Domain events/outbox.
- Absence of forbidden side effects.
- Error code or quarantine result on rejection.

Oracles should be independent of the production transition function. You can use a reviewed transition table, a separate test model, or business-confirmed expected examples.

Do not compute expectations by calling the production state transition function and comparing against its own output.

## 45. Testing Consistency After Rejected Transitions

For invalid transitions, verify:
- State is unchanged.
- Version does not increment if the contract increments only on committed transitions.
- No payment/refund/shipment record is created.
- No success event is emitted.
- Audit/rejection record is written if policy requires.
- Rejected/quarantined event is traceable.

A rejected transition may still emit an audit event. Distinguish audit/rejection records from domain events representing state changes.

## 46. Observing and Diagnosing State Traces

When a path test fails, record a structured trace:

~~~text
Order: ORD-TEST-17
Initial state: DRAFT, version=1
Step 1: SubmitOrder
Expected: PENDING_PAYMENT, actual: PENDING_PAYMENT
Step 2: PaymentCaptured(EVT-9)
Expected: PAID, actual: PAYMENT_FAILED
First divergence: Step 2
Payment operation: PAY-3
Correlation ID: CORR-TEST-22
~~~

Traces should highlight the first step diverging from the model. Do not print only the final state, as earlier transitions may already have been wrong.

Never write tokens, payment credentials, or real personal data to test logs. Use synthetic IDs and sanitized data.

## 47. Testing Terminal States

Terminal states must be tested:
- DELIVERED does not accept normal CancelOrder.
- CANCELLED does not accept PaymentCaptured to become PAID.
- REFUNDED does not accept duplicate RefundSucceeded to create another ledger entry.

If the product has post-delivery workflows such as returns/refunds, do not reopen normal lifecycle transitions. Create a return aggregate or dedicated workflow with its own states and contracts.

Terminal-state tests must verify both state and side effects. An old event may arrive after a terminal state; the system must ignore or quarantine it without corrupting the ledger.

## 48. Testing Transition Pairs and Retry Chains

Important transition pairs:
- PAYMENT_FAILED → PENDING_PAYMENT → PAID.
- REFUND_FAILED → REFUND_PENDING → REFUNDED.
- PAID → PROCESSING → SHIPPED.
- SHIPPED → DELIVERED.

Retry tests should verify:
- Whether a new attempt ID is created or the operation ID is retained per contract.
- Retry count and backoff.
- No unintended concurrent attempts.
- Permanent errors are not retried.
- Transient errors can be retried.
- Behavior/queue handling when retry limit is exhausted.

Never generate infinite retry sequences in tests. Set limits and use virtual clocks for precise verification.

## 49. Testing Rollback and Compensation

A transition with multiple side effects can fail partially. For example:
- Order transitions state but reservation release fails.
- Payment capture succeeds but writing order state fails.
- Refund request is sent but provider times out.
- Dispatch is recorded but outbox publish fails.

Identify which side effects sit inside the transaction and which require compensation. Test:
- Transaction rollback preserves prior state.
- Outbox retains events after commit for republishing.
- Compensation is idempotent.
- Unknown provider outcomes are reconciled.
- Do not mark completion before confirmation arrives.

Do not assume every external side effect can roll back. Once a provider has captured funds, the system typically needs a refund/compensation or reconciliation.

## 50. Model Changes and Test Impact

When adding/removing states or transitions:
1. Update the state model.
2. Update the transition table and guards.
3. Identify affected existing transitions.
4. Add invalid transition and terminal-state tests.
5. Update model-based generators.
6. Update traceability.
7. Run regression for related paths and side effects.

Do not edit only the diagram. Model, test data, expected results, and event contracts must stay synchronized.

## 51. Common Mistakes When Modeling Lifecycles

1. **Conflating states and events.** For example, treating PaymentCaptured as a state.
2. **Not defining terminal states.** Delivered orders still accept normal cancel commands.
3. **Missing guards.** An event with the right name yet wrong amount is still applied.
4. **Testing only happy paths.** No invalid transition tests.
5. **Testing only state coverage.** States are built directly without testing transitions.
6. **Not testing duplicates.** Side effects can run multiple times.
7. **Assuming events always arrive in order.** Stale events overwrite newer state.
8. **Not checking version/concurrency.** Two transitions overwrite each other.
9. **Asserting only exceptions.** State or ledgers may still be mutated.
10. **Conflating refund and restock.** Refunding money does not mean goods were returned to stock.
11. **Model sharing production logic.** Oracle repeats the same defect.
12. **Generating unbounded paths.** Test cost grows without risk criteria.
13. **Not logging traces.** Hard to find the first wrong step.
14. **No requirement traceability.** Unknown which transitions lack evidence.

## 52. State Model Construction Checklist

- [ ] State set is defined and has business meaning.
- [ ] Initial and terminal states are clear.
- [ ] Commands and events are distinguished.
- [ ] Each transition has source, trigger, and target.
- [ ] Actor/event source is identified.
- [ ] Guards and preconditions are described.
- [ ] Side effects and domain events are listed.
- [ ] Important invalid transitions are identified.
- [ ] Invariants are written clearly.
- [ ] Version/concurrency policy is defined.
- [ ] Refunds, returns, and partial fulfillment are distinguished where needed.

## 53. Test Generation Checklist

- [ ] Each valid transition has a happy-path test.
- [ ] Critical guards have true/false cases.
- [ ] Guard boundaries are tested.
- [ ] Invalid transitions have tests.
- [ ] State coverage and transition coverage are reported separately.
- [ ] Important transition pairs/paths are tested.
- [ ] Duplicate and stale events are tested.
- [ ] Unauthorized actors are rejected.
- [ ] State, version, and side effects are verified.
- [ ] Concurrency tests control interleavings.
- [ ] Expected results come from an independent model.
- [ ] Requirements/transitions/tests have traceability.

## 54. Test Quality and Operations Checklist

- [ ] Fixtures explicitly declare initial state.
- [ ] Event IDs/operation IDs are stable in duplicate tests.
- [ ] Clocks are controlled for deadlines/retries.
- [ ] Database/outbox/broker are tested at appropriate layers.
- [ ] Tests do not depend on execution order.
- [ ] Cleanup does not delete out-of-test data.
- [ ] Failure reports include state trace and correlation ID.
- [ ] No secrets or personal data written to logs.
- [ ] Model changes trigger test and traceability updates.

## 55. Practice Exercise

An online store must support:
- Placing an order and awaiting payment.
- Payment may succeed, fail, or time out with unknown outcome.
- Buyer may cancel before fulfillment begins.
- Warehouse reserves stock when the order is submitted.
- Fulfillment packs and hands off to carrier.
- Carrier sends delivery event.
- Paid orders can request a refund before delivery.

Perform the following:

1. Define the state set, initial state, and terminal states.
2. Draw the state transition diagram.
3. Write a transition table including trigger, actor, guard, target, and side effects.
4. Identify at least eight invalid transitions.
5. Write invariants for payment, inventory, shipment, and refund.
6. Generate test cases for each valid transition.
7. Generate guard boundary tests and a decision table for CancelOrder.
8. Design duplicate tests for PaymentCaptured and RefundSucceeded.
9. Design a race test between PaymentCaptured and CancelOrder.
10. Build an independent reference model and generate bounded command sequences.
11. Calculate state/transition coverage and state the limitations of each metric.
12. Write a traceability matrix from requirements to transitions and tests.

**Self-assessment criteria:** The model has clear states/transitions; guards and invariants are consistent; tests cover valid and invalid transitions; data triggers exact conditions; oracle is independent; duplicates, stale events, and concurrency are addressed; side effects are verified; coverage and traceability are explainable.

Modeling the order lifecycle turns scattered rules into a testable state system. When each transition has clear triggers, guards, targets, side effects, and invariants, teams can generate tests systematically, prioritize high-risk paths, and maintain evidence as business workflows evolve.
