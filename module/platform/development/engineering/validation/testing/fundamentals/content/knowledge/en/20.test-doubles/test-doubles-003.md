# Stub: Providing Prepared Responses

A booking service needs to call a payment system to confirm a transaction. When testing booking logic, the team may not want every test run to call the real payment provider: transactions may incur fees, results depend on the network, sandboxes have limits, or the external system may be under maintenance. Instead, the test can replace the payment gateway with a small component that always returns prepared responses: payment succeeded, card declined, transaction pending, or service temporarily unavailable.

Such a replacement component is a **stub**. A stub provides predetermined responses so that the software under test can continue processing in a controlled scenario. The tester actively selects the response, runs the business flow, and observes the system's outcome.

Stubs help isolate dependencies, make tests fast and repeatable, and allow testing situations that are difficult to reproduce with a real service. However, a stub returning scripted answers does not prove that the application integrates properly with the real service. To check contracts, communication, and actual dependency behavior, supplementary checks at appropriate levels are required.

This lesson belongs to the **Test Doubles** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate coverage by risk. This lesson focuses on designing and using stubs intentionally, defining responses, managing state, writing expected results, and understanding the limits of evidence.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a stub is and its role in software testing.
2. Distinguish stub from mock, fake, spy, and dummy at the level of intended purpose.
3. Identify which dependencies should be replaced by a stub and why.
4. Design prepared responses for success, decline, error, timeout, and boundary data branches.
5. Create static stubs, request-based stubs, sequential stubs, and stubs for asynchronous processing.
6. Inject stubs through dependency injection or an appropriate seam without altering the business logic under test.
7. Verify system behavior based on expected results and an independent oracle.
8. Recognize that stubs do not fully simulate real services and design complementary integration tests.
9. Avoid mistakes such as overly permissive stubs, responses violating contracts, shared state, and testing the wrong target.

## 1. What Is a Stub?

A **stub** is a test double that replaces a dependency with a component providing prepared responses for a test scenario. "Test double" is the general term for an object or component used in place of a real dependency in a test.

For example, an application calls PaymentGateway.authorize(amount, cardToken). In tests, a stub can be configured to:

- Return APPROVED with a fake transaction code.
- Return DECLINED with a specified reason code.
- Return PENDING to test pending-state handling.
- Throw a connection error to test the recovery branch.
- Simulate a timeout in the way supported by the test harness.

The application receives the response from the stub through the same interface or contract provided by the real dependency. Tests can then check order status, notifications, or business outcomes produced by the application.

### 1.1. What "prepared response" means

A prepared response is an outcome selected by the test author before running or determined by explicit rules inside the stub. It does not depend on external services at test time.

A response can include:

- Return values, such as a transaction code.
- Business status, such as APPROVED or DECLINED.
- Metadata, such as a provider reference or timestamp.
- Structured error payloads.
- Thrown exceptions.
- States or sequences of events over time.

Responses must be realistic enough to match the contract used by the application. If the application expects a transaction_id field yet the stub only returns status, the test may fail because of a faulty stub. If the stub always returns a response simpler than the real contract, the test may pass while missing that the application mishandles real payloads.

### 1.2. Where does a stub take effect?

A stub usually replaces a boundary collaborator or dependency:

- HTTP client calling an external service.
- Repository accessing a database.
- Adapter sending email or SMS.
- Payment gateway.
- Clock/time provider.
- File storage.
- Message publisher or consumer.
- Identity provider.

A stub should not replace the very logic the test wants to verify. If the goal is to check pricing rules, keep the real pricing logic and only stub the exchange rate source or payment gateway if needed. If the stub always returns the final precalculated total, the test no longer verifies the application's pricing logic.

### 1.3. A stub is not arbitrary fake data

A good stub has clear configuration, scope, and purpose:

- Which dependency is being replaced?
- Which test condition requires this response?
- Which contract or fixture is the response derived from?
- Which scenarios will use this stub?
- Is state reset between tests?
- What evidence confirms the system handled the response properly?

An object cobbled together to return null or a random string is not necessarily a useful stub. If the response does not represent a meaningful situation, the test may follow the wrong path or produce false failures.

## 2. Why Use a Stub?

### 2.1. Isolating the system from dependencies

A test for OrderService may need to verify order confirmation rules without testing networking, TLS, quotas, or payment provider uptime. A stub enables testing OrderService logic independently of the provider.

Isolation is helpful when:

- External dependencies are unavailable or unstable.
- Tests need to run frequently in CI.
- Calling the real service incurs fees or side effects.
- Access to the real environment is unavailable.
- Rare or hard-to-trigger responses need testing.
- Exact timing or ordering of responses needs to be controlled.

### 2.2. Producing repeatable results

If tests rely on a real service, the same input can yield different outcomes over time due to accounts, quotas, network state, or external data. Stubs eliminate many of these sources of variance.

For example, a test handling a DECLINED payment always receives the same error code and payload, allowing expected results to be evaluated consistently. When the test fails, the tester can focus on application logic rather than investigating the provider.

### 2.3. Testing hard-to-reproduce scenarios

An external service may rarely return HTTP 503, timeouts, or incomplete payloads. Stubs help actively generate these responses to verify:

- Retries and backoff.
- Circuit breakers.
- Rollbacks or compensation.
- PENDING state.
- Handling of invalid data.
- Error messages shown to users.
- Absence of duplicate side effects.

There is no need to wait for a real service outage to test error branches.

### 2.4. Increasing speed and lowering cost

Stubs are usually lighter than spinning up multiple real dependencies. They can help unit/component tests run quickly, in parallel, and with minimal infrastructure. However, this benefit is only meaningful when the team still maintains appropriate integration tests to verify real boundaries.

## 3. Distinguishing Stubs from Other Test Doubles

Test double terminology can vary slightly across frameworks and teams. The practical distinctions below focus on primary purpose.

| Type | Primary Purpose | Example |
| --- | --- | --- |
| **Stub** | Provide prepared responses | Payment stub returns APPROVED |
| **Mock** | Set expectations and verify interactions | Verify OrderService calls authorize with exact amount |
| **Fake** | Simple working implementation | In-memory repository storing and querying records |
| **Spy** | Record calls/arguments for observation | Spy counts notification sends |
| **Dummy** | Placeholder object passed in but unused | Passing an empty context into a function that never reads it |

### 3.1. Stub and mock

A stub returns responses so the test can observe the system's outcome. A mock is typically configured with interaction expectations: which method is called, how many times, with what arguments, and in what order.

Example:

- Stub: authorize returns APPROVED; test verifies order transitions to CONFIRMED.
- Mock: verify authorize was called exactly once with amount 245000.

A framework may allow the same object both to return data and verify interactions. Even so, understand the goal of each assertion. If a test only cares about business outcomes, do not tightly bind internal function-call details outside the contract.

### 3.2. Stub and fake

A fake has simple working logic—for example, an in-memory repository actually stores objects and lets them be queried afterward. A stub usually focuses on returning predetermined responses without necessarily simulating all dependency behavior.

Example:

- Stub repository always returns a prepared list of two orders.
- Fake repository accepts save calls, stores them in an in-memory dictionary, and returns results on query.

Fakes fit when a test needs multiple stateful read/write operations. Stubs fit when a test only needs a dependency to return a specific outcome.

### 3.3. Stub and spy

A spy observes actual interactions by recording calls, arguments, or results. A stub mainly supplies responses. Both roles can be combined, but keep the questions separate:

- Does the test need a controlled response?
- Or does it need to know how the dependency was called?

Do not add a spy solely to count every call if that is unrelated to requirements or risks.

### 3.4. Choosing the right type of double

| Testing Objective | Usually Suitable Choice |
| --- | --- |
| Test handling when payment is approved | Stub |
| Test that app sends exact amount and idempotency key | Mock or spy |
| Test multiple operations on a simple repository | Fake |
| Function requires a mandatory parameter that is unused | Dummy |
| Test real request/response between two services | Integration test with real dependency or sandbox |

There is no rule that each test may use only one type. However, if a test has too many doubles, re-examine test boundaries and whether enough real software is actually being tested.

## 4. Identifying Dependencies to Stub

### 4.1. Start from the test objective

Before creating a stub, write down clearly what needs to be verified. Example:

> When the payment provider confirms a successful transaction, OrderService saves the order in CONFIRMED state and emits exactly one OrderConfirmed event.

In this test, the payment provider is the dependency to control. OrderService, state-update logic, and event-creation logic must remain the real software under test.

If the goal is to test the payment provider's HTTP adapter, stubbing at the OrderService level may obscure the very adapter under test. In that case, use the provider sandbox or a simulated HTTP server with a defined contract to check requests/responses at the appropriate boundary.

### 4.2. Choosing a seam or interface

A seam is a point where a test can swap how a dependency is supplied without modifying business logic. Common seams include:

- Constructor injection.
- Interface/port and adapter.
- Configurable factory or provider.
- Passed-in HTTP client.
- Repository passed to a service.
- Clock or scheduler abstraction.

