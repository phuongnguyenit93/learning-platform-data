# State Verification vs. Interaction Verification

> **Chapter: Test Doubles** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> When testing a component that depends on a repository, payment gateway, message queue, or notification service, testers must decide what to verify. **State verification** checks observable results or state after an action completes. **Interaction verification** checks how the component communicated with collaborators: whether a call happened, which arguments were passed, how many times, and in what order. The two approaches answer different questions. Choosing rightly helps tests protect meaningful behavior; choosing poorly can miss side effects or couple tests too tightly to implementation details.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain state verification and interaction verification when testing components with dependencies.
2. Distinguish an object's outcomes/state from calls made to collaborators.
3. Recognize how fakes, stubs, mocks, and spies support each verification approach.
4. Choose state verification when outcomes are what matter and interaction verification when communication/side effects are part of the contract.
5. Combine both approaches when a requirement demands both business outcomes and integration behavior.
6. Write tests verifying arguments, call counts, order, or non-invocation where appropriate.
7. Avoid overspecification, meaningless internal interaction checks, and implementation coupling.
8. Understand test double limitations and know when contract, integration, or system tests are needed.

## 2. Two Different Questions When Verifying a Test

A component typically takes inputs, applies rules, updates state, and communicates with collaborators. When running a test, two sets of questions can be asked:

**State verification**

- What is the return value?
- What state is the object in after the operation?
- Is the persisted data accurate?
- Do business invariants still hold?
- Does the caller observe the right result per contract?

**Interaction verification**

- Did the component call the required collaborator?
- With which arguments, identifiers, or payload?
- Was it called the right number of times?
- Was it called in the required order?
- When rejected, did it avoid calling a sensitive collaborator?

For example, when placing an order:

- State verification asks: was the order saved with the right total and status?
- Interaction verification asks: was the payment gateway called with the right amount and idempotency key?

A test checking order state can pass even if the payment gateway was never called. Conversely, a test confirming the gateway received the right arguments can pass even if the repository saved the wrong order state. When both aspects are requirements, evidence is needed for both.

### 2.1. State is not just database data

State can be:

- Return value from a function or API.
- Domain object state after an action.
- Records in a repository or database.
- State of a workflow.
- Event contents or published outcomes.
- System invariants after a sequence of operations.

What matters is that the state is observable through an appropriate interface and compared against an oracle.

### 2.2. Interaction is not just a function call

An interaction can be:

- Calling an interface or service.
- Sending a message/event.
- Recording an audit event.
- Calling a payment gateway or email service.
- Reading data from a collaborator.
- Executing a retry or compensation request.

Not every internal call needs verification. Only verify interactions meaningful to requirements, contracts, or risks.

## 3. Test Doubles and Their Roles

A **test double** is an object replacing a real dependency in a test. It enables controlling inputs, simulating responses, and observing interactions.

| Type | Common Role | How It Supports Verification |
| --- | --- | --- |
| **Dummy** | Passed in to satisfy signature but unused | Usually requires neither state nor interaction verification |
| **Stub** | Returns predefined data/responses | Supports testing state/outcomes under controlled inputs |
| **Fake** | Has a simple working implementation | Allows checking state via the fake's real behavior |
| **Mock** | Sets interaction expectations and fails if unmet | Supports interaction verification |
| **Spy** | Records actual calls for later test inspection | Supports interaction verification without necessarily pre-declaring expectations |

Naming across libraries and teams may differ. One object can both provide simulated responses and record calls. Describe its role in the test rather than relying solely on class names.

### 3.1. Stub fits when component inputs need control

For example, testing Order Service when inventory reports in-stock or out-of-stock. An Inventory Gateway stub returns predefined results so the test focuses on Order Service's decisions.

The test can verify:

- With an in-stock response, what is the business outcome?
- With an out-of-stock response, is the order rejected?
- With a timeout, does the component transition to an appropriate state?

If you only need to know how the component reacts to a result, checking every internal call is unnecessary.

### 3.2. Fake fits when post-action state needs observation

A fake repository can store objects in memory, supporting simple save/read operations. The test checks the order after the service executes.

A fake is not a real database. It helps check rules at the component scope, yet does not prove production database transactions, indexes, constraints, locking, or queries.

### 3.3. Mock fits when interaction is behavior needing protection

