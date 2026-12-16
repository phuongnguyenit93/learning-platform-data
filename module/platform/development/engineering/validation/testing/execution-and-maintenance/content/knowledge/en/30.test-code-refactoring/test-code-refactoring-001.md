# Identifying Long Tests, Vague Assertions, and Oversized Fixtures

Test code needs to be maintained just like production code. When tests are long, assertions are hard to understand, or fixtures set up too much state, readers waste time finding the important conditions and struggle to tell which behavior a test is protecting. Such tests often require costly updates whenever the product changes, easily hide bugs, and can create a false sense of security by having many lines of code with few meaningful checks.

Three common symptoms are long tests containing multiple actions or scenarios; vague assertions that do not pinpoint what must be true; and oversized fixtures that prepare many dependencies, data, or state that the test does not use. They can appear individually or together. A long test may use a massive fixture and end with a generic assertion; a large fixture can also make a test look short while remaining hard to understand.

Identifying these smells is not about counting lines and applying a hard threshold. You must look at structure, intent, behavioral scope, and the cost of understanding the test. Good refactoring clarifies conditions, actions, and results; reduces unnecessary dependencies; and preserves the test's defect-detection capability.

## Learning Outcomes

After this lesson, learners can:

- Identify long tests caused by multiple behaviors, multiple stages, or multiple failure reasons.
- Distinguish the necessary length of a scenario from length caused by poor structure.
- Recognize vague assertions, overly broad assertions, and error messages lacking context.
- Distinguish useful fixtures from oversized fixtures or fixtures with many side effects.
- Evaluate clarity through arrange, act, and assert.
- Choose appropriate refactoring techniques such as extract helper, parameterized test, builder, factory, and custom assertion.
- Keep test data minimal and set up only the dependencies that the test actually needs.
- Avoid generic helpers that hide intent or create over-abstraction.
- Verify that refactoring does not alter test behavior or detection power.

## 1. Why Identify Test Code Smells?

A test suite is living documentation describing how the system is expected to behave. When tests are readable, developers can use them to understand contracts, detect regressions, and change code more safely. When tests are hard to read, every product change requires deciphering the test before knowing what it protects.

A test can pass consistently and still have low quality if:

- It only checks a generic value without stating the business rule clearly.
- Setup builds many services or records while the test uses only a small portion.
- Multiple actions are chained together, making it hard to identify which step failed.
- Assertions depend on an entire large object or snapshot, causing small errors to produce unreadable diffs.
- Helpers have generic names like setupEverything or verifyResult, hiding actual behavior.
- Understanding the inputs and results requires reading multiple files or multiple fixtures.

Test code smells do not automatically prove a test is wrong. An integration test may need multiple setup steps because it verifies a cross-service flow. An assertion on an entire response may be reasonable if the endpoint's contract is what is being tested. You need to evaluate based on purpose and clarity.

### 1.1. Good Tests Help Readers Quickly Answer Three Questions

1. **Arrange:** What initial conditions does the test establish?
2. **Act:** What action does the test perform?
3. **Assert:** What result proves the behavior is correct?

If readers cannot answer these three questions without tracing through multiple helpers, the test may be hiding its intent.

### 1.2. Three Smells Often Appear Together

| Smell | Signs | Cost Incurred |
|---|---|---|
| Long test | Multiple actions, multiple scenarios, or multiple check branches | Hard to tell which behavior the test verifies |
| Vague assertion | Generic asserts, error messages without context | Hard to understand which condition failed |
| Oversized fixture | Many unrelated dependencies, data, and setup | Slow tests, high coupling, and hard to reuse safely |

Refactoring must address the root cause of confusion. Merely extracting lines into helpers or reducing line count does not guarantee a better test.

## 2. Identifying Long Tests

A long test is one where readers must hold too many details in mind to understand a single behavior. Length can come from many types of work: setup, operations, verification, cleanup, handling multiple scenarios, or control logic.

### 2.1. Structural Signs

Watch for these signs:

- More than one primary business action.
- One test checks multiple independent outcomes.
- Multiple if/else branches or loops to create and verify data.
- Interleaved setup, act, and assert.
- The same test contains multiple different before/after states.
- Multiple assertions that do not protect the same rule.
- The setup section is much longer than the action and assertion sections without a clear reason.
- A test needs many comments to explain the sequence.

