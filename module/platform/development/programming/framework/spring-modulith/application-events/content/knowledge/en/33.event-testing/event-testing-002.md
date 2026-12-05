# Testing Event Publishing

Testing event publishing verifies that a use case emits the right application event when a business state change meets its conditions, with the appropriate payload and publication count. In Spring Modulith, events are the communication contract between modules: the source module announces something that happened, and receiving modules react through listeners. Tests need to clarify whether the publisher emitted the event, whether listeners received and completed processing, and whether the source transaction committed before after-commit listeners ran.

Do not lump every step into a single "event succeeded" assertion. Calling `publishEvent`, triggering a listener, committing the listener's own changes, and sending a message through a broker are distinct milestones. Each type of test should verify the exact milestone it is responsible for.

## 1. Identify what needs to be tested

A use case that publishes an event usually has the following conditions to verify:

- The event is only published when business rules are satisfied, for example when an order transitions to `CONFIRMED`.
- The event has the right type and contains required fields such as event ID, aggregate ID, version, and timestamp.
- The event is published the right number of times; a single confirmation must not emit duplicates due to branching code or retries within the same use case.
- Validation failures or transaction rollbacks do not trigger after-commit listeners.
- The appropriate listeners receive the event and produce the expected side effects.
- Incomplete publications can be detected and recovered according to the Event Publication Registry mechanism.
- If the event is externalized, the adapter sends the expected message and metadata to the broker according to a separate contract.

Before writing tests, define the event boundaries:

| Milestone | What is verified |
| --- | --- |
| Publisher calls `publishEvent` | The use case emitted an application event with a specific payload. |
| Source transaction commits | Business changes in the source module were persisted durably. |
| Transactional listener is triggered | The event was delivered in the configured transaction phase. |
| Listener completes | The receiving module's side effect committed in the listener's transaction. |
| Event is externalized | The adapter converted the event into a message sent to an external system. |
| Broker acknowledges publish | The broker confirmed receipt of the message per protocol configuration. |

A unit test checking the publisher does not prove that a listener processed the event. A listener test does not prove that the broker received the message. Choose the right test level to draw accurate conclusions.

## 2. Design a testable event contract

An event should describe a business occurrence that has already happened, be immutable, and have a stable identifier. Example:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
```

`eventId` helps identify the same event across retries or redeliveries. `orderVersion` helps consumers detect stale or out-of-order events. The payload should only contain data consumers need; do not pass entities managed by a persistence context or unnecessary secrets.

Publisher emitting an event inside a use case:

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public ConfirmOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.id(),
                order.version(),
                order.totalAmount(),
                clock.instant()
        ));
    }
}
```

`ApplicationEventPublisher` only publishes application events within the current process. If an event needs to be delivered to another module in the same application, a Spring listener can receive it. If it needs to be sent to a broker, the externalization and adapter layer must be tested separately.

## 3. Unit testing the publisher with Mockito

Unit tests are suitable for verifying use-case logic without booting a Spring context. Mock `ApplicationEventPublisher`, invoke the service, and verify that the event is published exactly once with the expected payload.

```java
@ExtendWith(MockitoExtension.class)
class ConfirmOrderServiceTests {

    @Mock OrderRepository orders;
    @Mock ApplicationEventPublisher events;
    @Captor ArgumentCaptor<OrderConfirmed> eventCaptor;

    private ConfirmOrderService service;

    @BeforeEach
    void setUp() {
        service = new ConfirmOrderService(
                orders,
                events,
                Clock.fixed(
                        Instant.parse("2026-01-10T09:00:00Z"),
                        ZoneOffset.UTC
                )
        );
    }

    @Test
    void publishesOrderConfirmedAfterConfirmingOrder() {
        UUID orderId = UUID.randomUUID();
        Order order = Order.pending(orderId, new BigDecimal("125.00"));
        when(orders.findById(orderId)).thenReturn(Optional.of(order));

        service.confirm(orderId);

        verify(orders).save(order);
        verify(events, times(1)).publishEvent(eventCaptor.capture());

        OrderConfirmed event = eventCaptor.getValue();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.totalAmount()).isEqualByComparingTo("125.00");
        assertThat(event.occurredAt())
                .isEqualTo(Instant.parse("2026-01-10T09:00:00Z"));
        assertThat(event.eventId()).isNotNull();
    }

    @Test
    void doesNotPublishWhenOrderDoesNotExist() {
        UUID orderId = UUID.randomUUID();
        when(orders.findById(orderId)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.confirm(orderId))
                .isInstanceOf(OrderNotFoundException.class);

        verify(events, never()).publishEvent(any(Object.class));
    }
}
```

