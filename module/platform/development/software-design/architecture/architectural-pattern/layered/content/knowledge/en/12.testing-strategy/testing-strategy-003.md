# Testing Application Services for Orchestration, Results, and Side Effects

An application service executes a use case by coordinating the required components: loading data through repositories, invoking Domain behavior, calling integration ports, and saving results. Testing an application service needs to verify that the workflow is orchestrated properly, results reflect the use case accurately, and side effects occur only when conditions are met.

In a layered architecture, Presentation translates requests into use case inputs; Application orchestrates; Domain enforces business rules; Infrastructure implements repositories, integration ports, and persistence. Accordingly, unit tests for an application service typically run the service directly with test doubles for its dependencies, without booting all of Spring or connecting to a database.

In the **Learning to Organize Software with Layered Architecture** module, this strategy tests the exact responsibility of the application layer: coordinating steps and ensuring the use case outcome. Internal Domain rules and technical adapter behaviors require separate tests at their respective boundaries.

## 1. What should be tested in an application service?

An application service is usually not where all business rules live. Its role is to orchestrate a workflow. When testing, focus on what callers and collaborating components can observe:

- **Inputs are used properly:** commands/queries are passed to the right repositories or ports with the required identifiers and parameters.
- **Steps are coordinated properly:** the use case loads required data, invokes Domain behavior, and executes subsequent steps conditionally.
- **Correct outcomes:** returns the right resource ID, status, output data, or application error.
- **Correct side effects:** persists changes, writes to the outbox, calls a payment gateway, or emits integration requests when business rules allow.
- **No side effects when disallowed:** if data is missing or business rules fail, nothing is persisted and no success events are emitted.
- **Errors are propagated or translated properly:** errors from repositories/ports are handled according to the use case contract.

Do not turn unit tests into a mirror of production code. Tests must check behaviors meaningful to the use case, without verifying every line of code or internal call that does not affect the outcome.

## 2. Distinguishing unit test scope from other test types

Each layer has distinct responsibilities, so tests also have distinct scopes:

| Scope | What to verify | Common testing approach |
|---|---|---|
| Application service | Orchestration, outcomes, errors, and calls to ports | Unit tests with fakes/mocks |
| Domain | Invariants, state transitions, and business rules | Unit tests directly on domain objects |
| Infrastructure adapter | SQL/JPQL, mapping, transactions, API communication | Integration tests with an appropriate database or test server |
| Presentation | HTTP mapping, validation, status codes, and response DTOs | Spring MVC tests |
| Full flow | Layers wired together in a critical scenario | Integration or end-to-end tests |

A unit test that instantiates `ConfirmOrderService` directly and calls its method does not go through a Spring proxy. Consequently, `@Transactional` on the service does not start a transaction in that test. Unit tests can check that the service requests the right operations; actual transactions must be verified with integration tests using Spring configuration and a database.

## 3. Structuring tests with Arrange – Act – Assert

A clear test usually has three parts:

1. **Arrange:** create the command, initial data, and configure repository or port responses.
2. **Act:** invoke the use case method once.
3. **Assert:** check the result, relevant state, and important side effects.

For example, the confirm-order use case needs to load the order, ask the Domain to transition state, save the order, and record an event in the outbox:

~~~mermaid
sequenceDiagram
    participant T as Application Test
    participant S as ConfirmOrderService
    participant R as OrderRepository
    participant D as Order Domain
    participant O as Event Outbox
    T->>S: confirm(command)
    S->>R: findById(orderId)
    R-->>S: Order
    S->>D: confirm()
    D-->>S: Confirmed Order
    S->>R: save(order)
    S->>O: append(OrderConfirmed)
    S-->>T: ConfirmOrderResult
    T->>T: Assert result and side effects
~~~

The diagram illustrates expected behavior at the use case level. The test does not need to verify every internal method call on `Order`; the post-execution state and interactions through ports are what matter.

## 4. Example application service to test

Suppose an order can only be confirmed if it exists and is in an eligible state. The application service orchestrates as follows:

~~~java
public record ConfirmOrderCommand(UUID orderId) {}

public record ConfirmOrderResult(
        UUID orderId,
        OrderStatus status
) {}

public interface OrderRepository {
    Optional<Order> findById(UUID orderId);
    void save(Order order);
}