### 2.2. Multiple Actions in One Test

For example, the following test creates a customer, creates an order, pays, cancels the order, and checks the refund:

~~~java
@Test
void orderLifecycleWorks() {
    Customer customer = customerRepository.save(
        new Customer("linh@example.test")
    );

    Product product = productRepository.save(
        new Product("Keyboard", 1200)
    );

    Order order = orderService.create(customer.getId(), product.getId());
    paymentService.pay(order.getId(), "test-card");
    assertEquals(OrderStatus.PAID, orderService.get(order.getId()).status());

    orderService.cancel(order.getId());
    assertEquals(OrderStatus.CANCELLED, orderService.get(order.getId()).status());
    assertEquals(RefundStatus.COMPLETED,
        refundService.getForOrder(order.getId()).status());
}
~~~

This test may be valid if the goal is to verify the entire order lifecycle. However, if the goal is only to test successful payment, the cancellation and refund parts make the test longer and give failures multiple possible causes.

Before splitting, determine the goal:

- If you need to test the full lifecycle, keep the scenario but name it clearly and separate steps using meaningful helpers.
- If you need to test each rule independently, split into separate tests for order creation, payment, cancellation, and refund, each with minimal setup.
- If you need to test cross-step interaction, keep a separate integration scenario rather than using it as a replacement for smaller tests.

### 2.3. Multiple Failure Reasons

A test should have one primary reason to fail. This does not mean having only a single assertion. Multiple assertions can verify the same contract together, such as response status, order ID, and order status after creation.

A test becomes hard to diagnose when the beginning checks customer creation, the middle checks payment, and the end checks email and inventory reporting. If email fails, the reader must determine whether that is a payment flow bug or a secondary behavior.

### 2.4. Multiple Control Branches

A test with its own logic—such as selecting data conditionally, looping over multiple status types, and computing the expected result itself—may be duplicating production logic in the test. When a test contains the same algorithm as the code under test, both sides can fail in the same way.

Instead of writing a complex loop, use parameterized tests for independent inputs or create separate tests for branches with distinct meanings.

### 2.5. Length Is Not the Only Criterion

An 80-line test can be clear if it is an integration scenario requiring multiple steps and has well-named helpers. A 12-line test can still be hard to understand if every line calls a vague helper. Evaluate the number of ideas, number of failure reasons, navigation depth, and how much implementation detail you need to know.

## 3. Identifying Vague Assertions

Assertions are where a test expresses what must be true. Vague assertions prevent readers from knowing which expectation is being checked or why the current result is wrong.

### 3.1. Boolean Assertions Lacking Context

Example:

~~~java
assertTrue(result);
assertFalse(response.isEmpty());
assertNotNull(value);
~~~

These assertions may be technically correct, but they do not express business meaning. If the test fails, the reader must trace back to see what result, response, or value represents.

Express the specific condition instead:

~~~java
assertTrue(order.isEligibleForShipment(),
    "A paid order with available stock should be eligible for shipment");
~~~

If the assertion library supports it, use assertions with explicit property names and clear expected/actual values.

### 3.2. Asserting on Large Objects

Example:

~~~java
assertEquals(expectedOrder, actualOrder);
~~~

Comparing an entire object can be appropriate if equality is the contract being tested. However, for entities with auto-generated IDs, timestamps, audit fields, or unrelated properties, the diff can be long and make the test sensitive to unnecessary details.

If the test only cares about status and total amount, assert those two properties:

~~~java
assertThat(actualOrder.status()).isEqualTo(OrderStatus.CONFIRMED);
assertThat(actualOrder.total()).isEqualByComparingTo("1200.00");
~~~

If the entire response is the API contract, use recursive comparison or contract assertions with clear diff messages instead of skipping checks on important fields.

### 3.3. Multiple Conditions in One Expression

Example:

~~~java
assertTrue(order != null && order.isPaid() && order.total() > 0);
~~~

When it fails, you cannot tell which condition was false. Split into named assertions:

~~~java
assertThat(order).as("created order").isNotNull();
assertThat(order.status()).isEqualTo(OrderStatus.PAID);
assertThat(order.total()).isPositive();
~~~

You do not need to split every boolean operator into a separate assertion if they form a single logical condition. However, the failure message must clearly identify the important condition.

### 3.4. Assertions Without Clear Expected Values

