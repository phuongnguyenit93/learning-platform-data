# Avoiding Over-Mocking That Prevents Tests from Checking Real Behavior

In **VALIDATION_TESTING_TEST_DESIGN**, test doubles isolate a component from external or hard-to-control dependencies. However, replacing nearly every dependency with mocks can reduce a test to verifying only that mocks were invoked according to a script written by the test author. Tests continue to PASS even when real integration is broken, configuration is wrong, data is not persisted, or components are incompatible.

A test's purpose is to provide evidence about behavior committed by the system. Therefore, mocking boundaries must be chosen deliberately: keep enough real components to test critical logic and integration; substitute dependencies that need control, are costly, unstable, or sit outside the test's scope. This lesson explains test double types, how to pick substitution points, signs of over-mocking, and how to combine unit tests, integration tests, and contract tests.

## 1. What Is a Test Double?

A test double is a substitute object or component used in a test to stand in for a dependency. It can supply data, record calls, simulate responses, or implement part of the real dependency's behavior.

For example, an `OrderService` must call `PaymentGateway`. When testing total calculation and order state transition rules, a test can replace `PaymentGateway` with a test double to avoid sending real transactions. Yet if the test mocks `OrderService`, the repository, the mapper, the validator, and every collaborator, it no longer exercises most of the behavior it aimed to verify.

Test doubles are commonly used to:
- Isolate the component under test.
- Control success, error, and timeout responses.
- Avoid calling external services or triggering real side effects.
- Supply input data that is hard or expensive to prepare.
- Verify meaningful interactions at boundaries.
- Make tests faster and more stable.

Test doubles are not the target of testing. They are supporting tools for testing the behavior of real components within a chosen scope.

## 2. Common Types of Test Doubles

Terminology varies across frameworks and literature, but typical roles include:

| Type | Primary role | When appropriate |
|---|---|---|
| Dummy | Object passed in but unused by the test | Satisfying function signatures or irrelevant parameters |
| Stub | Returns predefined data | Controlling dependency responses |
| Fake | Simple implementation with limited real execution | Replacing a database or service with a lightweight test version |
| Spy | Records calls or arguments for later inspection | Verifying an important interaction |
| Mock | Has pre-declared interaction expectations and fails the test if unmet | Verifying meaningful boundary communication |

Some libraries label every substitute object a "mock," even when its role is merely a stub or fake. When designing tests, care about what the object actually does rather than the class name assigned by the framework.

### Dummy

A dummy exists solely to be passed into a function. The test neither reads its result nor verifies interactions on it.

~~~ts
const unusedLogger = {} as Logger;
const result = calculateTax(invoice, unusedLogger);
~~~

A dummy fits when the logger is irrelevant to the behavior under test. If logging is part of an audit requirement, you cannot pass a dummy and claim audit behavior has been verified.

### Stub

A stub returns predefined responses:

~~~ts
const exchangeRateStub = {
  getRate: async () => 25000
};
~~~

Stubs let a test check how a component handles a specific exchange rate. They do not prove the client communicates properly with the real exchange-rate service.

### Fake

A fake has simple, executable behavior. For instance, `InMemoryOrderRepository` stores orders in a map instead of a real database. A fake can verify in-memory creation, retrieval, and updates, yet it does not prove real database transactions, indexes, constraints, or queries work properly.

### Spy

A spy records how a dependency was called:

~~~ts
const calls: string[] = [];
const notifierSpy = {
  send: async (message: string) => {
    calls.push(message);
  }
};
~~~

Spies are useful when call counts or arguments are part of the behavior to verify, such as not sending notifications when an order is rejected. Avoid verifying every internal helper call if it is purely an implementation detail.

### Mock

A mock typically declares interaction expectations before running the test:

~~~ts
paymentGatewayMock
  .expects("charge")
  .once()
  .withArgs(expectedPaymentRequest)
  .returns(approvedPayment);
~~~

Mocks can enforce boundary communication contracts, though overly detailed expectations tightly couple tests to call order or internal structure. Behavior-preserving refactors can break many mock-heavy tests.

## 3. System Boundaries Are Where Substitution Should Be Considered

