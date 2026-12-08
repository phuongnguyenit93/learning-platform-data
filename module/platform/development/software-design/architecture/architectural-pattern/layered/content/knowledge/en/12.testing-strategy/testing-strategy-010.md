# Avoiding Tests That Only Assert Internal Call Chains While Missing Business Behavior

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning to Organize Software with Layered Architecture), this lesson focuses on testing a use case so outcomes accurately reflect business rules. We use an order-creation feature to distinguish behavior-focused tests from tests verifying internal call sequences between classes, and explore when mocks, fakes, and integration tests are genuinely useful.

A test can assert that a controller called a service, the service called a repository, and the repository was asked to save data. Yet if the total price is wrong, the order is saved in an invalid state, or inventory is deducted incorrectly, that test can still pass. The goal of testing is to catch faulty behavior observable by users, external systems, or business data.

## 1. What to test: behavior or implementation?

In a layered architecture, a request typically travels through controller, application service, domain model, and repository. These classes collaborate to fulfill a goal. However, users do not care how many internal methods the application invoked. They care whether the order was created accurately, what the payable total is, whether stock was reserved in the right quantity, or whether the request was rejected when stock is insufficient.

**Behavior-focused tests** verify meaningful outcomes of a scenario:

- Valid input creates an order with accurate lines and total amount.
- Invalid quantities are rejected.
- With insufficient stock, the order is not recorded as successfully placed.
- Delivered orders cannot be cancelled according to policy.
- A duplicate payment request does not trigger a second charge.
- The API returns the right status code and payload per the published contract.

**Interaction tests** verify that a component communicated with a collaborator in a meaningful way, such as ensuring a payment gateway receives the right amount and idempotency key. This kind of test is valuable when the interaction itself is part of the contract. It becomes brittle when it merely asserts the order of internal method calls without checking business outcomes.

| Question | Behavior-focused test | Internal call-chain test |
|---|---|---|
| Does the order have the right total? | Verified directly | Might not be checked |
| Does the order have a valid status? | Verified directly | Might only check the repository was called |
| Did inventory change properly? | Inspects state after the use case | Only asserts `reserve()` was called |
| Coupled to class structure? | Typically less | Typically more |
| When is it useful? | Most business rules and use cases | Meaningful external interactions like payments, messaging |

Not every internal call should become an assertion. A service may be refactored from three helper classes into one, reorder steps that do not affect the outcome, or swap repository adapters; as long as public behavior stays accurate, business tests should stay green.

## 2. Why tests that only verify calls create a false sense of security

Suppose an order-creation test uses Mockito and only verifies expected collaborators were called:

```java
@Test
void placeOrderCallsExpectedCollaborators() {
    service.placeOrder(command);

    InOrder order = inOrder(productCatalog, inventory, orderRepository);
    order.verify(productCatalog).getSellableProduct(productId);
    order.verify(inventory).reserve(command.items());
    order.verify(orderRepository).save(any(Order.class));
}
```

This test can still pass in all of these broken scenarios:

- The service calculates the total using an outdated unit price instead of the current catalog price.
- The service saves the order with status `CANCELLED` instead of `PENDING_PAYMENT`.
- The quantity passed to inventory is doubled.
- The service drops an order line yet still calls `save()`.
- The repository receives an object, but the object contains wrong data.

It only proves a sequence of interactions occurred as the test expected. It does not prove the transferred contents are valid for the business or that the final state is valid.

A test becomes even more tightly coupled to implementation when checking excessive details:

- Requiring helper A to be called before helper B even though that order is not a business rule.
- Requiring the repository to be called exactly once even if a valid optimization merges or splits queries.
- Requiring a private method to be invoked via a spy.
- Requiring a specific concrete class even though the interface and external behavior are unchanged.

When refactoring without changing behavior, tests like these often fail. Developers must rewrite tests to match the new structure even though the product remains correct. Test maintenance costs rise without a matching increase in catching business defects.

## 3. Define meaningful outcomes before writing tests

Before mocking any collaborator, state the scenario in business terms:

**Given**: a valid customer, a product on sale at 12,000 VND, and sufficient stock.

**When**: the customer orders two units.

**Then**:

- A new order is created for the right customer.
- The order has one line with quantity two.
- The unit price taken from the catalog is 12,000 VND.
- The total amount is 24,000 VND.
- The initial status is `PENDING_PAYMENT`.
- Available stock decreases by two units or reserved quantity increases by two units according to the application's inventory model.