public interface OrderEventOutbox {
    void append(OrderConfirmedEvent event);
}

public class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderEventOutbox outbox;

    public ConfirmOrderService(
            OrderRepository orders,
            OrderEventOutbox outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public ConfirmOrderResult handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() ->
                        new OrderNotFoundException(command.orderId()));

        order.confirm();

        orders.save(order);
        outbox.append(new OrderConfirmedEvent(order.getId()));

        return new ConfirmOrderResult(
                order.getId(),
                order.getStatus()
        );
    }
}
~~~

In this example:

- The repository supplies the `Order` aggregate.
- The Domain method `confirm()` decides whether the current state allows confirmation.
- The application service orchestrates saving the aggregate and appending the event to the outbox.
- The use case returns the order ID and confirmed status.

The outbox records the intent to publish an event within the same database transaction as the order change. A separate worker publishes events to the broker after transaction commit. If the application uses an external event publisher directly, publishing does not automatically participate in the JPA transaction; proper error handling and idempotency must be designed.

## 5. Testing the happy path: results and side effects

With JUnit 5 and Mockito, repositories and the outbox can be replaced with mocks. The test verifies the returned result, that the order is saved with the right status, and that the event is recorded with the matching ID:

~~~java
@ExtendWith(MockitoExtension.class)
class ConfirmOrderServiceTest {

    @Mock
    OrderRepository orders;

    @Mock
    OrderEventOutbox outbox;

    ConfirmOrderService service;

    @BeforeEach
    void setUp() {
        service = new ConfirmOrderService(orders, outbox);
    }

    @Test
    void confirmsOrderAndRecordsEvent() {
        UUID orderId = UUID.randomUUID();
        Order order = Order.pending(orderId);

        when(orders.findById(orderId))
                .thenReturn(Optional.of(order));

        ConfirmOrderResult result = service.handle(
                new ConfirmOrderCommand(orderId)
        );

        assertEquals(orderId, result.orderId());
        assertEquals(OrderStatus.CONFIRMED, result.status());

        ArgumentCaptor<Order> savedOrder =
                ArgumentCaptor.forClass(Order.class);
        verify(orders).save(savedOrder.capture());
        assertEquals(
                OrderStatus.CONFIRMED,
                savedOrder.getValue().getStatus()
        );

        ArgumentCaptor<OrderConfirmedEvent> event =
                ArgumentCaptor.forClass(OrderConfirmedEvent.class);
        verify(outbox).append(event.capture());
        assertEquals(orderId, event.getValue().orderId());
    }
}
~~~

`Order.pending`, `OrderStatus`, and the event are illustrative types. Tests should construct valid initial state using the actual Domain API.

The test above verifies key side effects: saving the aggregate and recording the event. It does not need to verify `findById` was called before `save` using `InOrder` if that ordering is already implied by the outcome and rules. Only assert call order when ordering is genuinely part of the contract, such as checking permissions before performing a side effect.

## 6. Testing error branches and ensuring no invalid side effects

A single happy-path test is not enough. You must test branches where the use case stops before mutating data.

### Order not found

~~~java
@Test
void doesNotSaveOrPublishWhenOrderDoesNotExist() {
    UUID orderId = UUID.randomUUID();
    when(orders.findById(orderId)).thenReturn(Optional.empty());

    assertThrows(
            OrderNotFoundException.class,
            () -> service.handle(new ConfirmOrderCommand(orderId))
    );

    verify(orders, never()).save(any());
    verifyNoInteractions(outbox);
}
~~~

This test verifies that when the record does not exist, the service throws the expected exception and produces no side effects. Do not merely assert the exception and omit checking whether `save` or `publish` was mistakenly called.

### Domain rejects the state transition

If the order is already cancelled, the Domain may throw `OrderStateConflictException` on `confirm()`. The test must verify the exception propagates and no changes are saved or confirmation events recorded:

~~~java
@Test
void doesNotPersistOrEmitConfirmationForCancelledOrder() {
    UUID orderId = UUID.randomUUID();
    Order order = Order.cancelled(orderId);

    when(orders.findById(orderId)).thenReturn(Optional.of(order));

    assertThrows(
            OrderStateConflictException.class,
            () -> service.handle(new ConfirmOrderCommand(orderId))
    );

    verify(orders, never()).save(any());
    verifyNoInteractions(outbox);
}
~~~

