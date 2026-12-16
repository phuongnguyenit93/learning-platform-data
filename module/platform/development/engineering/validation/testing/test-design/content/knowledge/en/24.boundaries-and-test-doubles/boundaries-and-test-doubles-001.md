# Choosing the Unit of Behavior and Boundary for Each Test

A good test starts with a clear question: **what behavior needs to be verified, and which parts of the system must participate to prove that behavior?** If the unit under test is too small, the test may only verify an implementation detail without demonstrating whether the business rule is correct. If the scope is too broad, the test can become slow, hard to diagnose, and dependent on multiple external services or datasets. Choosing the right unit of behavior and boundary keeps tests meaningful, stable, and easy to maintain.

In test design, a "unit" does not necessarily mean a method, a class, or a source file. A useful unit is typically **an observable behavior with a clear expected outcome**. That behavior may be implemented by a pure function, an object collaborating with a few components, an API, or a business flow spanning multiple systems. The test boundary defines which parts run for real, which parts are replaced with test doubles, and which interactions need to be verified.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, this lesson guides you through selecting test scope from requirements and business rules, identifying the System Under Test (SUT), collaborators, and dependency boundaries, and deciding when to use real data, stubs, mocks, fakes, or spies. The goal is to design test cases with clear inputs, expected results, appropriate isolation, and traceability to the behavior being protected.

## 1. The Unit of Testing Is a Behavior to Verify

A *test unit* is the scope that a single test is responsible for verifying. When selecting the scope, start from observable behavior rather than the current code structure.

Consider this requirement: "A customer with a valid discount code receives a 10% discount on eligible items; shipping fees are not discounted." The behavior to verify is how the system calculates the total amount according to this rule. The behavior might be implemented by a single `calculateTotal` method, or it might span `Order`, `DiscountPolicy`, and `Money`. What matters is that the test proves the total amount and related invariants hold.

A single test can span multiple methods or multiple objects if together they form one meaningful behavior. Conversely, a single method can contain multiple independent behaviors and require multiple tests to verify each rule.

### Distinguishing Code Units from Behavioral Units

| Concept | Question | Example |
|---|---|---|
| Code unit | Which piece of code is being called? | A `calculateTotal()` method |
| Behavioral unit | Which rule needs to be verified? | Shipping fees are not eligible for discounts |
| Test unit | What is one test proving? | With a valid discount code, only eligible items are discounted |
| Test boundary | What runs for real and what is replaced? | Calculation runs for real; payment gateway does not participate |

If a test only asserts that `calculateTotal()` was called, it has not verified the pricing rule. If the test checks that the total is right for a deterministic input, it has verified an observable behavioral outcome.

### When Should a Behavior Have Its Own Test?

Consider splitting into a separate test when:

- The rule has a different expected outcome.
- There is an independent condition or equivalence class.
- A failure in that behavior needs to be diagnosed separately.
- The behavior can be verified with simpler preconditions.
- An existing test checks multiple unrelated rules and makes failure root cause hard to pinpoint.

There is no need to create a separate test for every line of code or every getter if they do not represent a behavior with risk or an independent contract.

## 2. Starting from Requirements and Observable Outcomes

To choose the unit of behavior, write the rule using the structure:

- **Given:** initial state and data.
- **When:** triggering action or event.
- **Then:** observable outcome or effect.

Example:

```text
Given: An order has two eligible items and a shipping fee of 30,000 VND.
       Code SAVE10 is valid for 10% off merchandise.
When:  The customer applies the discount code.
Then:  The item subtotal is reduced by 10%; the shipping fee remains unchanged.
```

From this example, the test needs to verify at least two outcomes: the merchandise subtotal is discounted accurately, and the shipping fee is not discounted. Both assertions can sit in the same test since they are two aspects of a single discount rule. If there are additional rules for expired codes or codes inapplicable to a product category, those are separate behaviors needing their respective tests.

### Choosing Observable Outcomes

Observable outcomes can be:

- Return values.
- Object or aggregate state after the action.
- Records saved or not saved.
- Events emitted.
- API responses, error codes, and payloads.
- A call to an external system when that call is part of the contract.
- Resources created, released, or left unchanged.

