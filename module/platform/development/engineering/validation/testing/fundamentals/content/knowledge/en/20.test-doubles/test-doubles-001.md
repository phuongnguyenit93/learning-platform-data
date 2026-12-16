# What Is a Test Double and Why Do We Sometimes Need to Replace Real Dependencies?

A ticketing service has a payment confirmation feature. When a customer clicks the buy ticket button, the application calls the payment provider, records the transaction, updates the booking, and sends a confirmation email. If every unit test called the real payment provider, tests could take several seconds, require credentials and network access, create unintended transactions, or fail because the provider is undergoing maintenance. If every test sent a real email, the test mailbox would quickly fill up and recipients could be disturbed.

In unit tests, the team can replace the payment provider with a simulated object: this object returns a payment success, decline, or timeout result according to a predefined scenario. The team can also replace the email gateway with an object that records the email content instead of sending it. These replacement objects are collectively called **test doubles**.

A test double helps test the logic of the component under test under fast, controllable, and reproducible conditions. However, it only simulates or records part of a dependency's behavior. If a mock gets the contract wrong or simulates too many internal details, tests can pass while real integration still fails.

This lesson belongs to the **Test Doubles** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It explains what a test double is, why real dependencies sometimes need to be replaced, how to distinguish dummy, stub, fake, spy, and mock, how to design replacement points, how to use them in unit tests, and what limitations to keep in mind when evaluating quality.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain what a test double is and the purpose of replacing a real dependency in testing.
2. Identify the reasons for using a test double: speed, isolation, controllability, and avoiding external side effects.
3. Distinguish dummy, stub, fake, spy, and mock by their roles.
4. Choose the right type of test double for a given testing objective.
5. Design a test seam and dependency injection to replace dependencies in a controlled way.
6. Write illustrative unit tests with stubs, fakes, spies, and mocks.
7. Avoid anti-patterns such as over-mocking, mocking too deeply, and verifying unstable implementation details.
8. Identify when to test with real dependencies using integration tests or contract tests.
9. Evaluate the reliability of test doubles and manage differences between the simulated model and the real system.

## 2. What Is a Test Double?

A **test double** is a replacement object or component used in testing to stand in for a dependency that the component under test normally interacts with. It can provide data, return predefined results, record calls, or simulate part of the dependency's behavior.

The name is inspired by a stunt double: a test double plays the role of a dependency in a testing context. It does not necessarily have to be a full replica of the real component.

For example, an OrderService component depends on:

- PaymentGateway to collect payment.
- OrderRepository to save orders.
- EmailSender to send confirmations.
- Clock to get the current time.

In a unit test, these dependencies can be replaced with test objects:

~~~text
                 Unit test
                     |
                     v
              OrderService
               /    |    \
              /     |     \
             v      v      v
       Payment    Order   Email
       double     fake    spy
~~~

The test focuses on verifying the logic of OrderService. The replacement objects provide the necessary conditions and evidence without calling the entire external system.

### 2.1. A test double is not always a mock

In everyday conversation, many people call all replacement objects mocks. In the standard testing classification, a mock is only one type of test double. Dummy, stub, fake, and spy are other forms, each with a different purpose.

Distinguishing them properly makes tests easier to read:

- A dummy is only passed in to fill a slot and is normally not used.
- A stub provides predefined answers.
- A fake has a simple implementation that actually works within the test scope.
- A spy records how an object is used so it can be inspected afterward.
- A mock allows setting expectations on interactions and verifying those expectations.

A framework may use the word "mock" for many different capabilities. When designing tests, describe the actual role of the replacement object rather than relying on the framework's API naming.

### 2.2. What is a real dependency?

A real dependency is a component that the application will use in the actual environment or at a higher testing level:

- A real database.
- A payment provider or the adapter connecting to the provider.
- An SMTP/email service.
- A message broker.
- Another service's HTTP API.
- A file system or object storage.
- The system clock.
- An identity or authentication service.

Not every dependency needs to be replaced. A unit test can use plain in-memory objects, while an integration test uses a real database in a container. The choice depends on the question that needs to be answered.

## 3. Why Do We Sometimes Need to Replace Real Dependencies?

A test double is useful when a real dependency makes testing slow, hard to control, unstable, expensive, or prone to unwanted side effects.

### 3.1. Increasing feedback speed

Calling an external service over the network can take tens or hundreds of milliseconds, or even longer when retries occur. A unit test suite with hundreds of cases will become slow if every case calls the real service.

An in-memory stub or fake typically responds much faster. The team can run unit tests frequently during development and receive early feedback.

However, speed is not the only reason. If a test needs to verify a database transaction or an HTTP contract, replacing the database/API with a fake may remove the very thing being tested.

### 3.2. Isolating the logic under test

