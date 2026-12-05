# ApplicationListener, @EventListener, and Event Handling

## 1. Objectives and scope

In the **Aggregate Events** chapter of the **Spring Data Commons** module, this lesson focuses on the event-receiving side: registering listeners, selecting the right data type, and handling events according to business requirements.

After this lesson, you should be able to:

- Write listeners using the `ApplicationListener` interface or the `@EventListener` annotation.
- Receive the proper payload when an aggregate publishes a plain object or record.
- Distinguish publication, synchronous handling, asynchronous handling, and post-commit handling.
- Control filtering conditions, invocation order, and listener errors.
- Verify event routing using a small Spring context.

The running example is the order confirmation event. Creating the event inside the aggregate is the domain's responsibility; receiving the event and invoking application tasks is the listener's responsibility.

The listener mechanisms in this lesson belong to **Spring Framework**. Spring Data Commons provides the integration point for publishing events from aggregates via repositories. Mapping, repository capabilities, and transactions still depend on the store.

## 2. Placing listeners in the right processing flow

You can picture a domain event's path as follows:

~~~text
Aggregate executes behavior
    -> registers pending event
    -> repository passes through event-publishing integration point
    -> ApplicationEventPublisher
    -> multicaster routes to matching listeners
    -> listener invokes application task
~~~

A `@DomainEvents` method supplies events to repository infrastructure; `@AfterDomainEventPublication` can clear the list after publication. You do not need to put listeners inside the entity just to receive that event.

Repository publication points are documented in [Spring Data Commons: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html).

To diagnose why a listener is not running, separate two questions: was the event published, and is the listener registered with the right type?

Not every change in the database produces a domain event. For example, a direct update query does not automatically invoke business methods on the aggregate.

## 3. Payloads used in the examples

Each public type below goes in its own Java file when added to a project. Examples target Java 17 or newer.

~~~java
package com.example.orderevents;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        String channel,
        Instant occurredAt) {

    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(channel, "channel");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (channel.isBlank()) {
            throw new IllegalArgumentException(
                    "channel must not be blank");
        }
    }
}
~~~

The payload carries enough data for the examples: event ID, order ID, sales channel, and business timestamp. It does not hold a mutable entity or a lazy association.

The task invoked by the listener has this contract:

~~~java
package com.example.orderevents;

public interface OrderConfirmationHandler {

    void handle(OrderConfirmed event);
}
~~~

The application must provide a bean implementing this interface. It may update read-side data or perform another task by design. The test section at the end of the lesson provides a call-recording implementation so it can run independently of a database.

This separation keeps the listener focused on event intake; processing logic lives in a component that can be tested independently.

## 4. Approach one: implementing ApplicationListener

### 4.1. Understanding the type constraint

`ApplicationListener<E>` requires `E` to extend `ApplicationEvent`. If you define a custom event class extending `ApplicationEvent`, you can use that class directly as the type argument.

However, `OrderConfirmed` above is a plain record. Therefore, declaring `ApplicationListener<OrderConfirmed>` does not satisfy the generic bound.

See [ApplicationListener API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationListener.html).

When publishing an object that does not extend `ApplicationEvent`, Spring wraps it in a `PayloadApplicationEvent`. Interface-based listeners can accept the wrapper with the concrete payload type.

### 4.2. Listener for record payloads

~~~java
package com.example.orderevents;

import org.springframework.context.ApplicationListener;
import org.springframework.context.PayloadApplicationEvent;
import org.springframework.stereotype.Component;

@Component
public class InterfaceOrderListener
        implements ApplicationListener<
                PayloadApplicationEvent<OrderConfirmed>> {

    private final OrderConfirmationHandler handler;

    public InterfaceOrderListener(
            OrderConfirmationHandler handler) {
        this.handler = handler;
    }

    @Override
    public void onApplicationEvent(
            PayloadApplicationEvent<OrderConfirmed> event) {

        handler.handle(event.getPayload());
    }
}
~~~

