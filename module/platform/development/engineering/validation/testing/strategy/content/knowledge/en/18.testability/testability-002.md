# Designing Seams for Independent Behavior Testing

Within the `VALIDATION_TESTING_STRATEGY` testing strategy, testability must be treated as a property of software design. A component is easy to test when the team can trigger the behavior to be evaluated, control input conditions and dependencies, observe outcomes, and repeat the check without spinning up the entire system or relying on an uncontrollable external environment.

A useful design technique is creating a **seam** at the boundary between the logic under test and external factors such as databases, networks, the system clock, ID generators, queues, or provider services. A seam allows replacing or configuring how a dependency behaves during a test. When boundaries are cleanly designed, the team can test a component's behavior independently while still testing adapters and full integrations at the appropriate layers.

The goal is not to create interfaces for every class or mock every dependency. The goal is to make important behavior testable at a reasonable cost, with reliable results and a structure close enough to how the software actually operates.

## 1. What Are Testability and a Seam?

**Testability** is how easily a component or system can be tested to determine whether it meets expected behavior. This capability depends on how inputs, outputs, state, dependencies, configuration, and observable signals are designed.

**A seam** is a place in the design where the team can alter how a part of the program is wired or executed without modifying the logic being tested itself. In testing, seams are often used to supply an alternate implementation in place of a real dependency.

For example, an order service needs to verify payments through an external provider. If `OrderService` constructs its own HTTP client, reads URLs directly from environment variables, and calls the provider directly, unit tests struggle to control responses, timeouts, and network errors. If the service depends on a `PaymentGateway` port passed in from outside, tests can supply a fake or stub to simulate payment approval, decline, or timeout.

```text
Without a clear seam:

OrderService -----> Self-created HTTP client -----> Payment Provider
     |
     +---- tests struggle to control network, config, and responses

With a clear seam:

                 +--> Real PaymentGateway --> Payment Provider
OrderService ---|
                 +--> FakePaymentGateway --> Test
```

A seam can be an interface, function parameter, constructor injection, callback, adapter, port, configuration, or a data boundary. Not every seam requires an interface; what matters is that the dependency can be replaced or controlled at an intentional location.

## 2. Why Design for Independent Behavior Testing?

When business logic is tightly coupled to infrastructure, a small test might require starting a database, opening network connections, creating external accounts, or waiting in real time. This makes tests slow, brittle, and difficult to diagnose when they fail.

Designing clear seams helps:

- **Isolate behavior:** test business rules without depending on the state of external systems.
- **Control conditions:** proactively supply data, time, errors, responses, and event ordering.
- **Reproduce results:** rerun the same test with the same conditions and get consistent outcomes.
- **Diagnose faster:** determine whether a bug lies in the logic, adapter, or integration environment.
- **Get early feedback:** run small tests frequently during development.
- **Reduce environment costs:** avoid spinning up full infrastructure for every test case.
- **Support change:** swap dependency implementations without rewriting business logic.

Testability also yields broader design benefits. A component with clear inputs, outputs, and responsibilities is easier to understand, maintain, and replace. However, adding too many layers of abstraction has a cost. A boundary should reflect a real dependency or point of variation, not merely exist to make tests look flexible.

## 3. Identifying Dependencies That Make Tests Hard to Control

Before designing seams, look for sources of nondeterminism or side effects inside the component.

### Time Dependencies

Calls such as `Instant.now()`, `LocalDate.now()`, or `System.currentTimeMillis()` make results depend on when the test runs. Tests may fail at a different time, across midnight, or in another time zone.

For example, the rule "an order expires after 15 minutes" should not require waiting 15 minutes in a test. A `Clock` can be passed into the component and a fake clock used to test before, at, and after expiration.

### Randomness and Identifier Dependencies

UUIDs, random numbers, tokens, or auto-generated values can make results unpredictable. If a test needs to verify that a generated ID is created and stored properly, control the generator source or assert meaningful properties rather than comparing against a hardcoded random value.

### Network and External Service Dependencies