These outcomes are meaningful to the business. They remain true if the team renames the service, merges repositories, switches from JPA to JDBC, or optimizes querying.

A good test usually has three clear parts:

1. **Arrange:** set up initial data and required collaborators.
2. **Act:** invoke the public action on the object or use case.
3. **Assert:** verify results, state, and meaningful side effects.

Test names should describe preconditions and outcomes, such as `placesOrderAtCurrentCatalogPrice`, rather than implementation names like `callsCatalogThenInventoryThenRepository`.

## 4. Using fakes to test use cases through observable state

Mocks are convenient for substituting a collaborator, yet for repositories or simple stateful components, a fake can make tests more natural. A fake is an alternative implementation with working behavior adequate for test scope, such as an in-memory repository.

Suppose application defines these abstractions:

```java
public interface ProductCatalog {
    ProductSnapshot getSellableProduct(UUID productId);
}

public interface Inventory {
    void reserve(UUID productId, int quantity);
    int available(UUID productId);
}

public interface OrderRepository {
    Order save(Order order);
    Optional<Order> findById(UUID orderId);
    List<Order> findAll();
}
```

Fakes can hold state in memory:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<UUID, Order> orders = new HashMap<>();

    @Override
    public Order save(Order order) {
        orders.put(order.id(), order);
        return order;
    }

    @Override
    public Optional<Order> findById(UUID id) {
        return Optional.ofNullable(orders.get(id));
    }

    @Override
    public List<Order> findAll() {
        return List.copyOf(orders.values());
    }
}
```

```java
final class InMemoryInventory implements Inventory {
    private final Map<UUID, Integer> available;

    InMemoryInventory(Map<UUID, Integer> initialStock) {
        this.available = new HashMap<>(initialStock);
    }

    @Override
    public void reserve(UUID productId, int quantity) {
        int current = available.getOrDefault(productId, 0);

        if (quantity <= 0 || current < quantity) {
            throw new InsufficientStockException(productId);
        }

        available.put(productId, current - quantity);
    }