Tests that check "does not throw exception", "not null", or "list is not empty" may verify only a tiny fraction of behavior. Ask which contract the test needs to protect:

- Is the list non-empty because there must be at least one eligible product?
- Is the response non-null because the endpoint must return a body?
- Is there no exception because the operation must succeed, or because a specific exception must be translated into a business error?

Convert technical conditions into business expectations where appropriate.

### 3.5. Assertions Based on Messages or Implementation Details

Comparing exact exception message text can be brittle if wording, locale, or libraries change. If the message is part of the public contract, check it explicitly. Otherwise, prefer exception type, error code, or structured error fields.

Similarly, avoid asserting on collection order if the API does not guarantee ordering, internal CSS classes, or thread names that are not part of the contract.

### 3.6. Repeated and Copy-Pasted Assertions

If multiple tests repeat the same group of assertions, you can create a custom assertion whose name expresses the rule:

~~~java
assertThatOrderIsReadyForShipment(order);
~~~

Custom assertions must report which field failed and what expected/actual values were. Avoid creating helpers like assertEverything where readers cannot tell what the helper checks.

## 4. Identifying Oversized Fixtures

A fixture is the data and resources prepared for a test: objects, database records, mocks, containers, browsers, files, services, or configuration. Good fixtures keep tests focused on behavior. Oversized fixtures create unnecessary state and couple tests to many components.

### 4.1. Signs of an Oversized Fixture

- A test needs only one object, yet the fixture constructs a graph of many entities.
- Many dependencies are initialized even though the test never calls them.
- Setup calls many unrelated services or repositories.
- Default data has many random properties, making important values hard to see.
- The fixture writes to the database, sends messages, or calls APIs when only asked to construct an object.
- A small model change forces updates across many unrelated tests.
- Readers must open multiple files to know what values an object actually has.
- The fixture has multiple boolean flags to select behavior, such as createOrder(true, false, true).
- Setup and teardown have unpredictable side effects.

### 4.2. Fixtures Building Too Many Dependencies

For example, a test only verifies tax calculation, yet the fixture initializes the entire application context, database, message broker, and HTTP client. If tax logic is a pure function or a service with small dependencies, that fixture slows down the test and makes it hard to distinguish calculation errors from infrastructure failures.

Choose the fixture level according to behavior:

- Unit test: minimal objects and collaborators.
- Integration test: real components needed for the integration boundary.
- End-to-end test: realistic system, though their count should have a clear purpose.

Do not mechanically replace real dependencies with mocks. If a test verifies transactions or serialization, keep the real components at the right boundary.

### 4.3. Fixtures with Hidden Side Effects

A function named createCustomer might only create an object in memory, or it might write to the database, call an API, and send an email. If side effects are unclear, it is hard to know what state has been created.

Name according to behavior:

- buildCustomer: creates an object without saving.
- persistCustomer: saves to the repository.
- registerCustomer: invokes the registration business flow.

Names must reflect the helper's actual contract. Do not use a naming convention if the helper does not follow it.

### 4.4. Fixtures with Too Many Parameters

Example:

~~~java
createOrder(true, false, true, false, 3);
~~~

Booleans and integers do not tell the reader what state the test is creating. Replace with a builder using named fields:

~~~java
Order order = anOrder()
    .withStatus(OrderStatus.PAID)
    .withAvailableStock(3)
    .withShippingAddress(validAddress())
    .build();
~~~

A builder should have valid defaults and only require the test to specify values important to the scenario. Do not create a builder with dozens of rarely used options; split into domain-specific fixtures instead.

## 5. Using Arrange–Act–Assert to Evaluate Structure

Arrange–Act–Assert (AAA) organizes a test into three parts: preparation, execution, and verification. It is a tool for reading structure, not a mandatory rule requiring comments in every test.

~~~java
@Test
void confirmsPaidOrderWhenPaymentSucceeds() {
    // Arrange
    Order order = anOrder().withStatus(OrderStatus.PENDING).build();
    when(paymentGateway.charge(order.total())).thenReturn(PaymentResult.approved());

    // Act
    OrderResult result = orderService.confirmPayment(order);

    // Assert
    assertThat(result.status()).isEqualTo(OrderStatus.PAID);
}
~~~

