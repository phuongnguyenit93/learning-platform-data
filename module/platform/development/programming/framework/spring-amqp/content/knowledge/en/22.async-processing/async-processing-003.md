# Auto-Selecting MANUAL Ack by Return Type and Supported Versions

## 1. The Problem: The Listener Has Returned, but Work Is Still Running

In **Spring AMQP**, `@RabbitListener` typically processes a message on a thread managed by the listener container. For synchronous methods, the container knows clearly when processing finishes: the method returns normally or throws an exception. However, when a method **returns an asynchronous result** such as `CompletableFuture<?>` or `Mono<?>`, returning from the method only means *the work has been handed off*, not that the work has succeeded.

For example, a system receives invoice generation requests from the `invoice.jobs` queue. The listener delegates the request to an executor and immediately returns `CompletableFuture<Void>`. The actual task might take several seconds to call another service and persist to a database. If the message is acknowledged (acked) as soon as the method returns, a failure occurring afterward can forfeit the opportunity to reprocess it.

Spring AMQP solves this with a mechanism that **acknowledges the message when the asynchronous result completes**. Releases with return-type detection can **automatically select `AcknowledgeMode.MANUAL`** for asynchronous listeners.

> Distinction: this is **Spring AMQP itself managing ack/nack after the async result completes**, even though the mode name is `MANUAL`. Normal application code **does not call `Channel.basicAck()` directly** inside a listener returning a Spring-supported `CompletableFuture` or `Mono`.

### Lesson Scope

This content belongs to the **Asynchronous Processing** chapter of the **SPRING_AMQP** module: integrating RabbitMQ via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and handling errors, retries, dead-lettering, and system observability to build reliable asynchronous workflows. The focus of this lesson is the relationship between **listener return type, ack timing, and Spring AMQP version**.

## 2. Three Acknowledgement Modes and Completion Timing

Do not confuse Spring's `AcknowledgeMode.AUTO` with *auto-ack* in the RabbitMQ protocol.

| Spring AMQP mode | Who decides ack? | Timing and notes |
| --- | --- | --- |
| `AUTO` | Listener container | For **synchronous** listeners, the container acks when processing finishes normally; on error, the container decides reject/nack per configuration. This is usually the default. |
| `MANUAL` | Listener or Spring's async infrastructure | For `void`/sync listeners configured as MANUAL, the application must ack/nack itself. For **supported async returns**, Spring acks/nacks when the async result completes. |
| `NONE` | RabbitMQ considers the message received (protocol auto-ack) | There is no consumer ack for the broker to wait on; unsuitable when you want to recover failed work based on unacked messages. |

An **unacked** message is one the broker has delivered to a consumer without yet receiving final confirmation. With an async listener, a message can remain in this state for the entire duration of the `Future`/`Mono` execution. If the connection drops before ack, RabbitMQ can generally redeliver unacked messages when a consumer recovers; therefore, tasks must support **idempotency** (safe repeated processing without wrong side effects).

### Lifecycle of an Async Listener

```mermaid
sequenceDiagram
    participant P as Publisher / RabbitTemplate
    participant B as RabbitMQ / queue
    participant L as @RabbitListener
    participant T as Async task
    P->>B: Publish message
    B->>L: Deliver message (unacked)
    L->>T: Start async task
    L-->>B: Return CompletableFuture / Mono
    Note over B,L: Message remains in unacked state
    alt Task succeeds
        T-->>L: Async result completes
        L->>B: Spring sends basicAck
    else Task fails
        T-->>L: Async result completes with error
        L->>B: Spring sends nack/reject per policy
        Note over B: May requeue or dead-letter
    end
```

The diagram illustrates the behavior **of Spring AMQP's infrastructure with supported async return types**. It does not mean the application method should manually call `basicAck` after the `Future` finishes.

## 3. From Which Version Does Spring AMQP Auto-Select MANUAL?