A boundary is where the component under test communicates with another component or the outside world. Examples:
- HTTP APIs or third-party provider services.
- Databases, message brokers, and object storage.
- Email or SMS delivery systems.
- System clocks, timezones, and random sources.
- File systems or hardware devices.
- Payment gateways, identity providers, or identity services.
- Another service with an independent deployment lifecycle.

These are typically appropriate places for test doubles because tests should not trigger real transactions, depend on public networks, or mutate external data.

Even so, not every collaborator needs mocking. A pure calculation class, value object, or simple validator can usually run for real. Mocking everything leaves the test verifying only how mocks are wired together, not the component's real logic.

### Boundary Diagram

~~~mermaid
flowchart LR
    A[Test] --> B[Real application service]
    B --> C[Real domain logic]
    B --> D[Test double at external boundary]
    D --> E[Simulated external provider]
    B --> F[Real local adapter or repository]
    F --> G[Test database or local infrastructure]
~~~

The diagram illustrates one option: keep the service and domain logic real, replace the external provider, and use either a test database or a fake for the repository depending on the goal. No single setup fits every test.

## 4. Define the Goal Before Choosing Mocks

Before replacing a dependency, answer:
1. What behavior must this test prove?
2. Which component is responsible for that behavior?
3. Which dependencies make the test slow, flaky, costly, or side-effect-prone?
4. If a dependency is replaced with a mock, what part of the contract goes untested?
5. Is a fake or real test environment more suitable?
6. Is a separate integration test needed to verify the mocked boundary?

For example, when testing `OrderService`, goals may include:
- Calculate order totals accurately.
- Reject orders when inventory is insufficient.
- Send payment requests only when the order is valid.
- Record order status per the payment response.
- Avoid charging twice when a request is retried.

`PaymentGateway` is usually a sound boundary for stubbing responses or simulating errors. Domain calculations and state transition rules should run for real. The repository can be a fake in unit tests, paired with integration tests against a real database to verify persistence and transactions.

## 5. Signs of Over-Mocking

A test may be over-mocking when:
- Nearly all dependencies are mocked, even pure or simple classes.
- The test verifies a series of internal calls instead of business outcomes.
- Every collaborator method is stubbed to mirror the current implementation flow.
- Tests must be updated whenever a private helper is renamed or extracted.
- No tests run through real adapters or integrations.
- Mocks return ideal outputs that ignore real schemas, errors, or semantics.
- Tests PASS while the application fails when connecting to the database or provider.
- Mock setup is longer than the action and assertions combined.
- The test checks that one mock called another mock rather than checking user-visible behavior.

A large mock count alone is not automatically wrong. A test orchestrating several external systems may need multiple doubles. The issue is whether the test still exercises critical logic and produces evidence matching its goal.

## 6. Risks of Checking Only Interactions

An interaction is a component calling a dependency with a particular method, arguments, or frequency. It is useful evidence when the interaction carries business significance, yet it does not replace assertions on outcomes.

Example:

~~~ts
expect(paymentGateway.charge).toHaveBeenCalledTimes(1);
~~~

This assertion only shows the method was invoked. It does not prove:
- The amount sent was right.
- The order moved to the appropriate state.
- The transaction linked to the right order ID.
- Provider output was handled properly.
- Retried requests avoid creating a second charge.

A stronger test combines the necessary assertions:

~~~text
- Charge is called exactly once with the contract's order ID and amount.
- Order is persisted in PENDING_PAYMENT or PAID based on the response.
- Payment reference is persisted and linked to the right order.
- No second transaction is created when handling the same idempotency key.
~~~

Verify calls only when the call itself is what must be protected, such as not sending emails before order confirmation. For the rest, prefer checking observable outcomes and state.

## 7. Over-Mocking Example in OrderService

Suppose the service follows this flow:
1. Validate the cart.
2. Calculate the total.
3. Check inventory.
4. Create the order.
5. Send the payment request.
6. Update the status.

An over-mocked test might replace every component with mocks:
- `CartService` returns an already-validated cart.
- `PriceCalculator` returns a fixed total.
- `InventoryService` returns in-stock.
- `OrderRepository` pretends saving succeeded.
- `PaymentGateway` returns approved.
- `OrderStateManager` pretends to return PAID.