This is a unit test for the use case's publishing decision. Mockito verifies the publisher call and payload, but it does not test Spring transactions, listener discovery, the Event Publication Registry, or broker delivery. Those parts require appropriate integration tests.

To keep tests deterministic, inject `Clock` instead of calling `Instant.now()` directly in logic requiring time comparison. Construct test inputs explicitly so tests only fail when publishing behavior changes.

## 4. Verifying published events in a Spring context

When you want to verify that an event was actually published through the application context, you can use `@RecordApplicationEvents` with Spring Test's `ApplicationEvents`:

```java
@SpringBootTest
@RecordApplicationEvents
class ConfirmOrderPublishIntegrationTests {

    @Autowired ConfirmOrderService service;
    @Autowired ApplicationEvents applicationEvents;

    @Test
    void recordsOneOrderConfirmedEvent() {
        UUID orderId = createPendingOrder();

        service.confirm(orderId);

        assertThat(applicationEvents.stream(OrderConfirmed.class))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.eventId()).isNotNull();
                });
    }
}
```

`@RecordApplicationEvents` captures application events published within the scope of the test. This verifies that the event was published in the Spring context with the right payload. It does not by itself prove that asynchronous listeners finished or that transactional listeners committed successfully.

Do not put `@Transactional` at the test level above if the goal is to observe post-commit behavior. Test-managed transactions in Spring Test usually roll back at the end of the test; in that case, `AFTER_COMMIT` listeners are not triggered in the way the test expects. Let the use case open and commit its own transaction, or control commit/rollback explicitly with `TransactionTemplate` or `TestTransaction` when needed.

## 5. Testing publishing and listeners with the Scenario API

Spring Modulith provides `@ApplicationModuleTest` and the `Scenario` API to test event communication within module boundaries. `Scenario` can trigger an application action and wait for an event to be published or for state updated by a listener.

Example verifying that a use case actually publishes an event:

```java
@ApplicationModuleTest
class OrderModuleEventTests {

    @Autowired ConfirmOrderService confirmOrder;

    @Test
    void publishesOrderConfirmed(Scenario scenario) {
        UUID orderId = createPendingOrder();

        scenario.stimulate(() -> confirmOrder.confirm(orderId))
                .andWaitForEventOfType(OrderConfirmed.class)
                .toArrive();
    }
}
```

If the goal is to verify that a listener updated a read model, wait for the state change rather than only waiting for the event to arrive:

```java
@ApplicationModuleTest
class OrderProjectionTests {

    @Autowired ConfirmOrderService confirmOrder;
    @Autowired OrderSummaryRepository summaries;

    @Test
    void updatesSummaryAfterOrderConfirmed(Scenario scenario) {
        UUID orderId = createPendingOrder();

        scenario.stimulate(() -> confirmOrder.confirm(orderId))
                .andWaitForStateChange(() -> summaries.findById(orderId))
                .andWaitAtMost(Duration.ofSeconds(3))
                .toMatch(summary -> summary
                        .map(OrderSummary::status)
                        .filter(OrderStatus.CONFIRMED::equals)
                        .isPresent());
    }
}
```

The Scenario API supports conditional waiting with a bounded timeout, avoiding arbitrary `Thread.sleep()` calls. Check the exact API and package of `Scenario` and `@ApplicationModuleTest` for the Spring Modulith version your project uses.

Distinguish between the two assertions:

- `andWaitForEventOfType(...).toArrive()` verifies that the expected event was published during the scenario.
- `andWaitForStateChange(...).toMatch(...)` verifies the observable effect after a listener processes the event.

An event can be published properly while the listener fails; conversely, state can change through another execution path. Tests should assert the exact cause and outcome required by the use case.

## 6. Testing publish-only-on-commit behavior

With `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener`, the listener is processed only after the source transaction commits according to its corresponding semantics. When the transaction rolls back, after-commit listeners must not run.