Suppose OrderService calculates the total amount, applies discounts, and decides whether to allow confirming the order. If the test simultaneously calls the real payment gateway, database, email, and inventory services, when the test fails it will be hard to tell whether the defect lies in the pricing logic or in one of the dependencies.

Replacing dependencies allows isolating specific questions:

- Does OrderService calculate the total amount correctly?
- When payment is declined, does the order remain in an appropriate state?
- Is an email requested to be sent after the order is confirmed?

Questions about real connections, transactions, and contracts should be tested separately at the integration level.

### 3.3. Controlling rare or hard-to-reproduce scenarios

Some scenarios are difficult to trigger naturally:

- Payment provider returns a timeout.
- Database temporarily loses connection.
- Email gateway returns a 503 error.
- Message broker redelivers the same message.
- Clock advances to the exact expiration instant.
- Dependent service returns data with missing fields.

A stub can return these results according to a script. As a result, tests can verify how the component handles failures without having to make the real service fail.

### 3.4. Avoiding external side effects

A real dependency may:

- Charge real money or create live transactions.
- Send emails, SMS messages, or push notifications.
- Create data in a partner's system.
- Alter quotas or usage limits.
- Put unnecessary load on a shared service.
- Expose data if the environment or credentials are misconfigured.

Test doubles help control side effects. For example, an EmailSender spy records emails to be sent so the test can verify the recipient and content without sending real mail.

### 3.5. Reducing dependence on network and environment state

Tests that call external services can fail due to DNS, TLS, network issues, rate limits, expired credentials, or downtime. Those failures are not necessarily related to the logic under test.

Replacing dependencies helps unit tests produce more stable results. However, other tests are still needed to verify connectivity, authentication, and the contract with the real service.

### 3.6. Testing error branches and boundaries

A real payment gateway may not easily return every decline code, timeout, or abnormal state on demand for a test. A stub allows simulating each response to verify controlled error handling.

Do not simulate responses that cannot occur under the contract without a valid reason. If a test uses a wrongly assumed response, it may force code to handle an impossible situation and increase complexity.

## 4. Five Common Types of Test Doubles

### 4.1. Dummy

A **dummy** is an object passed in to satisfy a function or constructor signature, but is not used in the test. It usually exists only to fill a parameter.

For example, a report class accepts both a Logger and a Clock, while the test is checking report title formatting and does not need the logger:

~~~python
class NoOpLogger:
    def info(self, message):
        pass

    def error(self, message):
        pass

def test_report_title():
    report = ReportBuilder(
        logger=NoOpLogger(),
        clock=FixedClock("2026-12-14T10:00:00Z"),
    )

    assert report.title_for("sales") == "Sales report"
~~~

NoOpLogger is a dummy if the test does not observe or rely on logger calls. If the test needs to verify that a log entry was written, this object is no longer sufficient.

**How to recognize:** an object is passed in but does not affect the result and is not asserted on.

### 4.2. Stub

A **stub** provides predefined answers to calls made by the component under test. It helps control indirect inputs.

Example:

~~~python
class ApprovedPaymentStub:
    def charge(self, amount, currency, idempotency_key):
        return {
            "status": "approved",
            "transaction_id": "txn-test-001",
            "amount": amount,
            "currency": currency,
        }

def test_order_is_confirmed_after_approved_payment():
    payment = ApprovedPaymentStub()
    service = OrderService(payment_gateway=payment)

    result = service.checkout(
        order=sample_order(),
        idempotency_key="order-test-001",
    )

    assert result.status == "CONFIRMED"
~~~

This stub always returns an approved result. It fits tests for the successful payment flow. To test a decline or timeout branch, create a stub with the corresponding response or configure the response per test.

A stub typically answers the question: "If the dependency returns result X, how will the component under test handle it?"

### 4.3. Fake

A **fake** is a simple implementation that actually works within the scope of the test. It usually replaces a complex component with a lighter version.

For example, a real repository persists to a database; a fake repository stores records in a dictionary:

~~~python
class InMemoryOrderRepository:
    def __init__(self):
        self.orders = {}

    def save(self, order):
        self.orders[order.id] = order

    def get(self, order_id):
        return self.orders.get(order_id)

    def all(self):
        return list(self.orders.values())

def test_order_service_persists_confirmed_order():
    repository = InMemoryOrderRepository()
    payment = ApprovedPaymentStub()
    service = OrderService(
        repository=repository,
        payment_gateway=payment,
    )

    order = sample_order()
    service.checkout(order, idempotency_key="test-order-01")

    saved = repository.get(order.id)
    assert saved.status == "CONFIRMED"
~~~

A fake repository can perform real in-memory save/get operations. It helps test logic that uses the repository without needing a database. However, it does not prove that transactions, indexes, SQL, constraints, locking, or real database behavior are correct.