State transition conditions are Domain rules. Domain unit tests should separately test every valid and invalid state; the application test here only verifies the service coordinates properly when the Domain rejects the action.

### Failure while saving

If `orders.save` throws an exception, the service must not continue to record a success event. You can verify this:

~~~java
@Test
void doesNotAppendEventWhenSavingFails() {
    UUID orderId = UUID.randomUUID();
    Order order = Order.pending(orderId);

    when(orders.findById(orderId)).thenReturn(Optional.of(order));
    doThrow(new DataAccessException("database unavailable") {})
            .when(orders).save(order);

    assertThrows(
            DataAccessException.class,
            () -> service.handle(new ConfirmOrderCommand(orderId))
    );

    verifyNoInteractions(outbox);
}
~~~

This test verifies orchestration flow when saving fails. It does not prove that a transaction rolls back previously written data; that must be verified in an integration test.

## 7. Checking arguments and data passed across ports

Besides verifying that a port was called, verify it received the right data whenever that data affects business behavior. For example, when Application calls a notification port, the recipient and order ID must be accurate; when calling a repository, the ID must come from the validated command.

`ArgumentCaptor` helps inspect objects passed across boundaries:

~~~java
ArgumentCaptor<OrderConfirmedEvent> eventCaptor =
        ArgumentCaptor.forClass(OrderConfirmedEvent.class);

verify(outbox).append(eventCaptor.capture());

OrderConfirmedEvent event = eventCaptor.getValue();
assertEquals(expectedOrderId, event.orderId());
~~~

Do not capture and assert every field if it is not part of the use case contract. Focus on meaningful data: resource ID, tenant, amount, currency, correlation ID, or fields affecting external behavior.

For large collections, you can assert the set of IDs or element count rather than relying on internal ordering if order is not guaranteed. If ordering is part of the contract, test it explicitly.

## 8. Choosing the right mock, stub, or fake

There are several ways to substitute real dependencies in unit tests:

| Test double | Description | When suitable |
|---|---|---|
| Stub | Returns predefined data | When you only need to supply inputs to the use case |
| Mock | Records calls and allows verification | When you need to verify an important interaction through a port |
| Fake | Simple working alternative implementation, e.g., a `Map`-backed repository | When testing multiple behaviors with mutable state |
| Spy | Wraps a real object and observes some calls | Use only with specific reason; easily couples tests to implementation |

Example fake repository:

~~~java
class InMemoryOrderRepository implements OrderRepository {
    private final Map<UUID, Order> data = new HashMap<>();

    @Override
    public Optional<Order> findById(UUID id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        data.put(order.getId(), order);
    }
}
~~~

Fakes are useful when testing a group of use cases that need simple stateful data. However, fakes do not prove SQL, transactions, or JPA mapping are correct. Those properties require adapter integration tests.

There is no requirement to mock every dependency. If an object is pure Java, immutable, and cheap to create, use the real object. Over-mocking makes tests hard to read and forces updates whenever internal structure changes.

## 9. Verifying side effects by contract

Side effects are actions beyond returning a local value, such as:

- Saving or updating an aggregate.
- Writing to an outbox or emitting domain/application events.
- Calling payment, shipping, or email gateways.
- Updating caches or search indexes.
- Scheduling background jobs or sending commands to another system.

Application tests need to verify which side effects are required on success and which are forbidden on failure. Still, respect boundaries:

- If the use case writes an event to an outbox in the same transaction, the application test can verify `outbox.append`.
- If a worker dispatches events to a broker, that belongs to the worker/adapter and needs separate tests.
- If a payment gateway performs a charge, unit tests can only verify the port was called with the right key and amount; adapter or contract tests must verify the actual request sent to the provider.
- If emails are sent asynchronously from an event, do not force application unit tests to launch an SMTP server just to test email sending.

In particular, do not verify an external side effect by asserting a mock and concluding the database transaction and provider commit atomically. Two systems do not automatically share a standard transaction. Separately test the outbox, consumers, and idempotency or compensation mechanisms.

## 10. Testing transactions and rollback at the right level

The `@Transactional` annotation is behavior executed by Spring proxies and a transaction manager. Unit tests calling the service directly do not go through a proxy; therefore, they do not verify:

- Whether a transaction starts at the right time.
- Whether repositories participate in the same transaction.
- Which exceptions trigger rollback or are configured as no-rollback.
- Whether database changes roll back if the outbox insert fails.
- Whether locks or optimistic versioning work properly.

To verify these, use integration tests that boot the necessary Spring context and a compatible test database. For example, execute the use case, force the outbox write to fail, and then query the database in a new transaction to confirm the order was not committed.

You can use Testcontainers to run a database close to production. H2 may be suitable for some fast tests, but differences in SQL, locking, isolation, and data types can cause tests to miss bugs that only appear on the real database.

Also note that `@Transactional` on a test method usually rolls back when the test ends, which can mask real commit behavior. When verifying post-commit state, design tests with explicit transaction boundaries and re-read data in an independent transaction.

## 11. Avoiding brittle tests and testing implementation details

Signs that a test is testing too deeply:

- Verifying every getter, setter, or internal Domain method.
- Checking the exact call count of a helper outside the contract.
- Mocking simple data objects instead of creating real ones.
- Asserting the order of every call even when order does not affect behavior.
- Checking variable names, private method structure, or class decomposition.
- Using `verifyNoMoreInteractions` on every mock, causing a new log or metric call to break tests even when use case behavior is unchanged.

Verify interactions that carry business meaning or guard side effects. For example, "do not save the order when it is not found" is an important guarantee. "The `mapStatus` method is called exactly once" is usually just an implementation detail.

Conversely, do not avoid checking interactions when the interaction itself is the behavior to verify. If the use case must call `PaymentPort.authorize` with the same idempotency key, or must write to the outbox after creating an order, verifying the port and its arguments is appropriate.

## 12. Organizing the test suite around use case behavior

A scenario table helps avoid testing only the happy path:

| Scenario | Outcome to verify | Side effects to verify |
|---|---|---|
| Valid data, use case succeeds | Returns right ID/status | Saves data and records event properly |
| Resource not found | Returns not-found error | No save, no event emitted |
| Domain rejects action | Returns business error | No changes persisted and no success event recorded |
| Integration port rejects | Returns result/error per contract | Does not execute disallowed subsequent steps |
| Repository fails | Error propagated or translated properly | Does not call side effects after failed step |
| Duplicate request or idempotency replay | Returns previously completed outcome | Does not create extra resources or side effects |
| Concurrent updates | Conflict outcome or retry per policy | Does not overwrite with invalid state |

You do not need a separate test for every data combination. Choose major decision branches, probable failures, and high-risk side effects. Use parameterized tests when many input values test the same rule.

## 13. A clear test directory structure

You can organize tests by use case and layer:

~~~text
src
├── main
│   └── java/com/example/shop
│       ├── application
│       │   └── order/ConfirmOrderService.java
│       ├── domain
│       │   └── order/Order.java
│       └── infrastructure
│           └── persistence/JpaOrderRepositoryAdapter.java
└── test
    └── java/com/example/shop
        ├── application/order
        │   └── ConfirmOrderServiceTest.java
        ├── domain/order
        │   └── OrderTest.java
        └── infrastructure/persistence
            └── JpaOrderRepositoryAdapterTest.java
~~~

Test names should describe behavior or conditions, such as `doesNotSaveWhenOrderIsMissing` or `recordsEventAfterSuccessfulConfirmation`. Names like `test1` or `testService` do not tell readers which guarantee is being checked.

Do not force every project into this exact layout. What matters is that developers can easily locate tests for a use case, the Domain, and the corresponding adapters.

## 14. Application service testing checklist

Before finishing tests for a use case, verify:

1. Does the test call the application service through its public API?
2. Are returned outcomes or errors verified against the contract?
3. Are dependencies stubbed/faked/mocked properly at the necessary boundaries?
4. Are important side effects and data passed through ports verified?
5. Have you verified no side effects occur when the use case fails?
6. Are Domain rules tested separately in the Domain?
7. Are transactions, SQL, and mappings tested at the integration boundary?
8. Do tests avoid depending on private methods and unnecessary call ordering?
9. Do test names clearly describe behavior and scenario?

Good application service testing proves that a use case is orchestrated correctly: data is fetched from the right sources, rules are delegated to the Domain, outcomes are returned per contract, and side effects occur under the right conditions. When each layer is tested at its appropriate boundary, the test suite both catches real defects and keeps the layered architecture easy to evolve.
