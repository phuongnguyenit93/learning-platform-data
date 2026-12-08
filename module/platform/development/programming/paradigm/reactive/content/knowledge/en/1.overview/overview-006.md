# Overview

## Relationship with functional programming, object-oriented programming, and event-driven programming

Reactive programming is frequently used alongside functional programming, object-oriented programming, and event-driven programming. These approaches address different aspects of a program. Object-oriented programming helps organize responsibilities and state; functional programming helps describe data transformations; event-driven programming defines how a program reacts when an occurrence takes place; and reactive focuses on representing and propagating values that change over time, typically through asynchronous streams with demand control.

In the **REACTIVE_PROGRAMMING** module, we use these concepts to understand Publisher–Subscriber, backpressure, and how to build pipelines with **Mono** and **Flux** in Project Reactor. Reactive does not require discarding familiar programming styles. A Java application can use classes and interfaces to encapsulate business logic, pure functions to transform data, receive events from external systems, and combine everything with a reactive pipeline.

### 1. Four complementary perspectives

| Approach | Primary question | Focus |
| --- | --- | --- |
| Object-oriented (OOP) | Which object owns responsibilities and state? | Encapsulating data, behavior, and collaboration between objects |
| Functional (FP) | How are inputs transformed into outputs? | Functions, immutability, composing transformations, and controlling side effects |
| Event-driven | What triggers work? | Events, emitters, handlers, and reactions when events arrive |
| Reactive | How is data changing over time propagated and consumed? | Data streams, asynchronous signals, subscription, demand, and backpressure |

These approaches can appear in the same codebase. For example, an object-oriented service holds a reference to an event source; the source emits payment events; a reactive pipeline filters payments needing processing; functional-style functions transform events into invoice data; and finally an integration gateway sends the invoice to another system.

### 2. Reactive and functional programming

Functional programming views computation as applying functions to inputs to produce outputs. A pure function always returns the same result for the same input and creates no observable side effects. Immutable data prevents one processing step from silently mutating an object that another step is using.

This mindset fits reactive pipelines well. Each step can be described as transformations:

- **map** transforms each element into another value.
- **filter** keeps only elements satisfying a condition.
- **flatMap** turns each element into a publisher and merges asynchronous results.
- **reduce** aggregates elements into a single result.

For example, transforming a payment event into invoice data can be written as a pure function:

~~~java
import java.math.BigDecimal;

record PaymentReceived(String orderId, BigDecimal amount) {}

record InvoiceDraft(String orderId, BigDecimal total) {}

final class InvoiceMapping {
    static InvoiceDraft toInvoiceDraft(PaymentReceived payment) {
        return new InvoiceDraft(payment.orderId(), payment.amount());
    }
}
~~~

The **toInvoiceDraft** function accesses no database, sends no email, and mutates no input event. Therefore, it can be tested independently and reused across multiple pipelines.

With Reactor, transformations can be composed over a stream:

Suppose **paymentEventSource** has been injected and provides **Flux<PaymentReceived>**:

~~~java
import java.math.BigDecimal;

import reactor.core.publisher.Flux;

Flux<PaymentReceived> paymentEvents = paymentEventSource.paymentEvents();

Flux<InvoiceDraft> drafts =
    paymentEvents
        .filter(payment ->
            payment.amount().compareTo(new BigDecimal("100.00")) >= 0
        )
        .map(InvoiceMapping::toInvoiceDraft);
~~~

The pipeline above keeps events with an amount of 100 or more and transforms them into invoice drafts. **filter** and **map** describe the input/output relationship of each step; Reactor coordinates signal flow through the pipeline as elements are emitted.

Not every operator is a pure function. A callback may log, update a database, or call an external service. Side effects should be placed deliberately, typically at integration boundaries or within operators that compose publishers of I/O operations. Keeping data transformations as pure as possible makes pipelines easier to read, test, and predict.

### 3. Reactive and object-oriented programming

Object-oriented programming organizes programs into objects with clear responsibilities. An object can encapsulate state, expose behavior, and collaborate with other objects through interfaces. This organization remains useful in reactive applications: event sources, business services, and data-access gateways can be independent components.

A key point is that a regular Java field does not automatically become a reactive stream. If the program assigns a new value to **order.status**, subscribers are not automatically notified. To observe changes, the object must emit events through a publisher or use a state mechanism capable of change notifications.

For example, an interface can represent a payment event source:

~~~java
import reactor.core.publisher.Flux;

interface PaymentEventSource {
    Flux<PaymentReceived> paymentEvents();
}
~~~

A business service uses that interface to expose a stream of invoice drafts:

~~~java
import java.math.BigDecimal;

import reactor.core.publisher.Flux;

final class InvoiceService {
    private final PaymentEventSource eventSource;

    InvoiceService(PaymentEventSource eventSource) {
        this.eventSource = eventSource;
    }

    Flux<InvoiceDraft> invoiceDrafts() {
        return eventSource.paymentEvents()
            .filter(payment ->
                payment.amount().compareTo(new BigDecimal("100.00")) >= 0
            )
            .map(InvoiceMapping::toInvoiceDraft);
    }
}
~~~

In this example, **InvoiceService** encapsulates business rules and depends on an interface. This organization allows swapping the event source without rewriting filtering and transformation logic. **PaymentReceived** and **InvoiceDraft** can be immutable records, while the pipeline describes how data flows through the service.