The concrete generic parameter lets Spring route by event type. There is no need to accept all `ApplicationEvent` instances and cast manually inside the method body.

`getPayload()` returns `OrderConfirmed`. Meanwhile, `getSource()` belongs to the wrapper and carries no contract that it is the aggregate that confirmed the order.

Similarly, the wrapper's timestamp does not replace `occurredAt` provided by the domain. Those two timestamps can represent two different moments.

See [PayloadApplicationEvent API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/PayloadApplicationEvent.html).

## 5. Approach two: using @EventListener

With the annotation, a method can receive the payload directly:

~~~java
package com.example.orderevents;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class AnnotatedOrderListener {

    private final OrderConfirmationHandler handler;

    public AnnotatedOrderListener(
            OrderConfirmationHandler handler) {
        this.handler = handler;
    }

    @EventListener
    public void onOrderConfirmed(
            OrderConfirmed event) {

        handler.handle(event);
    }
}
~~~

You do not need to unwrap `PayloadApplicationEvent` manually in this method. Spring allows listeners to receive published objects even when those objects do not extend `ApplicationEvent`.

A method handling one event type takes one event parameter. Other dependencies, such as repositories or services, should be injected into the bean rather than added arbitrarily to the listener method's parameter list.

See [EventListener API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/event/EventListener.html).

### 5.1. Conditions for method registration

The class must be a Spring-managed bean, such as via component scanning or configuration declaration. Putting the annotation on an object created manually with `new` and never registered in the context does not create a listener.

The method name is arbitrary; the parameter type is part of the routing contract.

### 5.2. Choosing a style for the same task

| Criterion | ApplicationListener | @EventListener |
| --- | --- | --- |
| Java contract | Implement interface | Annotate method on bean |
| Receiving method | `onApplicationEvent` | Arbitrary method name |
| Record in example | Received via typed wrapper | Received directly as record |
| Multiple event types | Must design suitable listener types | Can organize multiple methods |
| Transaction and executor control | Must inspect relevant configuration | Must inspect relevant configuration |

The two classes in this lesson are **two alternatives for the same role**. If you register both and point both at the same handler, the handler will be invoked twice for a single matching publication.

Having multiple independent listeners for one event is valid. What to avoid is accidentally registering duplicates for the exact same task and assuming the framework picks only one.

## 6. Testing event publication and connecting to aggregates

In a bean with `ApplicationEventPublisher publisher` injected, you can test publishing:

~~~java
publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(),
        UUID.randomUUID(),
        "WEB",
        Instant.parse("2026-02-10T08:30:00Z")));
~~~

This snippet tests the listener's intake path, not that the repository path created and published the right domain event.

`publishEvent` hands off to the multicaster infrastructure; the publisher contract itself does not promise that every configuration runs synchronously or immediately. Plain objects are wrapped as payload events. See [ApplicationEventPublisher API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationEventPublisher.html).

In a flow using aggregate events, a business method can register `OrderConfirmed`, and then the service saves the root through an appropriate repository. The listener in section 4 or 5 receives the same payload type.

Do not manually re-publish the same event after `repository.save` if the repository already published it. Doing so introduces a double-processing bug in the event source design rather than in listener type filtering.

## 7. Synchronous execution: runtime and errors both affect the caller

With the default `SimpleApplicationEventMulticaster`, listeners are called on the publishing thread. Without an executor or other asynchronous configuration, listener work contributes to the caller's wait time.

~~~text
Caller publishes
    -> listener A
    -> listener B
    -> publish call returns
~~~

This diagram only illustrates sequential execution under synchronous configuration; it does not prescribe A/B order without an explicit ordering rule.

Under default configuration without a custom error handler, an exception from a listener can stop the multicast pass and propagate back to the publisher. See [SimpleApplicationEventMulticaster API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/event/SimpleApplicationEventMulticaster.html).

