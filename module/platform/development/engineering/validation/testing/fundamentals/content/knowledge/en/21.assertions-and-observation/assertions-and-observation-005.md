# Verifying State, Side Effects, and Meaningful Interactions

> **Chapter: Assertions and Observation** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A trustworthy test must demonstrate what changed, what had to remain intact, and which interactions needed to occur to fulfill the requirement. Checking only return values can miss data not saved, events not emitted, or payments charged twice. Conversely, checking every internal call can make tests brittle and coupled to the implementation. This lesson guides you on choosing observation points, writing assertions for **state**, **side effects**, and **meaningful interactions**, and determining required evidence at each test level.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish return values, states, side effects, and interactions with collaborators.
2. Identify claims to prove and choose appropriate observation points.
3. Write assertions verifying initial state, final state, invariants, and postconditions.
4. Identify meaningful side effects such as writing data, emitting events, sending notifications, recording audits, or executing transactions.
5. Verify contracted interactions: arguments, call counts, ordering, and non-invocation conditions.
6. Distinguish meaningful interactions from internal calls that need not be asserted.
7. Test synchronous side effects, asynchronous side effects, retries, and idempotency.
8. Combine multiple observation points without creating redundant assertions or coupling to implementation.
9. Document evidence and limitations of test doubles, mocks, logs, databases, and observability systems.

## 2. Four Concepts to Distinguish

When an action executes, a test can observe multiple dimensions:

| Concept | Question | Example |
| --- | --- | --- |
| **Return value / response** | What did the call return? | API returns HTTP 201 and order ID |
| **State** | What is the system's state after the action? | Order is saved in `PENDING_PAYMENT` state |
| **Side effect** | What effects beyond the return value did the action produce? | DB write, event emitted, email sent, audit record created |
| **Interaction** | How did the component communicate with collaborators? | Called Payment Gateway with amount and idempotency key |

These concepts relate to one another without being interchangeable:

- A success response does not prove data was saved.
- Properly saved data does not prove a required event was emitted.
- A mock recording a call does not prove the external system processed that call.
- Not observing a side effect at one observation point does not prove it did not occur elsewhere.

### 2.1. Simple Example

When a buyer confirms an order, the system must:

1. Return a valid order ID.
2. Save the order with the right total and status.
3. Reserve item quantities per rules.
4. Emit an `OrderCreated` event.
5. Send a payment authorization request for the right amount.
6. Record an audit entry for order confirmation if policy requires.

A single assertion like `status_code == 201` verifies only the response. It is insufficient to prove the remaining claims.

## 3. Start from Claims and Oracles

Before writing assertions, explicitly state what needs to be proven:

- **Claim:** a concrete statement about behavior or state.
- **Oracle:** the basis for determining whether the claim holds.
- **Observation point:** where evidence can be observed.
- **Assertion:** the condition checked against that evidence.

Example:

| Component | Content |
| --- | --- |
| Claim | Valid order is saved in `PENDING_PAYMENT` status |
| Oracle | Requirement `ORD-STATE-01` and approved state transitions |
| Observation point | Order repository or read API for the order |
| Assertion | Record exists, `total` is right, `status` is `PENDING_PAYMENT` |

Another claim:

| Component | Content |
| --- | --- |
| Claim | When an order is invalid, Payment Gateway is not called |
| Oracle | Validation rules and payment contract |
| Observation point | Mock/spy at gateway boundary or sandbox audit |
| Assertion | Gateway received no authorize request |

If requirements or oracles are unclear, clarify them before concluding pass/fail. Never turn a test author's assumption into a product rule.

## 4. Choosing Appropriate Observation Points

An observation point is where the test gathers data to evaluate a claim. Options include:

| Observation Point | What It Can Prove | Limitations to Note |
| --- | --- | --- |
| Function return value | Output for input within function scope | Does not prove side effects if unobserved |
| API response | Response contract, returned data | May not yet reflect committed state |
| Repository/database | Saved state and data relationships | Direct DB access can couple tests to schema; requires right transaction/read model |
| Fake/in-memory store | Logic using interfaces within component scope | Does not prove real DB/driver/transactions |
| Mock/spy/call recorder | Calls sent to collaborators in test | Does not prove real collaborator received or processed them |
| Event/outbox/broker | Event recorded or broker received message at observation point | Does not automatically prove consumer succeeded |
| Log/trace/metric | Trails, states, and diagnostics per instrumentation | Logs can be sampled, delayed, or not the source of truth for state |
| UI/task observation | What users see and can complete | Does not replace backend/data verification when the claim requires it |