HTTP APIs, payment gateways, email, SMS, mapping services, or partner systems can be slow, rate-limited, change data, or become unavailable. Business logic should not manage protocol details for every provider.

### Storage and Shared State Dependencies

Databases, filesystems, caches, object storage, and message brokers create state that persists beyond a single test's lifecycle. If tests cannot explicitly prepare and clean up state, results can depend on execution order or leftover data.

### Configuration and Environment Dependencies

Environment variables, feature flags, locales, time zones, OS permissions, file paths, and network settings can alter behavior. Identify which configuration acts as an input to logic and provide a controlled way to set it.

### Execution Flow and Side-Effect Dependencies

Threads, executors, schedulers, callbacks, and asynchronous events make it hard for tests to know when work has completed. Operations that send notifications, write external logs, update multiple systems, or emit events can also produce unwanted side effects.

A useful review question is: "What could cause the same input to yield different results across two runs?" Those factors are usually candidates to control or observe through a seam.

## 4. Favor Pure Logic and Separate Side Effects

One of the simplest ways to improve testability is separating calculation and decision-making from communication with the outside world.

**Pure logic** takes explicit inputs, computes a result, and mutates no external state. Given the same inputs, it returns the same result. Such functions are easy to unit test because they do not need network, database, or clock mocks.

For example, a discount calculation rule should take subtotal, customer tier, and discount policy, then return the result. Reading customer data from a database, fetching policies from an API, and saving the order should live in an orchestrator or separate adapter layer.

```java
public record DiscountInput(
        long subtotalMinor,
        boolean premiumCustomer,
        boolean promotionEnabled) {}

public final class DiscountCalculator {
    public long calculate(DiscountInput input) {
        if (input.subtotalMinor() < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        if (!input.promotionEnabled()) {
            return 0;
        }
        return input.premiumCustomer()
                ? input.subtotalMinor() / 10
                : input.subtotalMinor() / 20;
    }
}
```

Tests for `DiscountCalculator` can check negative amounts, disabled promotions, regular customers, and premium customers without starting Spring, a database, or an HTTP server.

Separating side effects does not mean eliminating them. Applications still need to read and write data, call services, emit events, and send notifications. What matters is placing side effects at identifiable boundaries so business decisions are not tangled with execution details.

## 5. Use Interfaces and Dependency Injection at Appropriate Boundaries

### Dependency Inversion

The Dependency Inversion Principle encourages high-level logic to depend on stable abstractions rather than directly on infrastructure details. For example, `OrderService` depends on `PaymentGateway` instead of a concrete HTTP client class.

```java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

public record PaymentRequest(String orderId, long amountMinor) {}

public record PaymentResult(boolean approved, String reference) {}

public final class OrderService {
    private final PaymentGateway paymentGateway;

    public OrderService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    public PaymentResult pay(String orderId, long amountMinor) {
        if (amountMinor <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        return paymentGateway.charge(
                new PaymentRequest(orderId, amountMinor));
    }
}
```

In production, the composition root or dependency injection container supplies the real implementation. In tests, the test supplies an alternate implementation.

```java
final class FakePaymentGateway implements PaymentGateway {
    private PaymentResult nextResult;
    private PaymentRequest lastRequest;

    FakePaymentGateway(PaymentResult nextResult) {
        this.nextResult = nextResult;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        lastRequest = request;
        return nextResult;
    }

    PaymentRequest lastRequest() {
        return lastRequest;
    }
}
```

A test can pass `FakePaymentGateway` with a predetermined outcome and verify `OrderService` sends the right order ID and amount. A fake can hold state for interaction inspection; a simple stub can merely return a preset result.

### Constructor Injection

Constructor injection makes dependencies visible immediately upon object creation. If a service needs `Clock`, `PaymentGateway`, and `OrderRepository`, those dependencies are declared in the constructor. Tests can supply suitable implementations without modifying global state.

```java
public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-16T08:00:00Z"), ZoneOffset.UTC);
ExpiryPolicy policy = new ExpiryPolicy(fixedClock);

assertTrue(policy.isExpired(
        Instant.parse("2026-11-16T07:59:59Z")));
assertFalse(policy.isExpired(
        Instant.parse("2026-11-16T08:00:01Z")));
```

