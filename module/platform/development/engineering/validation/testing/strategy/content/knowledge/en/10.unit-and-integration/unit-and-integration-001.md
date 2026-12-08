# Defining Units of Behavior and Isolation Boundaries

Designing unit tests and integration tests starts with an important decision: which behavior does the team want to verify, and which components must be controlled to reach a reliable conclusion? If the chosen unit is too small, tests easily become tightly coupled to implementation details and have to be modified repeatedly when the code is refactored. If the chosen scope is too broad, tests become slow, environment-dependent, and hard to diagnose when they fail.

The goal is to choose a **meaningful unit of behavior** and define the right **isolation boundary** around it. Unit tests focus on the behavior that a unit is responsible for. Integration tests verify that components collaborate properly at boundaries where failures can occur, such as databases, queues, APIs, or adapters. The two types of tests complement each other with evidence in the testing strategy.

## 1. A Test Unit Is the Unit of Behavior to Verify

In unit testing, a "unit" does not always have to be a method or a class. It is the smallest meaningful scope for the testing question being asked. Depending on the software design, that unit can be:

- A pure function performing a calculation or data transformation.
- A domain object maintaining rules and invariants.
- A service class orchestrating a behavior through collaborators.
- A small module providing an interface with clear responsibilities.

What matters is that the test can describe observable behavior: initial conditions, action, expected outcome, and relevant side effects. For example, instead of separately checking how many times the `calculateDiscount()` method was called, the team can verify that an eligible order receives the correct discount amount and an ineligible order keeps its original total.

One method may contain multiple business branches, while one behavior may span multiple methods. Therefore, using the number of methods as the measure of a test unit often leads to an arbitrary, meaningless division of scope.

### Start from Responsibility and Behavior

To choose a unit, consider:

1. **Responsibility:** which component is responsible for the rule or decision being tested?
2. **Inputs and state:** which initial conditions affect the behavior?
3. **Observable outcome:** which output, new state, or side effect proves the behavior is correct?
4. **Dependencies:** which objects or systems does that component need to collaborate with?
5. **Failure scope:** if the test fails, can the team determine relatively clearly whether the defect belongs to the logic under test or an external dependency?

For example, the rule for applying a discount code may belong to `DiscountPolicy`. The unit of behavior to verify is the discount decision based on expiration date, order value, and customer tier. This rule can be tested directly with input data and expected results, without standing up the entire ordering system.

## 2. Distinguishing Unit Testing from Integration Testing

Unit testing and integration testing differ primarily in scope and evidence goals.

| Criterion | Unit Testing | Integration Testing |
| --- | --- | --- |
| Scope | A unit of behavior or a small group with clear boundaries | Two or more components collaborating across an interface or infrastructure |
| Goal | Verify the logic and responsibility of the unit | Verify interaction, data mapping, protocol, and semantics between components |
| Dependencies | Usually controlled or replaced when isolation is needed | Usually uses at least one real dependency at the boundary being verified |
| Speed and stability | Usually fast with minimal environment dependency | Usually slower and dependent on configuration, infrastructure, or services |
| Typical defects found | Incorrect business rules, boundary handling, wrong state transitions | Schema, mapping, transaction, query, ordering, or error-handling defects between components |
| Concluding question | Does the unit fulfill its responsibility correctly? | Do the components collaborate properly under the tested conditions? |

A test that makes an automated HTTP API call is not automatically a unit test. If it boots the application and verifies that data is written to a real database, it is usually an integration test or a service test. The naming should reflect the actual scope, not merely how the test is automated.

Unit tests can use multiple real in-memory objects if they are lightweight, deterministic, and do not introduce unintended dependencies. Conversely, integration tests can use some simulated services, provided the team clearly identifies which boundary is being verified with real components.

## 3. Identifying Isolation Boundaries

An isolation boundary is the point where the team controls how the unit under test interacts with its collaborators. The purpose is to keep the test focused on the target behavior, produce repeatable results, and avoid interference from unrelated factors.

Boundaries commonly appear at:

- **External system communication:** HTTP APIs, payment services, identity providers, shipping, or notifications.
- **Storage:** databases, caches, files, or object stores.
- **Asynchronous messaging:** queues, brokers, event buses, and consumers/producers.
- **Sources of nondeterminism:** system clocks, random numbers, ID generation, or environment configuration.
- **Out-of-process side effects:** sending emails, writing files, calling hardware devices, or mutating shared resources.

Not every collaborator needs to be replaced. A value object, pure calculation, or simple domain rule should usually be used directly because it is part of the behavior being verified. Over-isolating can cause tests to verify only mocks configured according to the author's own assumptions.