Readers can see the input state, action, and result. If the arrange section is too long, review the fixture or builder. If act has multiple independent business actions, consider splitting the test or modeling a scenario. If assert is just a generic boolean, clarify the expected outcome.

### 5.1. One Primary Action, Multiple Related Assertions

A test may have multiple assertions if they verify a single result together. For example, after creating an order, you can check status, total, and order ID. This is still one primary action.

Do not split a test just so each test has exactly one assertion. Splitting can duplicate setup and prevent tests from describing the same contract together. Split when assertions belong to independent behaviors or failure reasons.

### 5.2. When Should You Split a Test?

Split when:

- One test verifies multiple distinct scenarios.
- Each part has its own input conditions or expectations.
- A failure in a later part is unrelated to the goal of an earlier part.
- The test needs multiple branches to determine expected results.
- One part can be tested independently at a lower layer.

Keep in the same test when:

- The steps form a workflow that cannot be split from a business perspective.
- The result of an earlier step is a mandatory input to the next step.
- The goal is to verify an end-to-end integration flow.

### 5.3. Use Test Names That Express Behavior

Good test names state the condition and the result:

- confirmsPaidOrderWhenPaymentIsApproved
- rejectsShipmentWhenStockIsUnavailable
- returnsConflictWhenVersionIsStale
- doesNotCreateDuplicatePaymentForRepeatedRequest

Avoid generic names like testOrder, testSuccess, or testScenario1.

## 6. Refactoring Long Tests

Refactoring long tests starts by separating intent, not mechanically splitting groups of lines.

### 6.1. Extract Domain-Named Helpers

Before:

~~~java
@Test
void rejectsShipmentWhenStockIsUnavailable() {
    Customer customer = customerRepository.save(
        new Customer("mai@example.test")
    );
    Product product = productRepository.save(
        new Product("Monitor", 5000, 0)
    );
    Order order = orderRepository.save(
        new Order(customer.getId(), product.getId(), 1, OrderStatus.PAID)
    );

    ShipmentResult result = shipmentService.ship(order.getId());

    assertEquals(ShipmentStatus.REJECTED, result.status());
    assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    assertEquals(OrderStatus.PAID,
        orderRepository.findById(order.getId()).orElseThrow().getStatus());
}
~~~

After:

~~~java
@Test
void rejectsShipmentWhenStockIsUnavailable() {
    Order paidOrder = aPaidOrderWithStock(0);

    ShipmentResult result = shipmentService.ship(paidOrder.getId());

    assertThat(result.status()).isEqualTo(ShipmentStatus.REJECTED);
    assertThat(result.errorCode()).isEqualTo("INSUFFICIENT_STOCK");
    assertThat(orderRepository.findById(paidOrder.getId()).orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PAID);
}
~~~

The helper aPaidOrderWithStock(0) must clearly reflect important defaults and persist only the data needed for the scenario. If the helper creates many hidden entities, provide a builder or a clearer descriptive name.

### 6.2. Split Scenarios with Parameterized Tests

When multiple tests differ in inputs and expected values but share the same behavior, use a parameterized test:

~~~java
@ParameterizedTest
@CsvSource({
    "0, REJECTED",
    "1, ACCEPTED",
    "5, ACCEPTED"
})
void shipmentDecisionDependsOnAvailableStock(
    int availableStock,
    ShipmentStatus expected
) {
    Order order = aPaidOrderWithStock(availableStock);

    ShipmentResult result = shipmentService.ship(order.getId());

    assertThat(result.status()).isEqualTo(expected);
}
~~~

Each row of data must have an easily understandable meaning. If inputs are complex or have many fields, use MethodSource or ArgumentsProvider with named-field records instead of an unreadable CSV table.

### 6.3. Separate Workflows into Scenario Tests

If a long test is a genuine workflow, use helpers named after business steps:

~~~java
Order order = customerPlacesOrder();
paymentIsApprovedFor(order);
shipmentIsCreatedFor(order);
assertOrderIsReadyForDelivery(order);
~~~

Helpers should maintain consistent abstraction levels. Do not mix low-level helpers like repository.save with business-level helpers like customerPlacesOrder in the same test if it makes the test hard to follow.

### 6.4. Avoid Helpers That Merely Relocate Complexity

Extracting a method does not automatically make a test readable. A 40-line helper named prepareData simply moves the problem to another file. A good helper has a name stating its purpose, minimal inputs, clear side effects, and can be understood without reading its implementation on every use.

