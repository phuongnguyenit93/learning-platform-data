# Choosing Mocks, Stubs, Fakes, or Real Dependencies by Goal

## Lesson Objectives

In unit and integration testing, a component often depends on databases, external services, system clocks, queues, storage, or other components. How these dependencies are controlled directly affects the type of evidence a test provides. Using a mock, stub, fake, or real component is not merely a tooling choice; it is a decision about test boundaries, isolation, reliability, and operational cost.

In the VALIDATION_TESTING_STRATEGY, the right choice must start from the question to verify. If you need to provide a deterministic response to test a processing branch, a stub may fit. If you need to verify that a collaborator receives the right command or data, a mock can be useful. If you need a lightweight implementation with realistic behavior, a fake can keep tests fast. If you need evidence that the application interacts properly with a real database, broker, or service, you need integration tests with real dependencies or an equivalent environment.

After this lesson, learners will be able to:

- Explain test doubles and distinguish mocks, stubs, and fakes from real dependencies.
- Choose whether to replace or keep a dependency according to the testing goal.
- Recognize benefits, limitations, and risks of each option.
- Design isolated tests that still protect contracts and integration behavior.
- Avoid over-mocking, testing mock assumptions, and unstable environment-dependent tests.
- Build a strategy combining unit tests, contract tests, and integration tests.

## 1. Start from the Testing Goal and Boundaries

Before choosing a mock or using a real database, define exactly what needs to be tested. A good test answers a clearly scoped question, such as:

- Does the fee calculation function apply rules properly for boundary cases?
- Does the service handle a payment gateway timeout response properly?
- Does the ordering component send the right request to the inventory service?
- Does the repository persist and query data accurately on the database engine in use?
- Is the application compatible with an external service's API contract?

Next, identify the system under test (SUT), direct collaborators, and boundaries to protect. For example, when testing an ordering service, the SUT may be OrderService. Collaborators include OrderRepository, PaymentGateway, InventoryClient, and Clock. The team must decide which collaborators will be replaced, which must run for real, and which behaviors must be verified at the integration level.

Do not choose a test double solely because it makes tests run fast. Ask whether the generated evidence fits the question. A mock can prove that the application called a method with given arguments, but does not prove the external service actually understands that request. A stub can help test error-handling branches, but does not prove the database stores data properly. A fake can offer consistent behavior in tests, but does not prove full equivalence to the real product.

## 2. What Is a Test Double?

A **test double** is an object or component used in place of a real dependency in a test. The term serves as an umbrella name for substitute forms such as dummy, stub, spy, mock, and fake. Each form serves a distinct purpose; in this lesson, the focus is on stubs, mocks, and fakes.

Test doubles can help:

- Isolate the system under test from slow, hard-to-initialize, or hard-to-control dependencies.
- Reproduce rare situations such as timeouts, network errors, unusual data, or failed responses.
- Control inputs and outcomes so tests are repeatable.
- Verify how a component collaborates with its peers.
- Reduce test execution costs and limit reliance on external services.

However, test doubles can also introduce risks:

- Substitute behavior diverges from real dependencies.
- Tests verify only the current implementation instead of expected behavior.
- Deep mocking causes internal structural changes to break many tests even when functionality stays intact.
- Fakes without compatibility checks hide discrepancies.
- Suites never run against real dependencies, missing configuration, protocol, query, or serialization defects.

Treat test doubles as targeted tools, not a way to replace every dependency in every type of test.

## 3. Stub: Supplying Predefined Answers

A **stub** is a test double that supplies predefined data or responses when called by the system under test. Stubs are typically used to control indirect inputs of the SUT and steer the SUT into a specific state or processing branch.

For example, OrderService needs to verify how it handles an out-of-stock response from the inventory service. An InventoryClient stub can return OUT_OF_STOCK without connecting to the real inventory system.

~~~java
interface InventoryClient {
    InventoryStatus check(String sku, int quantity);
}

enum InventoryStatus {
    AVAILABLE, OUT_OF_STOCK
}

class OrderService {
    private final InventoryClient inventory;

    OrderService(InventoryClient inventory) {
        this.inventory = inventory;
    }