### 4.1. Choose the Observation Point Closest to the Claim

If the claim concerns pricing rules, the output of a domain service or persisted value may be suitable. If the claim concerns a message being received by a broker, observe at the broker/outbox per contract. If the claim concerns users understanding a notice, observe the UI or evaluate task completion.

Do not pick an observation point merely because it is convenient. Ask:

- Does this point truly prove the claim?
- Could it report success even if the target behavior never happened?
- Is there a more independent or closer-to-boundary source of evidence?
- Is the test accidentally coupling to unguaranteed implementation details?

### 4.2. Avoid Over-Extrapolating Scope

For example, a Payment Gateway mock records that `authorize()` was called once. The valid conclusion is that the component sent the expected call to the mock. You cannot conclude a real transaction was authorized.

Similarly, an event appearing in an outbox proves the event was written via that mechanism; it does not guarantee a consumer processed it, sent an email, or updated downstream systems.

## 5. Assertions for State

**State assertions** verify outcomes or states after an action. State may reside in objects, repositories, databases, APIs, or domain models.

### 5.1. Verifying Final State

Example: after creating a valid order, the order must exist with the right total amount and `PENDING_PAYMENT` status.

```python
def test_create_order_saves_expected_state(
    checkout_service, order_repository
):
    result = checkout_service.create_order(
        order_id="ORD-101",
        unit_price=120_000,
        quantity=2,
    )

    saved = order_repository.get("ORD-101")

    assert result.order_id == "ORD-101"
    assert saved is not None
    assert saved.total_amount == 240_000
    assert saved.status == "PENDING_PAYMENT"
```

This is an illustrative example. The repository may be a fake in unit/component tests or a real database in integration tests. Record the dependency type so evidence is not over-interpreted.

### 5.2. Verifying Invariants

An invariant is a condition that must always hold within a defined scope:

- Reserved quantity does not exceed sellable stock.
- Total refunded amount does not exceed collected amount per policy.
- One idempotency key does not create multiple logical business effects.
- Unauthorized users cannot read another tenant's data.
- An order is never in `PAID` status without valid payment confirmation.

Example:

```python
def test_reservation_never_exceeds_available_stock(
    inventory_service, inventory_repository
):
    inventory_service.reserve("P-10", quantity=3)
    inventory_service.reserve("P-10", quantity=2)

    available = inventory_repository.available("P-10")
    reserved = inventory_repository.reserved("P-10")

    assert available >= 0
    assert reserved <= 5
```

Numbers and rules in this example are hypothetical. In real systems, clearly define `available`, `reserved`, `sold`, `returned`, and reservation states so invariants are unambiguous.

### 5.3. Verifying Unchanged State

Sometimes the crucial claim is that an action must not alter state:

- An invalid request does not create an order.
- An unauthorized user does not modify a profile.
- A callback with a bad signature does not change payment status.
- A rolled-back transaction leaves no half-written business records.

Example:

```python
def test_invalid_request_does_not_create_order(
    checkout_service, order_repository
):
    before = order_repository.count()

    result = checkout_service.try_create_order(
        order_id="ORD-INVALID",
        quantity=0,
    )

    assert result.is_error
    assert order_repository.count() == before
    assert order_repository.get("ORD-INVALID") is None
```

Checking record count before/after alone can fail under parallel tests or background activity. In those cases, use isolated IDs and observe the specific record rather than comparing global totals.

### 5.4. Verifying State Transitions

When an entity has a lifecycle, verify initial state, action, transition condition, and final state:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: valid confirmation
    PENDING_PAYMENT --> PAID: payment confirmed
    PENDING_PAYMENT --> CANCELLED: valid cancellation
    PAID --> FULFILLING: start fulfillment
    FULFILLING --> SHIPPED: hand off to carrier