For instance, the handler rejects processing a confirmation due to invalid data. With synchronous listeners, the caller may receive the exception from publication. If publication runs inside a transaction, rollback behavior also follows the transaction rules for that exception.

Do not assume all listeners always finish running after an earlier listener throws an error. Also do not assume an external side effect, such as an already succeeded HTTP request, is automatically undone when the database transaction rolls back.

Listeners should have clear responsibilities and error policies:

| Processing type | Question to answer |
| --- | --- |
| Task is a precondition of the current operation | Should its failure cause the current operation to fail? |
| Secondary task that can run later | Does the caller need to wait for the result? |
| Communicating with external systems | How should send intent, retries, and deduplication be persisted? |

## 8. Filtering events and controlling order

### 8.1. Use specific types first

A method accepting `OrderConfirmed` clearly expresses its interest. A method accepting `Object` is far broader and can receive events outside the ordering domain.

Choosing a sufficiently specific type avoids manual type checks and casts in multiple places.

### 8.2. Use condition for simple predicates

An alternative to an unconditional listener:

~~~java
@EventListener(condition = "#a0.channel() == 'WEB'")
public void onWebOrderConfirmed(
        OrderConfirmed event) {

    handler.handle(event);
}
~~~

`#a0` refers to the first parameter, so it does not depend on whether parameter names are preserved in bytecode. The record accessor `channel()` returns the payload's channel.

For plain payloads, `#root.event` is the underlying Spring event; it is not always the same object as the method's payload parameter. Using `#a0` makes the payload-filtering intent clearer.

The condition mechanism is described in [Spring Framework: Annotation-based Event Listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events-annotation).

If a rule has many branches, requires data lookups, or carries significant business meaning, put it inside directly testable handler code. A long SpEL expression makes processing decisions harder to trace.

### 8.3. Order is invocation order, not a durable workflow

You can assign order to a listener method:

~~~java
import org.springframework.core.annotation.Order;

@Order(20)
@EventListener
public void observeConfirmation(
        OrderConfirmed event) {

    handler.handle(event);
}
~~~

Lower order values have higher priority. For interface-based listeners, implement `Ordered` to supply order.

Invocation order does not guarantee completion order once work is handed to an executor. It also creates no global ordering across multiple requests or multiple application instances.

If step B strictly requires step A's output within the same business flow, an explicit orchestrating service usually expresses that relationship more clearly than implicit coupling between two listeners.

## 9. Be careful with @EventListener return values

A regular listener with a non-`void` return type can produce a follow-up event from its return value. For example, with a record:

~~~java
public record OrderConfirmationHandled(
        UUID sourceEventId,
        UUID orderId) {
}
~~~

A synchronous listener alternative:

~~~java
@EventListener
public OrderConfirmationHandled onConfirmed(
        OrderConfirmed event) {

    handler.handle(event);

    return new OrderConfirmationHandled(
            event.eventId(),
            event.orderId());
}
~~~

This is an alternative to the `void` method for the same role, not an extra method to register on top of it and run the same task twice.

Treating the return value like an ordinary HTTP response is misleading: here the return value participates in the event mechanism. Returning an array or collection may cause each element to be published as a separate event.

In particular, if a listener receives one event type and returns that same event, it can create a publication loop. Only return a follow-up event when intentionally designed; use `void` when you only need to perform a task.

This return-value publishing mechanism does not apply to asynchronous listener methods. If asynchronous work needs to publish further events, use an explicit publisher and design the lifecycle separately.

## 10. Asynchronous execution is a separate execution choice

To run a method through `@Async` infrastructure, the application must enable async support and provide a suitable executor. Illustrative configuration:

~~~java
package com.example.orderevents;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class OrderEventsAsyncConfiguration {

    @Bean("orderEventsExecutor")
    public ThreadPoolTaskExecutor orderEventsExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("order-events-");

        return executor;
    }
}
~~~

