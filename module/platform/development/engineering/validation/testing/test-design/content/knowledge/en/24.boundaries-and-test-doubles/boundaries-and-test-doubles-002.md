# Distinguishing Real Dependencies, Dummies, Stubs, Fakes, Spies, and Mocks

A software component rarely works in isolation. An ordering service might call a data repository, a payment gateway, an email service, the system clock, or external APIs. During testing, these dependencies can make tests slow, hard to reproduce, costly, or environment-dependent. The team needs to decide when to use a real dependency and when to replace it with a test helper object.

Substitute objects are collectively called **test doubles**. However, dummies, stubs, fakes, spies, and mocks serve distinct roles. If used interchangeably, tests may verify unimportant details, become brittle, or fail to test the real contract between components.

This lesson distinguishes real dependencies from the five types of test doubles, explains how they operate at component boundaries, provides concrete examples, and guides selection based on testing goals.

After this lesson, learners will be able to:

- Identify real dependencies and boundaries that need control in a test.
- Distinguish the purpose of dummies, stubs, fakes, spies, and mocks.
- Select test doubles based on the need to supply data, record interactions, or substitute a service.
- Distinguish state verification from interaction verification.
- Avoid over-mocking and understand the limitations of tests using fakes or stubs.
- Combine unit tests, integration tests, and contract tests to verify both logic and real connectivity.
- Write readable, stable tests whose expected results tie directly to the behavior being protected.

## 1. Dependencies and Boundaries in Testing

A dependency is a component that another component needs to perform its work. A dependency can be an in-process object, an internal module, a database, a file system, a clock, a queue, or a network service.

For example, `OrderService` may depend on:

- `OrderRepository` to read and save orders.
- `PaymentGateway` to collect payment.
- `EmailSender` to send confirmations.
- `Clock` to determine order creation timestamps.
- `InventoryService` to reserve or deduct stock.

A boundary is the point where the component under test interacts with a dependency. A boundary can be a method call, interface, API, network connection, file operation, or data query.

### 1.1. Simple Dependency Diagram

```mermaid
flowchart TD
    A[OrderService - component under test]
    A --> B[OrderRepository]
    A --> C[PaymentGateway]
    A --> D[EmailSender]
    A --> E[Clock]
    B --> F[(Database)]
    C --> G[Payment Provider]
    D --> H[Email Provider]
```

In a unit test for `OrderService`, some boundary dependencies can be replaced to focus on ordering logic. In an integration test, `OrderRepository` and a real test-environment database can be kept to verify mappings and queries. In an end-to-end test, execution may flow through multiple real components or controlled sandboxes.

### 1.2. Why Not Always Use Real Dependencies?

Real dependencies provide evidence close to how the system behaves in production, yet they can:

- Be slow or flaky due to networks and external systems.
- Incur costs, send real emails, or trigger real transactions.
- Require complex accounts, data, or configuration.
- Make rare scenarios like timeouts, auth errors, or malformed responses hard to trigger.
- Cause tests to depend on execution order or shared state.

Test doubles help control these factors. However, a test double does not prove the real dependency behaves the same way. Therefore, pick boundaries carefully and maintain integration or contract tests for critical connections.

## 2. Real Dependencies

A real dependency is the actual implementation of the component the system uses, or a real instance of that component in a test environment.

Examples:

- Using a PostgreSQL database running in a test container.
- Using the real implementation of `TaxCalculator` in a unit test.
- Using a temporary file system to verify read/write operations.
- Using the real SDK connecting to a payment provider's sandbox.
- Using the real system clock when time does not need control.

### 2.1. When to Keep Real Dependencies

Keep a real dependency when its own behavior is what needs verification or when replacing it would lose vital evidence.

Examples:

- Checking repository queries, transactions, constraints, and mappings: needs a real database in an integration test.
- Checking whether a serializer matches the library format in use: use the real serializer.
- Checking system integration against a provider sandbox: send real requests to the sandbox.
- Checking pure tax calculation logic with no I/O: use the real tax calculator implementation, not a fake.