    boolean canPlaceOrder(String sku, int quantity) {
        return inventory.check(sku, quantity) == InventoryStatus.AVAILABLE;
    }
}

// Simple stub returning a preconfigured result.
class OutOfStockStub implements InventoryClient {
    @Override
    public InventoryStatus check(String sku, int quantity) {
        return InventoryStatus.OUT_OF_STOCK;
    }
}
~~~

A test can instantiate OrderService with OutOfStockStub and verify that canPlaceOrder returns false. The goal is to verify that the SUT handles an out-of-stock response properly. The test does not need to prove that InventoryClient sends the right HTTP request; that is a question for integration or contract testing.

### 3.1. When to Use a Stub?

- Need to supply indirect input data to exercise a processing branch.
- Need to simulate success, failure, or boundary-value responses.
- The real dependency is slow, unstable, or hard to put into the desired state.
- Need to test timeouts, network errors, service unavailability, or exceeded quotas.
- Want to verify SUT outcomes without verifying interactions with the dependency.

Stubs generally do not need to record or verify every call. They mainly answer "if the dependency returns this result, how does the SUT handle it?" If a test needs to assert that the SUT sent the right command or refrained from sending one in a scenario, a mock or spy may fit better.

### 3.2. How Can a Stub Simulate Failures?

For example, a stub can throw an exception to test handling when an external service stops responding:

~~~java
class PaymentTimeoutStub implements PaymentGateway {
    @Override
    public PaymentResult charge(PaymentRequest request) {
        throw new GatewayTimeoutException("Payment provider timed out");
    }
}
~~~

The SUT can be verified to check whether it transitions the order to PENDING, records a transaction reference for reconciliation, and avoids sending duplicate payment requests. These behaviors must be defined by business requirements; do not assume every timeout means a failed transaction, as the provider may have processed the transaction while the response was lost.

## 4. Mock: Verifying Interactions with Collaborators

A **mock** is a test double configured to record or verify how the SUT interacts with it. Teams typically use mocks when the interaction is an important part of the contract under test—such as sending notifications, calling a payment service, emitting events, or omitting an operation when conditions are unmet.

For example, after successfully creating an order, OrderService must tell NotificationSender to send a confirmation. A mock can verify that the message is sent exactly once with the corresponding order ID.

~~~java
interface NotificationSender {
    void sendOrderConfirmation(String orderId);
}

// Illustrating mock-based verification style from a mocking library.
@Test
void sendsConfirmationAfterOrderIsCreated() {
    NotificationSender sender = mock(NotificationSender.class);
    OrderService service = new OrderService(repositoryStub, inventoryStub, sender);

    service.placeOrder(validOrder);

    verify(sender).sendOrderConfirmation("ORD-42");
}
~~~

In the example, what needs verification is the notification-sending interaction. If the goal were merely checking OrderService's return value, verifying every internal call might be unnecessary. Mocks are useful when a call has observable significance or belongs to a collaboration contract.

### 4.1. When to Use a Mock?

- Need to verify a critical command was sent to a collaborator.
- Need to verify call count, call order, or arguments of a meaningful interaction.
- Need to guarantee no unintended side effects occur, such as not sending a charge when data is invalid.
- Need to verify the application emits events or sends messages when business conditions are met.
- Need to simulate a dependency whose interaction behavior is the primary content under verification.

### 4.2. Be Careful with Overly Interaction-Driven Tests

Mocks can tightly couple tests to internal structure. For instance, a test verifying that OrderService calls three specific repository methods in exact order may fail after the team optimizes queries, even though the final order state remains accurate.

Prioritize verifying interactions when they have business meaning or form a contract to protect. Avoid asserting internal calls that do not affect observable outcomes. Several guidelines:

- Verify meaningful side effects such as charging payments, emitting events, or sending notifications.
- Do not mock simple value objects or pure logic without external dependencies.
- Limit call-order assertions unless that order truly matters.
- Avoid using mocks to re-encode the entire internal algorithm or flow of the SUT.
- When verifying final outcomes, prefer observable state or outputs over implementation details.

## 5. Fake: Lightweight Implementation with Realistic Behavior

A **fake** is a substitute implementation that genuinely works, though simpler or unsuitable for production use. A fake does not merely return a fixed value; it implements part of the dependency's behavior.