Prefer checking outcomes that are meaningful to the user or the component's contract. Avoid coupling tests to private variables, internal call order, or helper method names if those details are not commitments to protect.

## 3. Identifying the SUT and Collaborators

The **System Under Test (SUT)** is the part of the system being evaluated by the test. The SUT can be a function, object, module, endpoint, or larger flow. Components that the SUT uses are called *collaborators*.

Example of an order checkout service:

```text
CheckoutService (SUT)
  ├── CartRepository
  ├── PricingPolicy
  ├── InventoryGateway
  ├── PaymentGateway
  └── Clock
```

When testing the total calculation rule, `CheckoutService` or `PricingPolicy` may be the SUT depending on the behavior being protected, and `PaymentGateway` may be out of scope. When testing that an order is created only after successful payment, `CheckoutService` may be the SUT, in which case the payment gateway's response is a collaborator input to control.

### The SUT Does Not Have to Be a Single Class

A behavior can traverse multiple classes within the same module. For instance, testing `Order` may invoke real `OrderLine` and `Money` objects to verify the total. This can still be a domain-level unit test even though multiple objects execute.

An integration test may treat an adapter and database as a broader SUT. What matters is stating clearly the scope and contract under test.

### Mapping Dependencies Before Choosing Boundaries

For each behavior, list:

1. The component receiving the action.
2. The internal objects needed to execute the rule.
3. External services or systems called.
4. Sources of time, randomness, configuration, or shared state.
5. Observable effects after the action.

This map helps determine which dependencies should run for real, which need stubs/fakes, and which must be verified by integration tests or contract tests.

## 4. Test Boundaries Define Execution and Isolation Scope

A *test boundary* defines which components execute for real in a test and which are replaced or controlled. A boundary can sit:

- Between business logic and a collaborator.
- Between a module and an adapter.
- Between the application and the database.
- Between the application and an external service over HTTP or a message broker.
- Between the application process and the filesystem, clock, or randomness source.
- Between a service and an entire user journey.

A test can isolate the SUT from the network while still using many real domain objects. Another test can run the application, database, and message broker in a test environment to verify integration. Both are valid if the boundary fits the question being asked.

### Test Boundaries Are Not Class Boundaries

A single class may hold multiple responsibilities, while a single behavior may span multiple classes. Partitioning tests strictly per class while ignoring behavior can leave a suite with many small tests that still lack evidence for business rules.

Conversely, not every behavior needs to run through the full application stack. If a rule can be verified in a domain service with clear data, there is no need to spin up a web server and database just to verify a calculation.

## 5. Common Boundary Levels

There is no single taxonomy that fits every organization, but the following levels can describe test scope.

| Test level | Typically runs for real | Dependencies typically controlled | Primary question |
|---|---|---|---|
| Unit/domain | Function, object, or small group of objects | I/O, time, external services | Is the local rule correct? |
| Component/module | One module or component with core collaborators | External systems outside the component | Does the component fulfill its contract? |
| Integration | Two or more components integrating, potentially including a database or broker | Unrelated external services | Do the components communicate properly? |
| Contract | Provider or consumer at a communication boundary | The other end is simulated per the contract | Do both sides share the same understanding of the contract? |
| End-to-end/system | Journey across multiple layers and services | Few dependencies replaced; usually only data and environment isolation | Does the realistic user flow work? |

Naming and scope may vary across projects. Explicitly record what is real and what is doubled in each test rather than relying solely on labels like "unit" or "integration".

### Choosing the Smallest Scope That Still Proves the Behavior

A pragmatic principle is to pick the smallest scope capable of fully verifying the behavior and its critical effects. Narrow scope generally keeps tests fast and failures easy to localize. However, if a rule relies on transactions, data mapping, or real communication between two components, a test that is too small cannot prove it.

Examples:

- Regional tax calculation rules: can be tested at the domain/service level with the real policy.
- Entity mapping and database queries: require repository tests against a real database or equivalent.
- HTTP request and response formatting: require adapter/API tests or contract tests.
- Ordering, inventory reservation, payment capture, and event emission flow: require integration tests and selected end-to-end tests.