Example:

~~~python
class PaymentGateway:
    def authorize(self, amount, idempotency_key):
        raise NotImplementedError


class OrderService:
    def __init__(self, payment_gateway, order_repository, event_publisher):
        self.payment_gateway = payment_gateway
        self.order_repository = order_repository
        self.event_publisher = event_publisher

    def place_order(self, order):
        payment = self.payment_gateway.authorize(
            order.total,
            order.idempotency_key,
        )
        if payment.status != "APPROVED":
            return "PAYMENT_REJECTED"
        self.order_repository.save(order.confirm())
        self.event_publisher.publish("OrderConfirmed", order.id)
        return "CONFIRMED"
~~~

Tests can pass a payment stub into the constructor. OrderService still runs real logic; only the payment gateway is replaced.

### 4.3. Avoid stubbing too deeply

If a test replaces OrderService, the repository, domain rules, event publisher, and controller all with stubs, what remains may just be pass-through calls with little testing value.

Practical principles:

- Keep the target logic real.
- Replace dependencies at appropriate boundaries.
- Only replace components that cause noise or lie outside the objective.
- Document clearly what is simulated and what is executed for real.

## 5. Designing Prepared Responses

A stub needs to return responses accurate to the scenario and contract. You can prepare static responses, input-driven responses, or response sequences.

### 5.1. Success response

For example, payment provider returns:

~~~json
{
  "status": "APPROVED",
  "transaction_id": "txn-test-104",
  "amount": 245000,
  "currency": "VND"
}
~~~

Tests must verify that OrderService uses that result properly: the order is confirmed, the transaction reference is linked, and the event is emitted as required. Do not check merely that the stub returned APPROVED.

### 5.2. Decline response

~~~json
{
  "status": "DECLINED",
  "reason_code": "INSUFFICIENT_FUNDS",
  "transaction_id": null
}
~~~

Expected behavior might be that the order does not transition to CONFIRMED, the user receives an appropriate message, and no order confirmation event is emitted. If the system creates a PAYMENT_FAILED state, the test must verify that exact state.

### 5.3. Pending response

~~~json
{
  "status": "PENDING",
  "transaction_id": "txn-test-pending-01",
  "retry_after_seconds": 10
}
~~~

PENDING differs from DECLINED and APPROVED. The stub allows verifying that the application keeps the order in a pending state, does not prematurely report success, and continues handling via the designed callback/polling mechanism.

### 5.4. Technical errors

A stub can return:

- HTTP 503 Service Unavailable.
- HTTP 429 Too Many Requests.
- Connection refused.
- Read timeout.
- Invalid JSON.
- Payload missing required fields.
- Certificate/handshake error in a simulated environment.

Do not lump all errors into a single generic response. Different errors may trigger different policies: retry, backoff, circuit breaker, notification, or fail fast.

### 5.5. Boundary data and incomplete responses

Examples:

- Amount equals 0 or exceeds limits.
- Currency not in the supported list.
- Empty transaction ID.
- Status outside the enum.
- Missing optional fields.
- Required field with wrong type.
- Oversized response or data outside the contract.

Only use invalid payloads when the objective is to test the application's defensive handling. If a stub always returns invalid payloads across all tests, it no longer represents normal dependency behavior and will cause unrelated tests to fail.

### 5.6. Responses must tie back to contract sources

Response fixtures should be created from the API contract, schema, provider-confirmed examples, or reviewed test fixtures. When the contract changes, related fixtures and tests must be reviewed.

Do not invent fields or enums just because they are easy to write. A stub with responses differing from the real dependency can cause tests to falsely pass or create false defects due to a faulty test double.

## 6. Common Stub Styles

### 6.1. Static stub

A static stub always returns the same prepared response, regardless of inputs.

Example: every authorize call returns APPROVED. This style is simple and fits when a test only needs one specific branch.

Limitation: if inputs change while the response stays unchanged, tests may miss defects where the application sends the wrong amount, currency, or account reference.

### 6.2. Request-based stub

A request-based stub selects a response based on request data:

~~~python
class PaymentStub:
    def authorize(self, amount, idempotency_key):
        if amount <= 0:
            return {"status": "DECLINED", "reason_code": "INVALID_AMOUNT"}
        if amount > 10000000:
            return {"status": "DECLINED", "reason_code": "LIMIT_EXCEEDED"}
        return {
            "status": "APPROVED",
            "transaction_id": "txn-test-001",
            "amount": amount,
        }
