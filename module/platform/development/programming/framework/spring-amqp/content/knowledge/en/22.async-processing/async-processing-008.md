# Distinguishing a `Mono`-Returning Listener from a Fully Non-Blocking RabbitMQ Client

## 1. The Problem: One Word "Async" Has Multiple Meanings

When building asynchronous processing systems with **Spring AMQP** and RabbitMQ, developers might write:

```java
@RabbitListener(queues = "orders.async")
public Mono<Void> handle(String orderId) {
    return reservationService.reserve(orderId);
}
```

Because the method returns Project Reactor's `Mono`, it is tempting to conclude that **the entire RabbitMQ connection and application have switched to a non-blocking model**. That conclusion is **incorrect**. `Mono` describes how **the listener's processing result** is represented; it does not automatically change the API, thread model, or I/O mechanics of the underlying RabbitMQ client.

Lesson objectives:

- Distinguish **asynchronous broker delivery**, **asynchronous listener completion**, and **clients with reactive/non-blocking APIs**.
- Understand how Spring AMQP handles `Mono<T>`/`Mono<Void>` returned from `@RabbitListener`, especially **ack/nack, requeue, and replies**.
- Spot hidden blocking calls inside a Reactor chain and know how to coordinate `WebClient` or services with reactive APIs.
- Compare using `RabbitTemplate`/listener containers against **Reactor RabbitMQ** (`Sender`/`Receiver`) when you want reactivity down to the broker-interaction layer.
- Tune prefetch, concurrency, retries, and monitoring to ensure system reliability.

Example scope: a service receives reservation requests from queue `orders.async`, calls an HTTP reservation service, and decides ack/nack after processing. This is a practical pattern in the **SPRING_AMQP** module; DLX, retries, and request/reply are referenced as needed to understand the message lifecycle.

## 2. Three Layers to Distinguish

| Layer | Question | Typical Spring AMQP | What `Mono` changes |
| --- | --- | --- | --- |
| **Broker → consumer** | How does the message reach the app? | RabbitMQ pushes deliveries to consumers; listener containers coordinate callbacks/threads. | **Does not** change the protocol or message-receiving mechanism. |
| **Listener processing** | When is a message considered processed? | `@RabbitListener` returns `void` or a synchronous result; container handles ack per configuration. | Framework can wait for a **terminal signal** from `Mono` to ack/nack and send replies. |
| **RabbitMQ interaction API** | Which API expresses publish/consume/ack? | `RabbitTemplate`, `AsyncRabbitTemplate`, listener containers built on the RabbitMQ Java client. | **Does not** turn `RabbitTemplate` into a reactive client; getting Flux/Mono directly at the broker layer requires choosing a suitable API. |

A system can be asynchronous in the sense that **producer and consumer are decoupled via a queue**, while still having blocking code in the producer or consumer. Conversely, a `Mono`-returning listener can execute business I/O with non-blocking `WebClient`, while message reception remains managed by the Spring AMQP listener container.

### Message Path Diagram

```mermaid
flowchart TD
    P["Producer: RabbitTemplate"] -->|"Send message"| B["RabbitMQ broker<br/>orders.async"]
    B -->|"AMQP delivery"| C["Spring AMQP listener container"]
    C --> L["@RabbitListener returns Mono"]
    L -->|"Register async result handling"| M["Reactive HTTP / DB operation"]
    M -->|"onComplete"| A["Container acks message"]
    M -->|"onError"| N["Container nacks/rejects<br/>per policy"]
    A --> B
    N --> B
    C -.-> T["RabbitMQ layer is still<br/>Spring AMQP / Java client"]
```

What genuinely changes is **when the message completes** and **the ability not to hold the listener thread while awaiting downstream work**. You cannot infer from `Mono` in the method signature alone that every network operation in the application is non-blocking.

## 3. How Does Spring AMQP Handle a `Mono`-Returning Listener?

Spring AMQP supports asynchronous return types such as `CompletableFuture<?>` and `Mono<?>` in `@RabbitListener`. Typical lifecycle:

1. RabbitMQ delivers a message to the listener container (such as `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`).
2. The container invokes the `@RabbitListener` method and receives a `Mono` representing work that may not have finished yet.
3. The framework tracks the asynchronous result. **The message is not acked immediately just because the method returned a `Mono`**.
4. When `Mono` **completes successfully** (including `Mono<Void>` completing empty), Spring AMQP acks the message; if there is a result value and an applicable request/reply contract, the framework can send a reply.
5. When `Mono` **terminates with an error**, the framework nacks/rejects according to the exception, container settings, and error handler. The message may requeue or enter a dead-letter flow when the broker is configured.