A fake should be simple, have clear boundaries, and be faithful enough to the contract used by the component under test. If a fake becomes almost as complex as a new database, the maintenance cost may outweigh the benefit.

### 4.4. Spy

A **spy** records calls or data passed to it so the test can inspect them after the action occurs. A spy can execute real behavior or record interactions and return a simple result.

For example, an email spy does not send emails but stores the messages:

~~~python
class EmailSpy:
    def __init__(self):
        self.sent_messages = []

    def send(self, recipient, subject, body):
        self.sent_messages.append({
            "recipient": recipient,
            "subject": subject,
            "body": body,
        })

def test_confirmation_email_is_requested_after_checkout():
    email = EmailSpy()
    service = OrderService(
        payment_gateway=ApprovedPaymentStub(),
        email_sender=email,
    )

    order = sample_order(customer_email="buyer@example.test")
    service.checkout(order, idempotency_key="test-order-02")

    assert len(email.sent_messages) == 1
    assert email.sent_messages[0]["recipient"] == "buyer@example.test"
~~~

A spy tells us which calls happened and with what arguments. In the example, the test verifies that the system requested sending one email to the right address.

A spy does not by itself prove that the email was actually sent, accepted by the provider, or delivered to the recipient's inbox. Those behaviors require integration tests or verification in an email sandbox environment.

### 4.5. Mock

A **mock** is a replacement object with preconfigured interaction expectations. The test verifies whether calls occurred the right number of times, in the right order, or with appropriate arguments according to the objective.

Example with unittest.mock:

~~~python
from unittest.mock import Mock

def test_payment_gateway_receives_expected_amount():
    payment = Mock()
    payment.charge.return_value = {
        "status": "approved",
        "transaction_id": "txn-test-002",
    }
    service = OrderService(payment_gateway=payment)
    order = sample_order(total=250_000)

    service.checkout(order, idempotency_key="test-order-03")

    payment.charge.assert_called_once_with(
        amount=250_000,
        currency="VND",
        idempotency_key="test-order-03",
    )
~~~

A mock both provides a predefined response and allows verifying interactions. In the example, the test cares that OrderService sends the exact amount, currency, and idempotency key to the gateway.

Do not verify every internal call. Only check interactions that are meaningful to the behavior or contract the test is protecting.

## 5. Comparing Dummy, Stub, Fake, Spy, and Mock

| Type | Primary Role | Provides Results? | Records Interactions? | Example |
|---|---|---:|---:|---|
| Dummy | Fills an unused parameter | Not required | No | No-op logger |
| Stub | Returns predefined results | Yes | Not necessarily | Payment always approved |
| Fake | Simple working implementation | Yes | Possibly | In-memory repository |
| Spy | Records interactions | Possibly | Yes | Email sender recording a list of messages |
| Mock | Verifies interaction expectations | Possibly | Yes | Gateway must receive one charge with the right amount |

An object can combine multiple roles. For example, a mock framework can create an object that both returns responses and records calls. Classification should be based on the purpose the test is using it for, not just the class or library name.

### 5.1. Distinguishing stub and mock

This is a pair that is frequently confused:

- A stub focuses on providing answers to drive the execution path.
- A mock focuses on verifying that interactions occurred as expected.

Example:

**Stub:** PaymentGateway returns approved to test that OrderService transitions the order to CONFIRMED.

**Mock:** PaymentGateway must receive the correct amount and idempotency key when OrderService calls charge.

A mock can be configured with responses like a stub; however, when defining the goal, ask whether the test needs to control answers or verify interactions.

### 5.2. Distinguishing fake and stub

A stub usually returns fixed answers to calls. A fake has simple working logic.

Example:

- A stub repository always returns a predefined order.
- A fake repository supports save, get, and query in memory.

A fake is useful when state needs to change with actions; a stub is useful when a specific result needs to be controlled.

### 5.3. Distinguishing spy and mock

A spy typically records what happened for the test to inspect afterward. A mock typically has declared expectations, and the framework can report an error if expectations are not met.

Example:

- A spy stores emails requested to be sent, and the test inspects the list after running.
- A mock is configured to expect exactly one send call with a specific recipient; the framework verifies the expectation.

The boundary can vary across frameworks. What matters is distinguishing passive observation recording from setting expectations.

## 6. Test Seam and Dependency Injection

To replace a dependency, the code needs a point where substitution is possible. That point is often called a **test seam**: a place where how a dependency is wired or how it behaves can be swapped in a testing context.

### 6.1. Designing through interfaces/contracts

For example, OrderService depends on a PaymentGateway contract:

~~~python
from typing import Protocol

class PaymentGateway(Protocol):
    def charge(self, amount: int, currency: str, idempotency_key: str):
        ...