~~~

This stub is more flexible, but its conditions must stay clear. If stub logic performs complex calculations or duplicates application logic, tests can become hard to understand and end up depending on an unverified second implementation.

### 6.3. Response mapping stub

You can declare a lookup table mapping inputs or keys to responses:

| Request Key | Prepared Response |
| --- | --- |
| payment-success | APPROVED |
| payment-declined | DECLINED |
| payment-pending | PENDING |
| payment-unavailable | HTTP 503 |

Mapping makes scenarios easy to read, easy to review, and suited to per-test-case fixtures.

### 6.4. Sequential stub

A sequential stub returns responses in order of invocation:

1. First call returns 503.
2. Second call returns 503.
3. Third call returns APPROVED.

This style is useful for testing retry/backoff. However, counters must be reset between tests and stateful stubs must not be shared across parallel tests.

### 6.5. Stateful stub

A stateful stub maintains internal state—for instance, a transaction transitions from PENDING to APPROVED after one poll. It can simulate workflows or callbacks.

Use a stateful stub when the objective requires multiple related interactions. Keep state minimal and clearly publish state transitions. If a stub simulates too many provider rules, using a fake or sandbox may be better.

### 6.6. Stubs for time and schedules

A clock stub returns a prepared instant, allowing tests to check deadlines, token expiry, recurring schedules, and month rollovers. It avoids making tests depend on wall-clock time.

Example: clock is fixed at 23:59:59 UTC, the test verifies an order submitted before the deadline; then the clock advances to 00:00:01 UTC to check post-deadline behavior. Advancing time must go through the abstraction used by the application, not by altering the operating system clock of a shared environment.

## 7. Example: Building a Payment Stub for OrderService

### 7.1. Dependency interface

~~~python
class PaymentGateway:
    def authorize(self, amount, currency, idempotency_key):
        raise NotImplementedError
~~~

### 7.2. Stub with configurable response

~~~python
class ConfigurablePaymentStub(PaymentGateway):
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def authorize(self, amount, currency, idempotency_key):
        if self.error is not None:
            raise self.error
        return self.response
~~~

This stub is configured before the test runs. A success test supplies an APPROVED response; an error test configures an exception; a decline test supplies DECLINED.

### 7.3. Testing the success branch

~~~python
def test_order_is_confirmed_when_payment_is_approved():
    payment_stub = ConfigurablePaymentStub(
        response={
            "status": "APPROVED",
            "transaction_id": "txn-test-104",
            "amount": 245000,
            "currency": "VND",
        }
    )
    repository = InMemoryOrderRepository()
    publisher = RecordingEventPublisher()
    service = OrderService(payment_stub, repository, publisher)

    result = service.place_order(sample_order(total=245000))

    assert result == "CONFIRMED"
    saved_order = repository.get("order-test-104")
    assert saved_order.status == "CONFIRMED"
    assert saved_order.payment_reference == "txn-test-104"
    assert publisher.events == [
        ("OrderConfirmed", "order-test-104")
    ]
~~~

In the example, the payment gateway is a stub; the repository may be a fake; the event publisher may be a fake or spy depending on the objective. The test checks that real OrderService logic executes. Assertions use expected values from business rules and prepared fixtures.

### 7.4. Testing the declined branch

~~~python
def test_declined_payment_does_not_confirm_order():
    payment_stub = ConfigurablePaymentStub(
        response={
            "status": "DECLINED",
            "reason_code": "INSUFFICIENT_FUNDS",
            "transaction_id": None,
        }
    )
    repository = InMemoryOrderRepository()
    publisher = RecordingEventPublisher()
    service = OrderService(payment_stub, repository, publisher)

    result = service.place_order(sample_order(total=245000))

    assert result == "PAYMENT_REJECTED"
    assert repository.confirmed_orders() == []
    assert publisher.events == []
~~~

Expected behavior is not just the PAYMENT_REJECTED return value; it also verifies that the order is not confirmed and no OrderConfirmed event is emitted.

### 7.5. Testing the dependency error branch

~~~python
def test_provider_unavailable_keeps_order_unconfirmed():
    payment_stub = ConfigurablePaymentStub(
        error=ConnectionError("provider unavailable")
    )
    repository = InMemoryOrderRepository()
    publisher = RecordingEventPublisher()
    service = OrderService(payment_stub, repository, publisher)

    result = service.place_order(sample_order(total=245000))

    assert result == "PAYMENT_TEMPORARILY_UNAVAILABLE"
    assert repository.confirmed_orders() == []
    assert publisher.events == []