With **async returns**, acknowledgement must be handled under `AcknowledgeMode.MANUAL` semantics to avoid early ack on the consumer thread. Starting from Spring AMQP **2.2.21, 2.3.13, and 2.4.1**, the framework can auto-detect async returns and switch to MANUAL. To express intent clearly and simplify verification, the example below sets `ackMode = "MANUAL"` right on the annotation.

**Note:** `MANUAL` here **does not mean you must manually call** `Channel.basicAck(...)` inside the `Mono`-returning method. With the standard async return mechanism, **Spring AMQP coordinates ack/nack based on the asynchronous outcome**. Only call ack/nack manually if you are implementing a custom manual acknowledgement strategy and understand how to avoid double acks.

### Comparing Three States

| Listener reactive signal | Typical action | Effect |
| --- | --- | --- |
| `onComplete` with `Mono<Void>` | Ack when work finishes. | Broker can remove the message from the unacked list. |
| `onNext` then `onComplete` with `Mono<Result>` | Finish processing, send reply if a matching reply target exists, and ack on the async path. | Useful for request/reply; return values **are not sent back to the producer automatically** without reply setup. |
| `onError` | Nack/reject per policy. | May requeue, dead-letter, or discard depending on configuration. |
| `Mono.never()` | No terminal signal. | Message may remain **unacked**; this is a bug requiring monitoring/timeouts. |

By default, a listener container's `defaultRequeueRejected` is typically `true`. For unrecoverable errors, you can emit `AmqpRejectAndDontRequeueException`; when the async result terminates with this error, the message will not requeue. If the queue has a valid DLX, the broker can route the message to the DLQ.

## 4. Complete Example of a Listener Returning `Mono<Void>`

Suppose a Spring Boot application connects to RabbitMQ and an HTTP service handles reservation requests at `http://localhost:8081`. Required dependencies:

```xml
<!-- Versions managed by Spring Boot dependency management. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

`spring-boot-starter-amqp` provides Spring AMQP, RabbitMQ connections/listeners, and `RabbitTemplate`. `spring-boot-starter-webflux` provides `WebClient`/Reactor; the application **does not have to switch its entire HTTP server to WebFlux** just to use `WebClient`.

### 4.1. Declaring the Queue

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {

    @Bean
    public Queue ordersAsync() {
        return QueueBuilder.durable("orders.async").build();
    }
}
```

The queue is declared when a `RabbitAdmin` / auto-declaration mechanism is active; with the Spring Boot AMQP starter, this is standard setup. The example uses RabbitMQ's **default exchange**, whose routing key is the queue name `orders.async`, so no extra exchange/binding needs to be created manually.

### 4.2. Reactive HTTP Client

```java
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReservationClient {
    private final WebClient webClient;

    public ReservationClient(WebClient.Builder builder) {
        this.webClient = builder
                .baseUrl("http://localhost:8081")
                .build();
    }

    public Mono<Void> reserve(String orderId) {
        return webClient.post()
                .uri("/reservations/{orderId}", orderId)
                .retrieve()
                .bodyToMono(Void.class);
    }
}
```

`WebClient` has a reactive API. Before subscription, most of the I/O work in this chain **has not yet executed**. HTTP 4xx/5xx responses emit errors from `retrieve()` under default handling; real systems should classify business errors more specifically.

### 4.3. Listener Completes Only When the HTTP Call Completes

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

@Component
public class OrderListener {
    private final ReservationClient reservationClient;

    public OrderListener(ReservationClient reservationClient) {
        this.reservationClient = reservationClient;
    }