The test then merely asserts the mocks were called in sequence. It never executes pricing calculations, inventory checks, order persistence, or real state transitions. If `PriceCalculator` has a bug or `StateManager` allows transitioning from CANCELLED to PAID, the test can still PASS.

### Choosing Better Boundaries

| Component | Choice in service unit test | Reason |
|---|---|---|
| OrderService | Real | Target under test |
| PriceCalculator | Real | Pricing rules must actually execute |
| OrderState logic | Real | State transition rules must be tested |
| Inventory boundary | Stub/fake | Control stock responses |
| PaymentGateway | Stub/mock | Avoid real charges and simulate outcomes |
| Repository | Fake or test database | Depends on whether checking logic or persistence |

With this setup, the test executes most of the business logic. A separate integration test verifies the adapters, repository, and provider contract.

## 8. Stubbing Responses, Mocking Interactions, and Faking State

Select double types by need:
- Need a fixed return value to reach a branch: use a stub.
- Need to check a dependency was not called or called once: use a spy/mock.
- Need to persist and read data across multiple operations: consider a fake.
- Parameter irrelevant to the test: dummy.
- Need to verify real integration: use real components in a test environment.

Examples:
- Stub `PaymentGateway` to return approved, declined, or timeout.
- Spy on `NotificationSender` to ensure no notification is sent on rejected orders.
- Fake repository stores orders to test update flows.
- Test database verifies unique constraints and transactions.
- Contract tests check requests/responses between adapter and provider against the contract.

Do not pick mocks just because the framework makes them convenient. Choose based on the evidence the test needs to produce.

## 9. When Should Real Dependencies Be Used?

Use real dependencies when:
- They run locally or in a stable test environment.
- Initialization cost is low.
- They cause no unintended side effects.
- Their behavior is an important part of the test objective.
- State can be reset after each test.
- The test needs to catch configuration, mapping, query, or transaction bugs.

For example, when testing a repository, a database in a test container offers stronger evidence than a mock returning canned objects. It can uncover:
- Incorrect queries or mappings.
- Missing migrations.
- Undeclared constraints.
- Broken transaction rollbacks.
- Lost data types or precision.

It does not have to be the production database. A test database running the same engine or a compatible version is usually better than a fake when the goal is verifying real persistence behavior.

## 10. When Should Fakes Be Used?

Fakes are useful when you need a stateful dependency without heavy infrastructure. For instance, an `InMemoryRepository` can:
- Store objects by ID.
- Look up objects.
- Update state.
- Return copies to avoid sharing mutable state.
- Support resetting between tests.

A fake should simulate the portion of the contract used by the test. If the fake omits transactions, concurrency, or constraints present in the database, document those limits and maintain corresponding integration tests.

Avoid making fakes so complex they turn into a second database or provider implementation. When a fake must replicate many implementation details, maintenance can cost more than using real test infrastructure.

## 11. Mocks Should Not Replicate the Full Implementation

A common mistake is mocking individual internal methods of the component under test. For example, a test mocks `validateCart`, `calculateTotal`, `reserveStock`, and `persistOrder`, then invokes an orchestrating function. With all critical behavior replaced, the test no longer tests the service.

Mock dependencies at the boundaries the service talks to, while letting internal methods and domain logic run for real.

If a class is impossible to test without mocking its own internal methods, that often signals tangled responsibilities or unclear dependency seams. Improve design by:
- Extracting pure domain logic into directly callable components.
- Injecting dependencies via constructors or interfaces.
- Creating adapters for external services.
- Separating orchestration from calculation.
- Reducing shared state and hidden side effects.

Do not refactor solely to make everything mockable. Prioritize designs that make real behavior easy to test.

## 12. Avoid Testing Non-Contract Call Ordering

Mock frameworks often allow asserting call order. This is essential when order matters, such as authorizing before reading sensitive data or reserving stock before confirming an order per contract.

However, do not assert the order of internal helpers if users observe no difference and the specification makes no ordering requirement.