**Version milestones to remember:** automatic switching of the acknowledgment mode to `MANUAL` when an async return type is detected was added in **2.2.21, 2.3.13, and 2.4.1**, corresponding to the three maintenance branches. Versions 3.x/4.x also include this mechanism. These milestones are not three conditions that must all be satisfied together: the running release simply needs to belong to a branch **from that branch's own support milestone onward**.

| Spring AMQP version | Notable async return types | Auto-selects `MANUAL`? | How to use |
| --- | --- | --- | --- |
| Before 2.1 | No `@RabbitListener` async return mechanism as described in this lesson | No | Use synchronous listeners or manage ack manually with `Channel`. |
| 2.1.x | `ListenableFuture<?>`, `Mono<?>` | **No** | Explicitly configure `AcknowledgeMode.MANUAL` on the listener container factory. |
| 2.2.0–2.2.20 | `ListenableFuture<?>`, `Mono<?>` | **No** | Explicitly configure `MANUAL`. |
| 2.2.21+ | Async types supported by the 2.2 branch | **Yes** | Spring detects the return type to set `MANUAL`. |
| 2.3.0–2.3.12 | `ListenableFuture<?>`, `Mono<?>` | **No** | Explicitly configure `MANUAL`. |
| 2.3.13+ | Async types supported by the 2.3 branch | **Yes** | Automatically switches to `MANUAL` upon detection. |
| 2.4.0 | `ListenableFuture<?>`, `Mono<?>` | **No** | Explicitly configure `MANUAL`. |
| 2.4.1–2.4.6 | `ListenableFuture<?>`, `Mono<?>` | **Yes** | Auto-selects `MANUAL`, but does not yet support `CompletableFuture<?>` as an async return. |
| 2.4.7+ | Adds `CompletableFuture<?>` | **Yes** | Prefer `CompletableFuture` on modern Java. |
| 2.4.16+ | Adds Kotlin `suspend` on the 2.4 branch | **Yes** | Requires the corresponding coroutine dependency. |
| 3.0.0–3.0.4 | `CompletableFuture<?>`, `Mono<?>`; drops `ListenableFuture<?>` | **Yes** | Does not yet have Kotlin `suspend` support like 3.0.5+. |
| 3.0.5+ and 4.x | `CompletableFuture<?>`, `Mono<?>`, Kotlin `suspend` | **Yes** | Use async results; Spring manages ack/nack after completion. |

Version details to note:

- `ListenableFuture<?>` began being supported alongside `Mono<?>` in Spring AMQP **2.1**, and was announced for removal starting in 3.0; for new code, choose `CompletableFuture<?>` if the version permits.
- `CompletableFuture<?>` was added starting in **2.4.7**. Thus, **2.4.1 already auto-selected MANUAL yet did not yet have async return support for `CompletableFuture`**: these are two distinct feature milestones.
- Kotlin `suspend` is supported starting in **3.0.5** and was backported to the **2.4.16** branch. Spring AMQP requires `org.jetbrains.kotlinx:kotlinx-coroutines-reactor` on the classpath to invoke suspend listeners.
- The `@RabbitListener(ackMode = "MANUAL")` attribute was added in **2.2**. With **2.1.x**, declaring MANUAL requires using a listener container factory (or equivalent container configuration).
- Detection relies on **method return types supported by Spring**; not everything running in another thread triggers automatic MANUAL switching. Do not declare `Object` or `void`, return or launch a `Future` internally, and expect the container to wait automatically.

> When operating a project, check the **actual `spring-rabbit` version** in the dependency tree. The Spring Boot version governs dependency management, but is not sufficient to infer the exact milestones in the table if overrides or custom BOMs exist.

## 4. Spring AMQP Example: `CompletableFuture` and Post-Completion Ack

The example uses **Java 17+** and Spring AMQP **2.4.7+** (compatible with Spring AMQP 3.x/4.x). For simplicity, the message contains a `String` invoice ID.