    @Override
    public int available(UUID productId) {
        return available.getOrDefault(productId, 0);
    }
}
```

A use case test can assert outcomes instead of call order:

```java
@Test
void placesOrderAtCurrentCatalogPriceAndReservesRequestedQuantity() {
    UUID customerId = UUID.randomUUID();
    UUID productId = UUID.randomUUID();

    ProductCatalog catalog = new StubProductCatalog(Map.of(
        productId,
        new ProductSnapshot(
            productId,
            "Water Bottle",
            new BigDecimal("12000")
        )
    ));

    var inventory = new InMemoryInventory(Map.of(productId, 5));
    var orders = new InMemoryOrderRepository();

    var useCase = new PlaceOrderService(catalog, inventory, orders);

    var result = useCase.handle(new PlaceOrderCommand(
        customerId,
        List.of(new PlaceOrderItem(productId, 2))
    ));

    var saved = orders.findById(result.orderId()).orElseThrow();

    assertThat(result.total())
        .isEqualByComparingTo("24000");
    assertThat(saved.customerId()).isEqualTo(customerId);
    assertThat(saved.status()).isEqualTo(OrderStatus.PENDING_PAYMENT);
    assertThat(saved.lines()).singleElement().satisfies(line -> {
        assertThat(line.productId()).isEqualTo(productId);
        assertThat(line.quantity()).isEqualTo(2);
        assertThat(line.unitPrice()).isEqualByComparingTo("12000");
    });
    assertThat(inventory.available(productId)).isEqualTo(3);
}
```

This example assumes `PlaceOrderService` uses prices from `ProductCatalog`, checks and reserves stock via `Inventory`, and saves the `Order`. `StubProductCatalog` supplies a fixed snapshot for the test; domain and command types are illustrative application types. The key point is that the test observes the saved order and inventory after the action. The test needs no knowledge of which helpers the service called or whether the repository was called before or after a particular mapper.

### Testing rejected cases

Failure tests should also verify business outcomes:

```java
@Test
void doesNotCreateOrderWhenStockIsInsufficient() {
    UUID productId = UUID.randomUUID();

    var catalog = new StubProductCatalog(Map.of(
        productId,
        new ProductSnapshot(
            productId, "Water Bottle", new BigDecimal("12000"))
    ));
    var inventory = new InMemoryInventory(Map.of(productId, 1));
    var orders = new InMemoryOrderRepository();
    var useCase = new PlaceOrderService(catalog, inventory, orders);

    assertThatThrownBy(() -> useCase.handle(
        new PlaceOrderCommand(
            UUID.randomUUID(),
            List.of(new PlaceOrderItem(productId, 2))
        )
    )).isInstanceOf(InsufficientStockException.class);

    assertThat(orders.findAll()).isEmpty();
    assertThat(inventory.available(productId)).isEqualTo(1);
}
```

This test verifies an important guarantee: when stock is insufficient, no order is saved and stock is not reduced. With in-memory fakes, if the use case implementation must undo multiple changes when a later step fails, the fake must simulate that contract or the test must use an integration test with real transactions. Do not assume simple fakes automatically prove database rollbacks.

## 5. Testing domain rules directly

Rules belonging to the domain should be tested close to the domain model. There is no need to boot Spring, a database, or mock repositories when behavior can be verified directly on objects.

For example, a delivered order cannot be cancelled:

```java
@Test
void deliveredOrderCannotBeCancelled() {
    Order order = anOrder()
        .withStatus(OrderStatus.DELIVERED)
        .build();

    assertThatThrownBy(order::requestCancellation)
        .isInstanceOf(InvalidOrderStateException.class);

    assertThat(order.status()).isEqualTo(OrderStatus.DELIVERED);
}
```

This test checks two things: the action is rejected and state remains preserved. If you only assert that `requestCancellation()` throws an exception without checking status, an implementation could mutate status before throwing and the test would still pass.

For pricing rules, check results and boundaries:

```java
@ParameterizedTest
@CsvSource({
    "1, 12000",
    "2, 24000",
    "5, 60000"
})
void calculatesLineSubtotal(int quantity, String expected) {
    var line = new OrderLine(
        productId,
        quantity,
        new BigDecimal("12000")
    );

    assertThat(line.subtotal())
        .isEqualByComparingTo(expected);
}
```

Add tests for zero quantity, negative quantity, orders with no lines, negative unit price, rounding, and currencies per actual policy. A test only asserting `subtotal()` was called does not prove the arithmetic is correct.

## 6. When are mocks and interaction verification appropriate?

Mocks are not inherently bad. They are helpful when a collaborator is hard to construct, should not be called for real in unit tests, or produces external side effects. What to avoid is mocking the entire system and only asserting internal calls.

Verifying interactions makes sense when the interaction carries business meaning or represents an external boundary contract:

- The payment gateway must receive the right amount, currency, and idempotency key.
- A confirmation email should only be requested after the order has been successfully created.
- The messaging adapter must emit the right event type and order ID.
- External services must not be called when business preconditions are unmet.
- A costly or non-repeatable operation must obey the defined retry policy.

For example, instead of merely checking `paymentGateway.capture()` was called, inspect the request contents:

```java
@Test
void capturesTheExactAmountForTheOrder() {
    var gateway = new RecordingPaymentGateway();
    var service = new CaptureOrderPaymentService(gateway, orderRepository);

    service.handle(new CapturePaymentCommand(
        orderId,
        new BigDecimal("24000"),
        "VND",
        "capture-order-" + orderId
    ));

    assertThat(gateway.requests()).singleElement().satisfies(request -> {
        assertThat(request.orderId()).isEqualTo(orderId);
        assertThat(request.amount()).isEqualByComparingTo("24000");
        assertThat(request.currency()).isEqualTo("VND");
        assertThat(request.idempotencyKey())
            .isEqualTo("capture-order-" + orderId);
    });
}
```

Here, a recording fake captures requests so the test can check the contract with the payment gateway. With Mockito, `ArgumentCaptor` can check the same fields. What matters is checking the meaning of the request, not merely confirming a method ran.

Some interactions also require checking call counts. For instance, charging money is a side effect that can cause financial loss if unintentionally repeated. Idempotency tests should prove two requests with the same idempotency key do not cause two actual captures. That is a meaningful integration rule, unlike asserting an internal helper is called once because the current implementation happens to have a loop.

### When interaction order truly matters

Certain orderings are part of the contract:

- Webhook signatures must be verified before processing payment payloads.
- Permissions must be checked before returning sensitive data.
- Refund requests are sent only after confirming the order is eligible for cancellation.
- Success notifications are emitted only after business changes have committed.

In such cases, check ordering at meaningful boundaries and tie it to outcomes. For example, a test should not merely assert `authorize()` ran before `capture()`; it should prove capture does not occur when authorization fails and the order does not transition to paid.

Do not check the order of every call between classes when order is not a rule. A valid refactoring may rearrange internal coordination without altering outcomes.

## 7. Distinguishing stubs, fakes, mocks, and spies

Test doubles serve different purposes:

| Type | Role | Example |
|---|---|---|
| Dummy | Object passed in but unused in the test | An empty clock or context when the execution path never accesses it |
| Stub | Returns predefined data | Catalog always returns one product snapshot |
| Fake | Simple working alternative implementation | In-memory repository, fake inventory tracking stock counts |
| Mock | Records or verifies expected interactions | Mock payment gateway, mock message publisher |
| Spy | Wraps a real object and observes some calls | Tracking a real adapter when specifically needed |

There is no rule that fakes are always better than mocks. Pick the one matching your goal:

- Use stubs to control test input data.
- Use fakes when you need to observe state after a use case.
- Use mocks when you need to verify an external interaction contract.
- Use spies sparingly because spies easily couple tests to how an object is implemented.

If a test has to mock too many internal classes, that may signal the use case is overly coupled to implementation details or responsibilities are poorly split. Revisit abstraction boundaries before adding more mocks and `verify()` calls.

## 8. Layer-scoped testing without losing business behavior

Layered architecture enables picking the right test scope. Each layer can be tested independently, yet tests at each layer must still verify meaningful behavior.

| Scope | What to verify | Avoid verifying only |
|---|---|---|
| Domain unit test | Invariants, calculations, state transitions, rejection conditions | That an internal method was called |
| Application / use case test | Use case results, persisted state, errors, and meaningful side effects | That repository was called with `any()` |
| Repository / adapter integration test | Queries, mappings, transactions, constraints against a real database | A mocked Spring Data repository |
| Controller / API test | HTTP status, JSON contract, validation, access permissions | That controller called a specific service |
| End-to-end test | A critical flow works when all components are wired together | Every internal detail of the entire application |

### Domain unit tests

Fast, framework-independent checks. Include valid, invalid, and boundary cases. This is the right place to verify pricing rules, states, or action eligibility when those rules live in the domain.

### Application tests

Use fakes or mocks for ports the use case depends on. Verify use case outputs and observable state. Do not mock domain classes just to verify domain methods were called; let real domain objects execute so tests catch rule bugs.

### Repository integration tests

Use a test database to verify JPQL, SQL, mappings, constraints, and transactions. If you mock a Spring Data repository, the test only proves the service called the mock; it does not prove the query actually works or the database rejects bad data.

### Controller / API tests

Verify the HTTP contract: status codes, bodies, validation, security, and formatting. Avoid relying on internal service call counts unless that is meaningful behavior at the API boundary.

### End-to-end tests

Keep the count moderate, focusing on critical flows such as placing orders, payments, and cancellations. E2E tests verify overall wiring but are slower and harder to diagnose; do not replace all unit tests with E2E tests.

## 9. Testing transactions and side effects by final outcome

An application test using fakes does not prove real database transactions roll back. For a requirement like "if saving an order line fails, neither the order nor any order line exists," you need an integration test running through the Spring transaction manager and a database.

Conceptual example:

```java
@Test
void rollsBackOrderWhenSavingALineFails() {
    assertThatThrownBy(() -> service.createOrderThatFailsAfterHeader(command))
        .isInstanceOf(DataAccessException.class);

    assertThat(orderRepository.findById(expectedOrderId)).isEmpty();
    assertThat(orderLineRepository.findByOrderId(expectedOrderId)).isEmpty();
}
```

This is a conceptual example, assuming the fixture causes line persistence to throw `DataAccessException` and `expectedOrderId` is the known ID of the order. After catching the exception, the test re-queries data with an appropriate transaction/`EntityManager`. Avoid letting a test-opened transaction wrap the whole operation and causing the test to inspect uncommitted state. You can use a separate transaction for verification or configure the test not to open an outer transaction.

For outboxes or messages, verify the record is written in the same business transaction. If the transaction rolls back, no success event may exist in the outbox. If the publisher can redeliver, consumers need idempotency tests. A test merely verifying `eventPublisher.publish()` was called does not prove the event was durably saved or emitted only after commit.

## 10. Test data and fixtures should clarify business intent

Tests become hard to read when data is built with many constructors, UUIDs, and scattered values. Builders or fixtures help express context:

```java
Order order = anOrder()
    .forCustomer(customerId)
    .withStatus(OrderStatus.PAID)
    .withLine(productId, 2, money("12000", "VND"))
    .build();