Examples:
- Meaningful: do not call `PaymentGateway` when validation fails.
- Meaningful: emit `OrderConfirmed` only after payment is confirmed.
- Usually meaningless: whether helper `formatAddress` runs before or after `buildLabel` when the output is identical.

Unnecessary ordering assertions make tests fragile during refactors without adding behavioral evidence.

## 13. Test Doubles Must Reflect Real Contracts

Stubs or fakes can make tests artificially easy if they simulate only happy paths. Real dependencies can:
- Return errors with different schemas.
- Time out after already processing the request.
- Return missing data or new fields.
- Reject due to permissions or rate limits.
- Have latency and asynchronous processing.
- Enforce idempotency.
- Cap call rates.
- Roll back or return indeterminate states.

Test doubles should simulate critical contract outcomes, not just convenient ones.

For example, `PaymentGateway` needs scenarios for:
- Approved.
- Declined.
- Timeout before the provider receives the request.
- Timeout after the provider may have processed it.
- Authentication or configuration errors.
- Malformed responses if the adapter must handle them.

Never assume every timeout means the transaction did not occur. Integration contracts must define status queries or reconciliation before retrying.

## 14. Contract Tests Detect Drifting Test Doubles

Test doubles can diverge from real dependencies over time. A provider API changes fields, error rules, or semantics while stubs/fakes keep old behavior. Unit tests keep PASSING because they run solely against doubles.

Contract tests verify that both sides adhere to a shared communication contract:
- Requests use the right method, path, headers, and payload.
- Responses match expected schemas and data types.
- Error codes and error classifications match.
- Idempotency, retry, or correlation rules hold.
- Provider and consumer remain compatible with the contract version.

Contract tests can use a provider sandbox, a contract-generated stub server, or real provider verification in a test environment. Implementation varies by architecture. What matters is that the contract is not assumed solely from consumer-authored mocks.

### Distinguishing Evidence Layers

| Test type | Components running for real | Components that can be replaced |
|---|---|---|
| Unit test | Logic under test | External dependencies |
| Integration test | Multiple components integrating | Distant services may be stubbed |
| Contract test | Consumer/provider or adapter per contract | Provider sandbox or contract verifier may be used |
| End-to-end test | Main user flows and integrations | Substitute only external systems outside the test environment |

No single test type fully replaces the others.

## 15. Example: Testing Payment Decline Without Over-Mocking

Goal: when the provider declines payment, the order is not marked PAID and no `OrderPaid` event is emitted.

Setup:
- Real `OrderService`.
- Real order state rules.
- Fake repository or test database.
- `PaymentGateway` stub returning a declined result.
- `EventPublisher` spy if event emission is a side effect to verify.

Scenario:
1. Create an order in `PENDING_PAYMENT`.
2. Invoke payment confirmation.
3. Gateway returns declined.
4. Re-read the order.
5. Verify state follows the decline policy.
6. Verify no `OrderPaid` event was emitted.
7. Verify no successful payment record was created.

Key point: the test runs real state transition logic and persistence within the chosen scope. Only the gateway is replaced because it is an external boundary. The event spy verifies a business-significant interaction.

## 16. Example: Testing a Repository Against a Real Test Database

Suppose the requirement is that every order has a unique idempotency key. A mock repository can be configured to throw a duplicate error, yet that does not prove the database actually has a unique constraint.

An integration test should:
1. Initialize the test database with real migrations.
2. Insert an order with key K.
3. Attempt to insert another order with the same key K.
4. Verify the database rejects it per contract.
5. Verify only one valid order exists.
6. Verify the adapter maps the error properly.

Mocks can still be used in unit tests to verify how the service reacts to duplicate errors. Still, only a database test verifies the constraint truly exists.

## 17. Controlling Clocks, Randomness, and Environment Without Mocking Everything

Some hard-to-control dependencies can be wrapped behind small abstractions:
- A `Clock` interface providing fixed time.
- A random provider yielding deterministic value sequences.
- A file storage interface using a temporary directory.
- An HTTP client interface pointing to a test server.
- A message publisher interface using a test broker or recorder.

Do not mock the entire framework or runtime. Introduce seams only where the system genuinely needs control.