Dependency injection does not strictly require a framework. Passing dependencies via constructors or function parameters is often enough. Frameworks are useful mainly when an application has many implementations, lifecycles, or complex configuration.

### Avoid Service Locators and Hidden Dependencies

If a service pulls dependencies from a global registry or calls `ApplicationContext.getBean()` anywhere, tests struggle to see what it needs and struggle to swap the right boundary. Prefer explicit dependency declarations. If dynamic lookup is necessary, restrict it to the composition root or an adapter with clear responsibilities.

## 6. Choosing Seams for Common Dependencies

### Clocks and Calendars

Pass a `Clock` or time abstraction into components that need the current time. Use a fixed clock to test specific timestamps, or an advanceable clock to test timeouts and schedules. When testing date rules, specify the time zone explicitly.

### ID Generators and Randomness

Place ID generation behind an abstraction such as `IdGenerator` if the value affects the behavior under test. Tests can use a generator returning deterministic values in sequence. If the ID is an irrelevant detail, verify format or uniqueness instead of hardcoding exact values.

### HTTP Clients and External Services

Place HTTP communication in a dedicated adapter. Business logic calls a port such as `PaymentGateway`; the adapter handles URLs, headers, serialization, authentication, timeouts, and error mapping. Business tests use fakes; adapter tests use HTTP stub servers or contract tests; integration tests verify configuration and connectivity against a sandbox or real service under authorized conditions.

### Databases and Repositories

Route persistence operations through a repository or domain-aligned port. Logic tests can use a fake repository to verify decisions. However, fakes do not prove SQL, transactions, constraints, indexes, or ORM mappings are right. Those parts require tests against a real or compatible database in an integration environment.

Do not mechanically create interfaces for every table or every CRUD method. Create an abstraction when it represents a meaningful boundary, isolates a dependency, or shields logic from storage details.

### Filesystem and Object Storage

Route file read/write operations through an adapter or pass temporary paths/directories in tests. Use temporary directories to avoid depending on developer machine data. Tests must clean up resources and check permission errors, missing files, capacity limits, or invalid paths when those cases are in scope.

### Message Brokers and Events

Separate event creation logic from actual publishing. Business tests can verify the event was requested with the right data; adapter tests verify serialization, topic, and metadata; integration tests with a broker verify routing, acks, retries, redelivery, and DLQs. For flows requiring consistent data writes and event emission, test mechanisms such as transactional outbox rather than merely mocking the publisher.

### Configuration and Feature Flags

Read configuration at initialization boundaries and pass validated values into services. Tests can construct specific configurations without mutating global environment variables. For feature flags, test both enabled and disabled branches, default values, behavior when the flag service is unreachable, and how configuration syncs across environments.

## 7. Ports and Adapters and Architectural Boundaries

The Ports and Adapters architecture (also known as Hexagonal Architecture) organizes an application around business logic and communication interfaces (ports). Adapters connect those ports to concrete technologies such as REST, databases, message brokers, or external services.

```text
             REST Controller
                   |
                   v
            +--------------+
            | Application  |
            | / Domain     |
            +--------------+
              |          |
       Repository Port   Payment Port
              |          |
              v          v
        DB Adapter   HTTP Payment Adapter
              |          |
              v          v
          Database   Payment Provider
```

Benefits for testing:

- Application logic can be invoked directly without starting a UI or web server.
- Ports express the external capabilities logic needs without binding to specific libraries.
- Adapters can be tested separately for mapping, protocol, and configuration.
- Tests can replace adapters with fakes at appropriate boundaries.
- Changing storage technology or providers can have less impact on business logic.

It is not necessary to refactor the entire system into Hexagonal Architecture to achieve testability. You can start by isolating one hard-to-control dependency or high-risk business flow, then expand as real needs arise.

## 8. Choosing the Right Test Double for the Goal

A test double is an object that replaces a dependency in a test. Common types include:

- **Dummy:** an object passed in but never actually used.
- **Stub:** returns predetermined data or results.
- **Fake:** a lightweight working implementation, such as an in-memory repository.
- **Spy:** records how an object was called so tests can inspect necessary interactions.
- **Mock:** an object configured with call expectations that can fail the test if interactions do not match.

Naming and classification may vary across libraries. What matters is understanding what the test double replaces and the limits of its evidence.

### When to Use a Stub or Fake

Use a stub when a test needs a deterministic response, such as a gateway returning payment declined. Use a fake when stateful lightweight behavior is needed, such as an in-memory repository saving an order and querying it back. Fakes fit logic tests well, though they do not replace real database tests.

### When to Use a Mock or Spy

Use a mock when the interaction is part of a critical contract, such as never sending a notification before a transaction commits. Use a spy when you need to observe call counts or arguments without replacing the full behavior.

Avoid verifying every internal call. If a test asserts exact ordering of private methods or call counts on non-contract helpers, code refactoring can break tests even when user behavior has not changed. Prioritize checking observable outcomes and meaningful boundary interactions.

### Avoid Over-Mocking

Mocking every class can make tests reflect how code is written rather than the behavior to guarantee. Mocks can simulate a nonexistent system or hide mapping errors between components. For critical boundaries, add contract tests or integration tests using real implementations.

A practical rule: replace dependencies outside the test's target; keep the part being verified real; and use integration tests to confirm what fakes cannot prove.

## 9. Making State and Asynchrony Controllable

### Settable and Observable State

Tests need to know the initial state and have a way to verify the final state. Provide suitable APIs or fixtures to create data, query outcomes, and clean up state. Avoid letting tests depend on data left over from previous runs.

For multi-step workflows, represent state using explicit enums or a state machine rather than multiple hard-to-combine booleans. This helps test each valid and invalid state transition.

### Asynchrony and Waiting

Do not use long `Thread.sleep()` calls to wait for work to finish if you can wait on an explicit condition or synchronization primitive. Tests should have a way to observe completion, such as futures, latches, callbacks, event test hooks, or polling with a reasonable timeout.

For schedulers and retries, pass a controllable clock or scheduler so tests do not wait in real time. If the application uses a message broker, wait until the consumer finishes processing per a deterministic condition, and always include a timeout to avoid hanging tests.

### Observable Side Effects

If an operation must emit events, send notifications, or record audits, define what belongs to the contract. You can verify the event is emitted with proper data, without coupling business tests to unrelated implementation details. For critical side effects, also verify they are not emitted when conditions are not met.

## 10. Designing Independent Tests While Still Verifying Real Integration

An architecture with good seams lets you pick the right test level instead of forcing one test type to serve every goal.

| Test Level | Kept Real | Substitutable | What Is Proven |
|---|---|---|---|
| Pure logic unit test | Business logic under test | None or simple dependencies | Rules and results with deterministic inputs |
| Unit/service test | Service under test | Gateway, clock, repository port, ID generator | Service orchestration, decisions, and error handling |
| Adapter test | Adapter and mapping under test | Test HTTP server, broker, or database as needed | Protocol, serialization, mapping, and response handling |
| Contract test | Consumer/provider contract | Broker or provider simulated per tool | Both sides comply with the defined contract |
| Integration test | Components verified working together | Unrelated dependencies may be simulated | Real interaction across parts within chosen boundary |
| End-to-end test | User flows and systems to verify | Only approved dependencies simulated | Cross-system workflow under representative conditions |

Independent tests accelerate diagnosis; integration tests uncover bugs in adapters, configuration, schemas, and environments. Do not skip one layer simply because another passes. Allocate effort by risk and evidence value.

### Contract Tests for Alternate Implementations

When multiple implementations of the same port exist, a shared contract test suite can verify that all implementations conform to the same behavior. For example, a PostgreSQL repository and a fake repository can run the same suite covering save, query, and duplicate-record handling within the contract both commit to uphold.

Not every implementation difference should be hidden. If the real database has transaction, constraint, or concurrency behaviors that the fake does not simulate, dedicated database tests are required to verify those characteristics.

## 11. End-to-End Example: Designing a Testable OrderService