~~~

This is illustrative code; real systems may use different exception types, result objects, or async APIs. Tests must follow the module's actual interface and approved error policy.

## 8. Stubs for HTTP APIs and Asynchronous Services

### 8.1. HTTP stub server

When a test needs to verify an HTTP client or adapter, an HTTP stub server can run at a test endpoint. The server returns responses by configured route, method, header, or request body.

Example scenarios:

| Method/Path | Request Condition | Response |
| --- | --- | --- |
| POST /payments | Valid amount, key K1 | 201 APPROVED |
| POST /payments | Key K2 | 402 DECLINED |
| POST /payments | Key K3 | 503 SERVICE_UNAVAILABLE |
| GET /payments/T1 | Transaction T1 | 200 PENDING |
| GET /payments/T1 | After test triggers completed state | 200 APPROVED |

An HTTP stub server fits checking serialization, headers, status mapping, timeouts, and retries at the HTTP boundary. It still does not prove the real provider behaves identically if fixtures are not cross-checked against the contract.

### 8.2. Verifying requests and responses separately

With an HTTP stub:

- The response stub returns prepared data.
- Request capture can record method, path, headers, and body.
- Assertions on requests belong to the communication-verification goal.
- Assertions on business outcomes belong to the service-verification goal.

If you need to verify the application sends the proper Authorization header or idempotency key, use a spy/request recorder or appropriate mock expectation. Do not confuse the stub returning a response with the request being correct.

### 8.3. Stubs for queues and events

You can use a stub publisher to return prepared publish results or a fake queue to hold messages in memory. Tests should distinguish:

- The application requested publishing.
- The broker received the message.
- The consumer processed the message.
- The final business state was updated.

A stub publisher returning success only proves the service received a response from the double. It does not prove the real broker persists messages durably or that the real consumer processes them properly.

### 8.4. Callbacks and polling

For asynchronous workflows, a stub can simulate:

- Immediate callback.
- Delayed callback.
- Duplicate callback.
- Callback with invalid signature or missing fields.
- Poll returning PENDING multiple times before APPROVED.
- No callback within the deadline.

Expected behavior must state intermediate states, timeouts, and final state. Avoid fixed sleeps without wait conditions and time limits.

## 9. Stubs for Errors, Timeouts, and Retries

### 9.1. Distinguishing error types

| Stub Scenario | What to Verify |
| --- | --- |
| HTTP 400 | Application handles invalid request or client error |
| HTTP 401/403 | Authentication/authorization and credential handling |
| HTTP 404 | Mapping of nonexistent resources |
| HTTP 409 | Conflict, duplicate, or invalid state |
| HTTP 429 | Rate limit, Retry-After, and backoff |
| HTTP 500/503 | Server or temporary dependency error |
| Connection refused | Handling unreachable dependency |
| Timeout | Indeterminate outcome and retry/idempotency policy |
| Invalid payload | Validation and protocol error handling |

Not every error should be retried. Retrying HTTP 400 usually does not help; retrying 429 may need to respect Retry-After; retrying a timeout requires checking whether the prior operation was already processed.

### 9.2. Retries must not create duplicate side effects

A test can configure a stub:

1. First call raises timeout after simulating an indeterminate outcome state.
2. Next call returns the approved transaction for the same idempotency key.

Expected behavior is that the application does not create two orders or two transactions. If the test only checks that an APPROVED response eventually comes back without checking state and side effects, it may miss duplication defects.

### 9.3. Timeouts and timing

A stub can delay a response by a defined interval to test timeouts. Avoid overly long delays that slow down the test suite. Use fake clocks/schedulers or test synchronization mechanisms instead of real-time waiting when the framework supports them.

Document clearly:

- Client timeout.
- Delay created by the stub.
- Number of retries.
- Backoff intervals.
- Maximum total duration.
- Expected final state.

### 9.4. Circuit breaker

A stub can return 503 consecutively to trip a circuit breaker. Tests should verify:

- After the error threshold, the circuit transitions to OPEN.
- Subsequent requests do not call the dependency during the OPEN interval.
- After the configured duration, the circuit transitions to HALF_OPEN.
- Probe results determine CLOSED or OPEN.
- Users receive appropriate responses.

If you need to verify the number of dependency calls, use a spy/mock or request recorder alongside the stub. Returning 503 by itself does not prove the circuit breaker blocked subsequent requests.

## 10. Designing Test Cases When Using Stubs

### 10.1. Design steps