For example, FakeOrderRepository can store objects in memory and support lookup by ID. It enables testing business service logic without starting a database.

~~~java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
~~~

This fake performs in-memory save and read operations. It fits testing service logic that uses the repository, but does not prove that SQL statements, transactions, indexes, constraints, or real database settings work properly.

### 5.1. When to Use a Fake?

- Need a dependency with more realistic behavior than a stub, yet lighter than the real system.
- Multiple tests need to reuse the same substitute implementation.
- Want to test business logic with state that can be created and queried.
- The real dependency is costly or hard to run in every unit test.
- Can keep the fake simple and verify it aligns with the real dependency's contract.

### 5.2. Limitations of Fakes

A fake risks becoming a second system the team must maintain. If a fake grows complex—simulating transactions, locks, pagination, isolation, or database rules—it can diverge in behavior from the real system.

To keep it under control:

- Implement only the portion of the contract needed by tests.
- Do not invent behaviors that do not exist in the real dependency.
- Run the same contract test suite against both the fake and the real implementation when possible.
- Maintain separate integration tests for properties the fake does not simulate.
- Consider retiring the fake if maintenance cost exceeds its benefits.

## 6. Using Real Dependencies: Testing Integration Behavior

Using a **real dependency** means the test interacts with the actual implementation or a behaviorally equivalent instance, rather than replacing it with a stub, mock, or fake.

For example, repository tests can run against PostgreSQL in an ephemeral test environment. The test verifies queries, constraints, transactions, migrations, and actual database engine behavior.

Real dependencies are appropriate when the testing question concerns integration itself:

- Does the SQL statement work on the database engine in use?
- Does the transaction roll back properly when an operation fails?
- Are serialization and deserialization compatible with the API?
- Does the broker preserve ordering or acknowledgement semantics as configured?
- Do TLS, authentication, timeout, and retry settings work properly?
- Is the application compatible with the deployed service or library versions?

### 6.1. Advantages

- Provides evidence close to real operating conditions.
- Detects discrepancies test doubles cannot simulate, such as invalid queries, incompatible schemas, or misconfigurations.
- Reduces the risk of tests verifying only assumptions baked into test doubles.
- Valuable for contract, integration, migration, and platform-dependent behavior tests.

### 6.2. Costs and Risks

- Requires environment provisioning, configuration, and cleanup.
- Can be slower and sensitive to shared resources.
- Leftover data or state across runs can make tests nondeterministic.
- External dependencies may rate-limit test frequency or incur fees.
- If using real services with external side effects, tests might send emails, create transactions, or alter data unintentionally.

Use isolated test environments, containers, sandboxes, or vendor-provided test endpoints. Prevent automated tests from writing to production systems or creating real side effects outside controlled scope.

## 7. Comparing Mocks, Stubs, Fakes, and Real Dependencies

| Choice | Primary Role | Appropriate When | Main Limitation |
|---|---|---|---|
| Stub | Returns predefined data or errors. | Need to control responses to exercise SUT branches. | Does not prove real interactions or dependency behavior. |
| Mock | Records and verifies interactions. | Need to check commands, arguments, call counts, or meaningful side effects. | Can couple tests to implementation details. |
| Fake | Provides a simple working alternative implementation. | Need lightweight, repeatable stateful behavior. | Can drift from real implementation and requires maintenance. |
| Real dependency | Runs the actual implementation or equivalent. | Need to verify integration, protocols, queries, configuration, or platform behavior. | Consumes time and resources and requires environment/data management. |

A mocking library may label multiple capabilities as "mock", "stub", or "spy" in its own way. Tool terminology may differ from conceptual definitions. When writing a strategy, describe the needed behavior: returning fixed responses, recording interactions, implementing lightweight behavior, or connecting to real dependencies.

## 8. Choosing by Testing Goal

