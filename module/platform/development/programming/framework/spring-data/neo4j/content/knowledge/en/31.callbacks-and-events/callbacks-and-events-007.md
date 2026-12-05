# Distinguishing SDN Callbacks, Domain Events, and Post-Commit Events

Spring Data Neo4j (SDN) has multiple extension points around the entity and business lifecycle. A callback can adjust an entity before SDN writes it to the graph; a domain event describes something that happened in the domain; a transactional event listener runs only when the transaction reaches a chosen phase, typically after commit.

These three mechanisms can appear in the same use case while serving distinct purposes. Use callbacks to normalize persistence data, use domain events to express aggregate events, and use transaction-bound events to trigger work that depends on the commit outcome.

## 1. Three mechanisms, three points in time

Suppose an application creates an `Order`, saves its nodes and relationships to Neo4j, and then needs to send a notification to the customer.

| Mechanism | Timing | Suitable responsibility | Should not be used to |
| --- | --- | --- | --- |
| SDN entity callback | Before binding the entity to write data or after hydrating the entity | Normalizing, computing derived values, adjusting the entity | Sending emails, calling external systems, or publishing business events |
| Domain/application event | When business logic produces an event and the application publishes it | Describing events such as OrderCreated, OrderCancelled | Asserting that a transaction has committed |
| Transaction-bound event listener | At a transaction phase, such as AFTER_COMMIT | Sending notifications or launching work permitted only after commit | Replacing a durable event storage mechanism |

A typical sequence can be pictured as:

~~~mermaid
sequenceDiagram
    participant S as OrderService
    participant A as Aggregate
    participant C as SDN callback
    participant R as Repository
    participant E as Event listener
    participant DB as Neo4j

    S->>A: Create Order / change state
    S->>R: save(order)
    R->>C: BeforeBindCallback
    C-->>R: Normalized entity
    R->>DB: Write nodes and relationships
    DB-->>R: Write result
    R->>E: Publish domain event when save completes
    E-->>R: @EventListener may run synchronously
    R-->>S: Saved order
    S->>E: Publish application event if service triggers it
    Note over S,E: Application listener may run before commit
    S->>DB: Commit transaction
    DB-->>S: Commit succeeded
    Note over E: @TransactionalEventListener(AFTER_COMMIT)
    E->>E: Send notification
~~~

The diagram illustrates the conceptual flow. When an event is published depends on where the application publishes it; the key point is that persistence callbacks, publication timing, and transaction phases are not the same point in the lifecycle.

## 2. SDN entity callback: a hook in the mapping lifecycle

Entity callbacks belong to the Spring Data callback infrastructure. SDN invokes callbacks at a defined checkpoint during persistence or hydration. A callback can return the same entity or a modified instance.

Two commonly used callbacks in SDN:

- BeforeBindCallback<T>: invoked before the entity is bound into a record/property map to write to Neo4j.
- AfterConvertCallback<T>: invoked after the Neo4j record has been converted into an entity and its associations have been processed.

For reactive persistence, SDN provides ReactiveBeforeBindCallback<T> in place of BeforeBindCallback<T>. AfterConvertCallback currently has no separate reactive variant and is used for both imperative and reactive workloads.

### 2.1. BeforeBindCallback: normalizing before writing

For example, the application wants to strip extra whitespace from a Person's name before SDN builds the write data:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@Configuration
public class PersonCallbackConfiguration {

    @Bean
    BeforeBindCallback<Person> normalizePersonName() {
        return person -> {
            person.setName(person.getName().trim());
            return person;
        };
    }
}
~~~

The callback is registered as a bean in the ApplicationContext. SDN discovers matching callback beans automatically; there is no need to invoke the callback manually from a repository or service.

The callback receives the entity before SDN converts it into the data structure for binding. The return value is the entity SDN continues using for writing. Therefore, if the callback creates a new instance for an immutable entity, it must return that instance; never discard the return value.