1. Define the test objective and the logic to keep real.
2. List dependencies that cause noise or are hard to control.
3. Choose a seam/interface to replace the dependency.
4. Define responses according to contracts and test conditions.
5. Prepare fixtures for success, negative, error, and boundary cases.
6. Inject the stub into the software under test.
7. Execute the action and collect actual outcomes from the target system.
8. Compare actual outcomes against an independent expected result.
9. Reset double state and clean up fixtures.
10. Document which dependencies were replaced and test limitations.

### 10.2. Response matrix

Example for PaymentGateway:

| Test ID | Stub Response | Expected for OrderService |
| --- | --- | --- |
| PAY-01 | APPROVED | Order CONFIRMED, transaction reference saved |
| PAY-02 | DECLINED | Order not confirmed, business error returned |
| PAY-03 | PENDING | Order awaiting payment, confirmation event not yet emitted |
| PAY-04 | HTTP 503 | Handle temporarily unavailable dependency |
| PAY-05 | Timeout | Indeterminate outcome handled per idempotency policy |
| PAY-06 | Payload missing transaction_id | Reject invalid response and log appropriate error |
| PAY-07 | APPROVED with amount differing from request | Reject inconsistent data per contract |

### 10.3. Expected and actual

Do not set expected equal to the stub's own response and merely compare the two values against each other. The stub is an input to the scenario, whereas actual must be observed on the software under test.

Example:

- Stub returns DECLINED.
- Actual: OrderService returns PAYMENT_REJECTED.
- Additional actual: order is not CONFIRMED, OrderConfirmed is not emitted.
- Expected: those exact conditions per business rules.

If a test only asserts that the stub returned DECLINED, it does not test application logic.

### 10.4. Test data and fixtures

Fixtures should:

- Have names describing the scenario.
- Use fake IDs and non-sensitive data.
- Conform to the schema/contract.
- Be independent between tests when necessary.
- Have clear reset/teardown.
- Contain no real tokens, passwords, or payment details.

Do not share a stateful stub between parallel tests if tests can alter the response sequence or counters.

## 11. Risks and Limitations of Stubs

### 11.1. Stubs can drift from the real contract

If the provider API changes enums, fields, or semantics while the stub keeps old fixtures, tests can continue to pass. This is a major risk of test doubles: they can create a self-consistent world that differs from the real system.

Reduce risk by:

- Sourcing fixtures from approved contracts/versions.
- Having contract tests at boundaries.
- Running integration tests against sandboxes or real dependencies as planned.
- Reviewing fixtures when schemas or dependency versions change.
- Tracking required fields, enums, and error semantics.

### 11.2. Overly permissive stubs

A stub always returns APPROVED regardless of amount, currency, or idempotency key. This can let the application send invalid requests while tests still pass.

If request correctness is an objective, verify requests with a mock/spy/recorder or contract assertion. Stubbing responses and verifying requests are two distinct tasks.

### 11.3. Stubs simulating too much logic

A stub with hundreds of lines of logic, complex state machines, and custom business rules can become a second implementation. When that happens:

- It becomes hard to tell whether a bug is in the app or the stub.
- The stub can introduce its own defects.
- Tests become hard to maintain.
- Stub logic may duplicate the implementation under test.

Keep stubs simple, scenario-focused, and centered on dependency responses. If rich stateful behavior needs simulation, consider a fake or sandbox.

### 11.4. Stubs do not prove real integration

Tests using stubs typically do not check:

- DNS, TLS, certificates, and network routing.
- Real inter-service authentication.
- Serialization/HTTP client compatibility with the provider.
- Real rate limits and quotas.
- Broker persistence and delivery semantics.
- Dependency transactions or consistency.

Add contract/integration tests at high-risk boundaries. Not every test needs to call real dependencies, but you must know what has been verified where.

### 11.5. State leakage between tests

Sequential or stateful stubs can retain counters, states, or response queues. If not reset, a later test may receive responses intended for an earlier test.

Measures:

- Create a separate stub instance for each test.
- Reset in setup/teardown.
- Do not share mutable state across parallel workers/tests.
- Use deterministic fixtures.
- If intentionally testing multiple interactions, state order and expected outcomes explicitly.

### 11.6. Stubs hiding setup defects

If a test replaces too many dependencies, configuration or wiring bugs in the real environment can be missed. A passing unit test with stubs does not prove dependency injection in production is wired correctly.

Keep some integration/smoke checks to verify wiring, credential references, endpoints, and contracts in appropriate environments.

## 12. Stubs Across Testing Levels