The numbers here merely illustrate a bounded pool and queue; applications must size them according to load and processing duration. Spring manages the executor bean's lifecycle.

An asynchronous listener method variant:

~~~java
import org.springframework.scheduling.annotation.Async;

@Async("orderEventsExecutor")
@EventListener
public void onOrderConfirmed(
        OrderConfirmed event) {

    handler.handle(event);
}
~~~

Use this method instead of its synchronous counterpart. It must go through a Spring-managed bean/proxy; calling a method internally on `this` does not go through async infrastructure.

See [Spring Framework: Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

New questions to resolve:

- When a task is rejected because the executor cannot accept more work, how do the caller and monitoring react?
- Where are errors inside the body of an async `void` method recorded?
- Are the handler's dependencies thread-safe when multiple events are processed concurrently?
- Does processing order need to be preserved for the same order?

Errors inside an asynchronous task body do not propagate back like synchronous calls. You can configure `AsyncUncaughtExceptionHandler` for errors in async `void` methods; failures during task submission are a separate case to handle.

Do not rely on the caller's request or transaction `ThreadLocal` when executing on a worker thread. The payload must carry the needed data, and the handler must have appropriate data-access boundaries.

Switching threads also does not automatically persist events to the database. An executor's in-memory queue has a very different lifecycle from a durable message queue.

## 11. Transactions: @EventListener does not wait for commit by default

A regular synchronous listener can run while the aggregate-saving transaction has not yet committed. If it sends an external notification and the transaction then rolls back, external parties may have received information for a change that was never persisted.

When execution must happen after commit, use this method in a Spring bean:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void onCommitted(
        OrderConfirmed event) {

    handler.handle(event);
}
~~~

This method replaces the intake option for the same task. If you keep both a regular listener and a post-commit listener invoking the handler, be intentional about running twice.

`AFTER_COMMIT` is the default phase. If publication happens without an active transaction, transactional listeners are skipped by default; `fallbackExecution` can change that rule.

After commit, if the handler needs to write to the database, design a suitable new transaction. Old resources may still be accessible, but that does not mean new changes will commit inside the already finished transaction. See [TransactionalEventListener API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html).

Transaction and async options answer two different questions:

| Option | Question addressed |
| --- | --- |
| Regular `@EventListener` | Receive events upon normal publication |
| `@Async` | Hand off work to a configured executor |
| `@TransactionalEventListener` | Bind execution to a transaction phase |
| Saving send intent in an outbox | Persist data so it can be resent by design |

`@Async` does not automatically mean "after commit". A post-commit listener also does not automatically mean "delivered reliably even if the process crashes".

The transaction examples here follow synchronous thread-bound transactions. For reactive transactions, verify transaction context propagation and API capabilities separately.

## 12. Testing routing with a minimal context

The tests below use JUnit Jupiter and a Spring context. They verify both registration approaches receiving the same record while ignoring unrelated payloads. No database is required.

~~~java
package com.example.orderevents;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;

import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class OrderListenerRoutingTest {

    @Test
    void annotationListenerReceivesPlainPayload() {
        verifyRouting(AnnotatedOrderListener.class);
    }

    @Test
    void interfaceListenerReceivesWrappedPayload() {
        verifyRouting(InterfaceOrderListener.class);
    }

    private void verifyRouting(Class<?> listenerType) {
        RecordingHandler handler = new RecordingHandler();

        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext()) {

            context.registerBean(
                    OrderConfirmationHandler.class,
                    () -> handler);
            context.register(listenerType);
            context.refresh();

            OrderConfirmed event = new OrderConfirmed(
                    UUID.randomUUID(),
                    UUID.randomUUID(),
                    "WEB",
                    Instant.parse("2026-02-10T08:30:00Z"));

            context.publishEvent(event);
            context.publishEvent("unrelated-payload");

            assertEquals(
                    List.of(event),
                    handler.received);
        }
    }

    static class RecordingHandler
            implements OrderConfirmationHandler {

        private final List<OrderConfirmed> received =
                new ArrayList<>();

        @Override
        public void handle(OrderConfirmed event) {
            received.add(event);
        }
    }
}
~~~