You can use `TransactionTemplate` to control a rollback scenario:

```java
@SpringBootTest
class OrderEventTransactionTests {

    @Autowired PlatformTransactionManager transactionManager;
    @Autowired ApplicationEventPublisher events;
    @Autowired InventoryRepository inventory;

    @Test
    void doesNotRunAfterCommitListenerWhenTransactionRollsBack() {
        UUID orderId = UUID.randomUUID();
        TransactionTemplate tx = new TransactionTemplate(transactionManager);

        tx.executeWithoutResult(status -> {
            events.publishEvent(new OrderConfirmed(
                    UUID.randomUUID(),
                    orderId,
                    1L,
                    new BigDecimal("50.00"),
                    Instant.now()
            ));
            status.setRollbackOnly();
        });

        assertThat(inventory.existsReservationFor(orderId)).isFalse();
    }
}
```

The example assumes `InventoryRepository` is updated only by an after-commit listener. The event may have been sent to the application event multicaster inside the transaction; what needs to be verified is that the transaction-bound listener performs no side effects after rollback. Do not assert that `publishEvent` was never called.

For commit tests, let the transaction actually commit and then wait for the listener to finish using the Scenario API or a bounded timeout condition. Do not rely on default rollback test transactions when testing `AFTER_COMMIT`.

## 7. Testing no-publish on invalid business state

A publisher should only emit an event when business state satisfies the required conditions. Scenarios to test:

| Scenario | Expected publish outcome |
| --- | --- |
| Valid order transitions to `CONFIRMED` | Emit exactly one `OrderConfirmed`. |
| Order not found | Do not emit an event. |
| Order already cancelled and cannot be confirmed | Do not emit a confirmation event. |
| Missing required data | Validation fails before publishing. |
| Saving business state fails and transaction rolls back | After-commit listeners do not run. |
| Repeated command with an already-processed idempotency key | Do not emit extra business events outside the defined contract. |

For idempotent commands, clearly decide whether a repeated call returns the previous result, emits a new event, or emits nothing. Tests must reflect that policy rather than merely asserting `times(1)` without considering business state.

## 8. Testing multiple listeners receiving the same event

One application event can interest multiple listeners. For example, `OrderConfirmed` is used by Inventory to reserve stock and by Billing to create an invoice. Each listener has its own responsibility and transaction.

Tests should verify:

- Expected listeners are all registered in the module/application context.
- Each listener receives the right event and applies side effects within its own scope.
- Unrelated listeners do not produce side effects.
- One failing listener is not masked by another succeeding listener.
- Retrying a failed listener's publication does not duplicate committed side effects in other listeners.

Do not write one oversized test that merely checks the whole system boots and every listener runs. Split tests by module/consumer so failures pinpoint the exact violated responsibility; add a few application-level integration tests for critical flows.

## 9. Testing payloads and event contracts

Publisher tests should verify contractually meaningful fields:

- Event type matches the occurrence that took place.
- `eventId` is non-null and stable for the emission.
- Aggregate ID references the right business object.
- Version/sequence increments per rule if ordering matters.
- Timestamp uses a consistent clock/timezone.
- Amount, currency, and status hold valid values.
- Payload does not contain persistence entities, tokens, passwords, or unnecessary data.

Do not assert every implementation detail such as exact repository call order if that order is not part of the contract. Prefer testing the event and observable business outcomes.

When an event is serialized for externalization, add contract tests for serializer/deserializer and schema versions. Older consumers must handle payloads according to the agreed compatibility policy. Publishing tests in a Spring context do not replace serialization tests through the adapter.

## 10. Testing the Event Publication Registry and recovery

The Event Publication Registry tracks publications to transactional listeners and records listener completion. When a listener fails or the process stops before completion status is saved, a publication may remain incomplete and be recovered according to the persistence configuration and mechanisms of the Spring Modulith version.

A recovery test suite can verify:

1. When a listener succeeds, the publication is recorded as complete.
2. When a listener fails, the publication is not marked complete.
3. Incomplete publications can be discovered via the registry's public API.
4. After the root cause is fixed and the publication is resent via the supported mechanism, the listener completes.
5. Consumers handle redelivery safely via idempotency/inbox if side effects already committed before the failure.