### 2.2. When Real Dependencies Cause Friction

If a test only checks how `OrderService` handles approved vs. declined payment results, calling the real provider in every test may be unnecessary. A stub or fake at the `PaymentGateway` boundary gives deterministic, fast outcomes without unintended transactions.

There is no absolute rule that "real dependencies are always better" or "every dependency must be mocked." The question to answer is: what evidence does the test need, and which dependencies must be real to produce that evidence?

## 3. What Is a Test Double?

A test double is a substitute object or component placed into a test to play the role of a dependency. It can supply data, execute simple behavior, record calls, or verify interactions.

Five roles are commonly distinguished:

| Type | Primary role | Question it helps answer |
|---|---|---|
| Dummy | Passed in but never used | Does the function require this parameter solely to match its signature? |
| Stub | Answers with configured data | How does the component under test handle dependency result X? |
| Fake | Simple working implementation substituting for the real dependency | Does the logic work with a lightweight implementation that has real behavior? |
| Spy | Records actual calls for later inspection | What arguments and how many times was the dependency called? |
| Mock | Sets interaction expectations and verifies them | Did the component follow the specified communication contract? |

These categories describe **roles in a test**, not necessarily five separate library classes. One framework may supply an object that both configures return values and records calls. When describing a test, name it according to how the test uses the object.

## 4. Dummy – An Unused Object

A dummy is a value passed in to satisfy a function or interface signature, where the test does not expect the component under test to read or invoke it.

Example:

```javascript
function formatReceipt(order, logger) {
  return `Receipt for ${order.id}`;
}

test("format receipt from order id", () => {
  const order = { id: "ORD-101" };
  const unusedLogger = {};

  const result = formatReceipt(order, unusedLogger);

  expect(result).toBe("Receipt for ORD-101");
});
```

`unusedLogger` exists only because the function takes a logger parameter; in this test it provides no behavior and is never used.

### 4.1. Characteristics of a Dummy

- Supplies no answers required by the logic.
- Needs no real behavior implemented.
- Usually `null`, an empty object, a default value, or a trivial instance.
- If the component starts using the dummy, the test may fail or require switching to an appropriate stub/fake.

### 4.2. When to Use a Dummy

Use a dummy when a parameter is mandatory per the API yet irrelevant to the behavior under test. If the test needs to verify the logger was called, an empty object is no longer suitable; a spy may be used instead.

Do not pass a dummy for a dependency that the component actually needs. That only produces runtime errors or causes the test to miss its target.

## 5. Stub – Providing Predefined Answers

A stub is a test double that returns preconfigured data or outcomes. It controls the scenario that a dependency supplies to the component under test.

Example: testing how `OrderService` handles successful payment:

```javascript
const paymentGatewayStub = {
  charge: async () => ({
    status: "APPROVED",
    transactionId: "TX-9001"
  })
};

test("marks order paid when payment is approved", async () => {
  const repository = new InMemoryOrderRepository();
  const service = new OrderService(repository, paymentGatewayStub);

  const result = await service.placeOrder({
    customerId: "C-10",
    amount: 250000
  });

  expect(result.status).toBe("PAID");
  expect(result.transactionId).toBe("TX-9001");
});
```

The stub returns a deterministic response so the test focuses on how `OrderService` handles payment status.

### 5.1. Scenario-Based Stubs

Stubs can be configured to return:

- Payment approved.
- Payment declined.
- Timeout or connection error.
- Record not found.
- Empty list.
- Response missing optional fields.
- Transient error on the first call followed by success on a subsequent call.

Error stub example:

```javascript
const paymentDeclinedStub = {
  charge: async () => ({
    status: "DECLINED",
    reason: "INSUFFICIENT_FUNDS"
  })
};
```

### 5.2. Stubs Do Not Necessarily Verify Interactions

A stub's main purpose is to supply answers. If a test only uses a stub, it does not inherently prove the dependency was called the right number of times or with the right arguments. If that is a requirement, combine with a spy or mock.

For example, a stub returns `APPROVED` without the test checking the amount passed in. The service might send the wrong amount and still receive a success response. Add interaction assertions or verify transactions at an appropriate layer.