For example, when a valid order is sent for payment, the service must call the gateway with the exact amount, currency, and idempotency key. If the gateway is not called, the buyer cannot pay even though the order was created.

A mock can verify:

- Gateway was called once per logical request.
- Arguments match the contract.
- Gateway was not called when the order was invalid.

A mock does not prove the real gateway received or processed the request. To verify contracts and integration, tests at the appropriate level are required.

## 4. State Verification

State verification focuses on results after execution. Tests typically prepare dependencies, invoke an action, and read the resulting state/outcome through an observable interface.

### 4.1. Workflow

1. Set up initial state and data.
2. Supply necessary dependency responses using stubs/fakes if appropriate.
3. Invoke the action under test.
4. Read the return value or post-action state.
5. Compare against expected results based on an oracle.
6. Verify relevant invariants/postconditions.

### 4.2. Example: checking order state with a fake repository

Suppose requirements state an order is created with status PENDING_PAYMENT and total computed from line items.

```python
from dataclasses import dataclass


@dataclass
class Order:
    order_id: str
    total: int
    status: str


class FakeOrderRepository:
    def __init__(self):
        self.orders = {}

    def save(self, order):
        self.orders[order.order_id] = order

    def get(self, order_id):
        return self.orders.get(order_id)


class CheckoutService:
    def __init__(self, repository):
        self.repository = repository

    def create_order(self, order_id, unit_price, quantity):
        order = Order(
            order_id=order_id,
            total=unit_price * quantity,
            status="PENDING_PAYMENT",
        )
        self.repository.save(order)
        return order


def test_create_order_persists_expected_state():
    repository = FakeOrderRepository()
    service = CheckoutService(repository)

    result = service.create_order("ORD-100", 100_000, 2)

    saved = repository.get("ORD-100")
    assert result.total == 200_000
    assert saved.total == 200_000
    assert saved.status == "PENDING_PAYMENT"
```

This test verifies:

- The return value has the right total.
- The fake repository holds an order with the right status.
- The order-saving postcondition is satisfied within the fake's scope.

The test does not prove the real database saves properly, transactions work, or the payment gateway was called. This limitation must be noted when aggregating evidence.

### 4.3. When is state verification suitable?

- Domain rules produce deterministic outcomes.
- Post-action state is what callers care about.
- Postconditions can be observed without depending on internal details.
- Wanting to test a sequence of operations and final invariants.
- Wanting tests that survive implementation changes while contracts stay stable.

Examples:

- After applying a discount code, the order total matches policy.
- After canceling an order, status is CANCELLED and reservations are released per rules.
- After updating a profile, reading it back returns the new value.
- After rejecting login, no valid session is created.

### 4.4. Limitations of state verification

Observing only the final state can miss how the component reached that state. For example, an order ends in PAID state yet the system sent two charge commands. If requirements forbid duplicate charges, checking order state alone is insufficient.

A fake may fail to simulate database errors, transactions, concurrency, or eventual consistency. When risks lie in those properties, integration/system tests are needed.

## 5. Interaction Verification

Interaction verification checks how a component communicates with collaborators. Tests can use mocks or spies to record and verify calls.

### 5.1. Commonly verified interaction properties

- **Whether called:** did a mandatory action happen?
- **Arguments:** were the right amount, ID, currency, role, or payload sent?
- **Count:** called once, never called, or retried within limits?
- **Order:** authenticated before writing data, or outbox written before publishing message?
- **Conditions:** when invalid/unauthorized, was calling a collaborator avoided?
- **Interaction outcome:** if a collaborator returns an error/timeout, how does the component respond?

### 5.2. Example: verifying proper payment gateway invocation

Suppose requirements state that when creating a valid order, the service sends an authorize request with total amount, currency, and idempotency key.

```python
from unittest.mock import Mock


class PaymentGateway:
    def authorize(self, amount, currency, idempotency_key):
        raise NotImplementedError


class PaymentService:
    def __init__(self, gateway):
        self.gateway = gateway

    def authorize_order(self, order_id, amount):
        return self.gateway.authorize(
            amount=amount,
            currency="VND",
            idempotency_key=order_id,
        )


def test_authorize_order_calls_gateway_with_contract_values():
    gateway = Mock(spec=PaymentGateway)
    gateway.authorize.return_value = {"status": "PENDING"}
    service = PaymentService(gateway)

    result = service.authorize_order("ORD-100", 200_000)

    assert result == {"status": "PENDING"}
    gateway.authorize.assert_called_once_with(
        amount=200_000,
        currency="VND",
        idempotency_key="ORD-100",
    )
```