## 7. Refactoring Vague Assertions

The goal is to make expected and actual values explicit while keeping assertions on the right contract.

### 7.1. Use Domain-Oriented Assertions

Before:

~~~java
assertTrue(response.getStatusCode() == 201);
assertTrue(response.getBody() != null);
assertTrue(response.getBody().getStatus().equals("PAID"));
~~~

After:

~~~java
assertThat(response.getStatusCode()).isEqualTo(201);
assertThat(response.getBody()).isNotNull();
assertThat(response.getBody().getStatus()).isEqualTo("PAID");
~~~

If domain helpers exist:

~~~java
assertThat(response).isCreated();
assertThat(response).containsPaidOrder();
~~~

Domain helpers are only useful when they provide clear messages and do not hide necessary fields.

### 7.2. Add Descriptions to Assertions

Good messages identify the subject or condition being checked:

~~~java
assertThat(order.total())
    .as("total for an order with one monitor")
    .isEqualByComparingTo("5000.00");
~~~

There is no need to repeat the exact expected value in the message if the framework already displays expected/actual. Add context that the framework does not know.

### 7.3. Assert Exceptions by Type and Contract

Instead of catching a generic Exception:

~~~java
assertThrows(Exception.class, () -> paymentService.pay(orderId));
~~~

Verify the exception type and business details:

~~~java
PaymentRejectedException error = assertThrows(
    PaymentRejectedException.class,
    () -> paymentService.pay(orderId)
);

assertThat(error.code()).isEqualTo("CARD_DECLINED");
~~~

If the exception message is part of the public contract, verify the message; otherwise, prefer stable types/codes.

### 7.4. Verify Collections Explicitly

Instead of checking only that a list is non-empty, state the condition:

~~~java
assertThat(results)
    .extracting(SearchResult::productId)
    .containsExactly(expectedProductId);
~~~

If order is not part of the contract:

~~~java
assertThat(results)
    .extracting(SearchResult::productId)
    .containsExactlyInAnyOrder(expectedProductId, anotherProductId);
~~~

Do not use containsExactlyInAnyOrder if ordering has business meaning. Assertions must reflect the contract rather than relaxing checks just to make the test pass.

## 8. Refactoring Oversized Fixtures

Fixtures should create minimal, readable state that can be tailored to each scenario.

### 8.1. Builders with Valid Defaults

~~~java
final class OrderBuilder {
    private OrderStatus status = OrderStatus.PENDING;
    private BigDecimal total = new BigDecimal("100.00");
    private int itemCount = 1;

    OrderBuilder withStatus(OrderStatus value) {
        this.status = value;
        return this;
    }

    OrderBuilder withTotal(String value) {
        this.total = new BigDecimal(value);
        return this;
    }

    OrderBuilder withItemCount(int value) {
        this.itemCount = value;
        return this;
    }

    Order build() {
        return new Order(status, total, itemCount);
    }
}

OrderBuilder anOrder() {
    return new OrderBuilder();
}
~~~

Builders allow tests to declare only the important differences. Defaults must be valid states and well documented. Do not let a builder default to an invalid state that tests are unaware of.

### 8.2. Builder and Object Mother

Builders fit well when tests need to customize multiple properties. Object Mother fits well when there are common domain states, such as aPaidOrder or anExpiredSubscription.

They can be combined:

~~~java
Order order = anOrder()
    .withStatus(OrderStatus.PAID)
    .withCustomer(aVerifiedCustomer())
    .build();
~~~

In a complete builder example, the customer field and corresponding withCustomer method must be declared; the snippet above illustrates how the API is called once the builder provides the domain properties the test needs.

Do not create too many similarly named factories for every combination. Create meaningful business states and let the builder handle variations.

### 8.3. Pure Fixtures vs. Persistent Fixtures

Distinguish helpers that only build objects from helpers that write to the system:

~~~java
Order draftOrder() {
    return anOrder().withStatus(OrderStatus.DRAFT).build();
}

Order persistedPaidOrder() {
    Order order = anOrder().withStatus(OrderStatus.PAID).build();
    return orderRepository.save(order);
}
~~~

Names tell readers whether a helper has side effects. If a helper calls multiple repositories or services, consider separating the pure factory from an explicit persistence step.