### 5.3. Avoid Overly Broad Stubs

A stub returning the same result for every input can mask parameter-mapping bugs. If behavior depends on amount, currency, or customer ID, configure the stub per those fields or use a fake with simple logic. Do not make a stub so complex that it mirrors the real system.

## 6. Fake – Lightweight Working Implementation

A fake is a working implementation that is simpler or unsuitable for production. It simulates part of the real dependency's contract so tests run fast and independently.

Example of `InMemoryOrderRepository` storing orders in memory instead of a database:

```javascript
class InMemoryOrderRepository {
  constructor() {
    this.orders = new Map();
  }

  async save(order) {
    this.orders.set(order.id, structuredClone(order));
  }

  async findById(id) {
    const order = this.orders.get(id);
    return order ? structuredClone(order) : null;
  }
}
```

The fake repository performs real in-memory saves and reads, but it does not enforce transactions, constraints, isolation, or SQL queries like a real database.

### 6.1. How a Fake Differs from a Stub

| Stub | Fake |
|---|---|
| Returns preconfigured answers | Executes simple logic to produce results |
| Typically does not simulate full behavior | Has a working subset of behavior |
| Used to control dependency responses | Used to substitute a dependency with a lightweight implementation |
| Example: always returns `APPROVED` | Example: in-memory repository capable of saving and querying multiple orders |

A stub can have multiple return branches, yet it remains a stub if its main role is supplying predefined responses. A fake performs behavior driven by state or input data.

### 6.2. Example of a Fake Clock

A `FakeClock` or `FixedClock` can return timestamps controlled by the test:

```javascript
class FakeClock {
  constructor(now) {
    this.current = new Date(now);
  }

  now() {
    return new Date(this.current);
  }

  advance(milliseconds) {
    this.current = new Date(this.current.getTime() + milliseconds);
  }
}
```

A test can advance time to check expiration without waiting in real time. The fake clock has simple stateful behavior: the current time shifts via `advance`.

### 6.3. Risks of Fakes

Fakes may omit important details of real dependencies:

- Real databases have distinct constraints, transactions, and isolation.
- Real file systems have permissions, encodings, and file-locking semantics.
- Real message brokers have retries, ordering, and delivery semantics.
- A fake clock does not simulate all OS clock or timezone characteristics.

Thus, fakes are helpful for fast tests, while integration or contract tests are needed to verify critical differences from the real dependency.

## 7. Spy – Recording Occurred Interactions

A spy records how it was called so the test can inspect interactions after execution. A spy does not usually pre-enforce that a call must happen; it records what actually occurred.

Example:

```javascript
function createEmailSpy() {
  const calls = [];

  return {
    calls,
    async send(message) {
      calls.push(structuredClone(message));
      return { accepted: true };
    }
  };
}

test("sends confirmation to the order customer", async () => {
  const emailSpy = createEmailSpy();
  const service = new OrderService(repository, paymentStub, emailSpy);

  await service.confirmPaidOrder("ORD-101");

  expect(emailSpy.calls).toHaveLength(1);
  expect(emailSpy.calls[0].to).toBe("buyer@example.test");
  expect(emailSpy.calls[0].template).toBe("ORDER_PAID");
});
```

The spy in this example both records calls and returns a simple response. The test verifies send count and message content.

### 7.1. Spies Can Wrap Real Dependencies

Some frameworks allow spying on a real method: the call still runs the original implementation while the framework records call counts and arguments. This is commonly called a spy-on or partial spy.

For example, a spy can observe `logger.info` while calling the real logger. Watch out for side effects: if the real method ships logs externally or writes files, the test still triggers those effects.

### 7.2. When to Use a Spy

- Checking that an email or event was sent with the right payload.
- Checking that a repository was called to persist a specific object.
- Checking retry counts.
- Checking that a dependency was not called when an operation was rejected.
- Recording call sequence when ordering is part of the contract.

A spy fits when you want to observe actual interactions without setting up strict upfront expectations.

