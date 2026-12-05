# Building the Producer

In Spring Modulith, a producer is the component that publishes an application event once a business fact has been established. The producer must expose a clear contract, publish the event at the right point in the transaction, and include only the data that receiving modules need in order to react. When the producer is properly designed, the owning module does not need to call individual listeners directly, and subscribers can be added without changing the publishing flow.

This hands-on exercise builds a producer for **SPRING_MODULITH_APPLICATION_EVENTS**. The example uses an Orders module: when an order is confirmed, the use case persists the order status and publishes an `OrderConfirmed` event. Other modules can register listeners to update projections or initiate subsequent work.

## 1. Defining the Contract Before Writing the Producer

Before creating classes, define the business fact to be announced. In this example, `OrderConfirmed` means the order has transitioned to the CONFIRMED state and that change was persisted within the business transaction.

The event needs to answer:

- What happened?
- Which business entity was affected?
- When did the event occur?
- What data do subscribers need to process it?
- Is an event ID needed for deduplication and an aggregate version needed to detect stale events?

Event names should describe a fact that has happened, typically in the past tense such as `OrderConfirmed`, `PaymentCaptured`, or `StockReserved`. Names like `ConfirmOrder` or `SendNotification` express an action request and fit commands better.

An event is not a copy of the entire aggregate. Include only fields belonging to the contract and required by subscribers. Do not put JPA entities, repositories, services, lazy proxies, or objects tied to a persistence context into an event.

## 2. Placing the Producer Inside the Module

The producer belongs to the module that owns the business fact. If Orders decides an order is confirmed, Orders is responsible for defining and publishing `OrderConfirmed`.

An illustrative package structure:

~~~text
com.example.orders
├── api
│   └── events
│       └── OrderConfirmed.java
├── application
│   └── ConfirmOrderUseCase.java
├── domain
│   ├── Order.java
│   └── OrderRepository.java
└── infrastructure
    └── persistence
        └── JpaOrderRepository.java
~~~

The event contract is placed in the API package exposed by the module. The use case lives in the application layer and depends on the domain repository and the Spring event publisher. Receiving module listeners live in their own modules; the producer does not import listener implementations.

If the project uses Spring Modulith named interfaces, the package containing events can be exposed as a named interface. The exact convention must stay consistent with the existing module layout. Do not place events into a `common` package just for convenient importing across modules if there is no clear contract owner.

## 3. Creating an Immutable Event Record

Use a Java record to represent an immutable event:

~~~java
package com.example.orders.api.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    BigDecimal totalAmount,
    String currency
) {}
~~~

The fields in the example serve these purposes:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier of the event emission, supporting deduplication and investigation |
| `orderId` | Identifier of the confirmed order |
| `occurredAt` | Business timestamp when the order was confirmed |
| `totalAmount` | Order total at the time of confirmation |
| `currency` | Currency code per contract, e.g., ISO 4217 |

`BigDecimal` suits monetary values better than floating-point types. Currency is represented with an unambiguous code; consumers should not have to guess units or decimal scale.

If subscribers need to detect out-of-order events, you can add an `aggregateVersion` or sequence owned by the aggregate. Add this field only when the source has a reliable version-increment rule. Timestamps cannot replace sequences because clocks can drift and multiple events can share the same timestamp.

The event ID must be generated once for the event and remain unchanged when a publication is retried or resubmitted. Do not generate a new ID each time a listener reprocesses the same publication.

## 4. Creating the Event-Publishing Use Case

The producer typically resides in an application service or use case coordinating a business change. The use case loads the aggregate, invokes domain behavior, saves changes, and publishes the event.

~~~java
package com.example.orders.application;

import com.example.orders.api.events.OrderConfirmed;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderUseCase {

    private final OrderRepository orders;
    private final ApplicationEventPublisher eventPublisher;
    private final Clock clock;

    public ConfirmOrderUseCase(
            OrderRepository orders,
            ApplicationEventPublisher eventPublisher,
            Clock clock) {
        this.orders = orders;
        this.eventPublisher = eventPublisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        Instant confirmedAt = clock.instant();
        order.confirm(confirmedAt);
        orders.save(order);

        OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            order.getId(),
            confirmedAt,
            order.getTotalAmount(),
            order.getCurrencyCode()
        );

        eventPublisher.publishEvent(event);
    }
}
~~~