This example fits simple persistence data normalization. Business rules such as whether a name is allowed to change or whether a user has permission to rename still belong in the domain/service layer.

### 2.2. ReactiveBeforeBindCallback: callback in the reactive pipeline

With reactive repositories, implement ReactiveBeforeBindCallback<T> and return a Publisher<T>:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import reactor.core.publisher.Mono;

@Configuration
public class ReactivePersonCallbackConfiguration {

    @Bean
    ReactiveBeforeBindCallback<Person> normalizePersonName() {
        return person -> Mono.fromSupplier(() -> {
            person.setName(person.getName().trim());
            return person;
        });
    }
}
~~~

The reactive callback executes when the publisher is subscribed to, before the entity is bound for saving. It can compose a reactive operation needed to produce the entity version to be written, though the callback should stay short and predictable.

Do not call subscribe() or block() inside the callback. Return the publisher so SDN composes it into the reactive persistence flow. Avoid calling external services or performing hard-to-undo side effects inside the callback, as the callback is part of saving the entity.

### 2.3. AfterConvertCallback: adjusting an entity after hydration

AfterConvertCallback is invoked after SDN reads a Neo4j record, maps properties, and processes associations. It can populate derived values that the application does not store as graph properties.

Example entity with an application-only field:

~~~java
import org.springframework.data.annotation.Transient;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Transient
    private String displayLabel;

    public String getName() {
        return name;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    // Other constructors and accessors omitted.
}
~~~

Callback setting displayLabel after the entity has been hydrated:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;
import java.util.Locale;

@Configuration
public class PersonReadCallbackConfiguration {

    @Bean
    AfterConvertCallback<Person> deriveDisplayLabel() {
        return (person, entityMetadata, source) -> {
            person.setDisplayLabel(person.getName().toUpperCase(Locale.ROOT));
            return person;
        };
    }
}
~~~

The callback receives three inputs: the hydrated entity, the persistent entity metadata, and the source record from Neo4j. It returns the instance used onward by SDN.

AfterConvertCallback is neither a post-commit callback nor a post-write event. It runs after a record is mapped into an entity. Under the current SDN API, this callback has no separate reactive variant and can be used in both imperative and reactive workloads. Therefore, do not place blocking operations or long synchronous I/O inside this callback.

### 2.4. Registration, ordering, and callback scope

SDN discovers callback beans in the ApplicationContext. If multiple callbacks apply to the same entity, you can specify their order using Ordered or @Order.

~~~java
import org.springframework.core.annotation.Order;

@Bean
@Order(10)
BeforeBindCallback<Person> normalizeName() {
    return person -> {
        person.setName(person.getName().trim());
        return person;
    };
}

@Bean
@Order(20)
BeforeBindCallback<Person> normalizeEmail() {
    return person -> {
        person.setEmail(person.getEmail().trim().toLowerCase());
        return person;
    };
}
~~~

Explicit ordering ensures later callbacks receive the entity processed by earlier callbacks. Avoid creating multiple callbacks that modify the same field without a precedence rule.

Callbacks are bound to a domain type via generics. Keep each callback focused on a specific technical change and avoid tying callbacks to large use cases.

## 3. Domain events: expressing business events

A domain event describes a meaningful event in the domain, typically emitted when an aggregate undergoes a valid state change. For example:

- OrderCreated: an order was created.
- OrderConfirmed: an order was confirmed.
- MembershipRevoked: a member's access rights were revoked.
- AccountSuspended: an account was suspended.

An event should carry the data listeners need to understand what happened, usually including the aggregate ID, timestamp, and required business values. An event should not carry an entire large entity graph or a repository for listeners to access arbitrarily.

### 3.1. Registering domain events on the aggregate root

Spring Data supports @DomainEvents and @AfterDomainEventPublication on the aggregate root. For example, you can use AbstractAggregateRoot to hold events waiting to be published:

~~~java
import org.springframework.data.domain.AbstractAggregateRoot;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Order")
public class Order extends AbstractAggregateRoot<Order> {

    @Id
    private String id;

    private String status;

    public void confirm() {
        if (!"PENDING".equals(status)) {
            throw new IllegalStateException(
                "Only pending orders can be confirmed"
            );
        }

        this.status = "CONFIRMED";
        registerEvent(new OrderConfirmed(this.id));
    }

    public String getId() {
        return id;
    }
}
~~~

The event is an independent data type:

~~~java
public record OrderConfirmed(String orderId) {}
~~~

When the repository executes save(order), Spring Data reads the domain events supplied by the aggregate and publishes them. AbstractAggregateRoot provides registerEvent(...) to store events, domainEvents() to return pending events, and cleanup after publication.

You can implement the same mechanism directly with annotations:

~~~java
import java.util.Collection;
import org.springframework.data.domain.AfterDomainEventPublication;
import org.springframework.data.domain.DomainEvents;

@DomainEvents
Collection<Object> domainEvents() {
    return pendingEvents;
}

@AfterDomainEventPublication
void clearPublishedEvents() {
    pendingEvents.clear();
}
~~~

A @DomainEvents method takes no parameters and can return a single event or a collection of events. @AfterDomainEventPublication is invoked after the events have been published, typically to clear the pending event list.

The name @AfterDomainEventPublication is easy to misinterpret: this annotation refers to cleaning up events after Spring Data has published them, not to the Neo4j transaction having committed.

### 3.2. Which repository operations trigger domain events?

Spring Data publishes domain events when calling repository methods that take an aggregate instance as input, such as save, saveAll, delete, and delete variants that accept an entity.

Methods taking only an ID such as deleteById have no aggregate instance from which to read domain events. Therefore, do not rely on @DomainEvents to emit events from ID-only deletions.

Domain events are published during the repository call. If the repository is called inside a transaction, the event may be published before the transaction commits. @DomainEvents itself does not defer publication until after commit.

The domain event list inside AbstractAggregateRoot or a field managed by the aggregate is in-memory state; @DomainEvents does not automatically persist events as nodes in Neo4j. Once an event is published, the list is typically cleared even if the enclosing transaction later rolls back. Consequently, domain events signal occurrences within the application, but do not replace an outbox when durable delivery guarantees are required.

## 4. Application events and @EventListener

An application can also publish an application event directly via ApplicationEventPublisher. The example below uses ManualReviewRequested, a distinct application-flow event rather than OrderConfirmed registered by the aggregate earlier:

~~~java
public record ManualReviewRequested(String orderId) {}
~~~

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher eventPublisher;

    public OrderApplicationService(
            OrderRepository orderRepository,
            ApplicationEventPublisher eventPublisher) {
        this.orderRepository = orderRepository;
        this.eventPublisher = eventPublisher;
    }

    @Transactional
    public Order requestManualReview(String orderId) {
        Order order = orderRepository.findById(orderId).orElseThrow();

        // This domain method checks conditions and updates state,
        // but does not register ManualReviewRequested via registerEvent().
        order.requestManualReview();
        Order saved = orderRepository.save(order);

        eventPublisher.publishEvent(new ManualReviewRequested(saved.getId()));

        return saved;
    }
}
~~~

A standard listener uses @EventListener:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderMetricsListener {

    @EventListener
    public void onManualReviewRequested(ManualReviewRequested event) {
        // Update metrics or handle appropriate application logic.
    }
}
~~~

By default, Spring application event listeners run synchronously on the publishing thread. Therefore, when an event is published inside a transaction, a regular listener may run while the transaction is still open, before commit occurs.

If the transaction subsequently rolls back, an already-executed listener is not automatically undone. For instance, an email already sent or an HTTP request already made does not disappear just because Neo4j rolled back.

Listeners can be configured asynchronously, such as with @Async, but then the listener executes on another thread and does not by default inherit the transaction context or security/logging context of the publishing thread. Do not treat an asynchronous event listener as a guarantee that the listener runs only after commit.