For example, replacing `SystemClock.now()` with an injected `Clock` lets tests check payment deadlines right at time boundaries without swapping out every other class.

## 18. Selecting Test Doubles by Risk and Cost

Evaluate each dependency using these questions:
- Does it cause real side effects?
- Does it depend on networks or external services?
- Is it slow or expensive?
- Can state be reset?
- Is the dependency's behavior part of the requirement under verification?
- If replaced by a double, which risks go undetected?

Reference matrix:

| Dependency | Risk when real in unit tests | Risk when mocked | Usually appropriate choice |
|---|---|---|---|
| Pure calculator | Low | Hides logic defects | Use real |
| Value object | Low | Test skips object rules | Use real |
| Payment provider | Real charges, network, external state | Mocks may drift from contract | Stub in unit; separate contract/sandbox test |
| Database repository | Slow and requires setup | Misses query/constraint/transaction bugs | Fake for unit; test database for integration |
| Clock | Non-deterministic over time | Overly broad mocks add complexity | Small clock abstraction |
| Message broker | Infrastructure and async | Misses serialization/delivery issues | Fake or stub for unit; broker test for integration |
| Logger | Usually low risk | Log assertions tightly couple to implementation | Dummy if out of scope; spy when audit is a requirement |

This is a starting guide, not an absolute rule. Decisions depend on each test's objective.

## 19. Signs a Test Checks Implementation Instead of Behavior

A test often couples too tightly to implementation when:
- Renaming a private method fails the test.
- Splitting one internal class into two requires fixing many mock expectations.
- The test asserts call counts on pure helpers despite counts not being in the contract.
- The test needs to know the exact call order of repository methods to verify a simple result.
- A refactor preserving outputs and side effects breaks a wave of tests.

To improve:
- Place assertions at observable boundaries.
- Verify business outcomes and post-action state.
- Verify interactions only when meaningful.
- Keep tests scoped to behaviors rather than class structure.
- Separate integration tests to verify real connectivity.
- Never expose private methods solely for testing.

## 20. Splitting Tests by the Question to Answer

A balanced test suite can include:
- Unit tests for business rules and conditional branches.
- Service tests using stubs/fakes for external dependencies.
- Repository integration tests with a database.
- Contract tests for inter-service communication.
- End-to-end tests for critical user journeys.

Example for order placement:

| Question | Appropriate test |
|---|---|
| Are totals and discounts calculated accurately? | Unit test using real calculator |
| Is insufficient stock rejected? | Service test with inventory stub |
| Are orders saved and transactions rolled back properly? | Repository integration test |
| Do payment requests/responses follow the contract? | Contract test or sandbox integration |
| Can users complete checkout end-to-end? | End-to-end test |

There is no need to turn every test into an end-to-end test. The goal is placing each question at the test level that delivers appropriate evidence at reasonable cost.

## 21. Comparison Example: Over-Mocked Test vs. Behavior-Preserving Test

### Over-Mocking Approach

~~~ts
const calculator = mock<PriceCalculator>();
calculator.total.returns(210000);

const inventory = mock<InventoryService>();
inventory.reserve.resolves(true);

const repository = mock<OrderRepository>();
repository.save.resolves(order);

const gateway = mock<PaymentGateway>();
gateway.charge.resolves(approved);

const stateManager = mock<OrderStateManager>();
stateManager.markPaid.returns(paidOrder);

await service.placeOrder(command);

expect(calculator.total).toHaveBeenCalled();
expect(inventory.reserve).toHaveBeenCalled();
expect(repository.save).toHaveBeenCalled();
expect(gateway.charge).toHaveBeenCalled();
expect(stateManager.markPaid).toHaveBeenCalled();
~~~

This snippet mainly checks a sequence of calls. It never runs total calculations, inventory reservation, persistence, or state transition rules.

### Preserving Logic Under Test

~~~ts
const repository = new InMemoryOrderRepository();
const inventory = new InventoryStub({ available: true });
const gateway = new PaymentGatewayStub({ result: approved });

const service = new OrderService(
  repository,
  new RealPriceCalculator(),
  inventory,
  gateway
);

const result = await service.placeOrder(command);