## 6. Isolation or Real Collaboration?

A *solitary test* replaces most collaborators to inspect only the SUT. A *sociable test* lets objects within scope run for real, replacing only dependencies outside the chosen boundary.

Both approaches have trade-offs:

| Criterion | Solitary test | Sociable test |
|---|---|---|
| Speed | Usually fast | Can be slower when many components run for real |
| Diagnostics | Easy to identify which collaborator returned simulated output | May require analyzing multiple components |
| Interaction reliability | Depends on accuracy of mocks/stubs | Verifies interactions among real components within scope |
| Maintenance cost | Can be high if mocks couple tightly to internal structure | Usually fewer mocks, though setup can be complex |
| Integration defect detection | Limited | Better within the scope running for real |

There is no need to force an entire test suite into one style. Choose isolation based on the question and risk. For pure domain logic, sociable tests with real objects are often simpler. For external payment or email calls, stubs/fakes help control responses and avoid real side effects.

## 7. What Is a Test Double?

A **test double** is a substitute object used in a test to stand in for a real collaborator. Its purpose may be to supply data, simulate behavior, record interactions, or control responses.

Common types:

- **Dummy:** an object passed in solely to satisfy parameter signatures and not used in the test.
- **Stub:** returns predefined data or responses.
- **Spy:** records how the object was called so the test can inspect interactions.
- **Mock:** an object with pre-declared interaction expectations verified in the test.
- **Fake:** a simplified but working implementation, often replacing a real component such as an in-memory repository.

In practice, a single library can provide mocks, stubs, and spies through the same API. The names describe the role in the test, not necessarily separate class types.

### Dummy

A dummy is useful when an API requires a parameter that the behavior under test does not use. If the dummy is unexpectedly accessed, the test can catch it by configuring the dummy to throw or provide no functionality. Avoid creating complex dummies if the API can be designed more cleanly.

### Stub

A stub provides predefined responses so the SUT takes a specific branch.

Example: `InventoryGateway` returns in-stock status to test order creation rules. The test focuses on `CheckoutService` behavior without testing inventory algorithms in the same test.

### Spy

A spy allows observing real or recorded interactions. For example, verifying that an `OrderCreated` event is emitted exactly once when an order is created successfully.

Use spies when call counts or interaction payloads are part of the contract. Avoid verifying every internal call because that couples the test to implementation ordering.

### Mock

A mock is typically configured with expectations such as "call `charge` exactly once with amount X." It fits when the interaction itself is a behavior to protect, such as ensuring payment is not requested if an order is invalid.

If a test only needs a return value from a collaborator, a stub is usually enough. Using mocks for every collaborator can turn tests into mirrors of the implementation algorithm.

### Fake

A fake has simple, working logic usable in tests. For example, `InMemoryOrderRepository` stores orders in a map to test component-level read/write behavior. A fake must preserve relevant contract properties, though it does not need to replicate every detail of a real database.

A fake repository does not prove that SQL, transactions, indexes, or ORM mappings are correct. Those require integration tests against an appropriate database.

## 8. Choosing a Test Double Based on the Question to Answer

| Question | Usually appropriate type | Example |
|---|---|---|
| Need an unused parameter? | Dummy | `AuditContext` in a test that does not take the audit branch |
| Need the SUT to receive a specific response? | Stub | Inventory returns `OUT_OF_STOCK` |
| Need to verify that an interaction occurred? | Spy | Event emitted after order creation |
| Need to ensure an external command was called per contract? | Mock | Charge only when the order is valid |
| Need a collaborator with realistic enough yet lightweight behavior? | Fake | In-memory repository |
| Need to verify real communication between two components? | Real component/contract test | Adapter calls API matching the agreed schema |

Choose test doubles after identifying the behavior. Do not start by asking "which class should I mock?" and then look for assertions afterward.

### A Test Might Need No Test Doubles

If the SUT depends only on pure domain objects, use the real objects. Mocking `Money`, `OrderLine`, or a simple value object rarely brings value and can skip the real logic the test needs to verify.

### A Test Might Need Multiple Types of Test Doubles