| Goal | Usually Suitable Choice | Why |
|---|---|---|
| Test a processing branch when a service times out | Stub | Easy to produce repeatable, controlled timeout responses. |
| Verify payment gateway is not called for invalid carts | Mock | Forbidden interaction is the property to verify. |
| Test business logic using a stateful repository | Fake | Can store and query data lightly in memory. |
| Verify queries and transactions on PostgreSQL | Real dependency | Requires actual database engine behavior. |
| Verify request structure sent to an external service | Contract test, possibly using a mock server or test environment | Must verify the communication contract, not just internal calls. |
| Test error handling when a provider stops responding | Stub or mock in unit tests; simulated environment in integration tests | Unit tests need deterministic cases; integration tests must verify real timeouts and network configuration. |
| Verify messages are published to a broker and processed by consumers | Real dependency or container in integration tests | Must check serialization, routing, acknowledgements, and broker config. |

### 8.1. Simple Decision Tree

~~~mermaid
flowchart TD
    A[Testing question defined?] --> B{Need to verify real integration behavior?}
    B -->|Yes| C[Use real dependency or equivalent environment]
    B -->|No| D{Need a lightweight stateful implementation?}
    D -->|Yes| E[Use Fake]
    D -->|No| F{Need to verify interactions/commands?}
    F -->|Yes| G[Use Mock]
    F -->|No| H{Need to control input responses?}
    H -->|Yes| I[Use Stub]
    H -->|No| J[Consider real values or simplifying boundary]
~~~

The decision tree is only a guide. One test may combine several approaches: a stub for the payment gateway, a fake for the repository, and a mock for the notification sender. What matters is that each test double has a clear purpose and does not obscure the system under test.

## 9. Example Test Design for an Ordering Service

Suppose OrderService performs these steps: validate cart, check inventory, calculate total, save order, request payment, and send notification. Dependencies include:

- InventoryClient: inventory checking service.
- PricingService: pricing calculation component.
- OrderRepository: persists and queries orders.
- PaymentGateway: payment gateway.
- NotificationSender: sends confirmations.
- Clock: supplies current timestamp.

The team might choose as follows:

| Dependency | Usage in Unit Tests | How to Test Integration |
|---|---|---|
| InventoryClient | Stub to return in-stock, out-of-stock, or error. | Sandbox or test service to verify protocol and timeouts. |
| PricingService | Use real implementation if pure and lightweight; stub when only a fixed result is needed. | Verify when rules depend on data or other services. |
| OrderRepository | Fake to test business flows, or mock when verifying a critical command. | Real database in a container to test queries, transactions, and migrations. |
| PaymentGateway | Stub success, decline, or timeout results; mock if verifying charge is not called. | Provider sandbox or protocol simulation environment. |
| NotificationSender | Mock to verify notification-sending event after order creation. | Broker/email sandbox to test integration and message processing. |
| Clock | Use fixed or fake Clock to verify deadlines, dates, and times. | Check time zone config and clock sync in an appropriate environment. |

Not every test needs to use the same approach. For example:

- Total calculation tests can use the real PricingService if it is pure logic already tested independently.
- Payment timeout handling tests use a stub to produce deterministic responses.
- Tests verifying no notification is sent when order creation fails use a mock to assert no send interaction.
- Order persistence and transaction tests use real PostgreSQL in an integration environment.
- Full purchase journey tests use sandbox services and controlled real dependencies.

## 10. Contract Tests to Control Drift Between Fakes and Reality

A common risk is that a fake or mock fails to reflect the real dependency's contract. For example, a fake repository might allow saving two records with the same ID, whereas the real database has a unique constraint. Unit tests with the fake pass while integration tests fail.

**Contract tests** help verify that implementations satisfy the same observable contract. You can build a shared test suite run against both the fake and the real implementation:

- Saving an object and querying it back returns equivalent data.
- Duplicate IDs are handled according to defined rules.
- Non-existent objects return the expected result.
- Update operations preserve required invariants.
- Invalid input data is rejected per the contract.

Conceptual example:

~~~java
interface OrderRepositoryContract {
    OrderRepository createRepository();

    default void savesAndFindsOrder() {
        OrderRepository repository = createRepository();
        Order order = new Order("ORD-1", "CUSTOMER-7");

        repository.save(order);

        assertEquals(order, repository.findById("ORD-1").orElseThrow());
    }
}
~~~

A contract test suite can be executed against InMemoryOrderRepository and a PostgreSQL implementation. Cases depending on database-specific features still need dedicated integration tests; contract tests do not replace all integration checks.

## 11. Controlling Time, Data, and Randomness