Suppose an e-commerce system needs to create orders, reserve inventory, compute payment deadlines, and emit an `OrderPlaced` event. External dependencies include a repository, inventory service, clock, and event publisher.

### Identifying Behaviors to Test

- Do not create an order if input data is invalid.
- Only reserve inventory when available quantity is sufficient.
- Payment deadline is calculated from the current time per policy.
- If inventory reservation fails, the order must not transition to confirmed.
- Events are recorded only when order creation succeeds per rules.
- When a dependency fails, the service returns an appropriate result without leaving inconsistent state.

### Defining Ports

```java
public interface InventoryPort {
    boolean reserve(String productId, int quantity, String orderId);
}

public interface OrderRepository {
    void save(Order order);
}

public interface EventPublisher {
    void publish(OrderPlaced event);
}

public interface IdGenerator {
    String nextId();
}
```

The clock can use the built-in `java.time.Clock`. These interfaces represent only the capabilities the service needs; concrete adapters handle communicating with the database, inventory API, or broker.

### Service Receiving Dependencies Externally

```java
public final class OrderService {
    private final InventoryPort inventory;
    private final OrderRepository orders;
    private final EventPublisher events;
    private final IdGenerator ids;
    private final Clock clock;

    public OrderService(
            InventoryPort inventory,
            OrderRepository orders,
            EventPublisher events,
            IdGenerator ids,
            Clock clock) {
        this.inventory = inventory;
        this.orders = orders;
        this.events = events;
        this.ids = ids;
        this.clock = clock;
    }

    public OrderResult create(String productId, int quantity) {
        if (quantity <= 0) {
            return OrderResult.invalid("Quantity must be positive");
        }

        String orderId = ids.nextId();
        if (!inventory.reserve(productId, quantity, orderId)) {
            return OrderResult.rejected("Insufficient inventory");
        }

        Instant paymentDeadline = clock.instant().plus(Duration.ofMinutes(15));
        Order order = Order.pendingPayment(
                orderId, productId, quantity, paymentDeadline);
        orders.save(order);
        events.publish(new OrderPlaced(orderId, paymentDeadline));

        return OrderResult.created(order);
    }
}
```

The snippet is an abridged example illustrating boundaries. In a real system, reserving inventory, saving the order, and emitting the event might require a transaction or transactional outbox to guarantee consistency. Do not treat the call order in the example as a universal rule for all architectures.

### Verifying Behavior with Fakes

Tests can supply a fake inventory, an in-memory repository, a recording event publisher, a fixed ID generator, and a fixed clock. Then check:

- When quantity is 0, inventory is not called, no order is saved, and no event is emitted.
- When inventory rejects, no order is saved and no event is emitted.
- When inventory accepts, the order has the deadline matching the clock and the event contains the right order ID.
- When the repository fails, the service handles the error per contract and the reservation state is handled per the designed compensation mechanism.

These tests run fast without a real database or broker. However, they do not prove transactions, SQL, serialization, or the broker work properly. Corresponding adapter tests and integration tests are required.

## 12. Designing Seams Without Over-Complicating Architecture

A common risk is creating abstractions solely for mocking, filling code with interfaces, factories, and forwarding classes that add no meaningful boundary.

### When to Create a Seam

Consider a seam when:

- A dependency is an external resource or nondeterministic.
- Logic to test contains important rules currently tightly coupled to I/O.
- Multiple implementations or swappable providers exist.
- Tests are frequently slow or unstable due to environment dependencies.
- Errors that are hard to trigger in real systems need to be simulated.
- The boundary carries independent architectural or business meaning.

### When a Separate Abstraction Is Unnecessary

You do not necessarily need a new interface for:

- A small, pure, stable class with no hard-to-control dependencies.
- Internal details that are not boundaries and never swap implementations.
- A wrapper that adds no meaning and only forwards each call.
- Every method getting a different mock without representing a stable contract.

Passing a function or parameter directly can be a simpler, clearer solution. Promote to a port/interface only when the number of behaviors, implementations, or responsibilities truly warrants a separate contract.