### 8.4. Set Up Only Necessary Dependencies

For unit tests, use mocks/fakes for collaborators outside the verification scope. For integration tests, instantiate the real components belonging to the boundary under test. Do not spin up an entire application context if only a pure class is needed.

Conversely, do not mock the database in tests meant to verify transactions or query mapping. Small fixtures do not mean always using mocks; they mean using only the components actually required.

### 8.5. Avoid Shared Mutable Global Fixtures

Fixtures shared across tests can be mutated and introduce order dependencies. Create new instances per test or per invocation when state can change. Share only immutable objects and safe resources when the framework guarantees their lifecycle.

### 8.6. Cleanup with Clear Ownership

Fixtures that create resources must own the corresponding cleanup: database records, temporary files, containers, browsers, executors, or message subscriptions. Cleanup must run when tests fail and must not delete resources belonging to other tests.

## 9. When Should You Create Custom Assertions or Fixture APIs?

Create an abstraction when it clarifies domain intent and reduces meaningful duplication. Do not create an abstraction just because two pieces of code share a few lines.

### 9.1. Custom Assertions Fit Well When

- A domain rule is checked across multiple tests.
- Failure messages need to display multiple related fields.
- The comparison logic is complex yet stable.
- The assertion has a short, clear name reflecting the contract.

Example:

~~~java
assertThat(payment).isApprovedFor(order);
~~~

The failure message should state the order ID, payment status, and expected relationship. It should not print sensitive data.

### 9.2. Fixture APIs Fit Well When

- A domain state is used repeatedly.
- Setup involves many technical details but a single business meaning.
- Side effects and ownership can be expressed clearly.
- Schema changes can be isolated inside the builder/factory.

### 9.3. When Not to Abstract

- Code appears only once and is already easy to read.
- A helper needs multiple boolean parameters to control behavior.
- Helper names are too generic.
- The helper hides important actions or side effects.
- The abstraction needs multiple branches to serve unrelated tests.

A small amount of intentional duplication is sometimes easier to read and modify than a complex fixture framework.

## 10. Distinguishing Refactoring from Changing Test Behavior

Refactoring tests must preserve verification intent. When editing assertions or fixtures, there is a risk of accidentally weakening the test.

### 10.1. Before Editing

- Run existing tests and record results.
- Identify the expected behavior and defects the test must catch.
- Record data, dependencies, and side effects.
- Check whether the test is already failing due to a real bug.

### 10.2. During Editing

- Make small structural changes in batches.
- Keep inputs and expected results unchanged.
- Do not delete an assertion just because it is hard to read.
- Do not switch a test from integration to mocks if it removes the boundary being tested.
- Do not relax conditions to make the test pass.
- Ensure helpers do not change the order or count of dependency calls.

### 10.3. After Editing

- Run the refactored test.
- Run neighboring tests sharing the same fixtures/helpers.
- Compare important outcomes and side effects.
- Verify failure messages by intentionally setting a wrong expected value locally if needed.
- For critical regressions, verify the test still fails when the defect is simulated.

### 10.4. Selective Mutation Testing

Mutation testing can verify whether assertions catch faulty changes. For example, invert a status condition or remove a processing branch in a test environment to verify the test fails.

You do not need to run mutation testing on every test. Use it selectively for critical assertions, tests protecting invariants, and cases that might have been weakened during refactoring.

## 11. Complete Refactoring Example

Suppose a test verifies that a customer cannot pay for an expired order. The original version contains long setup, a fixture creating many dependencies, and a generic assertion.

### 11.1. Before Refactoring

~~~java
@Test
void testPayment() {
    Customer customer = new Customer();
    customer.setName("An");
    customer.setEmail("an@example.test");
    customer.setVerified(true);
    customerRepository.save(customer);

    Product product = new Product();
    product.setName("Desk");
    product.setPrice(new BigDecimal("250.00"));
    product.setStock(10);
    productRepository.save(product);

    Order order = new Order();
    order.setCustomerId(customer.getId());
    order.setProductId(product.getId());
    order.setStatus(OrderStatus.EXPIRED);
    order.setTotal(new BigDecimal("250.00"));
    orderRepository.save(order);

    PaymentRequest request = new PaymentRequest();
    request.setOrderId(order.getId());
    request.setPaymentToken("test-payment-token");

    PaymentResult result = paymentService.pay(request);

    assertTrue(result != null && !result.isApproved()
        && result.getErrorCode() != null);
}
~~~