The test verifies the service sent the right information to the collaborator per contract. It does not prove:

- The real gateway received the request.
- The gateway processed payment successfully.
- Networking/TLS/authentication work.
- The transaction was recorded in the external system.

Those points require evidence from contract/integration tests or a controlled sandbox environment.

### 5.3. Example: verifying the gateway is not called on invalid data

```python
from unittest.mock import Mock
import pytest


class Checkout:
    def __init__(self, gateway):
        self.gateway = gateway

    def pay(self, amount):
        if amount <= 0:
            raise ValueError("Amount must be positive")
        return self.gateway.authorize(
            amount=amount,
            currency="VND",
            idempotency_key="checkout-1",
        )


def test_invalid_amount_does_not_call_gateway():
    gateway = Mock()
    checkout = Checkout(gateway)

    with pytest.raises(ValueError):
        checkout.pay(0)

    gateway.authorize.assert_not_called()
```

Here, not calling the gateway is a critical part of the requirement: invalid requests must not trigger payment effects. Checking only ValueError without verifying the collaborator could allow the component to call the gateway first and only raise the error afterward.

### 5.4. When is interaction verification suitable?

- An external call is a business effect that must occur.
- A sensitive collaborator must not be called under specific conditions.
- Arguments, identifiers, or payloads must match the contract.
- Retries, idempotency, or communication order carry meaning.
- Final outcomes cannot reveal whether a side effect occurred.
- Wanting to verify the component coordinates properly with collaborators at its boundary.

Examples:

- Sending a confirmation email after the transaction reaches the right state.
- Not sending a charge command when an order is invalid.
- Emitting an event with the right order ID and schema version.
- Calling an audit logger for sensitive operations.
- Sending requests with an idempotency key to curb duplicate effects.

## 6. Direct Comparison of the Two Verification Approaches

| Aspect | State Verification | Interaction Verification |
| --- | --- | --- |
| Focus | Outcomes and state after an action | Communication with collaborators |
| Core question | What state does the system end in? | What did the component call, when, and with what data? |
| Common tools | Fakes, stubs, repositories, return values | Mocks, spies, call recorders |
| Evidence | Values, object state, records, invariants | Call counts, arguments, order, absence of calls |
| Strengths | Tied to observable behavior, usually less implementation-coupled | Detects missing/wrong side effects or communication |
| Risks | Can miss intermediate effects or duplicate calls | Easy to overspecify and couple tests tightly to implementation |
| Best fit | Domain rules and postconditions | Interaction contracts and side effects |

The two approaches are not mutually exclusive. A single test can verify final state and a mandatory interaction, though only when both are meaningful parts of the requirement and the test remains easy to understand.

## 7. Choosing Verification Style by the Nature of the Requirement

Start from the claim that needs proof:

| Claim to Prove | Preferred Approach | Optional Complement |
| --- | --- | --- |
| Summation function returns exact result | State/output | Property-based or boundary tests |
| Order is saved with right status | State | Integration test with real DB |
| Gateway receives right amount and idempotency key | Interaction | Contract/integration test |
| Unauthorized users cannot view data | State/security outcome | Interaction/audit if required |
| No email sent when order is rejected | Interaction | State: no notification record |
| Duplicate callback creates no duplicate logical charge | State/invariant | Interaction: retry or event per contract |
| Message written to outbox in same transaction | State and persistence | Integration test verifying transaction |
| Operation emits right event schema | Interaction/payload | Contract test with consumer |

### 7.1. When outcomes suffice to prove behavior

If a requirement only states "the function returns the accurate total," state/output verification is usually sufficient. Checking that the function called helper A then helper B adds no value if internal coordination can change while outputs stay accurate.

### 7.2. When interaction itself is the contract

If a requirement states "when an order is confirmed, the system must emit an OrderConfirmed event," checking order status alone is not enough. You must verify the event is produced with the right payload and identifier at the appropriate boundary.