class OrderService:
    def __init__(self, payment_gateway: PaymentGateway):
        self.payment_gateway = payment_gateway

    def checkout(self, order, idempotency_key):
        result = self.payment_gateway.charge(
            amount=order.total,
            currency=order.currency,
            idempotency_key=idempotency_key,
        )
        if result["status"] != "approved":
            return CheckoutResult(status="PAYMENT_FAILED")
        order.status = "CONFIRMED"
        return CheckoutResult(status="CONFIRMED")
~~~

OrderService receives its dependency via its constructor. Production can pass an adapter that connects to the provider; unit tests can pass a stub or mock. Business logic does not need to know the concrete implementation.

### 6.2. Dependency injection

**Dependency injection (DI)** is the practice of providing dependencies from the outside instead of letting a class instantiate and manage all its dependencies internally.

Common approaches:

- Constructor injection: passing dependencies when creating the object.
- Parameter injection: passing dependencies into the function that needs them.
- Setter/property injection: replacing dependencies after creating the object, if the design permits.
- Container/wiring: a composition root or dependency container creates and wires implementations.

Constructor injection is usually easy to see and easy to test because dependencies are declared explicitly. There is no need to put every function into a complex DI framework; objects can be passed directly.

### 6.3. Why not create real dependencies inside logic?

Example of a hard-to-test design:

~~~python
class OrderService:
    def checkout(self, order):
        gateway = RealPaymentGateway(api_key=load_secret())
        return gateway.charge(order.total)
~~~

Every call to checkout instantiates the real gateway. Tests have difficulty swapping the gateway without tampering with global state or patching the concrete implementation.

A more testable design:

~~~python
class OrderService:
    def __init__(self, payment_gateway):
        self.payment_gateway = payment_gateway

    def checkout(self, order):
        return self.payment_gateway.charge(order.total)
~~~

The application's composition root decides to use the real adapter; tests decide to use a test double.

### 6.4. Do not create abstractions just to mock

Not every function or class needs its own interface. If a pure function takes inputs and returns outputs, it can be tested directly without mocks. An abstraction should reflect a meaningful boundary: network, persistence, clock, message bus, filesystem, or an independent capability.

Creating too many interfaces merely to swap them in tests can complicate the design, increase indirection layers, and make code harder to understand.

## 7. End-to-End Example: Testing OrderService

Suppose OrderService has the following responsibilities:

1. Receive an order.
2. Call the payment gateway.
3. If payment is accepted, save the CONFIRMED state.
4. Request sending a confirmation email.
5. Return the checkout result.

Dependencies:

- PaymentGateway.
- OrderRepository.
- EmailSender.

### 7.1. Testing the successful payment flow

Objective: verify that when the gateway returns approved, the order is confirmed and an email is requested to be sent.

Test doubles:

- Stub for payment to control the response.
- Fake repository to inspect the persisted state.
- Spy email to inspect the requested content/recipient.

~~~python
def test_successful_checkout_confirms_order_and_requests_email():
    payment = ApprovedPaymentStub()
    repository = InMemoryOrderRepository()
    email = EmailSpy()
    service = OrderService(
        payment_gateway=payment,
        repository=repository,
        email_sender=email,
    )
    order = sample_order(customer_email="buyer@example.test")

    result = service.checkout(order, idempotency_key="order-100")

    assert result.status == "CONFIRMED"
    assert repository.get(order.id).status == "CONFIRMED"
    assert len(email.sent_messages) == 1
    assert email.sent_messages[0]["recipient"] == "buyer@example.test"
~~~

The test verifies important business outcomes. It does not verify the real database connection, payment provider, or SMTP server; those parts require other test levels.

### 7.2. Testing declined payment

Objective: when payment is declined, the order is not confirmed and no success confirmation email is sent.

~~~python
class DeclinedPaymentStub:
    def charge(self, amount, currency, idempotency_key):
        return {
            "status": "declined",
            "reason": "insufficient_funds",
        }

def test_declined_payment_does_not_confirm_order():
    payment = DeclinedPaymentStub()
    repository = InMemoryOrderRepository()
    email = EmailSpy()
    service = OrderService(payment, repository, email)
    order = sample_order()

    result = service.checkout(order, idempotency_key="order-101")

    assert result.status == "PAYMENT_FAILED"
    assert repository.get(order.id).status != "CONFIRMED"
    assert email.sent_messages == []
~~~

This is a stub with a decline scenario. Expected results must match real policy: the system might keep the order in PENDING, PAYMENT_FAILED, or another defined state.

### 7.3. Testing timeout

A stub can simulate a timeout:

~~~python
class TimeoutPaymentStub:
    def charge(self, amount, currency, idempotency_key):
        raise TimeoutError("payment provider timeout")
~~~

The test needs to establish what OrderService must do:

- Is the order state kept as PENDING?
- Does it retry, and under what retry policy?
- Is the idempotency key preserved?
- Is an indeterminate outcome state recorded?
- Is a confirmation email sent or not?

Do not guess the answer. Expected results should be based on the payment contract and the rules for handling indeterminate transactions.

## 8. Using Mocks to Verify Interactions

A mock is suitable when interaction with a dependency is part of the behavior that needs protection. For example, the application must send the exact amount or must not call email when payment is declined.

### 8.1. Checking arguments

~~~python
from unittest.mock import Mock

def test_checkout_passes_order_amount_to_gateway():
    gateway = Mock()
    gateway.charge.return_value = {"status": "approved"}
    service = OrderService(payment_gateway=gateway)
    order = sample_order(total=425_000)

    service.checkout(order, idempotency_key="order-102")

    gateway.charge.assert_called_once()
    args, kwargs = gateway.charge.call_args
    assert kwargs["amount"] == 425_000
    assert kwargs["currency"] == "VND"
~~~

If amount is part of the payment contract, checking arguments is reasonable. If a test also checks the call order of every internal helper not in the contract, it may be too coupled to the implementation.

### 8.2. Checking call counts

For example, the same request might be retried. We need to determine what the contract requires:

- Do not retry on certain types of errors.
- Retry up to a specified maximum number of attempts.
- Use the same idempotency key when retrying.
- Do not submit multiple logical transactions.

A mock can verify the number of gateway calls, but the number of calls does not always equal the number of transactions recorded by the provider. Integration tests with a sandbox need to verify the semantics of the adapter/provider.

### 8.3. Checking that a dependency was not called

For example, if payment is declined, do not send a confirmation email:

~~~python
def test_declined_payment_does_not_send_confirmation():
    gateway = Mock()
    gateway.charge.return_value = {"status": "declined"}
    email = Mock()
    service = OrderService(
        payment_gateway=gateway,
        email_sender=email,
    )

    service.checkout(sample_order(), idempotency_key="order-103")

    email.send.assert_not_called()
~~~

Verifying non-invocation is useful when a side effect must not happen. However, do not assert that every dependency was not called if it is unrelated to the objective.

### 8.4. Checking call order when meaningful

Order should only be verified when required by a contract or invariant. For example, the system must record the payment result before issuing tickets. If the order is merely an implementation detail that can change without affecting behavior, do not lock tests to that order.

## 9. Choosing the Right Test Double

Start from the question that needs to be answered.

| Testing Objective | Usually Suitable Choice |
|---|---|
| Need to fill an unused parameter | Dummy |
| Need to control a dependency's response | Stub |
| Need simple working state | Fake |
| Need to record what was called | Spy |
| Need to verify interactions against expectations | Mock |
| Need to test SQL/transactions/indexes | Real database in an integration test |
| Need to verify HTTP auth/schema/TLS | Adapter and service sandbox/contract test |
| Need to verify email provider accepts messages | Email sandbox or integration test |
| Need to check compatibility with a provider | Contract test and controlled integration test |

### 9.1. Selection rules

1. Choose the simplest type that meets the objective.
2. Use a stub to control responses.
3. Use a fake when state and real in-memory operations are needed.
4. Use a spy when requested side effects need to be observed.
5. Use a mock when interaction is an important part of the contract.
6. Use real dependencies at the integration level when verifying what replacements cannot prove.

### 9.2. Do not replace everything out of habit

If a test checks a pure summation function, there is no need to mock the calculator or mock every internal function. Calling the function directly and checking its output is usually simpler and more reliable.

If a test checks repository transactions, an in-memory fake cannot prove that database rollback works properly. Use a real database in an integration test.

## 10. Test Doubles and Testing Levels

Test doubles appear most frequently in unit tests, but they can also be used in component tests or integration tests when a specific dependency needs to be replaced.

### 10.1. Unit tests

The goal is to test small units of logic in isolation:

- Replace HTTP clients with stubs/mocks.
- Replace repositories with fakes.
- Replace the clock with a fixed/fake clock.
- Replace message publishers with spies.

Unit tests should be fast and focused. There is no need to boot the entire system if the question only concerns the logic of one class.

### 10.2. Component tests

Test a larger component with some dependencies replaced:

- Booking service using a fake payment provider.
- Message worker using a fake broker.
- API handler using a fake repository.

The component boundary and what gets replaced must be defined. If the goal is to test serialization or database mapping, replacing that part may strip away the value of the test.

### 10.3. Integration tests

Test components when connected for real:

- Repository with a real database.
- Adapter with a contract-based mock HTTP server or sandbox.
- Producer/consumer with a message broker.
- Transactions across services.

Test doubles can still be used for out-of-scope dependencies, but at least some integration tests are needed to verify real connections at important boundaries.

### 10.4. System and end-to-end tests