expect(result.status).toBe("PAID");
expect(result.total).toBe(expectedTotal);

const saved = await repository.findById(result.orderId);
expect(saved.status).toBe("PAID");
expect(saved.lines).toEqual(expectedLines);
expect(gateway.requests).toHaveLength(1);
~~~

This remains an illustrative example. Real tests must match the project's API and choose appropriate fakes/stubs. If database transactions are in scope, swap `InMemoryRepository` for a test database in an integration test.

## 22. Avoid Fakes That Ignore Dependency Semantics

A fake can feel realistic while missing critical rules:
- Real databases have isolation and transactions; fakes do not.
- Real brokers have retries and redelivery; fakes only append to a list.
- Real providers enforce idempotency; fakes always return approved.
- Real file systems have permissions and locking; fakes only keep objects in memory.
- Real clocks involve timezones and daylight saving; fakes return a plain timestamp.

Explicitly document what a fake simulates and what it omits. Never use results from a fake to draw conclusions about semantics the fake does not implement.

One control mechanism is running the same contract test suite against both the fake and the real adapter where design permits. For a repository, define contract tests covering save, find, update, uniqueness, and transaction semantics. Any fake that fails the contract is unsuitable for that goal.

## 23. Managing Test Doubles to Prevent Drift Over Time

Test doubles require maintenance:
- Name them to reflect their role, such as `PaymentGatewayStub` or `InMemoryOrderRepository`.
- Keep interfaces small, containing only behaviors needed for tests.
- Do not copy the entire implementation of the real dependency.
- Maintain contract tests for important fakes.
- Update doubles when communication contracts change.
- Remove unused stubs.
- Avoid a global shared mock with state leaking between tests.
- Reset spies/mocks after every test.

If many tests repeat complex mock setups, consider a fixture builder or a simple stateful fake. Still, avoid building an overly large shared abstraction just to save a few setup lines.

## 24. Checklist for Right-Sized Mocking

- [ ] Test objective and behavior to prove are clearly stated.
- [ ] Component under test runs for real.
- [ ] Core domain logic, calculators, and value objects are not inadvertently mocked.
- [ ] External or unstable dependencies are replaced at sensible boundaries.
- [ ] Each test double has a clear role: dummy, stub, fake, spy, or mock.
- [ ] Mock expectations verify only meaningful interactions.
- [ ] Assertions verify outcomes and state, not just calls.
- [ ] Fakes are not used to conclude about transactions or unsimulated semantics.
- [ ] Integration tests exist for critical databases, brokers, or adapters.
- [ ] Contract tests exist when consumer and provider evolve independently.
- [ ] Critical failure, timeout, retry, and idempotency scenarios are tested.
- [ ] Tests do not rely on private details or internal helper ordering.
- [ ] Test doubles are reset and do not share unintended mutable state.
- [ ] Limitations and simulation scope are explicitly documented.

## 25. Practice Exercise

An order-completion feature depends on `PriceCalculator`, `InventoryRepository`, `OrderRepository`, `PaymentGateway`, and `NotificationSender`.

Design three test groups:

1. Unit/service tests verifying total calculation, rejection on insufficient stock, and handling of declined payments.
2. Integration tests verifying the repository with a database, including order persistence, unique idempotency keys, and rollbacks.
3. Contract or sandbox tests verifying `PaymentGateway` requests and responses.

For each group:
- Specify which components run for real.
- Choose which dependencies use stubs, fakes, spies, or mocks.
- Write at least three assertions on outcomes or state.
- Identify one interaction worth verifying for business significance.
- State one defect that test group can catch and one defect it cannot catch.
- Explain which test would detect if a fake or mock drifted from the real contract.

**Self-assessment criteria:** Tests execute in-scope logic; only controllable dependencies are doubled; assertions tie to observable behavior; complementary tests cover integration boundaries; internal refactors do not break tests when behavior is unchanged.

Avoiding over-mocking does not mean eliminating mocks from every test. What matters is keeping real behavior under test and using test doubles cleanly at boundaries. When unit tests, integration tests, and contract tests reinforce one another, the team validates logic, state, and real communication while keeping suite cost and stability under control.