    @RabbitListener(queues = "orders.async", ackMode = "MANUAL")
    public Mono<Void> handle(String orderId) {
        // Create the task in deferred style so synchronous errors during
        // publisher creation (if any) are converted into an error signal.
        return Mono.defer(() -> reservationClient.reserve(orderId))
                .onErrorMap(
                        WebClientResponseException.BadRequest.class,
                        ex -> new AmqpRejectAndDontRequeueException(
                                "Invalid reservation data: " + orderId, ex)
                );
    }
}
```

Behavior:

- **HTTP 2xx**: the publisher completes; the listener container acks the message.
- **HTTP 400**: maps the error to `AmqpRejectAndDontRequeueException`; the broker will not requeue. If a DLX/binding exists, the message can move to the DLQ.
- **HTTP 5xx, timeout, or network loss**: remaining errors follow container policy; under default requeue, the message may be redelivered repeatedly. Production needs **bounded retries** before routing to a DLQ.

Do not call `subscribe()` inside `handle`, and do not return `Mono.empty()` before the real work finishes:

```java
// WRONG: fire-and-forget; framework may ack early.
@RabbitListener(queues = "orders.async", ackMode = "MANUAL")
public Mono<Void> incorrect(String orderId) {
    reservationClient.reserve(orderId).subscribe();
    return Mono.empty();
}
```

The `incorrect` snippet only illustrates the design mistake; **do not register it concurrently** with `handle` in a live example. Calling `subscribe()` yourself decouples the work from the listener outcome: errors can happen **after the message is already acked**, breaking the guarantee of acking only after successful processing.

### 4.4. The Producer Can Still Use `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Injected into a service/command runner to send an order.
rabbitTemplate.convertAndSend("", "orders.async", "ORDER-1001");
```

With the default exchange `""`, routing key `orders.async` delivers the message to the queue of the same name. **Even though the consumer returns `Mono`, the producer API here is still `RabbitTemplate.convertAndSend(...)`**. It does not automatically become a `Mono<Void>` or a reactive producer mechanism; if you need delivery/routing guarantees from the broker, additionally configure **publisher confirms/returns** accordingly.

## 5. Why Returning `Mono` Does Not Guarantee Non-Blocking Execution

`Mono` is a Publisher type describing emitting at most one value and then completing or erroring. The return type itself **does not verify that the code inside uses non-blocking I/O**.

### 5.1. Hidden Blocking Patterns

```java
public Mono<String> bad(String orderId) {
    // findByIdBlocking runs IMMEDIATELY on method call, before returning Mono.
    String data = jdbcRepository.findByIdBlocking(orderId);
    return Mono.just(data);
}
```

`Mono.just(...)` does not make the preceding JDBC call asynchronous. Similarly, the snippet below still **blocks** the thread calling the listener:

```java
public Mono<Void> alsoBad(String orderId) {
    reservationClient.reserve(orderId).block(); // waits synchronously
    return Mono.empty();
}
```

This unnecessarily holds the listener thread, reducing throughput and raising congestion risk when many messages arrive concurrently.

### 5.2. Adapting Legacy Blocking Libraries

When you cannot yet replace JDBC or a blocking library, you can offload that segment to a dedicated bounded scheduler:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<Void> reserveWithLegacyClient(String orderId) {
    return Mono.fromRunnable(() -> legacyService.reserveBlocking(orderId))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
```

Now the listener callback can return `Mono` earlier, and the blocking call runs on another pool. **The I/O inside `reserveBlocking` is still blocking**; only the execution thread moved. You must bound in-flight tasks, timeouts, and pool resources. Do not use `Schedulers.parallel()` for long blocking I/O.

### 5.3. Differences Among Publish/Reply Models

| API | Invocation interface | Does it make the entire RabbitMQ client reactive? |
| --- | --- | --- |
| `RabbitTemplate.convertAndSend(...)` | Regular Java method; does not return `Mono`. | No. |
| `RabbitTemplate.convertSendAndReceive(...)` | Synchronous request/reply; calling thread waits for result or timeout. | No. |
| `AsyncRabbitTemplate` | Returns a future for async request/reply. | Does not convert listener containers/clients to Reactive Streams. |
| `Reactor RabbitMQ Sender/Receiver` | Publish/consume with `Mono`/`Flux` at the broker integration layer. | Provides reactive APIs and backpressure coordination; still built over the RabbitMQ Java client at the lower layer. |

**Do not conflate "returns future/Mono" with "all I/O operations are non-blocking"**: these are two distinct engineering criteria.

## 6. When You Need a Reactive API Right at the RabbitMQ Layer

**Reactor RabbitMQ** is an alternative separate from Spring AMQP, providing `Sender` and `Receiver` built on Project Reactor. Basic model:

```mermaid
flowchart LR
    A["Source Flux / Mono"] --> S["Reactor RabbitMQ Sender"]
    S --> Q[("RabbitMQ")]
    Q --> R["Reactor RabbitMQ Receiver<br/>Flux<Delivery>"]
    R --> W["Reactive business pipeline"]
    W --> K["Controlled ack / nack"]
```