```

Builders should provide valid defaults and allow overriding fields relevant to the scenario. Avoid hiding too many rules inside fixtures so readers still understand why an order is considered valid.

Avoid sharing mutable objects across tests. Each test should build its own initial state or use immutable fixtures. For time, inject `Clock` into services to test expirations or payment timestamps without relying on the system clock. For IDs, fixed UUIDs can be used when readable results help.

A failing test should indicate which data and which rule broke. Variable names like `paidOrderPastDeliveryWindow` carry more meaning than `order1` when testing refund policies.

## 11. Avoiding weak assertions and misleading coverage

Some tests contain assertions yet still fail to check enough behavior:

- Checking only that the result is non-null.
- Checking only that a list is non-empty without inspecting elements.
- Checking only the exception without checking post-error state.
- Checking only that the repository received an entity without checking fields inside the entity.
- Checking only status code 200 without checking the response body.
- Checking only one happy branch, ignoring boundary conditions and rejected branches.

High code coverage does not equal good tests. A line can execute without any assertion detecting an incorrect result. Branch coverage also does not guarantee key state and data combinations were verified.

A useful evaluation question is: if someone intentionally broke the total price calculation, removed the inventory check, or allowed cancelling delivered orders, which test would fail? If no test fails, the suite does not protect that rule.

You can use mutation testing, such as PIT for Java, to make small source mutations during test runs and see whether tests catch them. Mutation testing helps find weak assertions or unprotected branches, though it carries runtime cost and requires distinguishing equivalent mutants from real bugs. You do not need to enable it on every module from day one.

## 12. Avoiding brittle tests during refactoring

Tests should protect committed behaviors, not lock the implementation into a single shape.

Signs of brittle tests:

- Using `InOrder` to assert multiple internal calls with no business significance.
- Verifying every getter, mapper, or helper.
- Spying on a service just to verify a private method was called.
- Asserting a specific repository query even though the contract only requires accurate results.
- Mocking the domain model itself so tests do not run real rules.
- Checking internal call counts instead of observable outcomes.

When refactoring, keep tests describing contracts and remove assertions that only reflect old structure. If switching from JPA to JDBC still returns accurate data from endpoints and upholds use case rules, business tests should not require wholesale rewrites.

However, certain technical details are valid test targets. For instance, a list query must not trigger N+1 queries, or an adapter must send requests according to a defined protocol. When testing performance or protocol requirements, document the reason and scope of the assertion so maintainers know it is a genuine requirement.

## 13. A scenario matrix for the create-order use case

Before finalizing the test suite, build a matrix from important rules:

| Context | Action | Business outcome to verify |
|---|---|---|
| Product on sale, enough stock | Place order | Order created, price and total accurate, stock reserved properly |
| Quantity equals 0 | Place order | Rejected, no order created |
| Product no longer sellable | Place order | Rejected per policy, no order created |
| Stock lower than requested quantity | Place order | Rejected, stock non-negative, no successful order |
| Catalog changes price | Place order | Uses price applicable at placement time per policy |
| Saving order fails | Place order | Changes in transaction roll back |
| Payment confirms twice with same reference | Handle webhook | Payment not recorded twice |
| Delivered order | Request cancel | Rejected and status remains delivered |
| User does not own order | View/cancel order | Cannot access or modify order without authorization |
| Event replayed | Update read model | Projection does not duplicate data |

Not every row needs an E2E test. Domain rules can be checked with unit tests; use case orchestration with application tests; SQL and transactions with integration tests; HTTP contracts with controller tests. Pick the cheapest scope that sufficiently proves the behavior.

## 14. Process for reviewing a test

When writing or reviewing a test, ask in order:

1. Which business scenario does the test describe?
2. Is the expected outcome observable from outside the component under test?
3. Do assertions verify real values, state, persisted data, or side effects?
4. If helper call order changes or the repository adapter is swapped, does the test remain valid?
5. Are mocks substituting an external boundary or merely simulating internal classes?
6. If `verify` is used, does the checked interaction carry business meaning or an integration contract?
7. On failure, does the test verify data was not unintentionally partially mutated?
8. Does the test run real domain rules, or did mocks bypass the most critical part?
9. Are there integration tests for behaviors relying on the database, transactions, or framework?
10. If a rule is intentionally broken, which test will fail?

A valuable test suite helps the team catch bugs that alter business outcomes while allowing safe changes to internal structure. Prioritize checking what the system must do and what it must reject; use interaction verification when external boundaries genuinely require it. In doing so, tests both safeguard correctness and support refactoring across application layers.