At the system level, keep a suite of tests running through critical flows with representative integrated components. Replacing all dependencies with mocks turns a system test into a test of a fake model and no longer proves real system behavior.

### 10.5. Testing pyramid

~~~text
             /\
            /  \        Few system/E2E tests
           /----\       Many real components
          /      \
         /--------\     Integration/contract tests
        /          \    Verify boundaries
       /------------\
      /              \  Many unit tests
     /________________\ Fast, isolated, using appropriate doubles
~~~

This is a common mental model, not a mandatory ratio. Each project needs to balance according to architecture, risk, and maintenance cost.

## 11. Test Doubles for Time, Network, and External Systems

### 11.1. Clock double

Code that calls the system clock directly can be hard to test for deadlines:

~~~python
from datetime import datetime, timezone

class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant

def is_expired(expires_at, clock):
    return clock.now() >= expires_at

def test_booking_expires_at_deadline():
    deadline = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)
    clock = FixedClock(deadline)

    assert is_expired(deadline, clock) is True
~~~

FixedClock makes it possible to test accurately before, at, and after the deadline without waiting in real time. In system tests, clock and scheduler integration still need verification if that is a risk.

### 11.2. HTTP stub server

When testing an HTTP adapter, a simulated server can return responses by scenario:

- 200 with valid payload.
- 400/422 according to contract.
- 429 with Retry-After.
- 500/503.
- Slow response or connection reset.
- Payload missing fields or having wrong types.

An HTTP stub server verifies how the adapter sends requests and handles responses. It does not prove that the real provider is up or that the contract between the two sides remains compatible if the stub is not kept in sync with the contract.

### 11.3. Fake message publisher

A fake publisher can store published messages in memory:

~~~python
class InMemoryPublisher:
    def __init__(self):
        self.messages = []

    def publish(self, topic, payload, key=None):
        self.messages.append({
            "topic": topic,
            "payload": payload,
            "key": key,
        })
~~~

Tests can verify that events are created with the right content and key. It does not prove that the real broker persists messages durably, routes properly, preserves order, or handles redelivery.

## 12. Limitations of Test Doubles

Test doubles make tests controllable, but they create a gap between the test environment and the real dependency.

### 12.1. Doubles can model the contract inaccurately

If a stub returns a response different from the real API, tests may pass while the application fails against the provider.

For example, a stub always returns a transaction_id field, while the real API might return it inside a nested object or only when the transaction succeeds. The adapter could end up tested against a nonexistent contract.

**How to mitigate:** use versioned contracts, contract tests, schema validation, and some integration tests with a sandbox/real provider.

### 12.2. Fakes can differ from real behavior

An in-memory repository may not support transaction isolation, constraints, collation, locking, or query semantics like a database. A test passing on a fake does not prove SQL executes properly.

**How to mitigate:** keep integration tests with a real database for critical queries, transactions, and constraints.

### 12.3. Over-mocking can test implementation instead of behavior

If tests assert every internal call, a behavior-preserving refactor will still cause a wave of test failures.

**How to mitigate:** prefer state verification and observable outcomes; only verify interactions meaningful to the contract or side effects.

### 12.4. Mocks do not test dependency quality

A mock payment gateway returning approved does not prove the payment provider processes transactions correctly. A mock email sender recording messages does not prove emails are delivered. A mock database returning records does not prove queries and schemas are valid.

**How to mitigate:** identify boundaries that need to be verified using integration, contract, or sandbox tests.

### 12.5. Test doubles can hide timing and concurrency bugs

Synchronous in-memory fakes usually do not reflect latency, retries, race conditions, and failures of distributed systems.

**How to mitigate:** add tests with concurrency, network faults, and real/simulated dependencies at the appropriate level. Test doubles can simulate certain failures, but cannot replace every distributed test.

### 12.6. Maintenance cost increases

When APIs change, stubs/fakes/mocks may need updating. If they are written in scattered places and simulate many details, the team will have to edit many files.

**How to mitigate:** use builders/helpers at appropriate boundaries, manage contracts, avoid mocking internal implementations, and review doubles like production code.

## 13. Common Anti-Patterns

### 13.1. Over-mocking

**Over-mocking** is replacing so many components with mocks that tests only verify that mocks were called according to a preprogrammed script.

Consequences:

- Real logic is not tested enough.
- Tests break easily during refactoring.
- Long, hard-to-understand setup.
- Tests pass even though components cannot integrate in real life.

Solution: only replace dependencies outside the target boundary; keep the logic under test real; verify important state/output.

### 13.2. Mocking implementation details

Do not mock a private helper or assert an exact internal call sequence if it is not part of the contract.

For example, a test requires calculate_tax() to be called exactly once solely because the current code uses that helper. If a refactor moves the calculation to a different pure function without changing output, the test should not fail.