### 7.3. When both are needed

If a requirement states "after reserving inventory successfully, the order transitions to CONFIRMED and emits an event," there are at least two claims:

- State: order is saved in CONFIRMED state after inventory reservation succeeds.
- Interaction: event is emitted accurately per contract.

If inventory reservation fails:

- State: order is not confirmed.
- Interaction: OrderConfirmed event is not emitted.

Both can be checked in one test if setup is clear and the test is not overloaded with responsibilities; they can also be split into separate tests to make failures easier to diagnose.

## 8. End-to-End Example: Checkout and Payment

Suppose a Checkout Service receives an order request, checks inventory, saves the order in awaiting-payment state, and calls Payment Gateway.

Illustrative requirements:

1. Valid orders are saved in PENDING_PAYMENT state.
2. Payment Gateway is called with the right amount and currency.
3. If inventory is insufficient, the order is not confirmed and the gateway is not called.
4. One logical request carries a stable idempotency key.

### 8.1. State verification for a valid order

A fake repository helps observe persisted state:

```python
class FakeOrderRepository:
    def __init__(self):
        self.items = {}

    def save(self, order):
        self.items[order.order_id] = order

    def get(self, order_id):
        return self.items.get(order_id)


def test_valid_checkout_saves_pending_order(
    checkout_service, fake_order_repository
):
    result = checkout_service.create(
        order_id="ORD-200",
        unit_price=75_000,
        quantity=2,
    )

    saved = fake_order_repository.get("ORD-200")
    assert result.order_id == "ORD-200"
    assert saved.total == 150_000
    assert saved.status == "PENDING_PAYMENT"
```

The checkout_service fixture in the example is assumed to be configured with the fake repository. This test verifies order state within the component scope.

### 8.2. Interaction verification for payment gateway

```python
from unittest.mock import Mock


def test_valid_checkout_requests_payment(
    checkout_service, payment_gateway
):
    payment_gateway.authorize = Mock(return_value={"status": "PENDING"})

    checkout_service.create(
        order_id="ORD-200",
        unit_price=75_000,
        quantity=2,
    )

    payment_gateway.authorize.assert_called_once_with(
        amount=150_000,
        currency="VND",
        idempotency_key="ORD-200",
    )
```

This test verifies communication with the gateway. It does not replace order-state tests or sandbox integration tests.

### 8.3. Interaction verification when inventory is insufficient

```python
from unittest.mock import Mock
import pytest


def test_insufficient_stock_does_not_request_payment(
    checkout_service, inventory_gateway, payment_gateway
):
    inventory_gateway.reserve = Mock(return_value=False)
    payment_gateway.authorize = Mock()

    with pytest.raises(ValueError, match="Insufficient stock"):
        checkout_service.create(
            order_id="ORD-201",
            unit_price=75_000,
            quantity=2,
        )

    payment_gateway.authorize.assert_not_called()
```

If requirements also specify no CONFIRMED order exists or no partial reservation is created, check state additionally. Not calling the payment gateway is interaction evidence; it does not prove the repository did not save a bad order.

## 9. Verifying Call Counts, Arguments, and Order

Interaction verification can check multiple properties. Use only the properties mandated by the contract or risk.

### 9.1. Call counts

Examples:

- One logical order creation sends one authorize request.
- An invalid request does not call the gateway.
- Retries are bounded per policy.

Do not assume by default that "every function may be called only once." A collaborator may validly be called multiple times to read data or retry. Call counts must originate from requirements.

### 9.2. Arguments

Verify meaningful values:

- order ID or correlation ID.
- amount and currency.
- idempotency key.
- tenant/customer ID.
- event type and schema version.
- status or metadata mandated by the contract.

Avoid checking an entire internal object when only a few fields belong to the contract. Overly strict assertions break tests when adding an unrelated field that does not affect behavior.

### 9.3. Interaction order

Order only matters when it changes correctness:

- Authenticate permissions before reading sensitive data.
- Reserve inventory successfully before confirming the order.
- Write outbox in the same transaction as state changes.
- Verify callback signatures before updating payment status.

If two independent calls can occur in either order and still produce a valid result, do not assert a specific order. Doing so binds tests to an uncommitted execution schedule.

### 9.4. Verifying absence of interaction