```

Example claim: an order transitions to `PAID` only after a valid payment confirmation. Tests should observe:

- Before action: order is `PENDING_PAYMENT`.
- Action: valid signed callback arrives.
- After action: order is `PAID` with a corresponding payment transaction.
- Negative case: invalidly signed callback does not change state.

## 6. Assertions for Side Effects

A **side effect** is an impact produced by an action outside its direct return value. It can be a critical part of business behavior.

### 6.1. Categories of Side Effects

| Category | Example | Usable Observation Points |
| --- | --- | --- |
| Persistence | Create/update/delete records | Repository, DB, read API |
| Event/message | Emit `OrderCreated` or send queue message | Outbox, broker, consumer test |
| Notification | Email, SMS, push | Notification record, provider sandbox, test inbox |
| External transaction | Authorize/capture/refund | Gateway mock, sandbox, transaction reference |
| Audit | Record who performed what action | Audit store/log per contract |
| File/object | Generate report, upload document | Storage fake, object metadata, file content |
| Cache/index | Invalidate cache, update search index | Cache spy, index query, integration test |
| Scheduling | Create job or reminder | Job store, scheduler adapter |

### 6.2. Verifying Required Side Effects

For example, when an order is confirmed, the system must record an `OrderCreated` event with the right order ID:

```python
def test_confirm_order_records_order_created_event(
    order_service, event_store
):
    order_service.confirm("ORD-102")

    events = event_store.events_for("ORD-102")

    assert len(events) == 1
    assert events[0].event_type == "OrderCreated"
    assert events[0].order_id == "ORD-102"
```

This test verifies the event is recorded in the provided event store. If `event_store` is a fake, it does not prove a real broker received the message. Add integration tests when risk lies in the broker, serialization, or consumer.

### 6.3. Verifying Prohibited Side Effects

For example, when validation fails:

- Do not create an order.
- Do not reserve inventory.
- Do not call the gateway.
- Do not emit `OrderConfirmed`.
- Do not send a success notification.

Verify each claim at an appropriate observation point. Avoid asserting "no event" on a fake while another code path might still publish to a real broker.

### 6.4. Side Effects as Part of a Transaction

A common defect is saving an order while failing to emit its event, or emitting an event even when the order-saving transaction rolls back. When requirements demand consistency between the two, verify the transaction/outbox mechanism:

- The order and outbox record commit together.
- If the transaction rolls back, neither is considered committed.
- The publisher delivers events from the outbox under retry rules.
- Consumers handle duplicate messages safely under idempotency policies.

Unit tests with mocks can check publisher-calling logic; integration tests are needed to verify real transactions and persistence.

## 7. Assertions for Meaningful Interactions

A **meaningful interaction** is communication with a collaborator that matters to required behavior, contracts, security, or operational risk.

### 7.1. Interaction Properties to Check

- **Presence:** is the required collaborator called?
- **Absence:** under what conditions must it not be called?
- **Arguments:** are payload, ID, amount, currency, role, or keys accurate?
- **Count:** called once, not called, or retried within what bounds?
- **Order:** is any ordering mandated by the contract?
- **Outcome handling:** when the collaborator returns success, pending, timeout, or error, how does state behave?

### 7.2. Example: Calling a Gateway with Contracted Data

```python
from unittest.mock import Mock


class PaymentGateway:
    def authorize(self, amount, currency, idempotency_key):
        raise NotImplementedError


def test_checkout_requests_authorization_with_contract_values(
    checkout_service
):
    gateway = Mock(spec=PaymentGateway)
    gateway.authorize.return_value = {"status": "PENDING"}
    checkout_service.payment_gateway = gateway

    checkout_service.request_payment(
        order_id="ORD-103",
        amount=240_000,
    )

    gateway.authorize.assert_called_once_with(
        amount=240_000,
        currency="VND",
        idempotency_key="ORD-103",
    )
```

The test proves `checkout_service` sent the call with specified values to the mock gateway. It does not prove a real transaction was authorized.

### 7.3. Example: Not Calling a Collaborator Under Invalid Conditions

```python
from unittest.mock import Mock
import pytest


def test_invalid_amount_does_not_call_gateway(checkout_service):
    gateway = Mock()
    checkout_service.payment_gateway = gateway

    with pytest.raises(ValueError):
        checkout_service.request_payment(
            order_id="ORD-104",
            amount=0,
        )

    gateway.authorize.assert_not_called()