This is an illustrative example; repository, exception, and domain method names must match the application's model. `Order.confirm()` is responsible for enforcing valid state transitions. The use case coordinates the transaction and publishes the event after performing the domain change.

Calling `publishEvent()` happens inside the transaction. This allows the event publication to participate properly in the business flow, while how listeners react depends on listener type. A standard `@EventListener` may run immediately in the publishing thread. For reactions that must happen after commit, use appropriate after-commit semantics such as Spring Modulith's `@ApplicationModuleListener`.

## 5. Configuring Clock to Control Time

Avoid calling `Instant.now()` directly in many places when deterministic time testing is needed. Inject `Clock` via constructor so production uses UTC and tests can supply a fixed clock.

~~~java
package com.example.orders.infrastructure;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

In tests, you can use `Clock.fixed(...)` to verify `occurredAt` matches the expected instant. This keeps tests deterministic and avoids depending on wall-clock execution time.

If the application already provides a shared `Clock` bean, reuse it instead of declaring a duplicate bean.

## 6. Aligning Publish Timing with the Transaction

A key principle is that events describe committed facts. In the use case above, the order update and the publication are created within the same transaction. Listeners configured for after-commit only execute their reactions after the transaction commits successfully.

Processing flow:

~~~text
ConfirmOrderUseCase
        |
        v
Begin transaction
        |
        v
Load and validate Order
        |
        v
Change Order state
        |
        v
Save Order
        |
        v
publishEvent(OrderConfirmed)
        |
        v
Commit transaction
        |
        v
After-commit listener runs
~~~

If the transaction rolls back, after-commit listeners must not execute as if the order were confirmed. Distinguish between publishing an event into the Spring application context and actually invoking a listener after commit.

Do not blindly make every listener async just so the producer returns quickly. Doing so changes data visibility timing, error propagation, and recovery requirements. Choose synchronous or asynchronous execution based on the business contract.

## 7. Creating a Sample Listener in a Receiving Module

To see the producer in action, create a listener in another module. The listener depends only on the public event contract:

~~~java
package com.example.notifications;

import com.example.orders.api.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedNotificationListener {

    private final NotificationJobRepository jobs;

    OrderConfirmedNotificationListener(
            NotificationJobRepository jobs) {
        this.jobs = jobs;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        jobs.createConfirmationJob(
            event.eventId(),
            event.orderId(),
            event.occurredAt()
        );
    }
}
~~~

This listener merely illustrates how a subscriber uses the event. The producer does not need to know the listener class or that the Notifications module exists. In a real application, the email job should be persisted durably and sent by a separate worker; do not hold a listener transaction open while making network calls to an email service.

If no receiving module exists yet, you can still build and test the producer independently by verifying that the event is published. Contracts should be designed around identified subscriber needs, without creating fake listeners just to make the producer compile.

## 8. What Does the Event Publication Registry Do?

Spring Modulith's Event Publication Registry tracks publications of application events to managed listeners. With suitable transactional listeners, the registry persists publication status to know whether a listener has completed or remains incomplete.

The registry helps handle scenarios such as listener failures or application shutdown before publication completion. However, the registry does not guarantee every external side effect executes exactly once and does not replace listener idempotency.

When using the registry:

- Keep appropriate persistence configuration if recovery across restarts is needed.
- Let exceptions propagate out of listeners when a publication must be marked as failed.
- Do not catch exceptions only to log them and return normally.
- Design idempotent listeners because publications may be resubmitted.
- Monitor incomplete publications and publication age.
- Check the recovery APIs for the exact Spring Modulith version in use.

The producer only needs to publish the event via the application event publisher. Publication tracking depends on the listener and Spring Modulith configuration; do not manually record a "delivered" status just because `publishEvent()` returned.

## 9. Distinguishing Internal Events and Externalized Events

This exercise creates an application event used within the Modulith application. If you later need to send events to Kafka or another system, treat that as an intentional integration contract.