### Avoid Designing Tests Around Current Structure

If tests must know too many internal details, small refactors break scores of tests. Test behavior at public APIs or meaningful boundaries, keeping tests close to how users or other components interact. A good test protects the behavioral contract rather than freezing every implementation step.

## 13. Signs a Component Is Hard to Test

The following signs often indicate a design review is needed:

- Instantiating a service requires opening network connections or reading many environment variables.
- Tests must wait in real time or depend on the runner machine's time zone.
- Tests fail intermittently due to execution order or shared data.
- Results cannot be verified without reading a production-like database directly.
- Errors from external providers cannot be simulated safely.
- A small change forces starting the entire system to run tests.
- It is impossible to tell whether side effects occurred after a timeout.
- Tests mock too many classes and still fail to prove critical behavior.
- The final state of an asynchronous workflow cannot be observed.
- Tests depend on concrete implementation details rather than behavioral contracts.

Not every sign requires a major refactor. You can begin by passing `Clock`, extracting an HTTP adapter, creating data fixtures, adding correlation IDs, or providing an explicit state query mechanism.

## 14. Process for Improving Testability

A step-by-step approach helps avoid over-engineering:

### Step 1: Select Critical Behavior

Choose a high-risk business rule or flow that is currently hard to test. Describe inputs, conditions, results, and side effects to verify.

### Step 2: Map Dependencies

List components the logic calls, including databases, HTTP, clocks, randomness, filesystems, queues, configuration, and global state. Identify which dependencies make tests slow, unstable, or irreproducible.

### Step 3: Separate Logic from Side Effects

Move pure calculations and decisions out of read/write or communication code. Keep each component's responsibilities clear.

### Step 4: Place Seams at Meaningful Boundaries

Use constructor injection, function parameters, ports/interfaces, or adapters depending on complexity. Declare dependencies explicitly and create a composition root to select implementations.

### Step 5: Write Tests with Alternate Implementations

Use stubs, fakes, spies, or mocks appropriately. Verify meaningful results and side effects; avoid asserting on internal details outside the contract.

### Step 6: Add Tests for Real Implementations

Write adapter tests, contract tests, or integration tests to verify mapping, protocol, transactions, schema, and configuration. Do not extrapolate fake results to real dependencies.

### Step 7: Re-Measure Cost and Reliability

Compare execution time, stability, diagnosability, and test maintenance cost before and after. Check whether the new abstraction genuinely reduces coupling or merely moves complexity elsewhere.

### Step 8: Expand as Needed

Apply the approach to other boundaries when justified by evidence. Maintain contracts and tests as implementations or providers evolve.

## 15. Evidence and Metrics for Evaluating Testability

No single metric measures overall testability. Combine qualitative observations with numbers in context.

Signals worth tracking:

- Time to run tests for a component without starting the entire system.
- Flaky test rate and rerun counts caused by environment or timing.
- Time spent preparing data and cleaning up state.
- Time from detecting a test failure to identifying the root cause.
- Number of external dependencies mocked in a critical test and why.
- Ability to reproduce a bug with the same build, data, and conditions.
- Degree to which tests verify behavior through contracts rather than internal details.
- Proportion of critical risks covered by both independent tests and complementary integration tests.

Do not optimize mechanically by minimizing mocks or maximizing interfaces. Assess whether tests are reliable, understandable, maintainable, and produce risk-appropriate evidence.

## 16. Common Pitfalls

**Creating interfaces for every class.** This increases abstraction count and navigation overhead without necessarily improving testability. Focus on volatile dependencies, I/O, or items needing test control.

**Mocking everything.** Tests may pass with mocks that do not reflect real behavior. Keep the logic under test real and add adapter/contract/integration tests at critical boundaries.

**Letting services create their own dependencies.** Calling HTTP client constructors, reading environment variables, or accessing singletons inside services hides dependencies. Move dependency creation and configuration to the composition root.

**Using sleep to synchronize tests.** Waiting a fixed duration makes tests slow and flaky. Use controllable clocks/schedulers, completion signals, or condition-based waits with timeouts.