## 8. Mock – Defining Interaction Expectations

A mock is a test double configured with expectations about how the component under test must interact with it. After execution, the mock verifies whether those expectations were met.

Example: when placing an order succeeds, the service must call the payment gateway exactly once with the exact amount:

```javascript
const paymentMock = createMock();
paymentMock.expect("charge")
  .once()
  .withArgs({ amount: 250000, currency: "VND" })
  .returns({ status: "APPROVED", transactionId: "TX-9001" });

const service = new OrderService(repository, paymentMock);
await service.placeOrder({ amount: 250000, currency: "VND" });

paymentMock.verify();
```

This is illustrative pseudocode; real APIs depend on the framework. The core idea is that expectations are set up front and verified after execution.

### 8.1. How a Mock Differs from a Spy

| Spy | Mock |
|---|---|
| Records calls that happened | Defines expectations of calls that should happen |
| Usually asserted after the action finishes | Can verify expectations during or after the test |
| May permit unexpected calls unless the test explicitly checks | Frameworks often fail if expectations are unmet or forbidden interactions occur |
| Useful for observation | Useful when communication is a key part of the contract |

Terminology boundaries vary across frameworks. An object created with a `mock` API may be used as a stub or spy. Classify by role: does it supply answers, record calls, or verify expectations?

### 8.2. When to Use a Mock

- A request must send exactly one payment command.
- On permission denial, a service must not invoke a data-write operation.
- During retries, a dependency must be called at most the policy-defined number of times.
- An event must be emitted after a transaction commits.
- Call ordering is critical and explicitly specified.

Do not mock every internal call. If tests expect non-contract implementation details, minor refactors can fail tests even when external behavior stays right.

## 9. Comparing the Six Categories of Dependencies and Test Doubles

| Type | Has working behavior? | Records interactions? | Auto-verifies expectations? | Example |
|---|---|---|---|---|
| Real dependency | Yes, real implementation | Depends on instrumentation | Not by default | PostgreSQL test instance |
| Dummy | Not needed | No | No | Empty object just to pass arguments |
| Stub | Returns predefined results | Not necessarily | Not by default | Gateway returning `DECLINED` |
| Fake | Yes, simplified | Possible | Not by default | In-memory repository |
| Spy | May have or wrap real behavior | Yes | Assertions usually written in test | Email sender recording messages |
| Mock | Can supply fake responses | Yes | Has verified expectations | Gateway must receive exact amount once |

The most important distinction lies in the test double's purpose, not the library's class name or API.

## 10. State Verification vs. Interaction Verification

These two verification approaches complement each other.

### 10.1. State Verification

State verification inspects state or output after the action.

Example:

```javascript
await service.addItem(cartId, "SKU-01", 2);

const cart = await repository.findCart(cartId);
expect(cart.items["SKU-01"].quantity).toBe(2);
expect(cart.total).toBe(200000);
```

The test checks the resulting data. It does not necessarily care how many times the repository was called if the final state is correct and call count is not part of the contract.

### 10.2. Interaction Verification

Interaction verification checks how the component communicated with a dependency: method calls, arguments, call counts, or sequence.

Example:

```javascript
await service.addItem(cartId, "SKU-01", 2);

expect(repository.save).toHaveBeenCalledTimes(1);
expect(repository.save).toHaveBeenCalledWith(
  expect.objectContaining({ id: cartId })
);
```

This is evidence of interaction, not proof by itself that the database stored the data properly. Verifying persistence requires tests against a real repository or integration tests.

### 10.3. Choosing Verification Based on the Contract

| Question | Appropriate verification |
|---|---|
| Did the order move to PAID? | State verification |
| Did the balance decrease correctly? | State verification |
| Did the gateway receive the right amount? | Spy/mock interaction verification |
| On denial, did it avoid calling `repository.save`? | Spy/mock to verify non-invocation, plus state verification |
| Did SQL/transactions persist and roll back properly? | Integration test with a real database |

Do not choose interaction verification merely because mocking is easy. If behavior is defined by final outcomes, prefer checking those outcomes. Use interaction assertions when communication with a dependency is an essential part of the contract.