### 13.3. Shared mutable mock

A global mock shared across multiple tests can retain call history or configured responses from earlier tests.

Solution:

- Create fresh doubles for each test.
- Reset state intentionally.
- Avoid mutable global fixtures unless there is a reason.
- Ensure parallel tests do not write to shared call history.

### 13.4. Overly complex fake

A fake repository can gradually accumulate a query language, transaction manager, and concurrency semantics, becoming a second database that behaves differently from the real one.

Solution: keep fakes small in scope; if database semantics need testing, use a real database in integration tests.

### 13.5. Stubs unable to detect wrong interactions

A stub that always returns approved may let tests pass even when the service calls charge with the wrong amount or calls it multiple times. If amount/call count is part of the goal, add a spy/mock or boundary assertion.

### 13.6. Mocks without an independent oracle

If expectations in a mock are copied from the implementation under test, the test can reaffirm the exact same defect. Expected results must come from requirements, contracts, or independent rules.

### 13.7. Using mocks to replace integration testing

Mocking every service in a test labeled end-to-end does not make it an E2E test. Name the level accurately and state which dependencies are real and which are doubles.

## 14. Designing Meaningful Tests: State Verification and Interaction Verification

Two common verification approaches:

- **State verification:** checking state/outcomes after an action.
- **Interaction verification:** checking whether an interaction happened as expected.

### 14.1. State verification

Examples:

- Order transitions to CONFIRMED.
- Repository contains an order with the correct total.
- Booking does not issue a ticket when payment is declined.
- Logical transaction count remains one after duplicate callbacks.

State verification is usually less coupled to implementation details when state is observed through an appropriate contract.

### 14.2. Interaction verification

Examples:

- Payment gateway receives the exact amount and idempotency key.
- Email sender is asked to send a message after confirmation.
- Refund is not called when the transaction has not been paid.
- Event publisher emits the right event type when state changes.

Interaction verification is appropriate when a call or side effect is part of the behavior to protect.

### 14.3. Selective combination

For example, a successful checkout test can check:

1. Return result is CONFIRMED.
2. Repository saves the order in CONFIRMED state.
3. Payment gateway receives the right amount.
4. Email is requested to be sent to the right recipient.

These are direct observations serving the objective. There is no need to assert every internal function ran in its current order.

## 15. Contract Tests and Controlling Drift Between Doubles and Real Systems

A common issue is that test doubles are written from developer assumptions and gradually diverge from the real contract. **Contract testing** helps verify that both communicating sides still adhere to the defined contract.

### 15.1. What should a contract cover?

For an HTTP API or provider, a contract may define:

- Method, path, and headers.
- Request schema and required fields.
- Response schema and data types.
- Status codes and semantics.
- Authentication/authorization.
- Error format.
- Retry, timeout, and idempotency behavior.
- Versioning and compatibility.

### 15.2. Consumer/provider contracts

The consumer is the component calling the API; the provider is the component providing the API. Contract tests can verify:

- The consumer only relies on guaranteed fields.
- The provider returns the published schema and semantics.
- Contract changes do not silently break the consumer.

Mocks/stubs can be generated from the contract or verified against the contract. This reduces the risk of test doubles defining an API that does not match reality.

### 15.3. Integration tests are still necessary

Contract tests do not necessarily verify every operational factor such as TLS, DNS, real credentials, network policy, rate limits, or end-to-end transactions. Some integration tests with a sandbox or integration environment still need to be maintained for risky boundaries.

## 16. Process for Creating and Reviewing Test Doubles

### 16.1. Before creating

1. Identify the test objective and the component under test.
2. Identify which dependencies are out of scope.
3. Read the dependency's interface/contract.
4. Identify responses, failures, and side effects to control.
5. Choose dummy, stub, fake, spy, or mock.
6. Identify what still needs real testing at the integration level.

### 16.2. When implementing

- Use dependency injection or clear test seams.
- Keep the double simple.
- Only implement behavior needed for the test.
- Do not embed real secrets or credentials.
- Ensure double state is reset between tests.
- Name it to reflect its role and scenario.
- Document clearly what is simulated.

### 16.3. When reviewing

Ask:

- Does the double reflect the required contract accurately?
- Are important error branches simulated?
- Is the test checking behavior or implementation details?
- Could a simpler fake/stub be used?
- Is there anything that should be tested with a real dependency?
- Can tests run independently and in parallel?
- Does the double have shared state or hidden side effects?
- When the contract changes, does the team know which tests to update?

## 17. Examples of Choosing Doubles by Scenario