A component test might use a stub for the payment gateway, a fake for the repository, and a spy for the event publisher. Still, each test double should serve a clear purpose. If setup becomes more complex than the logic under test, revisit the boundary or split the behavior into smaller tests.

## 9. Java Example: Choosing Boundaries for Checkout Behavior

Suppose the requirements are:

1. Do not create an order if the cart is empty.
2. Do not create an order if stock is insufficient.
3. Only charge payment once the order is valid and stock is confirmed.
4. On payment success, transition the order to `PAID` and emit an order-created event.
5. On payment failure, do not mark the order as paid.

The dependency ports can be modeled as:

```java
interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

interface OrderRepository {
    void save(Order order);
}

interface EventPublisher {
    void publish(OrderCreated event);
}
```

`CheckoutService` can be the SUT for checkout orchestration. `Order`, `Money`, and total-calculation rules can be real objects; the inventory/payment/repository/event ports can be replaced in unit/component tests to control scenarios.

### Testing the Empty Cart Rule

Behavioral unit: an empty cart is rejected and causes no external side effects.

Expected result:

- Returns `EMPTY_CART` error or equivalent per contract.
- Does not call inventory check.
- Does not call payment gateway.
- Does not save an order.
- Does not emit an order-created event.

Here, verifying interactions with external ports is reasonable because the requirement guarantees no side effects for an empty cart. There is no need to verify every internal method of `CheckoutService`.

### Testing Successful Payment

Behavioral unit: a valid order is paid and recorded with the correct state.

Setup:

- Cart contains one valid item.
- Inventory stub returns in stock.
- Payment stub returns success.
- Repository fake stores orders in memory.
- Event publisher spy records emitted events.

Expected result:

- Checkout succeeds.
- The order is saved with status `PAID`.
- The amount sent to the payment gateway equals the total per business rules.
- One `OrderCreated` event is emitted with the correct order ID.

### Testing Failed Payment

Behavioral unit: when the payment gateway declines, the system does not mark the order as paid.

Expected result depends on business policy: the order may be saved with status `PAYMENT_FAILED` or not saved at all, which must be clearly specified. The test needs to verify the actual state and effects rather than inferring from internal method names.

## 10. Example Tests with Stubs and Fakes

A simple example of how a fake repository stores state:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

This fake is suitable for testing component logic that needs to save and read an order within the same test. It does not simulate concurrency, transactions, or real database queries.

A payment stub can be written directly:

```java
final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        return result;
    }
}
```

This stub allows the test to control approved or declined payment responses. If the test needs to check the amount or call count, recording can be added or a library mock/spy can be used. Avoid adding counters to every stub if the test does not need to verify that interaction.

## 11. State Verification or Interaction Verification?

Two common verification approaches:

- **State verification:** checks state or output after the action.
- **Behavior/interaction verification:** checks interactions with collaborators.

State verification is generally more resilient when the goal is a business outcome. Interaction verification fits when the interaction is part of the contract or when no direct state can be observed.

| Scenario | Prefer | Reason |
|---|---|---|
| Total calculation function | State/result | The total value is the business outcome |
| Order after checkout | State | Order status and data must be right |
| Must not charge on invalid order | Interaction | Not calling the payment gateway is a critical condition |
| Emitting integration events | Interaction or message state | The event is an externally published effect |
| Calling internal helpers | Usually do not verify | Implementation detail subject to change |
| Retrying an external service at most N times | Interaction | Attempt count is part of the retry policy |

### Avoiding Over-Verification

A test asserting "calls `validateCart`, then `calculateTax`, then `calculateShipping`, then `persist` in exact order" can break when the team refactors without changing behavior. Only verify order when order affects the outcome or is a protocol guarantee.

For example, "confirm inventory before charging payment" is an important rule because charging before discovering an out-of-stock item creates unwanted side effects. Conversely, the call order of two independent pure functions generally does not need verification.

## 12. Placing Test Doubles at Stable Boundaries

A good boundary is usually where the system communicates with its environment or a collaborator with a clear contract:

- Interface to a payment gateway.
- HTTP client or message producer.
- Repository or database adapter.
- Clock or time source.
- File system or object storage.
- Email, SMS, or notification delivery service.

Substituting at stable boundaries keeps tests independent of how a module is split into private classes. For instance, mocking `PaymentGateway` is usually more durable than mocking an internal `PaymentRequestBuilder` class that only exists to support the current implementation.

### Ports and Adapters

In Ports and Adapters (Hexagonal Architecture), the application depends on a port (interface) describing needed capabilities; adapters connect that port to HTTP, a database, or an external provider. Tests can swap the real adapter for a fake or stub at the port.

You do not need to apply this architecture dogmatically to every application. The core idea is having a clear communication seam to control dependencies and test contracts.

### Do Not Create Interfaces Just to Mock

Not every class needs an interface. If a pure domain class has no external dependencies and can be instantiated directly, using the real object is usually simpler. Creating interfaces solely to enable mocking can complicate architecture without improving testability.

## 13. When Should Real Dependencies Be Used?

Use real collaborators when:

- They are small, deterministic, fast domain logic.
- Their behavior is part of the rule under test.
- Replacing them would cause the test to skip important logic.
- There is no I/O or hard-to-control shared state.
- Real setup is simple and results are reproducible.

For example, `Money`, `TaxRate`, `OrderLine`, or a pure policy should usually run for real when testing totals. Mocking these objects can leave the test asserting values it supplied itself rather than real calculations.

Real dependencies are also appropriate in integration tests: a real database in a container, a test broker, or a contract-conforming mock HTTP server. What to avoid is calling production services or uncontrolled external systems in automated tests.

## 14. When Should Dependencies Be Replaced?

Replace a collaborator when it:

- Makes slow network calls or calls external services.
- Causes irreversible side effects like charging money or sending real notifications.
- Depends on hard-to-control time, randomness, or environment state.
- Holds shared state that makes tests flaky.
- Is unrelated to the question under test.
- Needs to simulate rare failure modes hard to reproduce against the real service.

For example, a test for coupon expiration rules should use a fixed clock instead of relying on the system clock. A declined payment test should use a stub returning a declined status rather than sending a real transaction to the payment gateway.

### Caution When Replacing a Database

A fake repository can test orchestration logic, but it does not prove:

- SQL or ORM queries are correct.
- Transactions and rollbacks work.
- Constraints, indexes, or isolation levels are right.
- Data type and timezone mappings are accurate.
- Migrations are schema-compatible.

These behaviors require integration tests against an appropriate database. Do not use a fake repository to conclude that the entire persistence layer is correct.

## 15. Boundaries for Time, Randomness, and Configuration

Clocks, random generators, ID generators, and feature flags are dependencies that can make tests non-reproducible.

### Clock