### 4.1. Declaring Exchange, Queue, Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceMessagingConfig {

    @Bean
    DirectExchange invoiceExchange() {
        return new DirectExchange("invoice.x", true, false);
    }

    @Bean
    Queue invoiceJobsQueue() {
        return QueueBuilder.durable("invoice.jobs").build();
    }

    @Bean
    Binding invoiceJobsBinding(Queue invoiceJobsQueue,
                               DirectExchange invoiceExchange) {
        return BindingBuilder.bind(invoiceJobsQueue)
                .to(invoiceExchange)
                .with("invoice.generate");
    }
}
```

A durable queue preserves the *queue definition* across broker restarts; to ensure messages are also stored durably, the producer must publish persistent messages with matching configuration. Consumer acknowledgement is a separate mechanism.

### 4.2. Sending Messages with `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class InvoicePublisher {
    private final RabbitTemplate rabbitTemplate;

    InvoicePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void requestInvoice(String invoiceId) {
        rabbitTemplate.convertAndSend(
                "invoice.x",
                "invoice.generate",
                invoiceId
        );
    }
}
```

### 4.3. Listener Returning `CompletableFuture<Void>`

Suppose `InvoiceService.generateAsync(id)` returns a `CompletableFuture<Void>` that only completes after invoice-generation business logic has finished or failed. This service manages its own executor, outbound timeouts, and per-request idempotency.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceJobListener {
    private final InvoiceService invoiceService;

    InvoiceJobListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = "invoice.jobs")
    public CompletableFuture<Void> generate(String invoiceId) {
        try {
            return Objects.requireNonNull(
                    invoiceService.generateAsync(invoiceId),
                    "InvoiceService must return a non-null future"
            );
        } catch (Exception ex) {
            // Errors during async task creation must also produce a failed result
            // so Spring's async ack/nack mechanism can handle them.
            return CompletableFuture.failedFuture(ex);
        }
    }
}
```

In a real project, `InvoiceService` is a dedicated service returning a future from an executor or async API; this example focuses only on how the listener hands that result back to Spring AMQP.

**Execution flow:**

1. `RabbitTemplate` publishes message `INV-1001`, and RabbitMQ routes it to `invoice.jobs`.
2. The listener calls `generateAsync("INV-1001")`, receives an incomplete future, and returns it.
3. On versions with auto-detection, Spring AMQP selects `MANUAL` for this listener; the message remains **unacked** while the task runs.
4. Future completes normally → Spring AMQP sends an **ack** for the message.
5. Future completes with an error → Spring AMQP performs **nack/reject** according to the error type and container policy; the message may return to the queue or move to a DLQ.

**Do not add** `channel.basicAck(...)` to the async listener above: ack is already handled by Spring based on the asynchronous result. Calling ack yourself as well can cause a double-acknowledgement error and close the channel.

### 4.4. When Using `Mono<?>`

`Mono<?>` has been a supported async result type since Spring AMQP 2.1. On modern versions, a listener can return the pipeline directly instead of calling `subscribe()` itself:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import reactor.core.publisher.Mono;

@RabbitListener(queues = "invoice.jobs")
public Mono<String> lookup(String invoiceId) {
    return invoiceReactiveService.lookupInvoiceStatus(invoiceId);
}
```

In this example, `invoiceReactiveService.lookupInvoiceStatus(id)` returns `Mono<String>` and the pipeline signals success only when the result is ready. To let Spring AMQP manage completion and ack/nack, **return the `Mono` itself**; do not manually call `subscribe()` and return `void`. A `Mono` using a blocking API without configuring an appropriate scheduler can still block the consumer thread.

If the request carries `replyTo`, the async return mechanism also lets Spring send a **reply** once the result completes. For one-way message processing, the primary purpose is **acknowledgement timing**; a reply is not necessarily involved.

## 5. Explicit MANUAL Configuration on Older Versions or for Explicit Control

On versions **without automatic MANUAL detection** (such as 2.1.x, 2.2.20, 2.3.12, 2.4.0), you must explicitly configure the listener container. Otherwise, a container running in `AUTO` mode can acknowledge the message before the async work truly finishes.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ManualAsyncListenerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory manualAsyncFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
```

Attach the factory to the listener:

```java
@RabbitListener(queues = "invoice.jobs", containerFactory = "manualAsyncFactory")
public Mono<Void> generateLegacy(String invoiceId) {
    return invoiceReactiveService.generateInvoice(invoiceId);
}
```

In the example above, `invoiceReactiveService.generateInvoice(id)` returns `Mono<Void>`. On the 2.1 branch, setting MANUAL on the factory is the compatible option. On 2.2+, you can set `ackMode = "MANUAL"` on `@RabbitListener` when overriding factory configuration, but **you should never casually set `AUTO`** on a method returning an async result.

In a Spring Boot project using the default factory, property-based configuration can look like:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

**Note:** the property above affects listeners using the Boot-autoconfigured simple listener container factory. If the same application also has synchronous listeners returning `void`, enabling `manual` globally can require them to **call `basicAck/basicNack` themselves**, or else unacked messages will accumulate. Therefore, in mixed applications, **a dedicated factory for async listeners** is usually easier to control.

### Distinguishing a `void` Listener with MANUAL

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "invoice.jobs", ackMode = "MANUAL")
public void processSync(String invoiceId,
                        Channel channel,
                        @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
        throws IOException {
    try {
        invoiceService.processSynchronously(invoiceId);
        channel.basicAck(deliveryTag, false);
    } catch (Exception ex) {
        channel.basicNack(deliveryTag, false, false);
    }
}
```

This is **application-managed manual ack** for a synchronous listener: unlike Spring's automatic ack/nack mechanism when receiving `CompletableFuture` or `Mono`. The example passes `multiple = false` to acknowledge or reject **only a single delivery tag**, reducing the risk of accidentally acking other messages on the same channel. Do not use this pattern for async-returning listeners already managed by Spring.

## 6. What Happens When an Async Task Fails?

An asynchronous result has two paths: **completes successfully → ack**; **completes exceptionally → reject/nack**. Whether it requeues depends on the exception type, container configuration, and error handler.

| Processing outcome | Typical behavior |
| --- | --- |
| `CompletableFuture`/`Mono` completes successfully | Spring acks the message. |
| Async result fails with a regular exception | Default `defaultRequeueRejected = true` → message may be requeued. |
| Async result fails with `AmqpRejectAndDontRequeueException` | Not requeued; may be routed to DLX/DLQ if the queue is configured. |
| `defaultRequeueRejected = false` and async result signals `ImmediateRequeueException` | Can request requeue even though the container default is no-requeue. |
| Exception occurs before creating/returning async result | Catch the error and return a failed async result; do not leave Spring without the result it needs to decide ack/nack. |

Example handling invalid input data that should go to a configured dead-letter route:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;

@RabbitListener(queues = "invoice.jobs")
public CompletableFuture<Void> generateValidated(String invoiceId) {
    if (invoiceId == null || invoiceId.isBlank()) {
        return CompletableFuture.failedFuture(
                new AmqpRejectAndDontRequeueException("Invalid invoice ID")
        );
    }
    try {
        return invoiceService.generateAsync(invoiceId);
    } catch (RuntimeException ex) {
        return CompletableFuture.failedFuture(ex);
    }
}
```

This code example illustrates **exception logic**; in an application, register **only one listener responsible for the same kind of work** on a queue unless competing consumers are intentional. Do not run `generate` and `generateValidated` simultaneously on the same queue expecting every message to go through both.

Key distinctions regarding retries and dead-lettering:

- **Requeue** does not imply a maximum attempt count. If an error always reproduces, it can create a **high-speed redelivery loop**.
- **DLX/DLQ** only works when the broker has proper dead-letter configuration and the message is rejected/nacked with `requeue = false` (or other dead-letter conditions). Auto-switching to MANUAL does not create a DLQ by itself.
- **Spring Retry** for synchronous listeners should not be assumed by default to retry every exception thrown *after a future completes*. Verify how retry integration works for async results in your version, or design explicit business retries, backoff, and DLQs.
- **Publisher confirm** confirms that the broker accepted the publish, which is different from the request's **consumer ack**. Do not use confirms as proof that business processing finished.
- If a service updated the database and lost connection before ack, the message may be redelivered. Use `requestId`/`invoiceId` as an idempotency key or include safeguards against creating duplicate invoices.

### Why Catch Exceptions Before Returning the Future?

Async task creation itself can fail: the executor rejects the work (`RejectedExecutionException`), input validation fails, or the service throws an exception immediately. When an async listener is configured in `MANUAL`, Spring needs **a valid async result** to know when to ack/nack. Therefore, convert early errors into `CompletableFuture.failedFuture(ex)` or `Mono.error(ex)` so the async infrastructure handles them consistently.

## 7. Performance and Operational Impact

MANUAL ack tied to an async result improves acknowledgement timing correctness, **without giving the system infinite throughput**:

- While a future runs for a long time, the message stays in the **unacked** group and continues occupying the **prefetch** quota. If a consumer has prefetch 10, multiple messages can sit waiting for confirmation without more being dispatched.
- Consumer count, prefetch, and the executor's actual processing capacity must stay balanced. Too high a prefetch combined with many long-running tasks easily increases RAM usage and active work; too low can cap throughput.
- For multi-step tasks, external API timeouts and executor shutdown must be managed; a future that never completes can leave a message unacked for a long time.
- Increasing concurrency can alter message completion order. If strict ordering is required, review your consumption and idempotency strategy.
- With RabbitMQ Management or metrics, monitor `messages_unacknowledged`, ack rate, redeliveries, queue depth, and DLQ; inside the application, track future completion latency, error rate, and executor queue wait time.

### Test Scenarios Worth Running

| Test | Expectation |
| --- | --- |
| Future completes only after 2 seconds | Message stays unacked during that time, then acks when the future succeeds. |
| Future completes exceptionally | Observe requeue or dead-letter matching the configured policy. |
| Error occurs before future creation | Listener returns a failed future, avoiding leaving the message stuck due to a missing async result. |
| Stop worker while task is unacked | After channel/connection closes, unacked messages may be redelivered; business logic does not misprocess duplicates. |
| Use Spring AMQP 2.4.0 with `AUTO` factory | Do not rely on auto-detection; test and configure `MANUAL` explicitly. |
| Use Spring AMQP 2.4.7+ with `CompletableFuture` | Auto-detection sets MANUAL and acks/nacks upon completion. |

These are **recommended test scenarios to run**, not claims of results already executed in the current environment.

## 8. Choosing in Real-World Projects

1. **Verify the actual version** of `spring-rabbit` and the return type to be used.
2. If using `CompletableFuture<?>`, ensure version **2.4.7+**. If using `Mono<?>`, require **2.1+**. If using Kotlin `suspend`, check milestones **2.4.16+** (2.4 branch) or **3.0.5+**.
3. On branches **2.2.21+**, **2.3.13+**, **2.4.1+**, rely on MANUAL auto-detection **for the async types supported by that release**. On older releases, declare MANUAL on the container factory.
4. For **synchronous listeners** using MANUAL, explicitly ack/nack completely. For **Spring-supported async listeners**, let Spring handle ack/nack on completion; avoid acking a second time.
5. Design **timeouts, backoff retries, dead-lettering, idempotency, and metrics** before going to production.

The defining feature is that **Spring AMQP acknowledges a message based on the actual completion state of the asynchronous call**. *Auto-selecting MANUAL* eliminates a common configuration bug, but does not replace reliability design for the entire processing pipeline.

## References

- [Spring AMQP Reference — Asynchronous `@RabbitListener` Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ack/nack mechanism, auto-MANUAL milestones, Kotlin `suspend`.
- [Spring AMQP 2.4 Reference, Asynchronous `@RabbitListener` Return Types](https://docs.spring.io/spring-amqp/docs/2.4.17/reference/html/): history of `ListenableFuture`, `Mono`, `CompletableFuture` (since 2.4.7), and Kotlin `suspend` (since 2.4.16).
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `ackMode` attribute on `@RabbitListener` (since 2.2), listener container factory configuration.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): meaning of `AUTO`, `MANUAL`, `NONE`, prefetch, and container options.