Not calling a collaborator can also be critical behavior:

- Do not call payment gateway when validation fails.
- Do not send email when a transaction is declined.
- Do not emit success events when a transaction rolls back.
- Do not access another tenant's data.

Tests must verify the right boundary. For instance, confirming a mock gateway was not called does not prove another code path didn't call the real gateway; integration/security tests may also be needed.

## 10. Avoiding Overspecification and Implementation-Coupled Tests

**Overspecification** occurs when a test imposes more interaction details than the requirement needs to protect. Tests can fail after a valid refactor even when external behavior stays unchanged.

### 10.1. Example of checking unnecessary internal details

A test of PricingService requires:

1. Calling helper load tax rate once.
2. Calling helper normalize address before helper calculate tax.
3. Calling logger once with an internal string.
4. Calling repository in a fixed order.

If the contract only requires accurate totals and taxes, those expectations may be unnecessary. A developer could change algorithms or add caching with identical outcomes, yet the test produces a false failure.

### 10.2. Principles for reducing overspecification

- Verify observable behavior or contracts at boundaries.
- Assert only interactions with business, security, or operational meaning.
- Do not check private helper calls merely because you can mock them.
- Do not lock ordering if ordering is not required.
- Do not assert the full payload if the contract only specifies a subset.
- Prefer fake/state verification when outcomes suffice as proof.
- Split tests when one test ends up verifying too many unrelated interactions.

### 10.3. Mocks are not inherently better than fakes

Mocks are great for checking communication, yet many mocks can make tests mirror class structure rather than behavior. Simple fakes sometimes produce clearer tests because tests observe outcomes through a real-dependency-like API.

Choose test doubles by goal:

- Stub: control input responses.
- Fake: observe state with a simple implementation.
- Mock: verify meaningful interactions.
- Spy: record interactions to inspect afterward.

## 11. Spies and Recording Interactions Without Premature Enforcement

A spy records actual calls so assertions run after the action. It is useful when you want to verify specific interactions without declaring all expectations upfront.

Example:

```python
class RecordingNotifier:
    def __init__(self):
        self.sent = []

    def send(self, recipient, template, data):
        self.sent.append({
            "recipient": recipient,
            "template": template,
            "data": data,
        })


def test_paid_order_records_confirmation_notification(
    order_service, recording_notifier
):
    order_service.mark_paid("ORD-300")

    assert len(recording_notifier.sent) == 1
    message = recording_notifier.sent[0]
    assert message["recipient"] == "buyer@example.test"
    assert message["template"] == "payment-confirmed"
```

RecordingNotifier is a test double acting as a spy/recorder. The test verifies one notification was recorded with the right recipient and template. It does not prove a real email was sent or reached an inbox. That requires integration tests or provider/sandbox verification.

## 12. Combining State and Interaction in One Test

Combining makes sense when both aspects belong to the same requirement and a single test expresses them cleanly:

- State verifies business outcomes.
- Interaction verifies required or forbidden side effects.

For example, when an order is rejected due to out-of-stock inventory:

1. State: order is not in CONFIRMED state.
2. State: no valid reservation was created.
3. Interaction: payment gateway was not called.
4. Interaction: OrderConfirmed event was not emitted.

However, if one test checks too many details, split them:

- Domain/service tests for state.
- Orchestration tests for collaborator interactions.
- Integration tests for transaction/outbox/gateway contracts.

A failing test should pinpoint which claim failed, avoiding one failure dragging down unrelated assertions.

## 13. Asynchronous Interactions, Retries, and Idempotency

Systems using queues, events, or callbacks must distinguish calls initiated from final effects actually realized.

### 13.1. Sending a message does not mean a consumer processed it

A mock queue verifies the producer called publish with the right payload. It does not prove:

- The broker received and persisted the message.
- The consumer received the message.
- The consumer processed it successfully.
- The message was not processed twice.
- The final domain state is accurate.

To verify deeper, run integration tests with an appropriate broker, consumer tests, or system tests.

### 13.2. Retry does not always mean called once

A request may be resent after a timeout. The system may communicate multiple times while still guaranteeing one logical business effect under the idempotency policy.

Therefore, distinguish:

- How many times the client called the service.
- How many times the service called the collaborator.
- How many messages the broker received.
- How many times the consumer processed them.
- How many final business effects occurred.