## 11. Synthesis Example: Testing OrderService

Suppose `OrderService` performs:

1. Validate order data.
2. Save the order with status `PENDING_PAYMENT`.
3. Call `PaymentGateway`.
4. If approved, update the order to `PAID`.
5. Send a confirmation email.

### 11.1. Choosing Test Doubles for Unit Tests

| Dependency | Choice | Reason |
|---|---|---|
| OrderRepository | Fake | Need to save/read order state in memory |
| PaymentGateway | Stub or mock | Control payment outcome; verify amount if needed |
| EmailSender | Spy | Verify email sent with right content after payment |
| Clock | Fake | Control order creation timestamp |
| Pure TaxCalculator | Real dependency | Tax calculation logic is part of what is being tested |

### 11.2. Approved Payment Test

- Stub gateway returns `APPROVED`.
- Fake repository stores state.
- Email spy records sent payloads.
- Fake clock returns a deterministic timestamp.

Expected result:

- Order saved with status `PAID`.
- Transaction ID linked properly.
- Confirmation email sent exactly once to the buyer.
- Total and timestamp match input data and the clock.

### 11.3. Declined Payment Test

- Stub gateway returns `DECLINED`.
- Fake repository stores declined or pending state per contract.
- Success confirmation email spy records zero calls.

Expected result:

- Order is not in `PAID` status.
- No payment-success confirmation email is sent.
- No successful transaction is recorded.
- Error information is handled per contract.

### 11.4. Integration Tests with Real Dependencies

A separate integration test should verify:

- Real `OrderRepository` saves and reads orders properly.
- Transactions and rollbacks behave correctly.
- Data mappings and constraints are enforced.
- `PaymentGateway` adapter formats requests properly and handles sandbox responses.

Unit tests with doubles keep logic checks fast; integration tests verify real boundaries. The two test types answer different questions.

## 12. Contract Tests Between Fakes and Real Dependencies

Fakes risk drifting from the behavior of real dependencies. Contract tests verify that multiple implementations obey the same observable contract.

For example, `OrderRepository` has two implementations:

- `InMemoryOrderRepository` used in unit tests.
- `SqlOrderRepository` used in the real application.

A shared contract test suite can define:

1. Save an order and retrieve it by ID.
2. Missing ID returns `null` or contract-defined outcome.
3. Saving again with the same ID follows update policy.
4. Required fields and data types are preserved.
5. Transaction rollback leaves no partial records if the contract mandates atomicity.

Run the applicable contract suite against both the fake and the real implementation. Not every internal characteristic needs to match; what must align is the behavior published through the interface.

### 12.1. Contract Tests Do Not Replace Full Integration Tests

A contract test can verify a chosen set of behaviors. It does not automatically prove performance, concurrency, isolation, or every characteristic of a real database. For high-risk boundaries, integration tests with appropriate scope are still required.

## 13. Selecting Test Doubles by Goal

Start from the question to verify:

| Goal | Usually appropriate choice | Reason |
|---|---|---|
| Need a parameter just so the function runs, never used | Dummy | No behavior required |
| Need a dependency to return a deterministic outcome | Stub | Control input scenarios |
| Need a lightweight implementation capable of read/write or simple calculations | Fake | Executable yet simple behavior |
| Need to know actual calls and arguments | Spy | Post-execution observation |
| Need to enforce that a specific interaction happens or does not happen | Mock | Interaction expectation verification |
| Need to verify real integration | Real dependency | Keep real boundary in integration tests |

### 13.1. Decision Questions

- If the dependency were never called, would the test still serve its goal?
- Does the test need to control responses or inspect calls?
- Is the dependency behavior simple enough to fake without duplicating implementation?
- Can final state be checked instead of checking every internal call?
- Does this boundary require contract/integration tests to verify compatibility?
- Could the test double introduce side effects or shared state?

## 14. Common Mistakes When Using Test Doubles

**Mocking everything.** Tests lock onto implementation details and fail during refactors even when behavior is unchanged. Only mock contractually meaningful interactions.

