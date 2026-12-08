# Event Loops and the Message-Driven Processing Model

In a reactive application, data often arrives from many sources at unpredictable times: sockets receive data, timers emit signals, users send requests, or another service generates events. If every operation had to wait for the previous one to complete, the application could easily waste resources and respond slowly as load grows.

Two common ways to structure asynchronous processing are the **event loop** and the **message-driven processing model**. An event loop determines how an execution thread accepts and dispatches work. A message-driven model determines how components send, receive, and process work through messages. They can be used together: an event loop can dispatch messages to handlers, while a consumer processing messages can run on a worker thread.

In the Java ecosystem, these concepts appear in Java NIO, Netty, Vert.x, Spring WebFlux, and systems built around message brokers. Understanding their roles properly helps structure reactive pipelines, avoid blocking I/O threads, and control pending work.

## 1. Why Structure Asynchronous Processing?

Suppose a server is handling thousands of connections. A request might wait on network data, call another service, or write results to a data store. I/O wait time is usually much longer than the CPU time needed for a simple calculation.

Holding a dedicated thread for every connection and letting that thread wait on I/O can drive thread counts high. Every thread consumes stack memory and adds OS scheduling overhead. Another approach is to register non-blocking I/O operations and continue processing when the operating system notifies that an operation is ready or completed.

The event loop model builds on this approach. Instead of leaving threads sitting idle waiting on individual connections, one or a group of event loops monitors many event sources and invokes handlers when work is ready. The message-driven model adds a way to decouple senders from receivers: senders place messages onto a channel, and receivers take messages and process them according to their own capacity.

The two models address different parts of the problem:

- An event loop organizes the execution of callbacks or tasks on one or more threads.
- A message-driven model organizes the exchange of work and data between components.
- Reactive Streams specifies the signal-passing contract between Publisher and Subscriber, where Subscription.request(n) lets the receiver express demand.

## 2. How Does an Event Loop Work?

An event loop is a continuous loop that detects ready work, picks work to run, and invokes the corresponding handler. Depending on the framework, sources of work can be socket events, timers, queued callbacks, or tasks submitted from other threads.

A typical cycle may unfold as follows:

1. Register event sources, such as sockets or timers.
2. Wait for or poll I/O events using the platform's non-blocking mechanism.
3. Place ready callbacks or tasks into an execution queue.
4. Dequeue a task and run its handler on the event loop thread.
5. The handler executes quickly, registers the next operation, or offloads suitable work to a worker.
6. Return to monitoring new events.

High-level flow: **Socket / Timer / Task → Ready event → Callback or task queue → Event loop thread → Short, non-blocking handler → Register I/O or submit task → Monitor next event.** If a handler needs a blocking operation, that work is offloaded to an appropriate worker.

### 2.1. Event Loop Threads and Handlers

Within a single event loop, handlers typically execute sequentially on the same thread. While one handler is running, that event loop cannot run the next handler yet. Therefore, handlers must finish quickly and avoid waiting on blocking operations.

This does not mean the entire application has only one thread. A framework may create multiple event loop threads, each managing a subset of connections. An application may also have a worker pool for tasks that need to wait or consume significant CPU. The critical boundary is which thread owns the event loop and what work is permitted to run on that thread.

For example, an HTTP request handler can validate input data, invoke an asynchronous API, and register a callback to handle the result. While waiting on the network response, the event loop continues serving other connections.

### 2.2. Why Must You Never Block the Event Loop?

Suppose a handler calls Thread.sleep, executes a synchronous JDBC query, or reads a large file in a blocking manner. The event loop thread will be held until that operation finishes. During that time, other connections managed by the same event loop may have to wait even though their data is already ready.

Common consequences include across-the-board latency spikes, dropping throughput, and growing task queues. A single prolonged blocking operation can affect many unrelated requests.

Work that should be kept off the event loop includes:

- Calling APIs or databases with synchronous clients.
- Reading/writing files using blocking APIs.
- Waiting on contended locks or waiting on Future.get() / Thread.join().
- Prolonged heavy CPU computations.

For blocking I/O, offload the operation to an appropriate worker. For CPU work, use a pool dedicated to computation. Once finished, the result can be fed back into the pipeline for further processing. Thread switching should be intentional because it also introduces scheduling overhead and cross-thread data transfer.

### 2.3. Event Loops in Java

Java NIO provides Selector so a single thread can monitor the readiness of multiple channels. Frameworks such as Netty build event loops on top of these I/O primitives and organize channel registration, event reception, and task execution.

In Netty, an EventLoopGroup manages multiple EventLoops. A channel is typically bound to one event loop for the lifetime of its registration, so events for that channel are processed in order on its assigned event loop. One event loop can serve many channels.

Vert.x also uses event loops to execute handlers. Spring WebFlux running on Reactor Netty typically uses event loop threads for network I/O. By contrast, traditional Spring MVC applications usually handle requests on servlet threads. Choosing a framework does not automatically make all code asynchronous: a synchronous call can still block whichever thread executes it.

## 3. The Message-Driven Processing Model

In the message-driven model, a sender constructs a message and puts it into a receiving channel. A receiver pulls the message and performs the work. Both sides communicate via the message contract rather than calling each other's internal methods directly.

The core roles include:

- **Producer** creates and sends messages.
- **Channel, queue, or broker** accepts, buffers, routes, and optionally persists messages.
- **Consumer** receives messages and performs work.
- **Handler** contains the logic to process a specific message type.

A channel can be as simple as an in-memory queue inside one process, or an intermediary system like Apache Kafka, RabbitMQ, or another messaging service. An in-memory queue is usually simple and fast, yet does not inherently guarantee messages survive process termination. A broker can provide durable storage, distribution across multiple processes, and acknowledgment mechanisms depending on configuration.

### 3.1. Distinguishing Command, Event, and Message

Message is the general term for data sent through a channel. Two common kinds of messages are:

- **Command** asks a component to perform an action, such as ChargePayment. A command is typically directed to a single handler responsible for fulfilling the request.
- **Event** describes something that has happened, such as OrderPlaced. An event is typically emitted so interested components can react.

Names and payloads should reflect business intent clearly. CreateOrder is usually a command because it requests creating an order. OrderCreated is an event because it records that the order was successfully created.

A practical message may include fields such as:

| Field | Purpose |
|---|---|
| messageId | Uniquely identifies a message |
| type / schemaVersion | Identifies the message type and structure version |
| key | Selects a processing group or ordered partition |
| payload | Business data |
| occurredAt | Timestamp when the event occurred |
| correlationId | Links messages belonging to the same business flow |
| headers | Metadata for routing, tracing, or processing policies |

Not every system needs all of these fields. Define a minimal contract understood by both producer and consumer, and plan for compatibility as message schemas evolve.

### 3.2. In-Memory Queue Example in Java