| Level | How Stubs Are Used | Purpose |
| --- | --- | --- |
| Unit | Replace direct collaborators | Test small logic and response branches |
| Component | Replace services outside the component | Test component within an isolated boundary |
| Integration | Stub out-of-scope services while keeping dependencies under test real | Test partial integration under control |
| System/E2E | May stub third-party services outside scope | Test journeys with documented limits |
| Acceptance | Usually prefer realistic behavior; stubs only when agreed | Validate needs and acceptance criteria |

Stubs are common in unit/component tests. In integration/system/acceptance tests, using stubs requires considering the objective: if integration with a real provider needs proof, stubbing the provider removes that evidence.

### 12.1. Stubs in CI

Stubs can keep CI fast and stable:

- No need to call external services on every pull request.
- Able to create rare error branches.
- Run in parallel with independent fixtures.
- Reduce cost and side-effect risks.

However, CI should have appropriate testing tiers: unit/component tests with stubs, contract tests, scheduled or release-based integration tests, and smoke checks for deployment configuration.

## 13. End-to-End Example: Sending Notifications When Students Submit Work

### 13.1. Context

SubmissionService receives a submission, saves the record, and asks NotificationGateway to send a confirmation email. The test's goal is to verify that SubmissionService handles notification outcomes correctly.

Dependency to replace: NotificationGateway. Parts kept real: SubmissionService and submission-state creation rules.

### 13.2. Response scenarios

| Scenario | Stub Response | Expected |
| --- | --- | --- |
| Sent successfully | ACCEPTED, fake message_id | Submission saved; notification status recorded per policy |
| Provider rejected | REJECTED, reason INVALID_RECIPIENT | Submission still saved if business allows; notification logs error |
| Temporarily unavailable | UNAVAILABLE | Submission not lost; notification retried or queued per policy |
| Timeout | No response within limit | No duplicate notifications created; sending status managed |
| Invalid payload | Response missing required message_id | Adapter/service handles response error per contract |

### 13.3. Success test case

**ID:** STUB-NOTIFY-01

**Preconditions:**

- Student A is ACTIVE.
- Assignment AS-10 is OPEN.
- PDF fixture file F-01 is valid.
- Notification stub configured to return ACCEPTED with message ID MSG-TEST-01.

**Actions:**

1. Submit work F-01 through SubmissionService.
2. Service saves submission and calls NotificationGateway.
3. Stub returns ACCEPTED response.
4. Query submission status and notification record.

**Expected:**

- Exactly one submission linked to A and AS-10.
- Content/metadata saved correctly per test objective.
- Notification recorded as ACCEPTED with message ID MSG-TEST-01.
- No duplicate submissions or notifications created.

**Evidence:**

- Submission ID.
- Request/correlation ID.
- Notification stub fixture ID.
- Before/after state records.
- Event or outbox record if applicable.

### 13.4. Provider temporarily unavailable test case

**ID:** STUB-NOTIFY-02

Stub returns UNAVAILABLE.

Expected depends on product policy:

- If notification is a non-blocking side effect of submitting, submission is still saved and notification is queued for retry.
- If notification is a mandatory requirement of a special workflow, the service may return a pending or error state per contract.
- Must not report notification sent successfully when stub returns UNAVAILABLE.
- Retries must avoid sending duplicates when the provider received the message but the response was lost.

Tests must derive expected values from approved rules. Do not assume every system must roll back a submission when email fails.

### 13.5. What this test does not prove

Because NotificationGateway is stubbed, the test does not prove:

- Real SMTP/provider receives the message.
- DNS, TLS, and sender domain are correct.
- Email actually arrives in the inbox.
- Provider handles quotas or bounces like the fixture.
- Email content renders properly across all clients.

These goals require contract/integration tests or dedicated end-to-end testing.

## 14. Stub and Test Double Review Process

Before merging or adding tests to the suite, review:

1. Does the stub replace the right dependency outside the test target?
2. Is the logic under test still the real implementation?
3. Do response fixtures match the contract/version?
4. Are sufficient success, negative, error, and boundary cases covered?
5. Are expected results built from an independent source?
6. Does the test verify actual outcomes on the target software?
7. Are important post-states and side effects checked?
8. Does the stub have state, and is state reset?
9. Could tests running in parallel interfere with each other?
10. Are there integration/contract tests compensating for what is stubbed?
11. Do fixtures contain secrets or real data?
12. Are test limitations documented in reports?

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Stubbing the logic under test itself | Test only tests the test double | Keep target logic real |
| Stub always returns success | Misses decline and error branches | Prepare responses per condition |
| Response does not follow contract | Faulty test or false PASS | Use schema-reviewed fixtures |
| Checking only stub response | Does not verify application handles it properly | Assert actual outcomes and post-states |
| Stub overly permissive with requests | Fails to detect app sending wrong parameters | Use mock/spy/request recorder when needed |
| Using stubs instead of integration tests | Misses real network, auth, or serialization bugs | Add contract/integration tests |
| Stateful stub not reset | Tests depend on execution order | Separate instance or explicit reset |
| Sharing mutable stub across parallel tests | Race conditions in tests and flaky results | Isolate state per test run |
| Stub simulating too much business logic | Hard to maintain and may have its own defects | Keep stub simple or use fake/sandbox |
| Retrying stub without checking side effects | Misses duplicate transactions or notifications | Check state and effect count |
| Putting credentials in fixtures | Risk of secret exposure | Use fake data and secret references |
| Not documenting what was replaced | Readers misunderstand evidence scope | Explicitly state stubbed dependencies and limits |

## 16. Practice Exercise: Stub for a Deadline-Checking Service

A SubmissionService calls DeadlineService to determine whether an assignment is still open. Hypothetical contract:

- DeadlineService returns OPEN if the current server time is no later than the deadline.
- Returns CLOSED if past the deadline.
- Returns UNAVAILABLE if the service does not respond.
- SubmissionService must not confirm a submission as successful when the deadline status is unknown.

### Questions

1. Which dependency should be replaced by a stub if the goal is to test SubmissionService?
2. Prepare at least three response fixtures.
3. For each response, what is the expected behavior of SubmissionService?
4. How do you verify the test does not merely check that the stub returns the right response?
5. When is it necessary to test the real DeadlineService or sandbox?
6. If the stub is stateful and used across multiple parallel tests, what must be controlled?

### Guided Solution

**1. Dependency:** DeadlineService is replaced with a stub; SubmissionService and submission-handling logic remain real.

**2. Fixtures:**

- OPEN with valid deadline and policy reference.
- CLOSED with a past-deadline timestamp.
- UNAVAILABLE or timeout.

**3. Expected:**

- OPEN: valid submission is saved with status SUBMITTED.
- CLOSED: submission rejected per contract; no successful submission created.
- UNAVAILABLE: returns appropriate error/pending status; does not report confirmed submission.

**4. Checking actuals:** verify SubmissionService response, submission record, status, events/notifications, and side effects. Do not merely assert the stub object contains OPEN/CLOSED.

**5. Real testing:** when the goal is to verify contract, serialization, authentication, timezone semantics, timeouts, and integration between SubmissionService and DeadlineService.

**6. Controlling state:** create separate instances per test, reset response sequences, avoid shared mutable counters, record seeds/fixtures, and ensure cleanup. If concurrency is needed, design dedicated tests with explicit synchronization.

## 17. Stub Usage Checklist

### Objective and boundaries

- [ ] Test objective is clearly written?
- [ ] Dependency to replace has been identified?
- [ ] Target logic remains the real implementation?
- [ ] Seam/interface is appropriate and does not alter semantics?
- [ ] Unit/component objectives are distinguished from integration objectives?

### Prepared responses

- [ ] Responses are based on contracts/schemas or reviewed fixtures?
- [ ] Appropriate success, decline, pending, error, and boundary cases are present?
- [ ] Request-specific or sequential behavior is clearly described?
- [ ] Stub state is reset or isolated?
- [ ] Timeouts/retries are controlled and bounded?

### Assertions and evidence

- [ ] Expected results are independent of stub responses?
- [ ] Test verifies actual outcomes of the software under test?
- [ ] Important post-states and side effects are verified?
- [ ] Request correctness is verified separately when needed?
- [ ] Evidence is tied to test ID, fixture, and run ID?

### Limitations and maintenance

- [ ] Stubbed dependencies are explicitly documented?
- [ ] Complementary contract/integration tests exist for critical boundaries?
- [ ] No secrets or real data in fixtures?
- [ ] Parallel tests do not share unintended state?
- [ ] Fixtures are updated when contracts change?
- [ ] Evidence limitations are stated in reports?

**Takeaway:** a stub replaces a dependency with prepared responses so the software under test runs under controllable conditions. Choose the right boundary, prepare responses per contract, keep target logic real, and compare actual outcomes against an independent expected result. Stubs help test many hard-to-reproduce branches, but do not prove integration with real dependencies. A trustworthy test suite combines stubbed tests with contract/integration checks at risky boundaries.