## 5. Post-commit events with @TransactionalEventListener

When a listener must run only if the transaction commits successfully, use @TransactionalEventListener:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderNotificationListener {

    private final NotificationService notificationService;

    public OrderNotificationListener(
            NotificationService notificationService) {
        this.notificationService = notificationService;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderConfirmed(OrderConfirmed event) {
        notificationService.sendConfirmation(event.orderId());
    }
}
~~~

If no phase is specified, the default is AFTER_COMMIT. The listener is invoked only after the transaction containing the event commits successfully. If the transaction rolls back, the AFTER_COMMIT listener does not run.

Spring supports the following phases:

| Phase | Timing |
| --- | --- |
| BEFORE_COMMIT | Right before the transaction commits |
| AFTER_COMMIT | After commit succeeds; default |
| AFTER_ROLLBACK | After the transaction rolls back |
| AFTER_COMPLETION | After the transaction completes, regardless of commit or rollback |

If there is no active transaction, a transactional event listener is not invoked by default. You can set fallbackExecution = true to allow processing even when an event is published outside a transaction, though only do so when business logic genuinely accepts both cases.

### 5.1. Writing to the database from a post-commit listener

At AFTER_COMMIT, the original transaction has already completed. Spring notes that transaction resources may still be accessible during the completion callback, but any database changes made at that point are not committed to the old transaction.

If a listener needs to write additional data to Neo4j, call another service that opens a new transaction, typically using REQUIRES_NEW propagation:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void updateProjection(OrderConfirmed event) {
        // Write projection or secondary data in a new transaction.
    }
}
~~~

The AFTER_COMMIT listener calls OrderProjectionService through an injected Spring bean. Avoid calling a REQUIRES_NEW method on the same object via `this`, because self-invocation bypasses the default transaction proxy.

## 6. Combining domain events with post-commit events

A clean organization lets the aggregate emit domain events, the repository publish them, and listeners decide when to handle them.

Example flow:

1. Order.confirm() checks domain rules, transitions state, and registers OrderConfirmed.
2. OrderRepository.save(order) persists the entity and publishes domain events.
3. An @EventListener listener can handle it immediately in the publication flow.
4. A @TransactionalEventListener(AFTER_COMMIT) listener handles it only if the transaction commits successfully.

The same domain event can have multiple listeners for different purposes. Avoid letting a synchronous listener perform irreversible side effects if business rules require acting only after commit.

Domain events keep the domain decoupled from ApplicationEventPublisher. Transaction-bound listeners govern execution timing based on transaction outcome. The two mechanisms complement each other rather than replacing one another.

## 7. Reactive transactions and transactional events

Spring's reactive transactions use the Reactor Context instead of thread-bound transactions. Starting with Spring Framework 6.1, @TransactionalEventListener supports both imperative and reactive transactions, provided events published in a reactive transaction carry the TransactionContext in the event source.

For reactive flows, you can use TransactionalEventPublisher. This delegate constructs events whose source carries the Reactor-managed TransactionContext:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.reactive.TransactionalEventPublisher;

@Configuration
public class TransactionalEventConfiguration {

    @Bean
    TransactionalEventPublisher transactionalEventPublisher(
            ApplicationEventPublisher publisher) {
        return new TransactionalEventPublisher(publisher);
    }
}
~~~

The reactive service publishes the event and chains the returned publisher into the pipeline. This example uses a ReactiveOrder that does not register OrderConfirmed via @DomainEvents; the event is published explicitly with TransactionalEventPublisher. If the aggregate already registers the same event via registerEvent(), do not publish the same payload twice:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface ReactiveOrderRepository
        extends ReactiveNeo4jRepository<ReactiveOrder, String> {
}
~~~