### What to Isolate and What to Keep Real?

Before replacing a dependency, ask yourself:

- Is this dependency part of the behavior that the test needs to draw conclusions about?
- Does it produce out-of-process side effects, or is it slow, unstable, or hard to set up?
- Can a lightweight, deterministic real object be used without making the test environment-dependent?
- If replaced with a test double, what does the test still verify and what is left unverified?

For example, when testing discount rules, `Money`, `OrderLine`, and `DiscountPolicy` can be real objects. If `CheckoutService` calls an external `PaymentGateway`, the gateway can be replaced with a test double to simulate success, decline, or timeout. This test verifies how the service orchestrates and reacts, not the provider's API.

## 4. Types of Test Doubles and How to Use Them

A test double is a substitute object used in testing to control or observe interactions with a collaborator. Common types serve different purposes:

| Type | Purpose | Example |
| --- | --- | --- |
| Dummy | Passed in to satisfy a signature but not used in the tested behavior | A parameter object unnecessary for the case under test |
| Stub | Returns predefined data or results | An order repository returning a known order when queried |
| Fake | Has a simple working implementation but does not use production technology | An in-memory repository used to test application logic |
| Spy | Records how it was called so interactions can be inspected | Recording emitted events or sent notifications |
| Mock | Has interaction expectations and verifies calls or arguments | Verifying the gateway receives the exact amount and order ID |

In practice, a library may use a single object for multiple roles. What matters is understanding its purpose. A stub supplies responses; a mock checks interactions; a fake simulates part of a behavior. Not every substitute object should be called a mock.

### When to Use a Stub or Fake?

Use a stub when the unit needs a specific response to exercise a behavioral branch. For example, `PaymentGateway` returns `DECLINED` to verify that the service marks the payment as failed and does not confirm the order.

Use a fake when you need a lightweight implementation with useful behavior. For example, `InMemoryOrderRepository` can store orders in memory to test an application service that adds, finds, and updates orders. A fake keeps tests fast, though it does not verify SQL queries, transactions, or real database constraints.

### When to Use a Mock or Spy?

Use a mock when the interaction is part of the behavioral contract to verify. For example, when payment fails, the service must not publish an `OrderPaid` event. When payment succeeds, the service must send the exact order ID and amount to the gateway.

A spy is useful when you need to observe side effects while keeping most of the real object's behavior. However, verifying too many internal calls or call orders without business meaning couples tests tightly to the implementation structure.

### Avoid Mocking Everything

If every object is replaced with a mock, tests may run very fast without proving that the real objects work together properly. Mocks often reflect expectations set by the author; when the real contract changes, mocks can continue responding according to outdated assumptions.

Prefer real domain objects and lightweight components. Only replace dependencies when isolation provides clear value, such as controlling errors, time, data, or external system side effects.

## 5. Example: Testing Payment Service Behavior

Suppose `CheckoutService` is responsible for orchestrating payment. It uses `OrderRepository` to read and update orders, `PaymentGateway` to create transactions, and `EventPublisher` to emit events after a successful payment.

We want to verify the behavior: when the gateway confirms payment, the order transitions to `PAID` and an `OrderPaid` event is published with the right order ID.

```java
public class CheckoutService {
    private final OrderRepository orders;
    private final PaymentGateway gateway;
    private final EventPublisher events;

    public CheckoutService(
            OrderRepository orders,
            PaymentGateway gateway,
            EventPublisher events) {
        this.orders = orders;
        this.gateway = gateway;
        this.events = events;
    }

    public void checkout(String orderId) {
        Order order = orders.findById(orderId);
        PaymentResult result = gateway.charge(
            order.id(), order.total()
        );

        if (result.approved()) {
            order.markPaid(result.paymentId());
            orders.save(order);
            events.publish(new OrderPaid(order.id()));
        }
    }
}
```

In a unit test, you can use a real in-memory order, a stub for the gateway, and a spy or mock for the repository and publisher. The test should focus on business outcomes and meaningful interactions:

```java
@Test
void approvedPaymentMarksOrderPaidAndPublishesEvent() {
    Order order = Order.open("ORD-42", Money.of(12500, "VND"));
    OrderRepository orders = new InMemoryOrderRepository(order);
    PaymentGateway gateway = (orderId, amount) ->
        PaymentResult.approved("PAY-9");
    RecordingEventPublisher events = new RecordingEventPublisher();

    CheckoutService service =
        new CheckoutService(orders, gateway, events);

    service.checkout("ORD-42");

    assertEquals(OrderStatus.PAID,
        orders.findById("ORD-42").status());
    assertEquals(1, events.eventsOfType(OrderPaid.class).size());
}
```