**Using a stub and assuming calls were verified.** Stubs supply responses; they do not automatically prove arguments or call counts. Use spies/mocks when interaction verification is needed.

**Making fakes too production-like.** Complex fakes create a second implementation to maintain and can harbor their own bugs. Keep fakes small and focused on the needed contract.

**Using a fake to conclude the real database works.** In-memory fakes do not simulate transactions, constraints, locking, or SQL. Integration tests are needed.

**Mocking internal implementation instead of boundaries.** Tests know too much about private helper call order or internal method names. Prefer checking public behavior and collaborators at meaningful boundaries.

**Spying on real dependencies while forgetting side effects.** The method still runs its original implementation, which may send emails, write files, or hit the network. Understand whether the spy wraps or replaces behavior.

**Over-constraining call order in mocks.** If ordering is not part of the contract, ordering assertions make tests brittle. Only verify order when business rules require it.

**Failing to verify final state.** A mock verifying `save()` was called does not prove the data was persisted accurately. Add state assertions or appropriate integration tests.

**Not checking the test double's contract.** Stubs/fakes can drift from real dependencies, leaving unit tests green while integration fails. Use contract tests and integration tests.

## 15. Review Checklist for Tests Using Doubles

Before accepting a test, check:

- Have the dependencies and boundary under test been identified?
- Is there a clear rationale for keeping a real dependency or substituting a double?
- Is the double's role named accurately for how it is actually used?
- Is the dummy genuinely unused?
- Does the stub return the right scenario under test?
- Is the fake simple, equipped with necessary behavior, and free of excessive production-logic duplication?
- Does the spy record calls accurately, and is it clear whether it triggers real side effects?
- Are mock expectations tied to the contract rather than locked to internal details?
- Does the test verify state when state is a key outcome?
- Does the test verify interactions when communication is part of the contract?
- Are success, rejection, failure, and retry cases tested appropriately?
- Do critical boundaries have complementary integration/contract tests?
- Are test doubles recreated or reset between tests?
- Can tests run independently, reliably, and regardless of order?

## 16. Self-Check Questions

1. How does a dummy differ from a stub?
2. Why does a fake repository not prove a real SQL repository works correctly?
3. How does a call-recording spy differ from a mock with interaction expectations?
4. When should a real dependency be kept in a test?
5. If a test must verify `PaymentGateway` receives the exact amount and is called exactly once, which double type should be used?
6. Why can mocking every internal method make tests brittle?
7. What risk of using fakes do contract tests help mitigate?
8. Does checking that `repository.save` was called prove the data persisted successfully?

**Suggested Answers:**

1. A dummy is only passed in and never used; a stub provides predefined answers for a dependency.
2. Fakes typically store data in memory and do not simulate a real database's SQL, transactions, constraints, isolation, or locking.
3. A spy records interactions that happened for later assertions; a mock defines expectations and verifies whether they were satisfied.
4. When the real dependency's behavior is the target under test or substituting it loses crucial evidence, such as queries, transactions, or integration adapters.
5. A mock, or a spy with assertions on call count and arguments. The choice depends on the framework and how the test verifies interactions.
6. Because the test couples to implementation structure; refactors that reorganize code while preserving behavior can break the test.
7. They verify that both the fake and the real implementation adhere to behaviors published through the interface.
8. No. Persistence must be verified through a real repository or integration test; the call only proves the method was invoked.

## 17. Key Takeaways on Dependencies and Test Doubles

- A real dependency is the actual implementation; a test double is a purposeful substitute used at a boundary.
- A dummy only satisfies parameters and is unused; a stub returns predefined outcomes.
- A fake has simple working behavior; a spy records calls; a mock verifies interaction expectations.
- Framework names do not dictate roles; classify doubles by how they are used in the test.
- State verification checks outcomes/state; interaction verification checks communication with dependencies.
- Do not mock everything, and do not treat fakes as proof of real dependencies.
- Use contract tests and integration tests to verify critical boundaries.
- Choose doubles based on the question to validate, keeping tests readable and assertions tied to the contract.