ReactiveOrder in this example has a confirm() method that only updates domain state; it does not call registerEvent().

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.reactive.TransactionalEventPublisher;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrderService {

    private final ReactiveOrderRepository orderRepository;
    private final TransactionalEventPublisher eventPublisher;

    public ReactiveOrderService(
            ReactiveOrderRepository orderRepository,
            TransactionalEventPublisher eventPublisher) {
        this.orderRepository = orderRepository;
        this.eventPublisher = eventPublisher;
    }

    @Transactional
    public Mono<ReactiveOrder> confirm(String orderId) {
        return orderRepository.findById(orderId)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Order not found")
            ))
            .flatMap(order -> {
                order.confirm();

                return orderRepository.save(order)
                    .flatMap(saved ->
                        eventPublisher.publishEvent(
                            new OrderConfirmed(saved.getId())
                        ).thenReturn(saved)
                    );
            });
    }
}
~~~

The listener can use @TransactionalEventListener(AFTER_COMMIT) just like in the imperative case. The event publisher must be invoked inside the reactive transaction context and the returned publisher must be chained into the pipeline. Do not call subscribe() manually to publish events outside the transaction chain.

If using Spring Framework prior to 6.1, do not assume @TransactionalEventListener can bind to reactive transactions. Check the Spring Framework version managed by SDN/Spring Boot.

## 8. Post-commit does not mean durable delivery

@TransactionalEventListener(AFTER_COMMIT) prevents handling events when a transaction rolls back, but events remain an in-process mechanism. They do not automatically persist events to a durable queue and do not guarantee listener completion if the process terminates right after commit.

For example, the transaction commits successfully, yet the application crashes before the listener sends the email. There is no durable record for another worker to know the email still needs to be sent.

If eventual delivery guarantees are required, use a Transactional Outbox:

1. Within the Neo4j transaction, write the business change and create an OutboxEvent node.
2. Commit both the aggregate and the outbox node together.
3. A worker reads unprocessed outbox events.
4. The worker sends the message/email to external systems using an idempotency key.
5. Mark the event processed or record retry state.
6. If the worker fails, the event remains available for retry.

An outbox establishes a durable source of truth for delivery. An AFTER_COMMIT listener can be used to wake up the worker or send an optimization signal, yet the worker must still poll the outbox so it does not rely solely on a single in-process call.

## 9. Choosing the right mechanism for each need

| Need | Suitable mechanism | Reason |
| --- | --- | --- |
| Normalizing a name before writing | BeforeBindCallback or ReactiveBeforeBindCallback | Runs at the exact checkpoint before entity binding |
| Populating derived fields after reading the graph | AfterConvertCallback | Entity and associations have already been hydrated |
| Recording a domain event when an aggregate changes state | @DomainEvents or AbstractAggregateRoot | Events are emitted from domain behavior |
| Listener runs immediately when event is published | @EventListener | Standard application event handling |
| Sending notifications only after commit | @TransactionalEventListener(AFTER_COMMIT) | Does not run when transaction rolls back |
| Reacting to a rollback | @TransactionalEventListener(AFTER_ROLLBACK) | Runs only when the transaction rolls back |
| Writing new database changes from a post-commit listener | Service with REQUIRES_NEW | Starts an independent new transaction |
| Durable message delivery to other systems | Transactional Outbox | Events survive restarts and can be retried |

## 10. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending email inside BeforeBindCallback | Persistence callback creates side effects before knowing if the transaction commits | Use a post-commit event or outbox |
| Using AfterConvertCallback as a post-save callback | Confuses hydration timing with write timing | Choose the callback for the right lifecycle point |
| Thinking @AfterDomainEventPublication equals AFTER_COMMIT | Event queue is cleared before transaction finishes | Use @TransactionalEventListener for transaction phases |
| Using @EventListener for notifications meant only after commit | Listener may run before transaction rolls back | Switch to AFTER_COMMIT |
| Post-commit listener writing to database in the old transaction | New changes may not be committed | Call a service using REQUIRES_NEW |
| Invoking a reactive callback via manual subscribe() | Detaches operation from SDN pipeline | Return a Publisher from ReactiveBeforeBindCallback |
| Putting domain rules inside callbacks | Business logic is hidden inside persistence infrastructure | Move rules into aggregates/services |
| Relying on in-process events to guarantee message delivery | Events can be lost if the process crashes after commit | Use a Transactional Outbox |