Do not use a call-count-of-one assertion to conclude "duplicate charges are impossible" when the risk sits in the gateway or database. Verify idempotency keys and transaction state via integration/system tests.

### 13.3. Eventual consistency

If state updates asynchronously, state verification must wait within defined conditions and time limits. Do not read immediately and declare failure if the system permits latency within its SLA. Nor should you wait forever or use arbitrary fixed sleeps.

## 14. Choosing Test Levels and Test Doubles

Test doubles do not replace every testing level. Each level supplies a different kind of evidence:

| Level | Double Usage | Primary Evidence | Limitations |
| --- | --- | --- | --- |
| Unit | Stub/fake/mock collaborators to isolate logic | Rules, outputs, state, and local interactions | Does not prove real integration |
| Component integration | Some real dependencies, some controlled sandboxes/fakes | Contracts and coordination within component scope | Must state which dependencies are replaced |
| System integration | Sandbox/provider or test endpoints | Cross-system boundary communication | Sandbox may differ from production |
| System | Integrated system; may use simulators for unsafe dependencies | End-to-end flows and postconditions | Does not prove all production variants |
| Acceptance | Environment and data representing user tasks | Fitness for needs and acceptance criteria | Does not replace internal technical verification |

If a unit test using a mock Payment Gateway passes, you can only conclude the component sent the right call matching mock expectations. You must not report "verified payment with provider."

## 15. Designing Maintainable Tests

### 15.1. Start from the claim

Write out the claim needing proof before picking a mock:

- "Total after discount is calculated properly."
- "Gateway receives exact amount and currency."
- "Order is not confirmed when reservation fails."
- "A duplicate callback does not create an extra logical transaction."

Then choose state, interaction, or both.

### 15.2. Name tests after behavior

Test names should describe conditions and outcomes:

- test_creates_pending_order_for_valid_checkout
- test_requests_payment_with_order_amount
- test_does_not_request_payment_when_stock_is_insufficient
- test_duplicate_callback_does_not_create_second_payment

These names are examples; project conventions may differ.

### 15.3. Keep arrange-act-assert clear

- **Arrange:** set up data, initial state, and test doubles.
- **Act:** invoke one primary action.
- **Assert:** verify state and/or interactions tied to the claim.

If a test needs multiple unrelated actions, consider splitting so each test has one clear purpose.

### 15.4. Use test doubles with small contracts

Small interfaces keep test doubles understandable and cut unnecessary expectations. Avoid mocking a large object with dozens of methods when the test only needs one behavior.

### 15.5. Do not let mocks replace the oracle

A mock can be configured to return "success," yet that is not proof that business logic is right. Expected results must come from requirements, contracts, or approved rules; the mock only creates the conditions for testing the component.

## 16. Common Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Checking only state when a side effect is required | Misses failure to send event/payment/notification | Add interaction assertion at appropriate boundary |
| Checking only that mock was called | Unknown whether final business state is right | Verify state/postconditions |
| Mocking every collaborator | Couples tests to implementation and misses integration bugs | Use fakes or real dependencies where appropriate |
| Asserting every private helper call | Valid refactors break tests | Check only meaningful contracts/interactions |
| Asserting unspecified ordering | Creates brittle tests | Only verify order when required |
| Believing call count of one proves exactly-once | Ignores retries, brokers, and external effects | Verify idempotency and state at integration level |
| Using fake repository to claim DB transactions work | Overinterprets scope | Add integration tests with proper DB |
| Mock returns overly idealized responses | Misses timeouts, errors, pending, and duplicate callbacks | Design responses across contract states |
| Combining too many unrelated assertions | Hard to tell which claim failed | Split tests by behavior |
| Checking interactions not in requirements | Blocks valid implementation changes | Revisit oracle and test objective |

## 17. Applied Exercises and Reference Solutions

### Exercise 1 — Choosing state or interaction

Requirement: after updating a profile successfully, the API returns the new name when read back.

**Question:** Which verification approach should be preferred?

**Suggested answer:** State verification: read back the profile and verify the new name. Add an integration test with real persistence if appropriate. No need to verify how many times an internal helper ran if requirements do not specify it.

### Exercise 2 — Mandatory side effect

Requirement: when an order is confirmed, the system must emit an OrderConfirmed event.