Instead of calling `Instant.now()` directly inside expiration logic, pass a `Clock` or time abstraction. Tests use a fixed clock to verify behavior before, exactly at, and after expiration.

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);
```

A fixed clock keeps tests independent of the date they run. If elapsed time must be tested, use a controllable fake clock instead of `sleep`.

### Randomness Sources

If logic uses randomness to sample or generate IDs, control the seed or inject a replaceable random source. However, do not strip randomness out of integration tests if the random distribution itself is the behavior being evaluated.

### Configuration

Feature flags and environment variables should be configured explicitly in tests. A test should never depend on local machine settings or undocumented defaults.

## 16. Boundaries with Databases and Transactions

When the behavior under verification involves data persistence, choose the target explicitly:

- Testing domain rules before saving: a fake repository can be used.
- Testing the adapter mapping objects to records: needs a test database/container or compatible database.
- Testing multi-operation transactions: needs a test against a real transaction system or equivalent environment.
- Testing rollback when a step fails: needs to inject failure at the exact point and verify data after rollback.
- Testing uniqueness or concurrent updates: needs integration/concurrency tests with a real database.

An in-memory fake generally lacks database semantics for isolation, locking, constraints, or transactions. It is useful for a narrow scope, not as a replacement for all integration tests.

### Test Data and Cleanup

Integration tests need a data strategy:

- Create isolated data per test or per worker.
- Use transaction rollback if compatible with how the application accesses data.
- Delete data by test ID/namespace.
- Avoid run-order dependencies.
- Never use real data containing sensitive information.
- Verify cleanup after both passing and failing runs.

If tests run in parallel, data names or schemas may need separate namespaces to avoid conflicts.

## 17. Boundaries with HTTP, Message Brokers, and External Services

External communications must be tested at multiple levels.

### Unit/Component Tests

Replace HTTP clients or message producers with stubs/fakes to verify orchestration and response-handling rules. For example, a service receives HTTP 503 and retries according to policy.

### Contract Tests

Verify that the consumer builds valid requests and handles responses per the contract, or that the provider returns the expected schema, headers, status codes, and semantics. Contract tests catch incompatible changes on either side without running the full production system.

### Integration Tests

Run the real adapter against a mock server or sandbox service to verify serialization, headers, timeouts, retries, authentication, and protocol error handling.

### End-to-End Tests

Select a few critical journeys spanning multiple real services or a production-like environment. Keep their count controlled, as these tests are typically slow and environment-sensitive.

No single test replaces all levels. Unit tests prove local rules; contract/integration tests prove communication; end-to-end tests prove selected overall flows.

## 18. Testing Asynchronous Behavior and Events

When the SUT emits messages or events, tests must pinpoint the verification checkpoint:

- Event created in memory.
- Event written to an outbox.
- Message published to the broker.
- Consumer processed the message and updated state.

These checkpoints are not equivalent. A unit test may check that an event object is constructed. An integration test may check the outbox or broker. A consumer component test may verify that the message drives a state transition.

### Avoid Waiting with Sleep

Do not use `Thread.sleep()` with arbitrary durations to wait for events. Use bounded-timeout waiting, conditional polling, or synchronization supported by the test framework. Timeouts must report diagnostic messages and must not leave background workers running after the test fails.

### Verifying Exactly-Once vs. At-Least-Once

A broker may provide at-least-once delivery semantics. If a consumer can receive duplicate messages, tests should verify idempotent handling or deduplication per contract. Do not mock the broker and claim real delivery semantics have been tested.

## 19. Choosing Boundaries by Risk and Cost of Failure

Not every behavior requires the same test level. Prioritize based on:

- Impact if the behavior is wrong.
- Likelihood of defects.
- Logic complexity.
- Number of systems or owning teams involved.
- Difficulty of reproducing production failures.
- Test cost and desired feedback speed.

Example:

| Behavior | Risk | Boundaries to consider |
|---|---|---|
| Total and tax calculation | High | Unit/domain with real policies; add boundary tests |
| Access permission enforcement | High | Unit/component for rules; integration at middleware/API |
| Order persistence and transactions | High | Unit for rules; integration with database |
| Confirmation email sending | Medium | Unit with stub; adapter integration; never send real emails in routine tests |
| Date format display | Low to medium | Unit with fixed clock/locale |
| Cross-service checkout flow | High | Selected end-to-end plus many unit/contract/integration tests |

### Separating Tests by Type of Evidence

A critical rule may need multiple tests at different boundaries:

1. Unit test verifying calculations or decisions.
2. Component test verifying coordination within a module.
3. Contract test verifying request/response or message schema.
4. Integration test verifying database or adapter behavior.
5. End-to-end test verifying critical journeys.

These tests do not duplicate goals when each answers its own question and supplies distinct evidence. They become redundant only when multiple tests verify the exact same outcome without adding confidence.

## 20. Avoiding Brittle Tests

A *brittle test* frequently fails when internal structure changes even though behavior remains correct.

Common causes:

- Mocking too many internal classes.
- Asserting the order of every method call.
- Checking private details or call counts on non-contract helpers.
- Using large, hard-to-understand fixtures.
- Depending on time, randomness, test order, or shared data.
- Using overly broad snapshots without distinguishing meaningful fields.

### Testing Contracts Instead of Internal Call Graphs

Instead of requiring "method A calls B then C," ask:

- Given valid input, what outcome must appear?
- When a collaborator rejects, what state must be preserved?
- Are any external side effects forbidden?
- Is any specific ordering genuinely required for correctness?

If call order is a business rule, check it at the appropriate level. For example, verifying "do not charge before inventory is confirmed" is sound; verifying "call helper `buildPaymentPayload` before `mapOrder`" is usually an implementation detail.

## 21. Scoping Down When a Test Is Too Large

A test may be testing too much if:

- Setup requires many unrelated services and states.
- One test failure could stem from many different rules.
- It contains many assertions belonging to different behaviors.
- The test needs many mocks just to reach one small branch.
- Execution time is high mostly due to starting unrelated infrastructure.

### How to Split Tests

1. Group assertions by rule or behavioral outcome.
2. Identify shared preconditions.
3. Split tests when independent inputs and expected outcomes can be constructed.
4. Keep broad integration tests if they prove a critical cross-component contract.
5. Avoid splitting so finely that each test verifies only meaningless details.

For example, a giant checkout test can be split into:

- Empty cart is rejected.
- Out-of-stock order is not charged.
- Declined payment keeps appropriate state.
- Successful payment creates a `PAID` order.
- Event is emitted after the order is confirmed.

Some behaviors may still need an integration test to verify transactions and the outbox together.

## 22. Expanding Scope When a Test Is Too Small

A test may be too small if:

- It only verifies a method was called.
- All collaborators are mocked so no real logic produces a result.
- No meaningful output or state is checked.
- The test only proves a setter stored the exact value the test passed in.
- Small tests all pass while the module still integrates incorrectly.

In such cases, expand the scope to cover a complete domain behavior or component. Use real objects within the same module and replace only external dependencies.

## 23. Building Data and Fixtures Along Boundaries

A fixture is the data and state prepared for a test. Good fixtures clarify the conditions of a behavior; bad fixtures hide conditions behind layers of helpers.

### Minimal Meaningful Fixtures

- Create only the data needed for the behavior.
- Use business-meaningful values rather than arbitrary strings like `foo1` whenever possible.
- Express key state in the builder or test name.
- Avoid relying on hidden defaults.
- Do not share mutable fixtures across tests if state leakage is possible.

Examples of clear builder names:

```java
Order anOrderWithEligibleItems();
Order anOrderWithExpiredCoupon();
Order anOrderWithoutAvailableStock();
```

Builders should produce valid data by default. If invalid data is needed, the method name should make that explicit.

### Fixtures Do Not Replace Assertions

A builder named `paidOrder()` does not prove the SUT transitioned an order to `PAID`. The test must check the post-action state rather than trusting the fixture's name.

## 24. Documenting Boundaries and Test Doubles in Test Cases

To help others understand what a test proves, record the following fields:

| Field | Content |
|---|---|
| Test ID | Unique test identifier |
| Requirement/Rule ID | Source requirement or business rule |
| Behavior | Observable behavior to verify |
| SUT | Function, object, component, or API under test |
| Boundary | Real execution scope of the test |
| Real collaborators | Components running for real |
| Test doubles | Dummy/stub/spy/mock/fake and rationale |
| Preconditions | Initial data and state |
| Action | Triggering operation or event |
| Expected result | Values, state, or interactions to observe |
| Side effects | Permitted or forbidden external effects |
| Evidence | Assertions, responses, events, database state, or logs |

### Example Scope Record

```text
Test ID: CHK-EMPTY-01
Requirement: CHECKOUT-RULE-01
Behavior: Empty cart is rejected and triggers no payment.
SUT: CheckoutService
Real: Cart, Order validation, domain value objects
Stub: InventoryGateway not invoked
Mock/Spy: PaymentGateway, OrderRepository, EventPublisher
Precondition: Cart has no line items
Action: Invoke checkout
Expected: EMPTY_CART; no charge, no save, no publish
Boundary: Component test, no connection to external services or real database
```

This example makes clear what is under test, what executes for real, and why external ports are replaced.

## 25. Boundary Selection Matrix

When multiple behaviors exist, use a matrix to avoid putting every test at the same level.

| Behavior | Unit/domain | Component | Contract | Integration | End-to-end |
|---|---|---|---|---|---|
| Pricing and discount calculation | Primary | Optional | Infrequent | Infrequent | Selected flows |
| Authorization enforcement | Primary | Yes | API contract | Middleware/identity | Critical flows |
| Order persistence and transactions | Domain rule | Yes | Infrequent | Primary | Selected flows |
| Payment gateway communication | Response handling | Yes | Primary | Sandbox/adapter | Selected flows |
| Event publishing and consumption | Event creation | Yes | Schema/message | Broker/outbox | Selected flows |

"Primary" indicates the level that should supply the main evidence. "Optional" indicates supplementation when risk or architecture warrants it. Adapt the matrix to your actual product.

## 26. Process for Choosing Behavioral Units and Test Boundaries

1. **Read the requirement.** Identify rules, conditions, exceptions, and expected outcomes.
2. **Write the observable behavior.** Use Given/When/Then or an equivalent structure.
3. **Select the SUT.** Identify the function, object, component, API, or flow to evaluate.
4. **List collaborators.** Distinguish domain objects, I/O, external services, clocks, randomness, and configuration.
5. **Define the boundary.** Choose which components run for real and where dependencies are substituted.
6. **Assess risk.** Determine which behaviors require unit, component, contract, integration, or end-to-end evidence.
7. **Select test doubles if needed.** Use dummy, stub, spy, mock, or fake for a specific purpose.
8. **Define the oracle.** Prefer results and state; check interactions when interaction is part of the contract.
9. **Prepare fixtures.** Minimal data, explicit state, no hidden defaults.
10. **Write the test case.** Record ID, requirement, preconditions, action, expected result, and boundary.
11. **Check durability.** Evaluate whether the test depends on implementation details, time, or shared state.
12. **Add evidence at other levels.** If a narrow test cannot verify communication or transactions, add appropriate contract/integration tests.

## 27. Common Pitfalls

- **Equating one method with one test unit.** Misses behaviors spanning multiple objects or methods.
- **Equating one class with one test unit.** Can over-test structural details or miss actual behaviors.
- **Checking only method calls.** Does not prove business outcomes.
- **Mocking all collaborators.** The test may only verify how the mocks were configured.
- **Mocking pure value objects.** Skips real logic and complicates setup.
- **Using fake repositories to conclude SQL is right.** Fakes do not reproduce full database semantics.
- **Testing everything end-to-end.** Tests become slow and hard to diagnose.
- **Having only unit tests.** Misses mapping, transactions, contracts, and integration issues.
- **Mocking internal details.** Behavior-preserving refactors still break tests.
- **Verifying meaningless call ordering.** Introduces unnecessary coupling.
- **Leaving clocks or randomness uncontrolled.** Tests become non-reproducible over time.
- **Using sleep for async behavior.** Creates slow and flaky tests.
- **Overly large fixtures or hidden conditions.** Readers cannot tell why the test takes a branch.
- **Omitting boundary documentation.** Readers mistake mock tests for integration tests or vice versa.
- **Not linking tests to requirements.** Hard to tell which tests need updating when rules change.

## 28. Checklist Before Accepting a Test

- The behavior to verify is described in terms of observable outcomes.
- The test has one primary goal, reflected in its name.
- The SUT is clearly identified.
- The test boundary specifies real components and substituted components.
- Every test double has a concrete reason for existing.
- Critical domain logic is not bypassed via mocks.
- Assertions check meaningful outcomes or effects.
- Interactions are verified only when part of the contract.
- Fragile internal details are not checked unnecessarily.
- Clocks, randomness, configuration, and shared state are controlled when needed.
- The test causes no side effects on production services or real data.
- Where databases, brokers, or HTTP are involved, appropriate integration/contract levels are identified.
- The test has reproducible preconditions, data, and expected results.
- Links exist to requirements or business rules.
- When critical behavior crosses multiple boundaries, adequate evidence exists at the appropriate levels.

Choosing the right unit of behavior helps each test answer a meaningful question. Choosing the right boundary controls necessary dependencies while keeping critical logic running for real. When test doubles are used purposefully and outcomes are verified against the contract, the test suite becomes readable, resilient, and a reliable source of evidence for business rules.