```

If requirements also prohibit creating a payment intent or success audit record, check the corresponding state/side effects. Asserting the gateway was not called does not on its own prove the whole system created no unwanted effects.

### 7.4. When Does Call Count Matter?

Call count matters when:

- One logical operation may create only one transaction.
- A duplicate callback must not create duplicate payment effects.
- Confirmation emails may only be sent according to approved rules.
- Retries must be bounded by count or backoff.
- A rejected request must not invoke sensitive services.

Do not assume every method must be called exactly once. Caching, retries, batching, or data reads can vary call counts while behavior remains right. Assert call counts only with justification.

### 7.5. When Does Interaction Ordering Matter?

Ordering must be checked when changing order could violate requirements:

- Authorizing permissions before reading sensitive data.
- Successfully reserving inventory before confirming an order.
- Verifying callback signatures before updating payment status.
- Writing to the outbox within the same transaction as updating domain state.

If two independent operations can run in either order, do not assert ordering merely because the current implementation happens to run them that way.

## 8. Distinguishing Meaningful Interactions from Internal Details

Not every function call is part of a contract. Tests checking excessive internal details become hard to maintain.

### 8.1. Example of Overspecification

Requirement: after updating a profile, the API returns the new name and the data is saved.

An overly strict test might assert:

- The normalize helper was called exactly once.
- The logger was called before the repository.
- An internal mapper was called with a private object.
- The repository invoked a specific method in a specific order.

If those details do not affect the contract, a valid refactor can break the test.

### 8.2. Principles for Selecting Interactions

- Verify collaborator boundaries when the call is a required effect.
- Check payloads and counts per contract, not out of habit.
- Avoid mocking private helpers or algorithmic internals.
- Prefer state checks when state suffices to prove the claim.
- Use interaction assertions for side effects that cannot be deduced from final state.
- Split tests when too many unrelated interactions appear.

### 8.3. One Test Should Not Carry Too Many Responsibilities

If a test simultaneously verifies calculations, persistence, payment gateway, email, audit, cache, and scheduler, any failure can be hard to diagnose. You can split into:

- Unit tests for domain rules.
- Component tests for orchestration and interactions.
- Integration tests for database/outbox/gateway contracts.
- System tests for cross-application flows.

Each test should have one primary objective and the assertions needed to prove it.

## 9. Asynchronous Side Effects

In event-driven systems, side effects may occur after the API returns a response. Tests must distinguish "send requested" from "processed."

### 9.1. Different Milestones

Example of sending email via a queue:

1. Application creates a notification command.
2. Outbox records the event.
3. Publisher sends the message to the broker.
4. Broker acknowledges receipt.
5. Consumer receives the message.
6. Notification service calls the provider.
7. Provider accepts delivery.
8. Email arrives in recipient's inbox.

Each milestone is a distinct claim. Tests must state which milestone is being verified. Checking an outbox record does not prove the email reached the inbox.

### 9.2. Conditional Polling and Timeouts

Avoid fixed sleeps that are too short or waiting forever. Use bounded polling aligned with SLA/contract:

```python
import time


def wait_until(predicate, timeout_seconds, interval_seconds=0.1):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval_seconds)
    return predicate()


def test_notification_eventually_reaches_test_store(
    notification_store
):
    notification_id = "NOTIF-501"

    assert wait_until(
        lambda: notification_store.exists(notification_id),
        timeout_seconds=5,
    )
```

Illustrative functions must be adapted to real frameworks and contracts. A 5-second timeout is merely an example; real limits must come from SLAs. On timeout, save traces/correlation IDs and queue status for investigation.

### 9.3. Do Not Retry to Mask Failures

Retries in a test can turn results green even when the first attempt had a meaningful failure. If a test retries:

- Record attempt count and timestamps.
- Do not delete logs from initial failures.
- Distinguish test-runner retries from application retries.
- Verify business effects were not duplicated.
- Investigate if SLA or configured retry limits are exceeded.

## 10. Idempotency and Repeated Effects

**Idempotency** is the property that re-executing the same logical request creates no additional effects beyond policy. It is vital for payments, orders, callbacks, and message consumers.

### 10.1. Verify Both Interactions and State

Suppose the same payment callback arrives twice:

- Interaction: the component may receive two callbacks or execute mechanism retries.
- State: only one logical payment transaction is recorded.
- State: the order transitions cleanly once.
- Side effect: two success notifications are not sent if policy permits only one.

Do not merely assert the gateway mock was called once if the system can receive duplicate callbacks from a provider. Test idempotency at boundaries and final state with appropriate integration tests.

### 10.2. Example Test for State After Duplicate Callbacks

```python
def test_duplicate_payment_callback_has_one_logical_effect(
    payment_service, payment_repository, callback
):
    payment_service.handle_callback(callback)
    payment_service.handle_callback(callback)

    payments = payment_repository.find_by_reference(
        callback.reference
    )

    assert len(payments) == 1
    assert payments[0].status == "SUCCEEDED"