This is illustrative code; how money, repositories, and publishers are constructed should match the actual application model. The test verifies the order status and recorded events. Another test should verify that when the gateway declines payment, the order does not transition to `PAID` and no success event is published.

The test above does not yet prove that data is durably persisted in a real database, that transactions behave properly, or that messages are delivered by a broker. Those questions belong to integration testing.

## 6. When Should Real Dependencies Be Kept?

Keep a real dependency when its own behavior is an important part of the evidence to collect and it can be set up reliably.

For example:

- Use a real database in repository tests to verify SQL, mappings, constraints, transactions, and migrations.
- Use a real broker in producer/consumer tests to verify configuration, serialization, acknowledgements, and duplicate message handling if that is a risk to test.
- Use a local HTTP server or sandbox service in adapter tests to verify protocol, headers, timeouts, parsing, and error mapping.
- Use a fake or controllable clock in time-based logic tests to check expirations, schedules, and state transition timestamps.

It is not necessary to connect to production or real external systems. You can use containers, test services, local servers, or sandboxes. What is essential is that the real component sits at the exact boundary being verified.

## 7. Designing Integration Tests by Boundary

Integration tests should target places where incompatibility risks exist or where semantics cannot be verified by test doubles.

### Database Integration

Test repositories or adapters against the actual database engine in a test environment. Cases may include:

- Saving and reading back data with accurate types, formats, and null values.
- Unique constraints, foreign keys, check constraints, and delete/update rules.
- Transaction commit or rollback when a step fails.
- Queries, sorting, pagination, and boundary data handling.
- Migrations from previous schema versions and deployment compatibility.

An in-memory fake repository cannot prove that SQL or transactions work properly on a production database. Conversely, you do not need a real database for every application logic test; choose the right question to verify.

### HTTP or API Integration

Testing adapters against a local server or sandbox can verify:

- Request method, path, headers, and body.
- Serialization, encoding, units, and data formats.
- How success and error responses are parsed.
- Timeouts, dropped connections, retries, and invalid response handling.
- Version compatibility and communication contracts.

Mocking an HTTP client can help test how the application reacts to specific responses. However, contract or integration tests are still needed to detect mismatches between client and provider.

### Queue and Event Integration

Test producers and consumers against a broker or integration environment to verify:

- Topic/queue names, schemas, and message versions.
- Serialization/deserialization and metadata.
- Acknowledgements, retries, dead-letter queues, and error handling.
- Duplicate, out-of-order, or late-arriving messages.
- Idempotency and state updates when a consumer reprocesses a message.

A test that invokes a message handler function directly does not verify that the broker delivers or durably stores messages under the real configuration. Integration tests must be chosen for broker-dependent properties.

## 8. Choosing Boundaries by Risk and Cost

There is no rule that every dependency must be mocked or every dependency must be real. The decision must balance evidence reliability, execution speed, stability, setup cost, and diagnosability.

| Situation | Usually Suitable Choice | Reason |
| --- | --- | --- |
| Pure domain logic, simple data | Use real objects | This is the exact behavior to verify, with few external dependencies |
| Dependency returning controllable data | Stub or fake | Creates deterministic conditions and focuses on the unit's decision |
| Dependency with external side effects or instability | Test double in unit tests | Avoids sending notifications, charging money, or calling real services on every run |
| Need to verify SQL, transactions, or schemas | Real storage component in integration tests | Test doubles cannot verify infrastructure behavior |
| Need to verify API protocol or schema | Test server, sandbox, or contract tests | Verifies the actual communication boundary |
| Need to test an entire critical business flow | Selective integration or system tests | Multiple components must collaborate to produce the final outcome |

The higher the risk at a boundary, the more direct evidence is needed at that boundary. For example, if a transaction bug could lose money or create duplicate orders, testing with a real database and test payment service is more valuable than only verifying that a mock was called.

## 9. Signs That Test Boundaries Are Misplaced

Tests may be isolating at the wrong boundary if these signs appear:

- **Tests break after refactoring even though behavior did not change:** tests may depend too heavily on method names, call ordering, or internal structure.
- **One test requires too many mocks:** the unit may be taking on too many responsibilities or dependency boundaries are unclear.
- **Tests only verify calls without verifying outcomes:** the team may be testing implementation rather than meaningful behavior.
- **Unit tests fail due to external environments:** an un-isolated dependency is making tests slow or flaky.
- **The unit test suite always passes while integration breaks frequently:** tests may be missing at data, protocol, or configuration boundaries.
- **Integration tests are too large and hard to diagnose:** scope needs to be split along clear responsibility boundaries, or component tests should be added to narrow down failures.
- **Fakes diverge far from production behavior:** substitute implementations may hide differences in transactions, ordering, concurrency, or error handling.

When encountering these signs, review the behavior to verify, the unit's responsibilities, and the type of evidence that is missing. Do not simply add more mocks or increase test counts without examining the root cause.

## 10. Keeping Tests Independent, Deterministic, and Diagnosable

A useful test suite needs stable and explainable results. The following principles help reduce false failures and maintenance overhead:

- **Each test prepares its own data:** avoid depending on execution order or data created by other tests.
- **Clean up resources:** close connections, delete temporary data, and release ports and shared resources.
- **Control time and randomness:** use fake clocks, deterministic seeds, or recorded inputs when needed.
- **Avoid unnecessary network dependencies:** unit tests should not call production services or the Internet.
- **Use behavior-describing test names:** names should indicate conditions and expected outcomes.
- **Verify what matters:** assertions should check meaningful outcomes or state; avoid checking excessive non-contract details.
- **Preserve evidence on failure:** error messages should indicate relevant data, conditions, versions, or boundaries.

For integration tests, create reproducible environments, use isolated data per run, and record service versions, schemas, and configurations. If environments are shared, control data collisions and cross-run side effects.

## 11. Practical Workflow for Choosing Units and Boundaries

You can apply the following workflow when adding or changing a behavior:

1. **Describe the behavior:** write input conditions, action, and expected outcome in business language.
2. **Locate responsibility:** identify the class, module, or service that owns the relevant rules and state.
3. **List collaborators:** note domain objects, repositories, clients, brokers, clocks, and external side-effect sources.
4. **Classify dependencies:** identify which dependencies are lightweight and deterministic, and which are slow, volatile, or produce external side effects.
5. **Choose unit test boundaries:** keep real objects that belong to the behavior under verification; replace collaborators that need control with appropriate stubs, fakes, spies, or mocks.
6. **Identify complementary integration tests:** choose boundaries that need checking with a real database, broker, HTTP server, or sandbox service.
7. **Define evidence:** clearly state the state, outputs, interactions, or data to verify and the pass criteria.
8. **Re-evaluate after implementation:** if tests are brittle, mock-heavy, or miss integration bugs, revisit the boundaries and add missing evidence.

## 12. Test Design Review Checklist

- [ ] Behavior to verify is clearly described by conditions, action, and expected outcome.
- [ ] Test units are chosen by behavioral responsibility, not merely method count.
- [ ] Necessary domain and pure value objects are kept real when appropriate.
- [ ] Each test double has a clear purpose: dummy, stub, fake, spy, or mock.
- [ ] Verified interactions are a meaningful part of the behavioral contract.
- [ ] There are no production service calls or unintended side effects in unit tests.
- [ ] Critical boundaries such as databases, APIs, and brokers have appropriate integration tests.
- [ ] Limitations of fakes, mocks, sandboxes, and test environments are documented.
- [ ] Tests are independent, repeatable, and easy to diagnose when they fail.
- [ ] Each test contributes evidence for a specific requirement or risk.

## 13. Key Takeaways

- A test unit should represent a meaningful behavior and clear responsibility; it does not have to be a single method.
- Unit tests verify a unit's logic under controlled conditions; integration tests verify components collaborating at boundaries.
- Isolate dependencies that need control, but keep real domain objects when they are part of the behavior under test.
- Stubs, fakes, spies, and mocks serve different purposes; do not replace everything with mocks.
- Test doubles do not prove that real databases, brokers, or external services work properly.
- Choose integration tests based on risks of interfaces, data, protocols, and infrastructure.
- Good tests need to be independent, deterministic, easy to diagnose, and tied to concrete evidence.

## Self-Check Questions

1. Why does a test unit not necessarily correspond to a single method or class?
2. Distinguish between unit testing and integration testing using an order service example.
3. When should real objects be kept, and when should stubs, fakes, spies, or mocks be used?
4. Which database behaviors can and cannot an in-memory fake repository verify?
5. Why can unit tests with many mocks still miss critical integration bugs?
6. Define the test boundaries for a behavior in your system, listing collaborators to isolate and integration tests to add.
7. A test frequently fails after refactoring even though user behavior has not changed. Which signs would you inspect to improve the test design?