Example reading messages as a `Flux` (requires `io.projectreactor.rabbitmq:reactor-rabbitmq`, an existing broker/queue, and the application's `processReactive(String)` method):

```java
import java.nio.charset.StandardCharsets;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.rabbitmq.RabbitFlux;
import reactor.rabbitmq.Receiver;

Receiver receiver = RabbitFlux.createReceiver();

Disposable subscription = receiver.consumeManualAck("orders.async")
        .flatMap(delivery -> {
            String orderId = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);

            return processReactive(orderId)
                    // Ack only after business work completes successfully.
                    .then(Mono.fromRunnable(delivery::ack))
                    // Illustrates nack without requeue on processing error.
                    .onErrorResume(error ->
                            Mono.fromRunnable(() -> delivery.nack(false)));
        }, 8) // Limits to at most 8 concurrent inner tasks.
        .subscribe();

// On application shutdown: subscription.dispose(); receiver.close();
```

This snippet shows **you manage ack/nack yourself** using `AcknowledgableDelivery`; `nack(false)` can trigger a DLX if the queue is configured. In a real application, classify transient vs. unrecoverable errors, log/alert on failures, close `Receiver` with the lifecycle, and handle ack/nack or broker-connection failures.

On the sending side, `Sender` consumes a stream of `OutboundMessage`:

```java
import java.nio.charset.StandardCharsets;
import reactor.core.publisher.Mono;
import reactor.rabbitmq.OutboundMessage;
import reactor.rabbitmq.RabbitFlux;
import reactor.rabbitmq.Sender;

Sender sender = RabbitFlux.createSender();

Mono<Void> publishing = sender.send(Mono.just(
        new OutboundMessage(
                "", "orders.async",
                "ORDER-1002".getBytes(StandardCharsets.UTF_8))
));

// Integrate publishing into the reactive lifecycle to actually subscribe;
// remember to close sender on application shutdown.
```

`send(...)` returns a Publisher and starts only when subscribed. **Completing the send stream does not guarantee the broker confirmed storing/routing the message**; for stronger guarantees, use publisher-confirm APIs such as `sendWithPublishConfirms(...)` and inspect the results.

Reactor RabbitMQ fits when you intentionally design reactive pipelines on **both send and receive sides** and downstream dependencies are also non-blocking. It is not required in order to use `Mono` in a Spring AMQP listener; the choice depends on architecture, operational skills, and library support.

## 7. Backpressure, Prefetch, and Concurrency: Three Distinct Concepts

Having `@RabbitListener` return `Mono` reduces the need to hold threads while waiting on downstream work, yet **it does not turn processing latency into infinite capacity**.

- **Prefetch** (`basic.qos`): RabbitMQ limits how many delivered-but-**unacked** messages a consumer may hold. With an active `Mono`-returning listener, the message occupies an unacked slot until completion.
- **Listener container concurrency**: number of simultaneously active consumers. Increasing consumers can boost throughput, while also increasing HTTP/DB load and concurrent in-flight messages.
- **Reactive backpressure**: demand throttling inside `Flux`/`Mono`. `Flux.request(n)` does not automatically replace RabbitMQ broker prefetch limits; you must understand the receiving library's bridge, buffers, and ack behavior.

Example Spring Boot configuration for `SimpleRabbitListenerContainer`:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 16
        concurrency: 2
        max-concurrency: 4
```

These values are **examples for load testing**, not universal recommendations. Prefetch 16 with 2 consumers allows roughly 32 simultaneously unacked messages at 2 consumers; scaling to 4 consumers increases that ceiling. Balance downstream latency, memory, connection counts, timeouts, and ordering requirements.

With Reactor RabbitMQ, the receive API exposes `ConsumeOptions.qos` to tune prefetch; operators such as `flatMap(..., concurrency)` bound concurrent business tasks. Real load control requires coordinating **prefetch + concurrency + downstream capacity + acks**.

## 8. Ensuring Reliability When Listeners Process Asynchronously

RabbitMQ can redeliver a message if the consumer/connection drops before the broker receives the ack. Therefore, even with `Mono`, you must still design for **at-least-once processing**:

1. **Ack after success**: return the `Mono` representing the complete unit of work. If business logic involves DB writes and HTTP calls, complete only after all required steps finish.
2. **Idempotency**: use message IDs/business keys to avoid creating duplicate orders, duplicate payments, etc., upon redelivery.
3. **Classified retries**: transient infrastructure errors can use bounded retries; invalid-data errors should be rejected without requeue and routed to a DLQ if a DLX is configured.
4. **Timeouts**: avoid `Mono.never()` or hanging HTTP calls, as messages remain unacked and exhaust prefetch.
5. **Observability**: track `messages_unacknowledged`, ready messages, consumer count, ack/nack rate, processing latency, retry count, and DLQ depth.
6. **Reply results**: for `Mono<T>` listeners in request/reply flows, verify reply-to, correlation ID, and caller timeouts; **a successful reply** is not proof that a transaction spanning HTTP/DB/RabbitMQ was atomic.

A reactive snippet with retry/timeout can be written in the business layer like this:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Void> processing = reservationClient.reserve(orderId)
        .timeout(Duration.ofSeconds(3))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(this::isTransientError));
```

`isTransientError` is application logic to implement so only genuinely transient failures are retried; **never unconditionally retry** every error, especially 4xx data errors. If a step with side effects succeeded and a later step fails, retrying can repeat the side effect—requiring idempotency, a transactional outbox, or an appropriate consistency strategy.

## 9. Common Misconceptions and Remedies

| Claim or symptom | Explanation and how to handle |
| --- | --- |
| "If the method returns `Mono`, `RabbitTemplate` is non-blocking too." | False. `RabbitTemplate` keeps its traditional API; evaluate each publish/request-reply operation individually. |
| "Once the listener returns a `Mono` object, the message is done." | False. With async returns, the **terminal signal** determines ack/nack completion. |
| "`Mono.just(blockingCall())` moved I/O to the background." | False. `blockingCall()` executes before `Mono` is created. Switch to a reactive API or offload with `fromCallable`/`fromRunnable` and an appropriate scheduler. |
| "Calling `subscribe()` manually and returning `Mono.empty()` is safe fire-and-forget." | False. The framework may ack before the real task completes; **return the chain**. |
| "`ackMode=MANUAL` means always calling `basicAck` manually in a `Mono` listener." | Incorrect for Spring AMQP's standard async return support; the framework uses the result to ack/nack. |
| "Raising prefetch always increases throughput." | Not guaranteed. High prefetch inflates unacked/in-flight counts and can overload downstream services. |
| "Errors in `Mono` automatically go to the DLQ." | Not guaranteed. Default behavior may requeue; DLQs require a DLX, valid routing, and an appropriate reject policy. |
| "Reactor RabbitMQ makes every library inside non-blocking." | False. If the pipeline calls blocking JDBC or HTTP clients, those segments still block. |

## 10. Practice and Self-Assessment

### Hands-On Exercises

1. Declare `orders.async` and run the `handle` listener from section 4.
2. Send `ORDER-1001` via `RabbitTemplate`; use an HTTP service returning **200/204 after ~500 ms**. Observe the message staying **unacked while waiting** and being acked when HTTP finishes.
3. Change the service to return **400**. To retain failed messages, configure a DLX/DLQ on the queue first; verify `AmqpRejectAndDontRequeueException` handling.
4. Simulate service **timeout/500**. Observe the difference between default requeue and bounded retries. Do not loop endlessly on a broker serving real data.
5. Replace the non-blocking HTTP call with `Thread.sleep(...)` or `block()` to see the listener thread held up. Try `boundedElastic`, comparing completion times and in-flight task counts.
6. Inspect the RabbitMQ Management UI to compare `messages_ready`, `messages_unacknowledged`, ack rate, concurrency, and prefetch.

### Quick Questions

**Question 1.** A listener returns `Mono<Void>` but calls `Thread.sleep(5000)` before returning. Is the listener thread blocked?

**Question 2.** Why should you not call `reserve(...).subscribe()` and return `Mono.empty()`?

**Question 3.** A `Mono` terminates with `AmqpRejectAndDontRequeueException`. What conditions are needed for the message to enter the DLQ?

**Question 4.** What is the API difference between `@RabbitListener` returning `Mono` and `Receiver.consumeManualAck(...)`?

**Question 5.** When `messages_unacknowledged` keeps climbing, which components should you inspect?

**Suggested answers:** (1) Yes, blocking happens before returning the publisher; (2) because ack can occur early and real failures are not reflected in the listener outcome; (3) the source queue must configure a DLX, and the target exchange/binding/queue must route properly; (4) the former still uses the Spring AMQP listener container, whereas the latter exposes `Flux` at the RabbitMQ integration API and you ack explicitly; (5) timeouts/stuck `Mono`, prefetch, concurrency, downstream latency, retries, and connections.

## 11. Conclusion

**A `Mono`-returning listener is asynchronous at the message-processing boundary:** Spring AMQP can wait for work to complete before ACKing/NACKing or sending a reply. **The RabbitMQ client as a whole does not automatically become non-blocking just because a listener returns `Mono`.** To build reactive pipelines at the broker layer, evaluate APIs such as Reactor RabbitMQ; to achieve end-to-end non-blocking behavior, audit every I/O boundary and combine load limits, ack/retry policies, DLQs, and observability.

## References

- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `Mono`/`CompletableFuture`, async ack/nack, requeue, and version milestones.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): listener containers and `@RabbitListener` mechanics.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledge modes, prefetch, concurrency, requeue, and containers.
- [Reactor RabbitMQ — Reference Guide](https://projectreactor.io/docs/rabbitmq/milestone/reference/): `Sender`/`Receiver`, manual ack, reactive APIs, and backpressure.