```

This example checks state in the supplied repository. Proving idempotency under concurrency or multiple instances requires integration/system tests with representative databases, transactions, and topologies.

## 11. Transactions, Rollback, and Side Effects

An action may update multiple components. If one step fails, the system must guarantee a consistent final state according to policy.

### 11.1. Questions to Verify

- If saving the order succeeds but writing the outbox fails, what happens?
- If inventory reservation fails, is the order confirmed?
- If the gateway times out after receiving a request, how does the system determine status?
- If a transaction rolls back, are queued events or notifications accidentally sent?
- If compensation fails, how are intermediate states tracked and handled?

### 11.2. Transactional Outbox

With the outbox pattern, the application writes domain state and the event record within the same transaction. A publisher later dispatches events from the outbox.

Assertions may include:

- Transaction succeeds: both domain record and outbox record exist together.
- Transaction rolls back: neither is partially committed.
- Publisher succeeds: outbox record is marked per rule.
- Publisher retries: the same event creates no duplicate business effect at the consumer.

Unit tests can verify record-creation logic; integration tests with real databases or test containers verify transactions and constraints.

## 12. Observing via Logs, Traces, and Metrics

Not every claim can be verified directly via responses or repositories. Logs, traces, and metrics help observe behavior in distributed systems, provided their limits are understood.

### 12.1. Logs

Logs can help verify:

- An error was recorded with necessary context.
- Request ID/correlation ID propagated across steps.
- Retries or fallbacks occurred.
- No secrets or prohibited sensitive data were logged.

Do not use an internal log line as the sole oracle for business state if a more authoritative source exists. Logs can be sampled, delayed, or reformatted.

### 12.2. Distributed Traces

Traces connect spans across services:

- Request enters API.
- Call to Inventory Service.
- Database write.
- Event emission.
- Call to Payment Gateway.

Traces aid investigating order and latency. However, the presence of a span does not automatically prove business outcomes are right; combine with state and contract assertions.

### 12.3. Metrics

Metrics suit aggregate signals:

- Request error rate.
- Latency percentiles.
- Queue depth.
- Retry counts.
- Failed payment/order counts.

Metrics generally do not replace assertions for individual test cases. They are useful in performance, resilience, and production monitoring.

## 13. Choosing the Test Level for Each Kind of Evidence

| Level | State Assertions | Side-Effect / Interaction Assertions | Typical Evidence |
| --- | --- | --- | --- |
| Unit | Output, domain state, invariants | Mock/spy collaborators at logic boundaries | Assertions on objects and test doubles |
| Component | State in fake/in-memory or component store | Calls to interfaces, event adapters, notifiers | Fake repository, call recorder |
| Component integration | Persistence and state via real dependencies | Contracts with DB, queue, or service | DB/test container, broker, contract |
| System integration | Cross-service state | Events, callbacks, gateways, and retries | Sandbox, trace, read model |
| System | End-to-end results and observable data | Side effects across connected systems | UI/API, DB/read API, events/notifications |
| Acceptance | Task outcomes and user-required states | Business effects observed by users | UAT, workflows, reports, confirmations |

You do not need to verify everything at every level. Place assertions at the lowest level that can prove the claim reliably, then add integration/system tests for risks sitting at boundaries.

## 14. Designing Clear and Diagnosable Assertions

### 14.1. Arrange – Act – Assert

- **Arrange:** set up initial state, data, dependencies, and conditions.
- **Act:** perform one primary action.
- **Assert:** verify state, side effects, or interactions tied to the claim.

Keeping the three sections clear helps readers understand what the test proves.

### 14.2. Assertions Should Describe Behavior

Test names and assertions should express meaningful outcomes:

- `test_order_is_pending_after_valid_checkout`
- `test_payment_request_uses_order_total`
- `test_invalid_order_does_not_reserve_stock`
- `test_duplicate_callback_has_one_logical_effect`

Names are examples; follow project conventions.

### 14.3. Avoid Overly Weak Assertions

```python
# Too weak: only confirms a response exists
assert response is not None