Do not query or update the registry's internal tables directly just to make tests pass. Use the public API and recovery mechanisms supported by your Spring Modulith version. Registry tracking and listener effects are two separate outcomes that should be observed independently.

## 11. Testing externalized events and brokers

If an event is marked for externalization or routed through an adapter, internal publish tests are not enough. You need a dedicated integration test layer for the broker hop:

- The event maps to the right destination/topic/exchange.
- Message key, headers, event ID, and correlation metadata are passed properly.
- The serializer produces a consumer-compatible payload.
- The adapter handles publish failures and acknowledgements according to configuration.
- Retry/redelivery does not generate a new message ID for the same event.
- External consumers can process the message and commit according to the chosen delivery semantics.

Use an embedded broker or Testcontainers depending on project infrastructure. For Kafka, inspect the record in the topic along with its key and headers; for RabbitMQ, inspect routing, queues, and publisher confirms as appropriate. Do not use a mock `KafkaTemplate` or `RabbitTemplate` to conclude that a real broker received the message.

Spring Modulith externalization and broker adapters differ in APIs and configuration across versions and broker types. Tests must start the actual adapter deployed by the application rather than inferring broker delivery solely from an event being published in the application context.

## 12. Testing module boundaries

Events are the communication contract between modules. Beyond testing publishing behavior, include structural tests to ensure the source module does not depend on consumer internals.

```java
class ModuleStructureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This check verifies module dependency rules according to Spring Modulith configuration. It does not prove that a publisher emitted an event or that a listener ran; combine it with the unit and integration tests above.

## 13. Common mistakes when testing publishing

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Only verifying `publishEvent` and concluding the listener ran | Mocking the publisher bypasses Spring event dispatch. | Use a Spring context or the Scenario API to test listeners. |
| Using `Thread.sleep()` to wait for a listener | Tests become slow and flaky under machine load. | Wait on events/state with a bounded timeout. |
| Marking a test `@Transactional` and expecting `AFTER_COMMIT` | Test transactions usually roll back on completion. | Let the command commit for real or control commits explicitly. |
| Catching exceptions inside a listener so the test does not fail | Can cause the publication to be considered complete despite business failure. | Log the error and propagate the exception to the framework. |
| Testing only the publisher and ignoring the payload | Events can be emitted with wrong IDs or data. | Capture the event and assert contract fields. |
| Using a mock broker to verify externalization | Mocks do not prove a broker received the message. | Use integration tests with a real or embedded broker. |
| Testing too many modules in one context | Hard to isolate which listener failed and tests become slow. | Use per-module `@ApplicationModuleTest`, plus a few app-level tests. |
| Using current timestamps directly | Tests depend on execution time and are hard to compare. | Inject `Clock` and use a fixed clock in tests. |

## 14. Checklist for a publish test

- [ ] Clearly identify whether you are testing the publisher, listener, registry, or broker adapter.
- [ ] Verify event type, event ID, aggregate ID, version, and required payload fields.
- [ ] Confirm publishing happens the exact number of times required by the command contract.
- [ ] Verify that validation failure branches do not publish events.
- [ ] Verify that transaction rollback does not trigger after-commit listeners.
- [ ] Use `@RecordApplicationEvents` or Mockito at the appropriate test level.
- [ ] Use `@ApplicationModuleTest` and the Scenario API for asynchronous module flows.
- [ ] Wait using conditions and timeouts rather than arbitrary sleeps.
- [ ] Verify listener side effects and safe handling of duplicate deliveries.
- [ ] Verify incomplete publications and recovery if the flow requires high reliability.
- [ ] Verify serializer, destination, and broker delivery separately when events are externalized.
- [ ] Verify module structure with `ApplicationModules.verify()` as an additional safeguard.

Testing publishing should trace from the use-case contract down to the exact event delivery boundary. Mockito verifies the publishing decision in unit tests; `@RecordApplicationEvents` verifies the event is published in the Spring context; `@ApplicationModuleTest` with the Scenario API verifies events and listener effects; and broker integration tests verify the externalization leg. When each test verifies one specific guarantee, publishing errors, transaction errors, and delivery errors stay clearly separated, making communication across Spring Modulith modules more reliable.
