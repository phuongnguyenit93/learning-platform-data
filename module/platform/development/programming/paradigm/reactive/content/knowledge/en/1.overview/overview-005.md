# Distinguishing Reactive Programming, Reactive Systems, and Reactive Streams

These three terms often appear alongside each other in the Java ecosystem because they all address responsiveness to data and events. However, they describe three problems at three different levels:

- **Reactive programming** is a way of organizing code to describe and compose data or event streams, typically in a declarative and asynchronous manner.
- **Reactive systems** is a way of designing an entire system so that the system responds quickly, is fault-tolerant, and scales when load changes.
- **Reactive Streams** is a communication specification between a stream data producer and consumer, with a demand regulation mechanism (backpressure).

Understanding this boundary correctly helps choose the right tool and avoid concluding that simply using `Mono` or `Flux` makes an application a reactive system.

## 1. Reactive Programming: How to Write and Compose Data Streams

Reactive programming is a programming paradigm in which a program reacts to changes in data or to events arriving over time. Instead of only writing a sequential chain of instructions to fetch data, process it, and return a result, we describe how data flows through transformation steps and how to handle new values, errors, or completion.

For example, a temperature monitoring application may receive continuous measurements. A reactive pipeline can filter valid values, convert units, and emit alerts when the temperature exceeds a threshold. When a new measurement arrives, the pipeline continues processing without needing to rewrite the entire chain of operations.

In Java, a pipeline with Project Reactor can be written as follows:

```java
Flux<Integer> temperatures = Flux.just(24, 27, 31, 29, 35);

Flux<String> alerts = temperatures
    .filter(value -> value >= 30)
    .map(value -> "Alert: " + value + "°C");
```

The code snippet describes the filtering and transformation steps for the data. It does not by itself create a thread running in parallel: `Flux.just` emits values synchronously when subscribed to. Asynchrony and which thread it runs on depend on the data source, scheduler, and operators used.

Reactive programming typically has the following characteristics:

- **Declarative pipeline:** describes how data should be filtered, transformed, or combined.
- **Event-driven or incoming-data processing:** the pipeline can continue receiving and processing multiple values over time.
- **Composition of processing steps:** operators help chain filtering, mapping, combining, error handling, and asynchronous operations.
- **Stream lifecycle management:** a stream can emit values, complete normally, or terminate with an error; the consumer can also cancel the subscription.

Reactive programming is a choice at the source-code and component level. A program can use the reactive style in a few parts while the overall architecture still does not have the characteristics of a reactive system.

## 2. Reactive Systems: Characteristics of the Overall Architecture

A reactive system is a system designed to maintain responsiveness when facing high load, failures, or changes in scale. This concept is commonly explained through the four traits in the Reactive Manifesto:

| Trait | Meaning | Example |
|---|---|---|
| **Responsive** | Responds within a predictable time and detects problems clearly. | An API returns a result or an error message within a defined deadline. |
| **Resilient** | Continues providing service when a component encounters a failure. | A failing instance is isolated; requests are routed to remaining healthy instances. |
| **Elastic** | Adjusts resources according to load variations to maintain responsiveness. | Increases the number of workers when event volume rises and decreases them when load drops. |
| **Message-driven** | Components communicate via asynchronous messages, with boundaries and loose coupling. | The order service sends an `OrderCreated` event for the inventory service to process independently. |

The four traits are interrelated. Communicating via asynchronous messages prevents components from having to wait for each other directly and supports fault isolation. When components are decoupled and can process independently, the system can distribute load more easily. These mechanisms contribute to maintaining responsiveness.

A system does not become a reactive system merely by using a message broker, WebFlux, or a reactive library. The architecture also needs appropriate strategies for error handling, component isolation, resource limiting, system observability, and scaling. Conversely, a system can achieve reactive traits using many different technologies; Reactive Streams is not a mandatory requirement for every reactive system.

## 3. Reactive Streams: The Contract for Streaming Data Exchange

Reactive Streams is a specification for asynchronous stream processing with non-blocking backpressure. The goal of the specification is to help the data producer and data consumer coordinate demand, avoiding the producer continuously pushing data faster than the consumer can process.

In the Reactive Streams specification for Java, the four core components are:

| Component | Role |
|---|---|
| `Publisher<T>` | Emits elements of type `T` to a subscriber. |
| `Subscriber<T>` | Receives elements, errors, and completion signals. |
| `Subscription` | Represents the subscription relationship; allows requesting a number of elements and canceling the subscription. |
| `Processor<T, R>` | Acts as both a subscriber receiving `T` and a publisher emitting `R`. |

The basic lifecycle of a subscription proceeds as follows:

1. The Subscriber subscribes to the Publisher.
2. The Publisher calls `onSubscribe(subscription)` to provide the Subscription.
3. The Subscriber calls `request(n)` to signal that it can receive `n` more elements; this demand is added to the unfulfilled demand.
4. The Publisher emits elements using `onNext(value)` according to the received demand.
5. The stream ends with exactly one terminal signal: `onComplete()` or `onError(error)`. The Subscriber can also call `cancel()` to cancel receiving more data.

Simplified diagram:

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(S)
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    S->>P: request(1)
    P->>S: onNext(C)
    P->>S: onComplete()