Each test's context registers only **one** listener. The test uses basic synchronous configuration, so asserting right after publication matches that scope. `ArrayList` in the recorder is also strictly for this synchronous scenario.

Do not use the exact test above to conclude an `@Async` listener has finished. For async, you need a thread-safe recorder and conditional waiting with timeouts.

These tests also do not prove the aggregate constructs the right payload or the repository performs publication. Those outcomes require separate verification in your store's integration flow.

## 13. Testing errors and practical diagnostics

Beyond routing, select scenarios reflecting your application contract:

| Scenario | What to observe |
| --- | --- |
| Both alternative listeners registered together | Handler runs twice, if that is the active configuration |
| Listener conditioned on `WEB` receives another channel's event | Handler does not run for filtered-out events |
| Synchronous handler throws an error | Caller receives error per multicaster configuration |
| Transaction commits or rolls back | Phase-bound listener runs at the proper time |
| Publication without a transaction | Transactional listener follows fallback configuration |
| Async task fails | Error-recording mechanism exists instead of looking only at caller return |
| Same event published again | Critical tasks have duplicate-handling policies |
| Multiple events for the same order run concurrently | Business ordering is not accidentally overwritten or inverted |

Common symptoms:

| Symptom | What to inspect |
| --- | --- |
| Annotated method never runs | Bean registration, component scan, right context, and right payload type |
| `ApplicationListener<Record>` fails to compile | `ApplicationEvent` type bound; need wrapper for plain records |
| ClassCastException from `getSource()` | Confusing wrapper source with domain data inside payload |
| Task executes twice | Two listeners for the same role, two publishers, or retry |
| Caller becomes slower after adding a listener | Synchronous work is on the response path |
| `@Async` does not behave as expected | Async infrastructure, proxy, and self-invocation |
| Post-commit listener does not run in tests | Whether the test actually commits the transaction or rolls back |
| Database state rolls back but external side effect occurred | Side effect executed before commit or outside the database transaction |

Do not fix every error by adding more annotations. First identify where the event is published, which bean receives it, when it runs, and where errors propagate.

## 14. Duplicate handling and delivery guarantees

One publication pass may legitimately reach multiple listeners. At the same time, the same business information can appear again because a caller re-submits a request or due to a retry mechanism.

If a handler awards loyalty points for an order, awarding them twice is a business bug. The handler needs a mechanism to recognize prior execution, such as a unique key saved together with the state update inside an appropriate transaction.

Having `eventId` in the record alone does not create that mechanism. Keeping a set of IDs in singleton memory also does not protect across application restarts or multiple instances.

A design that must deliver events externally can persist the send intent alongside business state changes, then let a separate sender perform retries and track results. Listeners and an outbox can be components of that design, but Spring application events do not automatically configure this entire pipeline.

Assign clear responsibilities to each listener, avoiding multiple listeners mutating the same aggregate and triggering circular event chains with no end.

## 15. Practice exercise

Complete the order confirmation event intake flow:

1. Define an immutable record containing event ID and order ID.
2. Implement both listener approaches and pick one approach for the single role.
3. Verify receiving the right payload and ignoring unrelated types.
4. Add a `WEB` channel condition and test both branches of the condition.
5. Throw an error inside a synchronous handler, observing the caller and transaction.
6. Separate cases requiring post-commit execution from cases requiring asynchronous execution.
7. Test accidentally registering both listeners to understand the cause of duplicate processing.
8. Identify what mechanism must be added if the task must continue processing after an application restart.

The exercise is complete when you can trace the **publication source**, **payload type**, **receiving bean**, **execution timing**, **error propagation path**, and **task guarantees**, rather than merely seeing an annotated method get invoked.