## 11. Testing callbacks and events at the right point

Each mechanism calls for a distinct kind of test:

**Entity callbacks**

- Save an entity and verify BeforeBindCallback normalized values before writing.
- Read an entity and verify AfterConvertCallback runs after associations are hydrated.
- With reactive repositories, verify ReactiveBeforeBindCallback executes when subscribed.
- If multiple callbacks exist, verify order according to @Order or Ordered.

**Domain events**

- Invoke aggregate behavior and verify the event is registered.
- Call repository save and verify the event is published.
- Verify the event list is cleared after publication when using @AfterDomainEventPublication or AbstractAggregateRoot.
- Verify deleteById does not rely on an aggregate instance to emit domain events.

**Transactional events**

- Commit the transaction and verify the AFTER_COMMIT listener runs.
- Roll back the transaction and verify the AFTER_COMMIT listener does not run.
- Verify the AFTER_ROLLBACK listener runs only on rollback.
- Publish an event outside a transaction and verify the default listener does not run unless fallbackExecution is enabled.
- If the listener needs database writes, verify a REQUIRES_NEW transaction is opened.
- With reactive transactions, verify the event is published with TransactionalEventPublisher within the same Reactor pipeline.

In integration tests, invoke services through Spring beans so transaction interceptors actually activate. Do not simply call methods directly on objects instantiated with `new`. For reactive code, use StepVerifier to subscribe to publishers and verify results; then query Neo4j to confirm graph state and event listener effects.

## 12. Mechanism selection workflow

Before adding a callback or event, answer these questions in order:

1. Do you need to modify an entity during read/write, or react to a business event?
2. If modifying an entity, does it occur before binding or after hydration?
3. If it is a business event, which aggregate owns the behavior that emits the event?
4. Does the listener need to know whether the transaction committed or rolled back?
5. If the listener runs after commit, does it need to perform additional database writes?
6. Should the event be handled in-process, or does it need durable delivery across restarts?
7. Is the use case imperative or reactive, and does the event carry the proper transaction context?

Once these questions are answered, you can choose the appropriate mechanism without mixing persistence, domain, and side-effect logic.

## 13. Self-check exercises

1. At what point in the entity save process does BeforeBindCallback run?
2. How does AfterConvertCallback differ from a pre-write callback?
3. Why does SDN have ReactiveBeforeBindCallback while AfterConvertCallback has no separate reactive variant?
4. Which repository operations trigger @DomainEvents?
5. Does @AfterDomainEventPublication mean the transaction has committed?
6. How does @EventListener differ from @TransactionalEventListener(AFTER_COMMIT) in execution timing?
7. If a post-commit listener needs to write additional nodes to Neo4j, which transaction propagation should be used?
8. Why does an AFTER_COMMIT listener not guarantee durable message delivery?
9. What problem does TransactionalEventPublisher solve when publishing events inside reactive transactions?
10. When should a Transactional Outbox be used instead of an in-process event listener?

Upon completing this lesson, you should be able to distinguish SDN lifecycle callbacks, aggregate domain events, and transactional event listeners. You should also know how to place side effects at the right moment, handle imperative and reactive transactions appropriately, and choose an outbox when durable event delivery is required in Spring Data Neo4j applications.

## References

- [Spring Data Neo4j – FAQ and callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – BeforeBindCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j – AfterConvertCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data – Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/jpa/reference/repositories/core-domain-events.html)
- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring/reference/data-access/transaction/event.html)
- [Spring Framework – TransactionalEventPublisher API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/reactive/TransactionalEventPublisher.html)