```

In the example, the subscriber requests two elements first, then requests one more element. The publisher relies on that demand to regulate the amount of data emitted. This is **backpressure**: the consumer proactively signals the amount of data it is ready to process.

Backpressure is not synonymous with rate limiting. Backpressure is a demand coordination signal between a subscriber and a publisher within a stream. Rate limiting typically limits the rate or number of requests over a time window at a system boundary. Depending on the pipeline, when demand cannot keep up with the source, a component may buffer, drop elements, emit an error, or apply another policy. Therefore, having backpressure does not mean memory cannot grow or data can never be lost; it is necessary to understand the specific policy of each operator and data source.

Reactive Streams defines the contract and signaling protocol. The specification does not prescribe the full set of data transformation operators, how threads are chosen, or the application deployment architecture.

## 4. How Does Reactive Streams Relate to Mono, Flux, and Project Reactor?

Project Reactor is a reactive library for Java that provides data types and operators for building pipelines. The two most commonly used types are:

- **`Mono<T>`:** represents an asynchronous result that can have zero or one element.
- **`Flux<T>`:** represents an asynchronous stream that can have zero, one, or many elements.

Both `Mono` and `Flux` implement the Reactive Streams Publisher contract through Reactor's foundational types. Therefore, they can participate in Reactive Streams subscription, data request, cancellation, and termination signaling mechanisms, while also providing many convenient operators.

Example of the two result types:

```java
Mono<User> user = userRepository.findById(userId);

Flux<Order> orders = orderRepository.findByUserId(userId);
```

The query to find a user fits `Mono`, because the result has at most one user. The query to find orders fits `Flux`, because the result may consist of multiple orders. Whether the query is truly asynchronous and non-blocking also depends on how the repository and driver are implemented.

When combining operators, we can describe a processing chain:

```java
Mono<Receipt> receipt =
    orderRepository.findById(orderId)
        .switchIfEmpty(Mono.error(new OrderNotFoundException()))
        .flatMap(paymentService::charge)
        .map(payment -> Receipt.from(payment))
        .onErrorMap(error -> new CheckoutException(error));
```

The pipeline above demonstrates how to combine results, transition to the next asynchronous operation, and map errors. In real-world applications, it is necessary to choose error handling approaches appropriate to each error type and business rule. Operators such as `publishOn` and `subscribeOn` also allow controlling the scheduler at appropriate execution boundaries.

## 5. Comparing the Three Concepts

| Criterion | Reactive Programming | Reactive Systems | Reactive Streams |
|---|---|---|---|
| Level | Source code and components | Entire system, architecture | Stream communication contract |
| Main question | How to organize data and event processing? | How does the system stay responsive, resilient, and elastic? | How do Publisher and Subscriber coordinate emitting and receiving data? |
| Focus | Pipelines, events, operators, asynchronous results | Responsiveness, resilience, elasticity, message-driven | Subscription, demand, backpressure, terminal signals |
| Example | Composing `Mono` and `Flux` to process orders | The order service continues operating when an inventory instance fails | Subscriber requests 10 elements with `request(10)` |
| Must they be used together? | Does not require using Reactive Streams | Does not require using Reactive Streams or a specific library | Can be used by a reactive library as a contract |

The relationship can be remembered as follows:

- Reactive programming provides a way to build processing logic at the component level.
- Reactive Streams standardizes how components exchange data streams and regulate demand when a library implements this specification.
- A reactive system is an architectural goal at the whole-system level; appropriate components and protocols can help achieve that goal.

## 6. End-to-End Example: Order Processing

Suppose an e-commerce system receives an order placement request. There are three corresponding perspectives:

**From the reactive programming perspective:** the order service composes the operations of finding the order, checking inventory, and charging payment into a pipeline. Each operation can return a `Mono`; lists of items or events can be represented by a `Flux`. Operators combine results, handle missing-data cases, and transform errors into business errors.

**From the Reactive Streams perspective:** when a pipeline consumes a stream of order events, the subscriber can request a number of elements matching its processing capacity. If the event emission rate exceeds the consumption rate, backpressure helps propagate demand back toward the publisher according to the stream contract.

**From the reactive system perspective:** the order, inventory, and payment services communicate via messages. If the inventory service is temporarily unavailable, the system can store messages, retry according to a policy, isolate the failure, and continue serving other functions. When order traffic increases, the system can add workers to handle the load. These mechanisms need to be designed at the architectural and operational levels.

The three perspectives complement each other but do not replace one another. A Reactor pipeline may process data well within a service; that does not prove the entire order workflow is fault-tolerant or elastic.

## 7. Common Misconceptions

- **"Using Flux means the system is already reactive."** `Flux` is a data type and API in Project Reactor. It helps build reactive components, but does not by itself create fault tolerance, elasticity, or message-driven communication for the entire system.
- **"Reactive programming always runs multi-threaded."** A pipeline can run synchronously. It is necessary to understand the data source and how schedulers are configured; one should not infer the thread model solely from the names `Mono` or `Flux`.
- **"Asynchronous is synonymous with backpressure."** An asynchronous API may not provide a demand regulation mechanism according to Reactive Streams. Backpressure requires a demand coordination protocol between the publisher and subscriber.
- **"Reactive Streams is a library."** It is a specification of interfaces and signaling rules. Project Reactor is one of the libraries that implement that contract.
- **"A reactive system must use Project Reactor."** The traits of a reactive system are architectural goals and can be implemented using many technologies, including other messaging systems and distributed platforms.

## 8. How to Identify Which Concept Is Being Discussed

When reading documentation or designing a Java application, look at the problem being solved:

- If discussing how to combine data, events, operators, `Mono`, or `Flux`, that is the **reactive programming** perspective.
- If discussing response time, fault isolation, recovery, scaling, and inter-service communication, that is the **reactive systems** perspective.
- If discussing `Publisher`, `Subscriber`, `Subscription`, `request(n)`, `cancel()`, or backpressure, that is the **Reactive Streams** perspective.

Mastering these three levels is the foundation for continuing to learn how to use Mono and Flux, compose operators, control schedulers, handle errors, and test pipelines in the Java ecosystem.