The example below illustrates a producer sending order events into a bounded queue and a consumer processing them sequentially. This illustrates message-driven flow inside a single process; it is not yet a distributed broker and provides no durable storage.

    import java.math.BigDecimal;
    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.BlockingQueue;

    record OrderPlaced(String orderId, BigDecimal total) {}

    BlockingQueue<OrderPlaced> inbox = new ArrayBlockingQueue<>(1024);

    // Producer: offer does not wait if the queue is already full.
    boolean accepted = inbox.offer(
        new OrderPlaced("order-42", new BigDecimal("125.00"))
    );

    if (!accepted) {
        // Choose an appropriate policy: reject, bounded retry,
        // or persist durably for later processing.
    }

    // Consumer: run this block on a worker thread.
    try {
        while (!Thread.currentThread().isInterrupted()) {
            OrderPlaced event = inbox.take();
            processIdempotently(event);
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }

ArrayBlockingQueue bounds the number of queued messages. offer lets the producer know immediately when the queue cannot accept more items; take waits on the worker thread until a message is available. In a real application, the consumer must handle per-message errors, record outcomes, and have a strategy to retry or move failing messages to quarantine. An unexpected exception should never silently terminate the worker.

### 3.3. Decoupling Producer and Consumer

The producer does not need to know which machine the consumer runs on, how many instances exist, or how long processing takes. Consumers can scale out when message volume rises. An intermediary channel absorbs short traffic bursts and allows both sides to deploy more independently.

This decoupling also introduces design challenges:

- **Duplicate messages:** a consumer may receive a message again if prior processing succeeded before acknowledgment was recorded.
- **Ordering:** multiple consumers or partitions may process in parallel; do not assume all messages have global ordering.
- **Transient failures:** bounded retries with appropriate backoff are needed to avoid creating overload loops.
- **Persistent failures:** messages can be routed to a dead-letter queue for isolated investigation and handling.
- **Data compatibility:** producers and consumers may deploy at different times, requiring schema version management.

Under at-least-once delivery, consumers must be prepared to receive the same message multiple times. A common practice is idempotent processing: redelivering the same messageId does not repeat the business effect. You can record processed message markers alongside business changes in an appropriate transaction. End-to-end consistency across multiple systems does not emerge automatically just from using a broker; transactions, outbox/inbox patterns, or equivalent mechanisms must be designed as required.

## 4. How Do Event Loops and Message-Driven Models Differ?

| Aspect | Event loop | Message-driven |
|---|---|---|
| Focus | Scheduling and executing events/tasks | Exchanging work via messages |
| Unit of work | Callback, handler, or task | Message, command, or event |
| Key components | Event loop thread, I/O poller, task queue | Producer, channel/broker, consumer |
| Common goal | Serving many concurrent I/O operations with fewer waiting threads | Reducing direct coupling and distributing work |
| Scaling approach | Adding event loops or suitable workers | Adding consumers, partitions, or broker capacity |
| Risks to manage | Handlers blocking the loop, growing task queues, resource contention | Duplicate messages, ordering, retries, schemas, queue backlogs |

A system can combine both. For example, Reactor Netty reads socket data on an event loop, then a pipeline offloads some work onto an appropriate scheduler. At another layer, the application publishes OrderPlaced to a broker so billing and inventory services process it independently.

## 5. Connection to Reactive Streams, Publisher, and Subscriber

Reactive Streams defines a demand-controlled asynchronous signaling contract. The four core elements are:

- Publisher<T> emits data.
- Subscriber<T> receives data.
- Subscription connects both sides and lets the subscriber call request(n) or cancel().
- onNext, onError, and onComplete are the signals a publisher sends to a subscriber after establishing the subscription.

After onSubscribe, the subscriber can request the number of items it is ready to receive. The publisher may emit at most the requested number of items for that subscription. This mechanism is called **backpressure**. It lets the pipeline coordinate rates between producer and consumer rather than pushing unbounded data by default.

Event loops, message queues, and Reactive Streams are related but not synonymous:

- An event loop decides which thread executes a callback or task and when.
- A message queue holds messages waiting for a consumer; bounding queue capacity is one way to control backlogged data.
- Backpressure is a demand protocol between publisher and subscriber. It only regulates an external source when an adapter or connector can propagate that demand upstream to the source.

If an event source cannot pause, the application must pick a policy when the subscriber consumes slowly: bounded buffering, dropping items, keeping only the latest item, rejecting, or writing data to external storage. Unbounded buffering can turn a slow consumer into an out-of-memory failure.

### 5.1. Choosing Schedulers in a Reactor Pipeline

In Reactor, publishOn shifts signal processing downstream of that operator to the chosen scheduler. subscribeOn affects where subscription occurs and where source execution starts. They are not alternative names for an event loop; they are ways to control execution within a pipeline.

The example below assumes paymentEvents() emits payment events, legacyRiskClient.check is a synchronous call that may block, and decisionRepository.save returns a Mono performing asynchronous I/O:

    Flux<PaymentEvent> paymentEvents = paymentEvents();

    paymentEvents
        .filter(PaymentEvent::isValid)
        .flatMap(event ->
            Mono.fromCallable(() -> legacyRiskClient.check(event))
                .subscribeOn(Schedulers.boundedElastic())
                .map(risk -> new RiskChecked(event, risk)),
            32, 8
        )
        .publishOn(Schedulers.parallel())
        .map(this::toDecision)
        .flatMap(decisionRepository::save)
        .subscribe(
            saved -> log.info("Saved decision for {}", saved.paymentId()),
            error -> log.error("Payment pipeline failed", error)
        );

In this example:

- Mono.fromCallable wraps the synchronous call into a Mono source.
- subscribeOn(Schedulers.boundedElastic()) moves the potentially blocking call onto a scheduler suited for blocking tasks.
- flatMap caps concurrent risk checks at 32; the parameter 8 sets prefetch per inner publisher.
- publishOn(Schedulers.parallel()) moves subsequent steps onto a scheduler intended for computational work.
- flatMap(decisionRepository::save) integrates asynchronous persistence operations into the pipeline.

If the initial source is invoked from an event loop, the blocking section wrapped in fromCallable will run on boundedElastic instead of holding the event loop waiting for the result. Other steps still need evaluation based on their nature: you should not move a blocking call onto parallel and consider the problem solved. In a real application, manage subscription lifecycles, bound concurrency to system capacity, and define retry/error policies per business case.

## 6. Controlling Load and Errors in Both Models

When work generation outpaces processing speed, work accumulates in task queues, message queues, or pipeline buffers. Without bounds, memory usage and latency can climb continuously.

Several practical principles:

1. Set bounds on queues and buffers; clearly define behavior when bounds are reached.
2. Cap concurrent tasks according to downstream capacity, such as connection pools or target services.
3. Keep handlers on the event loop short; offload blocking tasks to workers.
4. Use timeouts for I/O operations and bounded retries with backoff.
5. Design idempotent consumers if messages may be redelivered.
6. Monitor queue depth, wait time, processing time, retry counts, and dropped message counts.
7. Attach a correlation ID to trace a processing flow across multiple components.

With Reactor, you can choose backpressure operators such as onBackpressureBuffer, onBackpressureDrop, or onBackpressureLatest depending on data semantics. If buffering, set a capacity bound and define what happens when the buffer fills. Dropping data suits some state-update streams where only the latest value matters; it is unsuitable for business events that must be persisted completely.

When consumers handle errors, distinguish transient errors (retryable) from data or business errors (needing quarantine or error responses). Infinite retries can keep a failing message cycling in the system and amplify load. With an event loop, an exception inside a handler must be caught at the proper boundary so it does not corrupt the loop thread's lifecycle. With Reactor, an error is normally a terminal pipeline signal; to continue under a specific policy, place error-handling operators at the right scope.

## 7. Choosing a Model for a Scenario

Use an event loop when the problem primarily involves managing many connections or non-blocking I/O sources and handlers can finish quickly. This fits network servers, gateways, or high-traffic request ingress layers.

Use a message-driven model when components need independence in deployment timing, processing speed, or scalability; when work can be queued and processed later; or when multiple consumers need to react to the same event. This is common for order processing, sending notifications, inventory updates, and cross-service integration.

Combine both when an application needs both efficient I/O handling and work distribution across components. For example: an API receives requests on an event loop, validates data quickly, emits a command to a broker, and consumers execute business logic and emit result events. Each tier requires its own load limits and error contracts.

When designing, answer three questions: where is work waiting, which thread executes the handler, and what mechanism prevents workload from exceeding processing capacity? These three answers clarify how event loops, queues, and backpressure work together across the entire asynchronous flow.