**Using fakes to conclude the real database is correct.** Fakes do not verify SQL, transactions, constraints, locking, or database-specific behavior. Test against a real implementation within an appropriate scope.

**Asserting on too many internal calls.** Tests tightly coupled to method order and helpers break easily during refactoring even without behavioral changes. Prioritize observable outcomes and contract-level interactions.

**Letting global state drive tests.** Mutable static state, singletons, system clocks, and shared environment variables cause tests to interfere with one another. Isolate state or pass dependencies explicitly.

**Creating seams without testing adapters.** Logic may pass with fakes while the real adapter serializes incorrectly, publishes to the wrong topic, or maps data wrongly. Add adapter and integration tests.

**Designing seams just to pass one test.** An abstraction tailored to a single test may not fit the architecture. Consider responsibilities, changeability, and real contracts before choosing boundaries.

## 17. Checklist for Designing Testable Seams

When designing a component:

- [ ] Component responsibilities and behaviors are clearly described.
- [ ] Business logic is separated from I/O and side effects where appropriate.
- [ ] Critical dependencies are declared explicitly.
- [ ] Time, randomness, IDs, configuration, and external state can be controlled when needed.
- [ ] Interface/port boundaries reflect meaningful dependencies without unnecessary abstractions.
- [ ] Input states can be created and final outcomes observed.

When writing tests:

- [ ] The target under test is kept real.
- [ ] Test doubles are selected to fit the goal and their limitations are understood.
- [ ] Tests verify contract behavior and contract-relevant side effects.
- [ ] Results are reproducible and tests do not depend on execution order.
- [ ] Tests use reasonable timeouts and avoid arbitrary sleeps.
- [ ] Data and resources are cleaned up after tests.

When verifying integration:

- [ ] Adapters are tested for serialization, mapping, protocol, and errors.
- [ ] Contract tests confirm consumer/provider compatibility when needed.
- [ ] Integration tests use real databases, brokers, or services at risky boundaries.
- [ ] Timeouts, retries, errors, and side effects are tested within scope.
- [ ] Limitations of fakes, mocks, sandboxes, and environments are documented.

## 18. Self-Check Scenarios

**Scenario 1:** A service calls `LocalDate.now()` to decide whether an order has expired. Tests run on different days produce different results. The fix is passing a `Clock` or timestamp into the service, then testing before, at, and after the expiration boundary.

**Scenario 2:** A service instantiates its own HTTP client and calls the payment provider. Tests must hit the real network. Extract `PaymentGateway` as a port, move the HTTP client into an adapter, and inject the implementation via constructor. Service tests use a fake; the adapter is tested separately with a stub server or sandbox.

**Scenario 3:** Tests using a fake repository pass, yet production hits an SQL constraint error. The fake only proves the logic calls the repository as expected; it does not prove the real database works properly. Add integration tests against a compatible database to check schema, transactions, and constraints.

**Scenario 4:** A test mocks every helper and verifies exactly 12 internal calls. A refactor changes call order without changing business outcomes, yet the test fails. Review the test to focus on contracts and observable outcomes, keeping interaction expectations only when they carry real business or technical significance.

**Scenario 5:** A consumer processes messages asynchronously; the test uses `Thread.sleep(5000)` and then reads the database. The test intermittently passes and fails. Provide a completion signal, wait on a condition with a timeout, use a controllable scheduler/clock if needed, and verify final state with a meaningful query.

When designing a component, ask: **which logic should be tested independently, which dependencies make outcomes hard to control, which seams represent meaningful boundaries, and which tests still must run against real implementations?** Answering these questions yields a testable design without over-complicating the architecture.

## Conclusion

Designing seams enables independent behavior testing by separating logic to verify from hard-to-control dependencies and side effects. Favor pure logic, declare dependencies explicitly, use constructor injection and ports/interfaces at meaningful boundaries; control time, data, IDs, and state; choose test doubles purposefully; and complement them with adapter, contract, and integration tests for real implementations. When tests focus on observable behavior and each piece of evidence has clear limits, systems become easier to test, easier to diagnose, and safer to change.