Some dependencies are not external services yet still make tests hard to repeat:

- System clocks and time zones.
- Random numbers, UUIDs, or nondeterministic ordering.
- File systems and paths.
- Environment variables and configuration.
- Threads, schedulers, and asynchronous tasks.
- Email, webhook, or notification services.

For these dependencies, pass them through an interface or adapter to control them in unit tests. For instance, using a fixed Clock lets you verify payment expirations without waiting in real time. For file systems, use temporary directories for integration tests while testing path-handling logic independently.

Do not simulate time or execution threads if the primary goal is verifying real environment synchronization or timeout behavior. Dedicated integration or specialized tests are needed for those risks.

## 12. Common Design Mistakes When Using Test Doubles

### 12.1. Over-Mocking

Mocking every dependency forces tests to describe too many internal details. Tests can break during refactoring even when public behavior has not changed. Keep test boundaries at meaningful collaborators and prefer verifying observable outputs or state.

### 12.2. Mocking the System Under Test

If a test replaces the very logic it needs to verify, it no longer provides evidence of SUT behavior. Replace only collaborators outside the test boundary, never the part under evaluation.

### 12.3. Stubs Making Unfounded Behavioral Assumptions

If stubs always return assumed success results, tests may miss real errors such as timeouts, authentication failures, or malformed responses. Identify key states from contracts and risks, then write corresponding tests.

### 12.4. Overly Complex Fakes

A fake simulating many database or broker features can become a separate system. If a fake needs complex logic to emulate transactions, locks, message ordering, or retries, consider running the real dependency in an integration environment.

### 12.5. Using Only Real Dependencies for All Unit Tests

Booting databases, networks, and external services for every test increases execution time, environment dependence, and diagnostic difficulty. Keep unit tests small and fast; reserve real dependencies for questions that genuinely need integration evidence.

### 12.6. Failing to Clean Up State

Leftover data from previous runs can make tests pass or fail inconsistently. Each test or suite must control data, transactions, resources, and cleanup.

### 12.7. Checking Implementation Details Instead of Contracts

Asserting that a private method was called or checking an internal sequence of commands makes tests fragile. Verify observable behavior, collaborator contracts, and business-meaningful side effects.

## 13. Applicable Selection Workflow

1. **Identify SUT and goal:** clearly write the behavior or risk to verify.
2. **List dependencies:** note direct collaborators, external side effects, and system boundaries.
3. **Classify evidence:** do you need to verify responses, interactions, state, or real integration?
4. **Choose suitable test doubles:** stubs for predefined responses, mocks for interactions to verify, fakes for lightweight stateful behavior.
5. **Keep real dependencies where needed:** use integration tests to verify protocols, configuration, queries, transactions, and compatibility.
6. **Assess reliability:** where can test doubles diverge from real implementations? Are contract tests needed?
7. **Control data and environment:** create isolated data, clean up state, and make outcomes repeatable.
8. **Review maintenance cost:** remove meaningless mocks, overly complex fakes, and redundant integration tests.
9. **Update when contracts change:** when APIs, schemas, or dependencies change, update related test doubles, contract tests, and integration tests.

## 14. Checklist Before Finalizing Dependency Strategy

- [ ] System under test and question to answer are defined.
- [ ] Which dependencies lie within the boundary under test is identified.
- [ ] Stubs supply only the responses needed for the processing branch.
- [ ] Mocks verify only meaningful interactions.
- [ ] Fakes have sufficient, simple behavior and do not pretend to emulate every detail of the real system.
- [ ] Real database, broker, API, or configuration properties are tested at the appropriate integration level.
- [ ] Contract tests exist when compatibility across multiple implementations must be protected.
- [ ] Data, time, state, and environments are controlled.
- [ ] No tests couple to implementation details without adding evidence.
- [ ] Execution and maintenance costs align with how often the test suite runs.

## Conclusion

Choose test doubles according to the question to verify: stubs control responses, mocks verify interactions, fakes provide simple substitute behavior, and real dependencies yield evidence of actual integration. No single option fits all situations. Combining unit tests, contract tests, and integration tests gives the team fast feedback while still protecting critical boundaries. Each choice must be evaluated by evidence reliability, risk of diverging from the real system, and maintenance cost.