Issues:

- The test name does not state the condition or expected outcome.
- Manual setup is repetitive and contains unnecessary data.
- Request is built manually even though a test payment data factory could be used.
- The assertion only checks that result is non-null, not approved, and has an error code; it does not verify the specific code.
- Readers cannot tell whether the expired order status is the reason for rejection or just arbitrary data.

### 11.2. After Refactoring

~~~java
@Test
void rejectsPaymentForExpiredOrder() {
    Order expiredOrder = orderRepository.save(anOrder()
        .withStatus(OrderStatus.EXPIRED)
        .withTotal("250.00")
        .build());

    PaymentResult result = paymentService.pay(
        aPaymentRequestFor(expiredOrder)
    );

    assertThat(result.isApproved()).isFalse();
    assertThat(result.errorCode()).isEqualTo("ORDER_EXPIRED");
}
~~~

The new version clearly shows the condition, action, and expected outcome. The builder only constructs the object; the repository.save call explicitly shows when persistence occurs. The request factory uses a controlled test token. If the payment service has side effects or needs to verify that no charge occurred, add assertions on gateway invocations or payment records according to the contract.

### 11.3. Post-Refactoring Verification

- Verify the builder does not create unnecessary dependencies.
- Verify the order is persisted exactly once and in the EXPIRED state.
- Verify the payment service rejects with error code ORDER_EXPIRED.
- Verify the gateway does not perform a charge if required by the contract.
- Run other tests using persistedPaidOrder or shared builders to detect unintended default changes.

## 12. Common Mistakes When Refactoring Tests

- **Only counting lines:** shorter tests are not necessarily clearer.
- **Splitting every assertion into a separate test:** duplicates setup and loses shared context.
- **Extracting overly generic helpers:** prepareData or verifyResult hides intent.
- **Builders with too many options:** creates a fixture API harder to understand than the original constructor.
- **Fixtures defaulting too much state:** tests accidentally depend on undeclared data.
- **Mocking everything:** may miss transaction, serialization, or integration behavior.
- **Mechanically comparing whole objects:** makes tests sensitive to unrelated fields.
- **Relaxing assertions to stop failures:** loses defect-detection capability.
- **Using sleep instead of wait conditions:** masks synchronization issues and slows down tests.
- **Helpers with hidden side effects:** readers do not know what data has been written.
- **Mutated shared fixtures:** creates coupling between tests.
- **Cleanup deleting too broadly:** affects other workers or tests.
- **Refactoring many tests at once:** makes it hard to determine which change broke the suite.
- **Not running tests sharing helpers:** bugs can spread across multiple suites.
- **Not checking detection power:** tests may pass even if an old defect returns.

## Identification and Refactoring Checklist

- [ ] Test has a name describing the condition and result.
- [ ] Readers can identify Arrange, Act, and Assert.
- [ ] Test has one primary goal or one well-defined workflow.
- [ ] Multiple independent actions have been split or justified.
- [ ] Control branches in the test do not duplicate production logic.
- [ ] Assertions state specific expected values and failure messages have context.
- [ ] Assertions only check properties belonging to the scenario's contract.
- [ ] Fixtures create only necessary dependencies and data.
- [ ] Helpers have names reflecting side effects and business meaning.
- [ ] Builders have valid defaults and avoid excessive ambiguous flags.
- [ ] Tests do not unintentionally depend on shared mutable fixtures.
- [ ] Cleanup has clear ownership and runs on failure.
- [ ] Refactoring preserves inputs, expected behavior, and detection power.
- [ ] Refactored tests and tests sharing helpers are all re-run.
- [ ] Critical regressions still fail when the defect is simulated.

## Conclusion

Long tests, vague assertions, and oversized fixtures all increase the cost of understanding and maintaining a test suite. Identify them through the number of ideas, failure reasons, clarity of expected values, and amount of unnecessary state rather than merely counting lines. Use AAA to clarify structure, domain-named helpers to separate behavior, assertions with specific expected outcomes, and minimal fixtures with clear ownership. After refactoring, verify that the test still protects the right contract and still catches old defects. The goal is readable tests with clear failure reasons that strongly protect product behavior.