| Scenario | Suggested Double | What the Test Needs to Verify |
|---|---|---|
| Test order handling when payment is approved | Stub | Order is confirmed according to rules |
| Test saving order in service logic | Fake repository | State and data are saved correctly within logic scope |
| Test sending confirmation email | Spy | Email is requested with correct recipient/content |
| Test payment receives exact amount | Mock | Gateway call complies with contract |
| Test unused logger | Dummy | No objective to test logging |
| Test booking expiration | Fixed clock/fake clock | Behavior before, at, and after deadline |
| Test SQL queries and rollback | Real database | Transactions and constraints work properly |
| Test HTTP adapter request serialization | Stub HTTP server | Request/response matches contract |
| Test real provider accepting sandbox transaction | Sandbox provider | Real integration with provider |

## 18. Practice Exercises

### Exercise 1 – Classifying a test double

An object is only passed into a constructor and is never called in the test. What type is it?

**Answer:** Dummy. It fills a parameter but does not participate in the verification.

### Exercise 2 – Choosing stub or mock

You need to test that OrderService transitions to PAYMENT_FAILED when the gateway returns declined. Which type should you use?

**Hint:** A stub is enough to control the declined response. If you also need to verify that the amount or idempotency key was sent correctly, add interaction verification with a mock/spy.

### Exercise 3 – Choosing fake or real database

A test needs to verify that a repository query uses the right index and transaction rollback. Is an in-memory fake enough?

**Answer:** No. An integration test with a real database or equivalent database environment is needed to verify query, index, and transaction semantics.

### Exercise 4 – Detecting over-mocking

A test mocks 12 internal helpers of OrderService and asserts the order of all calls. After a refactor that does not change output, the test fails. What is the issue?

**Hint:** The test is locked onto implementation details. Reduce mocks, keep logic real, and verify output/state along with meaningful interactions at boundaries.

### Exercise 5 – Checking side effects

When payment is declined, the confirmation email must not be sent. Propose how to test this.

**Hint:** Use an EmailSender spy or mock, configure the payment stub to return declined, execute checkout, and verify there is no call to send the confirmation email.

### Exercise 6 – Testing timeout

A payment provider may time out after receiving a request. What should the test double simulate and where should expected results come from?

**Hint:** Simulate timeout and possibly the indeterminate transaction outcome scenario. Expected results come from the approved payment contract/policy for retry, idempotency, and reconciliation.

### Exercise 7 – Identifying a fake that violates the contract

A fake repository allows saving an order missing customer ID, whereas the real database has a required foreign key. What can happen?

**Answer:** Unit tests can pass while real integration fails. The fake should reflect important constraints or tests must include integration with a real database.

### Exercise 8 – Identifying test level

A test uses a mock for payment, a fake repository, and an email spy. Can it be called an end-to-end test?

**Answer:** No. This is usually a unit/component test depending on the scope of logic tested. Test doubles replace boundaries, so the test does not prove end-to-end integration with real payment, database, and email systems.

### Exercise 9 – Designing a replacement point

A class creates an HTTP client internally and reads credentials directly in its constructor. Propose changes to make it easier to test.

**Hint:** Extract the HTTP adapter as a dependency, pass it via constructor or composition root; manage secrets externally; pass a stub/mock in unit tests, and verify the real adapter in integration tests.

## 19. Test Doubles Usage Checklist

- [ ] Test objective and component boundary are defined.
- [ ] There is a clear reason to replace the real dependency.
- [ ] Right role chosen: dummy, stub, fake, spy, or mock.
- [ ] Double reflects the necessary contract and does not over-simulate.
- [ ] Dependency is replaced via a clear test seam/DI.
- [ ] Expected results have an independent basis.
- [ ] Mocks only verify interactions meaningful to behavior/contract.
- [ ] State of fakes/spies/mocks is isolated and reset between tests.
- [ ] No real credentials used or unintended side effects created.
- [ ] Tests do not depend on execution order or shared state.
- [ ] Integration/contract tests exist for critical boundaries.
- [ ] Fakes are not used to draw conclusions about real databases/networks/providers.
- [ ] Test doubles are updated when contracts change.
- [ ] Reports clearly state which dependencies are real and which are replaced.

## 20. Summary

**A test double is an object that replaces a dependency in testing to create controllable, isolated, and reproducible conditions.** Dummies fill parameters; stubs return predefined answers; fakes have simple implementations; spies record interactions; mocks verify interaction expectations.

Choose the simplest type that fits the objective, create clear replacement points with dependency injection, and keep the logic under test real. Use test doubles to test error branches, avoid side effects, and speed up feedback, but do not over-mock to the point where tests only confirm the current implementation.

Test doubles do not prove that real dependencies work properly. A fake repository does not replace database transaction testing; a mock payment does not prove the provider collects money; an email spy does not prove mail is delivered. Supplement them with contract/integration tests at risky boundaries and clearly state the limitations of each piece of evidence. Reliable tests answer the right questions with appropriate isolation and real verification where needed.