You can use Spring Modulith's externalization mechanism, such as `@Externalized` metadata, once the corresponding integration is configured. Logical targets must be mapped to actual destinations; the annotation does not automatically create topics, serializers, ACLs, or brokers.

Before externalizing, determine:

- External consumers and the owner of each consumer.
- Schema, version, and compatibility policy.
- Event ID, correlation metadata, and routing key.
- Serialization, headers, and data classification.
- Retries, dead-lettering, and replay.
- Who is responsible when the broker is unavailable.

Do not externalize every internal event. Keep external contracts decoupled from internal entities and implementations so a module can change without inadvertently breaking independent consumers.

## 10. Testing That the Producer Publishes the Right Event

You can use Spring Test's `@RecordApplicationEvents` to capture published application events during tests:

~~~java
@SpringBootTest
@RecordApplicationEvents
class ConfirmOrderUseCaseTests {

    @Autowired
    ConfirmOrderUseCase confirmOrder;

    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void publishesOrderConfirmed() {
        UUID orderId = createDraftOrder();

        confirmOrder.confirm(orderId);

        List<OrderConfirmed> events =
            applicationEvents.stream(OrderConfirmed.class).toList();

        assertThat(events).hasSize(1);
        assertThat(events.get(0).orderId()).isEqualTo(orderId);
        assertThat(events.get(0).eventId()).isNotNull();
    }
}
~~~

This example uses Spring Test and AssertJ; `createDraftOrder()` is a fixture provided by the test. The test method should not wrap itself in a transaction if you want the use case to commit independently in its own transaction. If the test is wrapped in a test-framework transaction, explicitly control commit timing.

This test proves that the use case published the event with the expected data. It does not by itself prove that an after-commit listener completed or that the Event Publication Registry marked the publication complete. Those two behaviors require separate integration tests with the actual listener and persistent registry.

Additional cases to verify:

1. A valid order publishes exactly one event.
2. A non-existent order publishes no event.
3. An invalid state transition publishes no event.
4. The payload contains accurate order ID, amount, currency, and occurredAt.
5. Event IDs differ between two independent business occurrences.
6. Transaction rollback does not trigger after-commit listeners.
7. Event-consuming listeners do not access internal packages of the producer.

## 11. Avoiding Common Pitfalls When Building a Producer

| Mistake | Consequence | Fix |
|---|---|---|
| Publishing before business validation | Subscribers react to an invalid event | Validate and mutate the aggregate before publishing |
| Publishing outside the required transaction | Events can diverge from persisted state | Place publication inside the business transaction |
| Using a sync listener thinking it is after-commit | Listener may run before commit | Use an appropriate transactional/after-commit listener |
| Putting entities in the payload | Persistence model leaks and lazy-loading errors | Use immutable event DTOs |
| Producer calling each listener directly | Tight coupling to subscribers | Publish a contract and let receiving modules subscribe |
| Generating a new event ID on retry | Deduplication fails to recognize the same event | Preserve the original publication's event ID |
| Swallowing exceptions in a listener | Registry may treat publication as complete | Propagate errors or explicitly route to quarantine |
| Externalizing without a contract | External consumers couple to internal models | Create an integration contract and versioning policy |

## 12. Producer Completion Checklist

Before considering the producer ready, verify:

- The event expresses a business fact that has occurred.
- The publishing module owns the contract and exposes the appropriate package.
- The payload is immutable and contains no entities or services.
- Event IDs remain stable across retries and replays.
- Timestamps come from a `Clock` that can be controlled in tests.
- The use case performs validation and domain changes inside a transaction.
- The event is published within the proper business transaction.
- Listeners requiring after-commit execution are configured with the right semantics.
- The producer does not depend on listener implementations.
- The Event Publication Registry is configured with suitable persistence if recovery is needed.
- Listeners implement idempotency and handle exceptions per policy.
- Unit/integration tests verify event payloads and failure branches.
- Externalization is enabled only when clear contracts and consumers exist.

Building a producer in Spring Modulith is about capturing the right business fact, exposing an owned contract, and publishing events in the proper transaction. When a producer keeps payloads stable, stays decoupled from listeners, and is tested at transaction boundaries, other modules can react independently while preserving business consistency.