**Question:** Is checking only that the order has status CONFIRMED enough?

**Suggested answer:** Not yet. Interaction verification or checking an outbox/event store is needed to verify the event was produced with the right schema and order ID. If transactional guarantees are required, an integration test verifying state and outbox consistency is needed.

### Exercise 3 — Not calling collaborator

Requirement: an amount of 0 must not be sent to the payment gateway.

**Question:** What needs verification?

**Suggested answer:** Verify validation/result per oracle and verify the gateway is not called. If the system has a free-order policy, clarify whether that flow skips payment or uses a different confirmation method.

### Exercise 4 — Overspecification

A test checks that a service calls logger, mapper, validator, and repository in a fixed order, even though requirements only mandate returning the updated profile.

**Question:** What risks does the test carry?

**Suggested answer:** The test constrains implementation and can fail after a valid refactor. Prefer state verification on the returned/saved profile; keep interaction assertions only if order or calls are part of the contract.

### Exercise 5 — Retries and idempotency

A client sends a payment request, times out, and retries with the same idempotency key. The mock gateway is called twice.

**Question:** Can we conclude the product charged twice?

**Suggested answer:** No. Two calls do not by themselves prove two financial effects. Verify the idempotency contract, gateway responses, and final transaction status; integration tests with a sandbox or simulator are appropriate.

### Exercise 6 — Fake repository

A test uses a fake repository and verifies the order was saved accurately.

**Question:** Can we conclude the production database will save properly?

**Suggested answer:** No. The test proves logic interacts properly with the fake and state inside the fake. Integration tests with the appropriate database/driver/schema are needed to check queries, transactions, constraints, and migrations.

### Exercise 7 — Combining both approaches

Requirement: if inventory reservation succeeds, the order is confirmed and an event is emitted; if reservation fails, the order is not confirmed and no success event is emitted.

**Question:** State the state and interaction assertions for both branches.

**Suggested answer:**

- Success: order state CONFIRMED; interaction OrderConfirmed event emitted with exact order ID.
- Failure: state not CONFIRMED and reservation per policy absent; interaction OrderConfirmed event not emitted.
- Add integration tests if verifying transaction/outbox or real dependencies.

### Exercise 8 — Choosing a test double

A test needs to supply a simulated timeout response from Inventory Gateway to check how Checkout Service handles it.

**Question:** Which type of double should be used?

**Suggested answer:** A stub or mock configured to return/raise a timeout. If only checking Checkout Service's state and result, a stub is enough. If verifying retries or non-invocation of another collaborator, use a mock/spy for the relevant interaction.

## 18. Verification Selection Checklist

### Before writing tests

- [ ] Claim or behavior to prove is clear.
- [ ] Oracle and expected results come from a trustworthy source.
- [ ] Observable state/postconditions are identified.
- [ ] Required or forbidden side effects/interactions are identified.
- [ ] Test double chosen by objective, not habit.

### When using state verification

- [ ] State is read through an appropriate interface.
- [ ] Assertions verify meaningful outcomes and invariants.
- [ ] Fakes/stubs are not interpreted as evidence for real dependencies.
- [ ] Side effects invisible from final state have been considered.

### When using interaction verification

- [ ] Verified calls belong to contracts or risks needing protection.
- [ ] Arguments, counts, and order are asserted only with justification.
- [ ] Unnecessary private/helper detail checks are avoided.
- [ ] Mocks/spies are not treated as proof that the real provider processed requests.

### When combining

- [ ] State and interaction represent clear claims.
- [ ] Tests do not carry too many responsibilities.
- [ ] Failures pinpoint which assertion/claim failed.
- [ ] Complementary integration/system levels are identified when needed.

---

## Remember

**State verification** checks observable results or state after an action; **interaction verification** checks how a component communicates with collaborators. State fits when business outcomes are what must be proven; interaction fits when calls, arguments, counts, order, or non-invocation are part of the contract. Fakes and stubs typically help set conditions and observe state; mocks and spies help record interactions. Both can be combined when requirements demand both postconditions and side effects. Avoid over-mocking, never assert uncommitted implementation details, and never interpret test doubles beyond their scope. **Choose verification approaches from the claims and risks to protect, not simply because a framework offers a convenient mock function.**