# Stronger: checks contract and a required postcondition
assert response.status_code == 201
assert response.json()["order_id"] == expected_order_id
assert order_repository.exists(expected_order_id)
```

The stronger assertions are valid only if the contract specifies HTTP 201 and the test has a trustworthy repository observation point. Do not add assertions outside the claim just to make a test look thorough.

### 14.4. Avoid Overly Strict Assertions

- Do not compare an entire object if only specific fields belong to the contract.
- Do not verify JSON key ordering.
- Do not assert timestamps at finer precision than guaranteed.
- Do not assert private helpers or meaningless internal calls.
- Do not lock interaction ordering when operations are independent.

### 14.5. Every Assertion Needs a Reason

During reviews, ask:

- Which claim does this assertion protect?
- Where does the oracle come from?
- Is the observation point trustworthy?
- If we remove this assertion, what risk goes unchecked?
- If the implementation changes validly, could this assertion falsely fail?

## 15. Organizing Test Reports and Evidence

A test result must tell readers both what was observed and what remains unproven.

### 15.1. What to Record

- Test ID and claim.
- Build, commit, environment, and relevant configuration.
- Test data and initial state.
- Oracle/requirement/contract version.
- Expected result and actual result.
- Observation points: response, repository, event, mock, log, trace, or UI.
- Verified side effects/interactions.
- Real dependencies, sandboxes, fakes, or mocks.
- Pass/fail/blocked/not run and limitations.

### 15.2. Example Report

> **Test:** `TC-ORDER-021` — confirm valid order  
> **Claim:** Order is saved in `PENDING_PAYMENT` state and payment request uses the right total.  
> **State evidence:** Order repository contains `ORD-103`, total 240,000 VND, status `PENDING_PAYMENT`.  
> **Interaction evidence:** Payment Gateway mock received one `authorize` call with amount 240,000, currency `VND`, and idempotency key `ORD-103`.  
> **Limitation:** Gateway is mocked; test does not prove the real provider receives or processes the transaction. Contract/integration tests with a sandbox must supply additional evidence.  
> **Result:** Pass within the executed component-test scope.

This example shows how a passing report states scope and limitations rather than misinterpreting a mock as a real transaction.

## 16. Common Pitfalls

| Anti-Pattern | Consequence | How to Improve |
| --- | --- | --- |
| Asserting only response status | Misses wrong state or side effects | Verify required postconditions |
| Asserting only that a mock was called | Unknown whether final business state is right | Combine with state assertions when the claim requires |
| Checking all internal calls | Brittle tests impeding refactors | Assert only meaningful interactions |
| Omitting negative side-effect checks | Invalid requests may still trigger payments/events | Assert collaborators are not called and state is unchanged |
| Using fakes to claim real DB works | Over-extrapolated scope | Add integration tests with real dependencies |
| Checking outbox and concluding email hit inbox | Confuses async milestones | Observe the right milestone: broker, consumer, provider, or inbox |
| Checking only call count for idempotency | Misses duplicate effects in downstream systems | Verify state and transactions at the appropriate level |
| Using logs as sole oracle | Logs can be missing or change format | Prefer state/contracts; use logs for support |
| Asserting unrequired ordering | Creates false failures when scheduling changes | Assert ordering only when meaningful |
| One test checking too many claims | Hard to diagnose failures | Split tests by objective and level |

## 17. Practice Exercises and Reference Answers

### Exercise 1 — Classifying Evidence

An order-creation API returns HTTP 201 and the repository has the right order record, yet no `OrderCreated` event exists.

**Question:** Which part passes, and which fails if the event is a mandatory requirement?

**Suggested Answer:** Response and state claims may pass; the event side-effect claim fails. Determine whether the event must be written to an outbox or sent to a broker to pick the observation point and classify accurately.

### Exercise 2 — Negative Side Effects

An unauthorized user requests a refund. The API returns 403, yet Payment Gateway still receives a refund request.

**Question:** Which assertion is missing?

**Suggested Answer:** Besides the 403 response, verify transaction state remains unchanged and the gateway is not called. If policy requires an audit/security event, verify that effect separately.

### Exercise 3 — Choosing the Observation Point

Requirement: messages are written to the outbox in the same transaction as order changes.

**Question:** Is a mock publisher sufficient proof?

**Suggested Answer:** No. You need an integration test verifying that domain records and outbox records commit or roll back together in a database transaction. A mock publisher only tests adapter-calling logic in a different scope.

### Exercise 4 — Meaningful Interactions

A test checks that a service calls the logger three times and an internal mapper once, while the requirement specifies only that returned data is accurate.

**Question:** Should those assertions be kept?

**Suggested Answer:** No, unless logging/mapping call counts are explicit requirements or specific risk controls. Prefer state/output assertions to avoid coupling to the implementation.

### Exercise 5 — Duplicate Callbacks

A payment provider sends the same callback twice. A test only verifies the mock handler was called twice.

**Question:** What else must be observed?

**Suggested Answer:** Verify only one logical transaction exists, the order transitions once, and duplicate success notifications are not sent unless permitted by policy. Integration tests are needed to prove real transaction/idempotency behavior.

### Exercise 6 — Asynchronous Email

An API returns success immediately after recording a notification event. The email reaches the test inbox seconds later.

**Question:** Which milestone should be verified at each test level?

**Suggested Answer:** Unit/component tests can verify the event/notification command is created; integration tests verify broker/consumer/provider sandbox; system tests can poll the test inbox within SLA if email delivery is the claim. Do not conclude an email was sent from the API response alone.

### Exercise 7 — Unchanged State

A profile-update request is rejected due to validation. The API returns the right error, yet one database field was altered.

**Question:** Which assertion needs to be added?

**Suggested Answer:** Snapshot the initial state of the record by its specific ID, execute the invalid request, then re-read and verify state is unchanged. If a denial audit event is expected, check it separately per policy.

### Exercise 8 — Evaluating Test Double Scope

A Payment Gateway mock records that `authorize` was called with the right amount. The team reports "payment has been verified."

**Question:** Is this report accurate?

**Suggested Answer:** No. The evidence only shows the component sent the right call to the mock. Contract/integration tests against an approved sandbox or provider are needed to verify real communication, along with state tests verifying transaction recording.

## 18. Pre-Acceptance Checklist for Assertions

### Claims and Oracles

- [ ] Assertions tie to specific claims.
- [ ] Oracles have clear sources and versions.
- [ ] Preconditions, data, and initial state are defined.

### State

- [ ] Return values verified per contract.
- [ ] Final states and key postconditions observed.
- [ ] Invariants and unchanged-state cases considered.

### Side Effects

- [ ] Mandatory side effects checked at the right observation points.
- [ ] Prohibited side effects verified not to occur.
- [ ] Transactions, rollbacks, outbox, and cleanup considered when relevant.
- [ ] Asynchronous milestones clearly distinguished.

### Meaningful Interactions

- [ ] Collaborator calls belong to contracts or risks being protected.
- [ ] Arguments, counts, and ordering asserted only with justification.
- [ ] Unnecessary private implementation details are not asserted.
- [ ] Mocks/spies are not overstated as proof the real collaborator processed the call.

### Reliability and Reporting

- [ ] Test data and dependencies are appropriately isolated.
- [ ] Assertions are diagnosable upon failure.
- [ ] Logs/traces/evidence link to test runs and builds.
- [ ] Test reports state clearly what was verified and remaining limitations.

---

## Key Takeaways

A test must gather the right evidence for what it intends to prove. **State assertions** verify results and states after actions; **side-effect assertions** verify effects such as persisting data, emitting events, sending notifications, or recording audits; **interaction assertions** verify meaningful communication with collaborators including arguments, counts, ordering, and non-invocation conditions. Start from claims and oracles, choose appropriate observation points, and verify both what must happen and what must not happen. With async processing, retries, and idempotency, clearly distinguish invocation, message receipt, and final effects. Avoid asserting internal details outside the contract, and never extrapolate test doubles beyond their scope. **Good assertions produce the right level of evidence for the requirements and risks they protect.**