Thus, OOP and reactive complement each other: OOP organizes structure and ownership of responsibilities; reactive describes how values are emitted and propagated between components over time. Avoid hiding too much mutable state inside callbacks, as doing so makes it difficult to determine when and where data is updated.

### 4. Reactive and event-driven programming

In event-driven programming, a program performs work in reaction to an event. For example, upon receiving a **PaymentReceived** event, the system may confirm an order, generate an invoice, or send a notification. Event emitters and handlers are typically decoupled, so the emitting component does not need to know details of every consumer.

Reactive Streams uses the Publisher–Subscriber model to transmit sequences of asynchronous signals. This protocol adds important rules for stream consumption:

1. The Subscriber subscribes to the Publisher.
2. The Publisher sends a Subscription to the Subscriber.
3. The Subscriber requests the number of elements it wants to receive using **request(n)**.
4. The Publisher sends elements via **onNext** according to the requested demand.
5. The stream ends with **onComplete** or **onError**; the Subscriber may also cancel the subscription via **cancel**.

An event-driven system using plain callbacks may invoke a handler whenever an event arrives, yet those callbacks typically lack a standard demand protocol for the receiver to control data volume. Reactive Streams defines a signal-delivery and backpressure contract, allowing subscribers to regulate consumption rates when publishers support the protocol.

Not every event needs to be stored or replayed, and not every publisher has the same lifecycle. A cold publisher typically starts producing data per subscription; a hot publisher can emit independently of subscribers, and a late subscriber may miss previously emitted events. When integrating message brokers, WebSockets, or shared event streams, clearly define the source's retention, replay, sharing, and acknowledgment policies.

### 5. Combining all four approaches in a business flow

Suppose a system receives payment events and sends invoice drafts to another service. Responsibilities can be divided as follows:

- The event source emits **PaymentReceived** objects.
- An object-oriented service holds dependencies and payment filtering rules.
- Functional-style functions transform events into **InvoiceDraft**.
- A reactive pipeline propagates results over time and composes the publisher of the invoice-sending operation.
- An integrator performs the side effect of sending data to an external system.

An interface for the integrator can return **Mono<Void>** to represent an asynchronous send operation:

~~~java
import reactor.core.publisher.Mono;

interface InvoiceGateway {
    Mono<Void> send(InvoiceDraft draft);
}
~~~

At the composition root, suppose **invoiceService**, **invoiceGateway**, and **logger** have been initialized via the application's dependency injection mechanism. The orchestration part can combine the draft stream with the send operation:

~~~java
import reactor.core.Disposable;

Disposable subscription =
    invoiceService.invoiceDrafts()
        .concatMap(invoiceGateway::send)
        .subscribe(
            ignored -> {},
            error -> logger.error("Failed to process invoice stream", error)
        );
~~~

**concatMap** subscribes to and processes each draft in order, waiting for the current invoice-sending publisher to complete before processing the next one. Because **Mono<Void>** emits no data value, the element callback in this example is not invoked; the error callback still receives errors from the pipeline. For long-running sources, the application must manage the **Disposable** according to component lifecycle so it can cancel the subscription when shutting down the service.

This example demonstrates all four approaches participating in a single workflow. Events determine when work begins; objects hold business responsibilities and dependencies; functional transformations produce new data; reactive publishers and operators coordinate asynchronous processing.

### 6. Distinctions to keep in mind during design

These concepts can be combined, yet should not be equated with one another:

| Concept | What it does not automatically guarantee |
| --- | --- |
| Functional programming | Does not automatically provide asynchronous data transport or subscription management |
| Object-oriented programming | Does not automatically emit signals when state fields change |
| Event-driven programming | Does not necessarily provide unified backpressure, demand, or cancellation protocols |
| Reactive | Does not automatically make every operation non-blocking, guarantee parallel execution, or turn every source into an event stream |

Reactive is also not synonymous with asynchronous in all cases. A publisher can emit signals synchronously on the current calling thread. In Reactor, schedulers and operators such as **subscribeOn** or **publishOn** determine where part of a pipeline executes. If a blocking API is called inside a **map** function, the pipeline can still block; isolate that operation or use an appropriate asynchronous API.

Backpressure only takes effect when the source and intermediate components adhere to the protocol or provide suitable adaptation mechanisms. If an external source cannot slow down its emission rate, the system must define policies for buffering, dropping, keeping the latest value, or signaling errors according to business requirements. For financial events or order state transitions, dropping events can corrupt data; for continuous telemetry readings, keeping only the latest sample can sometimes be reasonable.

### 7. Choosing and coordinating them in Java applications

When designing a processing flow, start from responsibilities and business requirements:

- Use interfaces and classes to encapsulate data sources, business rules, and integration gateways.
- Use records or immutable objects to pass data clearly between steps.
- Write filtering and transformations as pure functions whenever possible.
- Represent changes over time with Publishers, then combine them using appropriate operators.
- Define demand, backpressure policies, error handling, and subscription lifecycles.
- Place operations with side effects at integration boundaries, where retries, timeouts, and idempotency can be controlled.

When testing, pure functions can be tested with standard unit tests; object rules can be tested by invoking their behavior; and **StepVerifier** can be used to verify element order, errors, and completion signals of publishers. Separating responsibilities this way gives each part a test strategy suited to its role.

In real-world Java systems, a reactive service is rarely a single isolated programming style. It combines object-oriented modeling to structure the application, functional thinking to process data, an event model to react to changes, and Reactive Streams to transport asynchronous data in a controlled manner. Understanding these relationships helps choose the right tool for each part and build pipelines that are readable, testable, and operable.
