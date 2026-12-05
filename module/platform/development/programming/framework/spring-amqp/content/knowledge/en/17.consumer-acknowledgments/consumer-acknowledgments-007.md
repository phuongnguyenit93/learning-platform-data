# Listener Exceptions and Spring AMQP's `defaultRequeueRejected`

When a `@RabbitListener` throws an exception, what happens to the message being processed? Does it automatically return to the queue for another try, get discarded, or move to a dead-letter queue (DLQ)? The answer depends not only on the exception type, but also on **acknowledgement mode, `defaultRequeueRejected`, the error handler, retry interceptors, transactions, and RabbitMQ broker configuration**.

This lesson belongs to the **Consumer Acknowledgments** chapter of the **SPRING_AMQP** module. When integrating RabbitMQ using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, a system must distinguish routing errors, deserialization errors, business errors, and infrastructure errors to choose the right acknowledgement, redelivery, or dead-letter action. This lesson focuses on **listener exceptions and `defaultRequeueRejected`**: this flag determines the default decision on whether to ask the broker to return a failed delivery to the queue, yet **it is not the only rule**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the **delivery → listener → ack/reject/nack** flow in `AcknowledgeMode.AUTO`.
2. Explain when `defaultRequeueRejected=true` leads to requeue and `false` leads to rejecting without requeue.
3. Explicitly override behavior using `AmqpRejectAndDontRequeueException` or `ImmediateRequeueAmqpException`.
4. Understand why `ConditionalRejectingErrorHandler` usually excludes permanent data-conversion errors from redelivery loops.
5. Distinguish direct requeue, bounded retry, delayed retry, and dead-lettering without creating poison-message loops.
6. Configure Spring Boot/Spring AMQP, write an illustrative listener, and test `ready`, `unacked`, redelivered, and DLQ states.
7. Identify cases where `MANUAL`, `NONE`, transactions, or async listeners change how acknowledgements are controlled.

## 2. Understanding the three actions: ack, reject, and nack

RabbitMQ delivers a message from a queue to a consumer. When using consumer-controlled acknowledgements, the delivery is considered **unfinished** until the broker receives a suitable settlement signal.

| AMQP 0-9-1 signal | Meaning | What happens next? |
|---|---|---|
| `basic.ack(deliveryTag, multiple)` | Consumer confirms the delivery finished processing | Broker removes delivery from pending-ack set; will not redeliver it |
| `basic.reject(deliveryTag, requeue=true)` | Rejects one delivery and asks to put it back in the queue | Message can be redelivered by the broker |
| `basic.reject(deliveryTag, requeue=false)` | Rejects delivery and does not return it to the source queue | Can dead-letter if the queue has a valid DLX; otherwise discarded |
| `basic.nack(deliveryTag, multiple, requeue)` | Negative acknowledgement, optionally spanning multiple deliveries via `multiple` | Requeues or rejects without requeue per parameter |

**Publisher confirms also have `ack/nack`, yet belong to a different protocol flow.** `RabbitTemplate` receiving a broker confirm `ack` does not mean the listener processed it successfully. Throughout this lesson, when discussing `requeue` and consumer `basic.reject`, we mean **broker-to-consumer deliveries**, not producer publishes.

~~~mermaid
flowchart TD
    Q["RabbitMQ queue"] --> D["Delivery to consumer"]
    D --> L["@RabbitListener"]
    L -->|"Processing succeeded"| ACK["Consumer ack"]
    L -->|"Processing failed"| DEC{"Container chooses requeue?"}
    DEC -->|"Yes"| R["Reject/nack requeue=true"]
    R --> Q
    DEC -->|"No"| DL["Reject/nack requeue=false"]
    DL --> X{"Queue has valid DLX?"}
    X -->|"Yes"| DLQ["DLX exchange → DLQ"]
    X -->|"No"| DROP["Message discarded"]
~~~

Once a delivery has been consumer-acked, it is no longer in the queue for the broker to retry later. If a listener writes to the database successfully yet the ack is lost due to a connection drop, the message **can still be redelivered**; therefore, **idempotency** is necessary even along normal paths.

## 3. Three `AcknowledgeMode` settings of the listener container

In Spring AMQP, `defaultRequeueRejected` matters most when the listener container owns delivery settlement. Before toggling this flag, check `AcknowledgeMode`:

| Acknowledge mode | Who sends consumer ack? | When the listener throws an exception? | Relation to `defaultRequeueRejected` |
|---|---|---|---|
| **AUTO** | Container sends ack when handler completes normally | Container/error handler decides reject or nack, optionally requeuing | **Primary target** of this flag |
| **MANUAL** | Application explicitly calls `basicAck/basicNack/basicReject` on channel | Do not assume every exception makes the container settle every delivery | Must understand manual settlement and container-level special error handling |
| **NONE** | Broker uses auto-ack/no-ack on delivery | Broker already considered delivery finished; business errors cannot trigger automatic broker requeue | Flag cannot restore an auto-acked delivery |

Spring's `AcknowledgeMode.AUTO` is **not** RabbitMQ's `autoAck=true`. In AUTO, Spring controls acknowledgement based on the method outcome; in NONE, the broker treats the delivery as acked immediately upon sending.

Example of a synchronous listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExampleListener {

    @RabbitListener(queues = "orders.work.q")
    public void handle(String body) {
        if (body.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid order event");
        }
        // Business work finishes and the method returns.
    }
}
~~~

With an AUTO container, when the method **returns normally**, the container can ack the delivery according to configured batch/transaction rules. When the method **throws an exception**, the container runs through the error handler and chooses requeue/reject. Catching an exception only to log and return causes the container **to potentially ack the message**; never swallow exceptions when business work hasn't succeeded.

## 4. What does `defaultRequeueRejected` decide?

`defaultRequeueRejected` is a property on Spring AMQP listener containers (`SimpleMessageListenerContainer`, `DirectMessageListenerContainer`). **The default is `true`** in standard container behavior.

When a listener fails and no special rule or exception overrides it, this flag decides the **`requeue` value** the container sends when rejecting/nacking the delivery.

| `defaultRequeueRejected` | For standard business exceptions in AUTO, no overrides | Typical outcome |
|---|---|---|
| **true** (default) | Container requests `requeue=true` | Broker puts message back in queue; may redeliver immediately |
| **false** | Container requests `requeue=false` | Broker does not return to queue; with valid DLX it can enter DLQ, otherwise discarded |

**Do not mistakenly assume "`false` automatically gives you a DLQ."** The queue must have a dead-letter exchange and matching binding configured. Otherwise, `requeue=false` can cause messages **to disappear from consumption**. Nor does `true` mean "bounded retry": this flag alone **sets no max attempt limit or backoff**.

### 4.1. Scenario: `default = true`

~~~text
T1: broker delivers msg-42 → @RabbitListener
T2: listener fails: IllegalStateException
T3: container handles exception, rejects/nacks with requeue=true
T4: broker returns msg-42 to queue
T5: msg-42 can be redelivered to same or another consumer
T6: if error persists, cycle repeats
~~~

RabbitMQ generally tries to put requeued messages back near their prior position / head of queue when possible. With multiple consumers or concurrent deliveries, actual redelivery ordering can shift. Continuous requeuing **is not a delayed retry scheduler**.

### 4.2. Scenario: `default = false`

~~~text
T1: broker delivers msg-42 → @RabbitListener
T2: listener fails: IllegalStateException
T3: container handles exception, rejects/nacks with requeue=false
T4a: queue has DLX + valid binding → dead-lettered
T4b: queue has no DLX / unroutable at DLX → may be discarded
~~~

When the default is `false`, even a brief transient database hiccup can send a message straight to the DLQ after **a single** processing attempt unless a retry mechanism is attached. Always separate permanent vs. transient errors before applying a blanket policy across all listeners.

## 5. Not every exception follows `defaultRequeueRejected`

Spring AMQP lets you dictate settlement behavior via special exceptions:

| Exception from listener or cause chain | Primary effect | Can it override the flag? |
|---|---|---|
| Standard business `IllegalStateException`, `RuntimeException` | Hands error handling back to container | Usually follows `defaultRequeueRejected`, unless error handler/retry changes it |
| `AmqpRejectAndDontRequeueException` | Requests not requeuing the delivery | **Yes:** no requeue even when default=true |
| `ImmediateRequeueAmqpException` | Requests requeuing the delivery | **Yes:** requeues even when default=false |
| Fatal conversion/method-mapping exceptions | Default error handler can turn them into reject without requeue | **Yes**, depending on fatal detection strategy |

Both special exceptions live in the **`org.springframework.amqp`** package:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
~~~

`AmqpRejectAndDontRequeueException` is commonly used when a payload cannot succeed no matter how many times it is retried, such as an unsupported schema. `ImmediateRequeueAmqpException`, introduced in Spring AMQP 2.1, explicitly requests broker redelivery even when the global setting disables requeue.

**Warning:** throwing `ImmediateRequeueAmqpException` repeatedly on a permanently failing message creates an ultra-fast redelivery loop. Use it only with recovery conditions, throttling, or proper redelivery counting.

## 6. Reading the decision diagram when a listener throws

~~~mermaid
flowchart TD
    A["@RabbitListener throws exception"] --> B["Listener container / ErrorHandler"]
    B --> E{"Fatal conversion/mapping<br/>or special policy?"}
    E -->|"AmqpRejectAndDontRequeue<br/>or detected fatal"| NR["requeue=false"]
    E -->|"ImmediateRequeue"| R["requeue=true"]
    E -->|"Ordinary exception"| D{"defaultRequeueRejected"}
    D -->|"true"| R
    D -->|"false"| NR
    R --> Q["Broker requeues<br/>may redeliver"]
    NR --> X{"DLX/binding active?"}
    X -->|"Yes"| DLQ["DLQ / another queue"]
    X -->|"No"| DROP["Discard"]
~~~

This diagram illustrates **the main decision branches** inside an AUTO listener container, not every protocol edge case. Channel disconnects, transaction rollbacks, manual acknowledgements, consumer batching, or custom error handlers can alter the exact sequence and result. A custom error handler can also return normally and cause the container to ack without rejecting at all.

### 6.1. Exceptions can be wrapped in `ListenerExecutionFailedException`

When a listener method throws an error, Spring AMQP often wraps it in `ListenerExecutionFailedException`, preserving the original exception in the cause chain. For example:

~~~text
ListenerExecutionFailedException:
  Caused by: IllegalStateException("Database temporarily unavailable")
~~~

If a retry classifier or custom error handler inspects exception types, **traverse the cause chain** when appropriate. Checking only the outer exception class can prevent rules targeting `IllegalStateException` from matching.

### 6.2. When an exception is caught and swallowed

~~~java
@RabbitListener(queues = "orders.work.q")
public void handle(String body) {
    try {
        paymentService.process(body);
    } catch (Exception exception) {
        System.err.println("Failed: " + exception.getMessage());
        // Method returns normally!
    }
}
~~~

This is an **anti-pattern** for required work: Spring may treat the listener as successful and ack, even though `paymentService.process` failed. If you want retry/rejection, **propagate the error to the proper layer** or perform explicit settlement per your chosen mode. Never log full payloads or sensitive data when handling exceptions.

## 7. Configuring `defaultRequeueRejected` in Spring Boot

With Spring Boot using RabbitMQ AMQP 0-9-1 and supported properties in the 3.x line, Simple listener configuration looks like:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        concurrency: 2
        prefetch: 10
~~~

Or for Direct listener containers:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        default-requeue-rejected: false
        consumers-per-queue: 2
        prefetch: 10
~~~

These two examples **are separate alternatives**, not two container types simultaneously applied to every listener. `spring.rabbitmq.listener.type` selects Spring Boot's default factory type; a listener specifying `containerFactory="customFactory"` can have independent settings unaffected by these properties.

**Setting `false` has broad impact:** ordinary business exceptions in any listener governed by this configuration can trigger reject without requeue. Make sure a DLX/error path exists and transient errors have a controlled retry strategy.

Property names can change across newer Spring Boot/AMQP generations. Before deploying to production, check the application properties **for your exact resolved version** and verify at runtime that the intended listener factory is active.

## 8. Configuring via `SimpleRabbitListenerContainerFactory`

When different listener groups need distinct policies, create a dedicated factory:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerFailureConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        return factory;
    }
}
~~~

Bind the factory explicitly to the listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersWorker {

    @RabbitListener(
        queues = "orders.work.q",
        containerFactory = "ordersListenerFactory")
    public void process(String body) {
        // When throwing a standard exception, the factory default flag = false.
    }
}
~~~

In Spring Boot apps, `SimpleRabbitListenerContainerFactoryConfigurer` applies Boot-supported defaults before your code overrides specific attributes. Creating a factory **without using the configurer** risks accidentally losing configured converters, retries, transactions, or observation. If using Spring AMQP standalone without Boot, build the factory directly and set every relevant property explicitly.

**Distinguish factory from container:** `setDefaultRequeueRejected(false)` on a factory applies to containers it creates; if `@RabbitListener` still points to the default factory or another bean, behavior will not change. Always verify the `containerFactory` name and runtime attributes before assuming configuration took effect.

## 9. Hands-on topology: source queue, DLX, and DLQ

To observe `requeue=false`, a test queue should have a dead-letter exchange routed to a DLQ. This example intentionally uses **`lab.ack.*`** names to keep lab resources separate from real business queues.

~~~mermaid
flowchart LR
    P["RabbitTemplate"] --> EX["lab.ack.x<br/>direct"]
    EX -->|"work"| Q["lab.ack.work.q"]
    Q -->|"Listener succeeds"| ACK["ack"]
    Q -->|"requeue=true"| Q
    Q -->|"requeue=false"| DLX["lab.ack.dlx<br/>direct"]
    DLX -->|"failed"| DLQ["lab.ack.dlq"]
~~~

Declaration code:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AckLabTopology {

    @Bean
    DirectExchange ackLabExchange() {
        return new DirectExchange("lab.ack.x", true, false);
    }

    @Bean
    DirectExchange ackLabDlx() {
        return new DirectExchange("lab.ack.dlx", true, false);
    }

    @Bean
    Queue ackLabWorkQueue() {
        return QueueBuilder.durable("lab.ack.work.q")
                .deadLetterExchange("lab.ack.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    Queue ackLabDeadLetterQueue() {
        return QueueBuilder.durable("lab.ack.dlq").build();
    }

    @Bean
    Binding ackLabWorkBinding(
            Queue ackLabWorkQueue, DirectExchange ackLabExchange) {
        return BindingBuilder.bind(ackLabWorkQueue)
                .to(ackLabExchange).with("work");
    }

    @Bean
    Binding ackLabDeadLetterBinding(
            Queue ackLabDeadLetterQueue, DirectExchange ackLabDlx) {
        return BindingBuilder.bind(ackLabDeadLetterQueue)
                .to(ackLabDlx).with("failed");
    }
}
~~~

`Queue`, `Exchange`, and `Binding` beans are declared on the broker only if `RabbitAdmin`/topology provisioning runs with adequate permissions. Ensure producer and consumer connect to **the same virtual host**. Never alter `x-dead-letter-exchange` on a live production queue without understanding re-declaration rules and migration; prefer broker policies where appropriate.

Path when `requeue=false`:

~~~text
lab.ack.x --(work)--> lab.ack.work.q
     listener exception
     container basic.reject / basic.nack (requeue=false)
lab.ack.work.q --(dead letter)--> lab.ack.dlx --(failed)--> lab.ack.dlq
~~~

A DLX **does not auto-create** target queues. If the DLX, binding, or permissions are wrong, messages may never reach the DLQ. For stronger durability guarantees, verify queue type and RabbitMQ's dead-lettering mechanics rather than treating `x-dead-letter-exchange` as an absolute delivery guarantee.

## 10. Listener illustrating three outcomes

With an AUTO container and `defaultRequeueRejected=false`, the following listener demonstrates three cases:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AckLabListener {

    @RabbitListener(
        queues = "lab.ack.work.q",
        containerFactory = "ordersListenerFactory")
    public void process(String command) {
        if (command.startsWith("INVALID:")) {
            // Permanent data error: do not return to queue even if default=true.
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid message contract");
        }

        if (command.startsWith("DOWNSTREAM_DOWN:")) {
            // Illustrative transient error: with default=false, also not requeued.
            throw new IllegalStateException("External service unavailable");
        }

        // Return normally only after real business processing completes.
        System.out.println("Processed command");
    }
}
~~~

Using the topology and factory above:

| Test body | What does the listener do? | Expected settlement | Outcome |
|---|---|---|---|
| `OK:1001` | Returns normally | Ack | Message leaves queue after processing |
| `INVALID:1002` | Throws `AmqpRejectAndDontRequeueException` | Reject `requeue=false` | Dead-letters to `lab.ack.dlq` if DLX is active |
| `DOWNSTREAM_DOWN:1003` | Throws `IllegalStateException` | With default=false: reject `requeue=false` | Also moves to DLQ **immediately**, with no retry |

This table shows why `defaultRequeueRejected=false` **does not classify errors on its own**. It prevents loops, yet can drop or DLQ valid messages that merely hit a temporary database glitch.

To test `true`, switch the factory in a test environment and send `DOWNSTREAM_DOWN:1003`. It can redeliver repeatedly. **Never let that test run unbounded**: limit test duration, stop the listener, or attach a bounded retry strategy to avoid log storms and broker overload.

## 11. Using `AmqpRejectAndDontRequeueException` to reject intentionally

In many projects, setting `defaultRequeueRejected=false` globally isn't ideal if most errors are transient. One pattern is keeping `default=true` while explicitly rejecting **unrecoverable errors**:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;

@RabbitListener(queues = "orders.work.q")
public void onOrder(String json) {
    try {
        businessService.process(json);
    } catch (UnsupportedEventVersionException exception) {
        throw new AmqpRejectAndDontRequeueException(
                "Unsupported event schema version", exception);
    }
}
~~~

`UnsupportedEventVersionException` and `businessService` here are **illustrative application components**. The idea is that version errors known to be unprocessable by retrying the exact same payload on the current code version should be **rejected without requeue**. Other exceptions escaping the method flow through the error handler/container as designed.

Other permanent errors:

- Unsupported message schema, missing unrecoverable required fields.
- Data violating immutable system contracts.
- Unauthorized producer message or invalid mapping.

However, **do not treat every `IllegalArgumentException` as permanent** if data could temporarily be missing or depend on another service. Prefer well-classified domain exceptions with alerts/metrics for rejected message types.

## 12. `ImmediateRequeueAmqpException`: overriding to request requeue

`ImmediateRequeueAmqpException` works in the opposite direction: telling the broker to requeue the message **even when `defaultRequeueRejected=false`**.

~~~java
import org.springframework.amqp.ImmediateRequeueAmqpException;

@RabbitListener(queues = "orders.work.q")
public void onTransient(String body) {
    if (isTemporarilyUnavailable()) {
        throw new ImmediateRequeueAmqpException(
                "Temporarily unavailable - request requeue");
    }
    process(body);
}
~~~

`isTemporarilyUnavailable()` and `process(...)` represent illustrative app logic. **This is not a safe production retry pattern if unavailability lasts.** Direct requeue can redeliver right away, making the same failing message throw again within milliseconds.

### Why not just catch and requeue forever?

~~~text
M1 delivered
  -> listener calls database, fails
  -> requeues immediately
  -> M1 delivered again
  -> database still failing
  -> requeues immediately ...
~~~

That loop causes:

- Spiking CPU, logs, and network traffic.
- Blocked consumer threads, delaying other messages.
- Extra load hitting an already unhealthy service.
- Possible duplicate side effects if part of the work succeeded before a lost ack.

When retrying transient errors, **define clear attempt limits and backoff intervals**; once exhausted, move the message to a DLQ/quarantine or separate scheduled replay. You can use Spring Retry, a delayed retry topology, or application-level orchestration.

## 13. `ConditionalRejectingErrorHandler`: fatal errors bypass the default

Spring AMQP uses `ConditionalRejectingErrorHandler` by default in many listener containers. Its purpose is preventing **technically unprocessable** messages from redelivering forever just because `defaultRequeueRejected=true`.

Exceptions classified as fatal by `DefaultExceptionStrategy` in Spring AMQP 3.x releases include:

- `org.springframework.amqp.support.converter.MessageConversionException` at the AMQP converter layer.
- `org.springframework.messaging.converter.MessageConversionException` at the Spring Messaging layer.
- `MethodArgumentNotValidException` and `MethodArgumentTypeMismatchException` during argument binding.
- `NoSuchMethodException` or `ClassCastException` in matching mapping scenarios.

This error group can happen **before `@RabbitListener` code even runs**, because the framework fails to decode the payload or resolve a target method.

### 13.1. Why malformed JSON doesn't loop forever?

Suppose a queue holds:

~~~text
{"eventId":"evt-1001","orderId":}
~~~

If the Jackson converter cannot parse the JSON, handing the exact same bytes back to the same converter will keep failing. `ConditionalRejectingErrorHandler` can wrap fatal errors in `AmqpRejectAndDontRequeueException` so the container rejects without requeue **even when `default=true`**.

~~~mermaid
flowchart TD
    Q["Malformed JSON message in queue"] --> CV["MessageConverter"]
    CV -->|"Conversion error"| EH["ConditionalRejectingErrorHandler"]
    EH --> F{"FatalExceptionStrategy classifies fatal?"}
    F -->|"Yes"| NR["Reject without requeue"]
    F -->|"No"| CFG["Apply matching exception/requeue flag"]
    NR --> DLX["DLX / discard per topology"]
~~~

**Never say:** "`defaultRequeueRejected=true` means every exception always requeues." For fatal errors, the error handler alters the decision. Conversely, not every validation error in business code is automatically recognized as fatal by the default strategy; sometimes you must translate it into the right exception or configure a custom `FatalExceptionStrategy`.

### 13.2. When a message carries an `x-death` header

Some Spring AMQP versions include a mechanism in `ConditionalRejectingErrorHandler` to **discard** fatal messages that already carry `x-death` metadata, preventing endless dead-letter cycling back into the source queue. Behavior varies across versions, such as the `discardFatalsWithXDeath` flag.

Do not assume a message replayed from a DLQ back into a source queue will always bounce back to the DLQ again. When operating dead-letter/retry topologies, verify `x-death` headers, fatal strategies, and exact behavior in your running version.

### 13.3. Manual mode and fatal conversion

In `MANUAL` mode, the container normally leaves ack decisions to business code. However, certain **fatal conversion** failures can still be rejected immediately by `ConditionalRejectingErrorHandler` to avoid leaving deliveries permanently unacked when they can never reach the listener method. Options like `rejectManual` govern this behavior in supporting versions.

So never state unconditionally that "in MANUAL, the container never rejects." Inspect the error handler, version docs, and test a malformed payload in a test environment.

## 14. How does bounded retry differ from immediate requeue?

These terms sound alike yet behave very differently:

| Approach | Nature | Pros | Risks |
|---|---|---|---|
| `defaultRequeueRejected=true` | Broker requeues on listener error | Simple, no immediate message loss | No built-in limit/backoff; prone to poison loops |
| Spring Retry interceptor | Re-invokes listener per app-side retry policy | Has `maxAttempts`, backoff, error classification | Ties up listener thread during retries; requires right stateless/stateful transaction pairing |
| TTL + DLX retry queue | Broker holds message in wait queue then reroutes | Offloads wait time from main workers | Complex topology, DLX/routing, potential ordering/duplicate concerns |
| `RepublishMessageRecoverer` | Publishes failed message to an error exchange with metadata | Preserves error context for debugging | Fresh publish needing confirms/routing/durability; not automatically atomic |
| `RejectAndDontRequeueRecoverer` | Tells container to reject without requeue once retries exhaust | Easily leverages source queue's DLX | Drops messages if DLX is misconfigured |

**A well-designed retry mechanism** typically classifies errors into:

- **Transient**: network timeouts, brief DB overload, downstream 503 → bounded retry with backoff.
- **Permanent**: bad JSON, unsupported schema, invariant validation failure → reject/quarantine/DLQ immediately without endless retries.
- **Unknown**: uncertain external side-effect state → flag for investigation, preserve event ID, and enforce idempotency against duplicate execution.

### 14.1. Spring Retry and recoverers

Spring AMQP provides `RetryInterceptorBuilder` to build a listener advice chain. Conceptual example:

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

RetryOperationsInterceptor advice =
        RetryInterceptorBuilder.stateless()
                .maxRetries(3)
                .backOffOptions(1000, 2.0, 5000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
~~~

This example requires importing `org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer` and attaching `advice` to your **actual factory** via `factory.setAdviceChain(advice)`. Depending on Spring AMQP/Spring Retry version, check the Javadoc for builder APIs and how `maxRetries` vs. total invocation attempts is counted. **Never guess retry counts** when committing to business SLAs.

Note that `stateless` suits cases without an outer transaction requiring rollback. With outer transactions or stateful retries, evaluate message identity (`messageId`) and transaction boundaries carefully. Once retries exhaust, `RejectAndDontRequeueRecoverer` generally instructs the container to reject without requeue, allowing the queue's DLX to handle it if topology matches.

### 14.2. What does a recoverer swallowing an exception mean?

A `MessageRecoverer` can **handle an error and return normally**. In that case, from the container's viewpoint, the delivery may be acked as consumed by the recoverer rather than rejected by the broker to a DLX. For instance, `RepublishMessageRecoverer` actively publishes a copy to an error exchange and finishes normally.

This explains a common debugging puzzle—"why is the source queue's DLX queue empty even though the listener threw?"—because the recoverer resolved it by **acking the source delivery after republishing**, rather than broker dead-lettering. To ensure the republished copy reached the broker reliably, check version-appropriate confirms/returns on the recoverer and system requirements.

## 15. MANUAL: when the application controls ack/nack directly

In `AcknowledgeMode.MANUAL`, the listener author must define when to ack and when to nack/reject; never rely on `defaultRequeueRejected` as a substitute for explicit acknowledgement code.

Example factory:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
SimpleRabbitListenerContainerFactory manualAckFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    return factory;
}
~~~

Listener:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
    queues = "lab.ack.work.q",
    containerFactory = "manualAckFactory")
public void receive(Message message, Channel channel) throws IOException {
    long deliveryTag = message.getMessageProperties().getDeliveryTag();
    String text = new String(
            message.getBody(), java.nio.charset.StandardCharsets.UTF_8);

    if (text.startsWith("INVALID:")) {
        channel.basicReject(deliveryTag, false); // Do not requeue.
        return;
    }

    if (text.startsWith("TEMP:")) {
        // Illustrative only: immediate requeue can loop infinitely.
        channel.basicNack(deliveryTag, false, true);
        return;
    }

    // Business logic succeeds before ack.
    channel.basicAck(deliveryTag, false);
}
~~~

In manual mode, **delivery tags are meaningful only on the channel that delivered the message**. Never grab a tag from one channel and ack it on another. Once `basicAck` or `basicNack` has been called, never settle the same delivery tag again; RabbitMQ can close the channel with `PRECONDITION_FAILED - unknown delivery tag`.

This sample is deliberately minimal: no database, transactions, or real retry classification. In production:

1. Run business handlers with timeouts, circuit breakers, and idempotency.
2. Ack **only after business state is durably persisted**.
3. Separate permanent errors from transient ones with bounded retries.
4. Handle channel loss during ack: outcome may be uncertain and the message can redeliver.
5. Watch `messages_unacknowledged`; missing acks exhaust prefetch credit and stall the consumer.

**Never use `AcknowledgeMode.NONE`** for flows needing retries after listener exceptions: the broker considers the delivery settled on dispatch, leaving no consumer nack mechanism.

## 16. Transaction rollbacks and `defaultRequeueRejected`

When a listener executes inside an AMQP transaction or framework-synchronized transaction, rollbacks are more involved than a plain method throwing an exception. When receiving a message rolls back, Spring AMQP may need to **reject the message** afterward so the broker knows how to treat it.

Per modern Spring AMQP documentation, after a rollback, the requeue/reject choice remains influenced by `defaultRequeueRejected` and special exceptions. Certain backward-compatibility options like `alwaysRequeueWithTxManagerRollback` can alter behavior.

**Never assume a JDBC transaction and a RabbitMQ transaction form a single atomic distributed transaction.** For example:

~~~text
T1: listener updates database successfully
T2: database commits
T3: RabbitMQ ack is lost due to connection failure
T4: broker redelivers message
T5: handler may attempt the side effect a second time
~~~

Typical remedies include idempotency keys, recording processed event IDs inside the same database transaction as business changes, and handling ack failures cleanly. If a publisher must emit events alongside DB changes reliably, consider a transactional outbox; consumer `defaultRequeueRejected` does not solve publisher-side transactions.

## 17. Identifying requeue, redelivery, and `x-death`

During debugging, these signals mean different things:

| Signal | What does it mean? | What does it NOT tell you? |
|---|---|---|
| `messageProperties.isRedelivered()` | Broker flagged that delivery was sent at least once before | Exact processing count, nor is it an event ID |
| `messages_unacknowledged` | Currently delivered messages awaiting ack | Number of retry attempts |
| `x-death` header | RabbitMQ's dead-letter history metadata | Does not automatically count every `requeue=true` |
| `x-delivery-count` (when applicable) | Delivery/return statistics on queue types like quorum | Exact semantics and limits depend on queue type/version |
| DLQ depth | Messages currently sitting in the dead-letter queue | Number of messages that never failed |

Common misreadings:

~~~text
redelivered=true → does NOT mean "retried exactly once"
x-death count=2 → does NOT mean "every listener exception was counted"
DLQ empty → does NOT mean "zero listener exceptions occurred"
~~~

With **quorum queues**, RabbitMQ supports configuring broker-side redelivery/delivery limits. Behavior under `x-delivery-limit` and `x-delivery-count` also depends on RabbitMQ version and reject/nack method (especially the `multiple` flag). Treat this as an extra safety net, **not a replacement** for application retry policies and error handlers. Check exact queue type and broker version before relying on broker limits.

## 18. Observing to catch poison-message loops

An unbounded requeue loop typically shows these symptoms:

- `@RabbitListener` logs the exact same exception repeatedly in a short window.
- Queue depth may not grow while the same message is continually popped and pushed back.
- `redelivered` is `true` on subsequent deliveries.
- CPU, network, consumer callback rate, and broker delivery rate spike despite flat business throughput.
- One permanently broken message starves healthy messages and hammers a struggling downstream service.

### Minimum metrics set

| Metric | Purpose |
|---|---|
| Listener success/failure count by exception class | Separate transient vs. permanent errors |
| Redelivery count/rate | Detect requeue loops or connection instability |
| DLQ depth and message age | Track messages diverted to failure handling |
| Ready/unacked and consumer count | Distinguish backlog growth from stalled consumers |
| Processing latency p95/p99 | Spot slow downstream dependencies |
| Retry attempts/exhausted | Measure whether retry policy is adequate or overwhelmed |
| Broker alarms, channel/connection errors | Avoid blaming business logic for infrastructure faults |

Logs should include **eventId**, `messageId`, consumer role, routing key, exception category, and attempt count from **your own managed retry mechanism**. Avoid logging sensitive payloads. Record whether `defaultRequeueRejected` is enabled or disabled in operational config notes so behavioral shifts are easy to trace.

### Investigation scenario

If the DLQ fills up rapidly right after switching `defaultRequeueRejected=false`, don't jump to concluding every message has a bad schema. A backend dependency might be down so valid messages are all throwing `IllegalStateException`. Inspect exception categories, downstream health, DLX paths, and retry policies before choosing to replay.

Conversely, if broker message rates surge abnormally while queue depth stays nearly flat, check whether the same event ID is requeuing continuously. Moving a poison message into controlled quarantine beats letting it spin on the main queue.

## 19. Integration testing with RabbitMQ

To verify `defaultRequeueRejected` accurately, you need a **real broker in a test environment**, because requeue/DLX/ack behavior emerges from coordination between the container and RabbitMQ and cannot be proven completely by plain Java unit tests on a listener method.

### 19.1. Setup

1. Create topology `lab.ack.x`, `lab.ack.work.q`, `lab.ack.dlx`, `lab.ack.dlq`.
2. Run **only one test listener** on the source queue to avoid noise; verify no other service competes for messages.
3. Set `AcknowledgeMode.AUTO`; verify which factory is active and the effective value of `defaultRequeueRejected`.
4. Disable retry interceptors in baseline tests so internal retries don't mask raw behavior; re-enable intentionally when testing retries.
5. Tag messages with unique IDs; use `RabbitTemplate` to send to the right exchange/routing key.

### 19.2. Producer template

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void sendTestMessage(
        RabbitTemplate rabbitTemplate,
        String payload) {
    rabbitTemplate.convertAndSend(
            "lab.ack.x", "work", payload);
}
~~~

Example sends:

~~~java
sendTestMessage(rabbitTemplate, "OK:1001");
sendTestMessage(rabbitTemplate, "INVALID:1002");
sendTestMessage(rabbitTemplate, "DOWNSTREAM_DOWN:1003");
~~~

Publishes must route into the source queue; if an exchange/binding is missing or the consumer starts before topology exists, results won't accurately reflect `defaultRequeueRejected`. If you also need to verify publishing, enable publisher confirms/returns separately.

### 19.3. Verification matrix

| Test | Config and error | Expected behavior | What to cross-check |
|---|---|---|---|
| **A** | AUTO, listener returns normally | Ack, no redelivery | Source queue drops by 1 |
| **B** | AUTO, default=true, normal exception | Requeues and may redeliver | `redelivered`, failure logs; stop test promptly |
| **C** | AUTO, default=false, normal exception | Rejects without requeue | DLQ grows by 1 if DLX is valid |
| **D** | AUTO, default=true, `AmqpRejectAndDontRequeueException` | No requeue | DLQ or discard per topology |
| **E** | AUTO, default=false, `ImmediateRequeueAmqpException` | Requeues despite default=false | Redelivery; avoid running infinitely |
| **F** | AUTO, default=true, fatal JSON error | `ConditionalRejectingErrorHandler` can reject without requeue | Container logs, DLQ, and cause chain |
| **G** | MANUAL, app calls `basicReject(tag,false)` | No requeue | DLX/DLQ |
| **H** | NONE, business exception | Cannot ask broker to requeue auto-acked delivery | Queue loses message, no consumer nack |
| **I** | Bounded retry, reject recoverer | Retries then rejects once exhausted | Attempts, backoff, DLQ |

To avoid runaway loops in B/E, keep test runs short, use latches/delivery counters in the consumer, or pause the container after a fixed number of attempts. When asserting attempt counts, count inside the **test listener** rather than relying on fixed sleep durations.

### 19.4. Writing reliable assertions

- For AUTO success, wait for listener completion rather than inspecting the queue immediately after publish.
- For DLQ tests, wait until the message actually appears, then inspect body and dead-letter headers.
- For requeue tests, log event ID and `redelivered` flag in a test listener; never let the same ID spin indefinitely.
- For MANUAL, assert channel/delivery tag matching and ensure settlement runs exactly once.
- For retries, compare observed handler attempts against configured max attempts and ensure the message eventually stops cycling back to the main queue.

## 20. Common design mistakes

### 20.1. "Default is true, so throwing always gives bounded retries"

**False.** `defaultRequeueRejected=true` requests requeue—it provides no backoff or attempt limit. An unrecoverable error can make the broker redeliver endlessly.

**Fix:** add a bounded retry policy, fatal classification, quarantine, and DLQ.

### 20.2. "Setting false means every failed message is safe in a DLQ"

**False.** Without matching DLX/binding/permissions, non-requeued messages can be dropped. Some dead-letter topologies also carry specific reliability caveats.

**Fix:** verify DLX end-to-end with integration tests and alert if DLQ routing fails.

### 20.3. Throwing an exception after manual ack

Once `basicAck` runs, throwing an exception afterward cannot "undo" the consumer acknowledgement. In `MANUAL`, duplicate settlement can trigger protocol errors.

**Fix:** pinpoint the business commit point, call ack **once** after success, and do not perform failure-prone critical work after acking if broker retry is expected.

### 20.4. Catching an exception only to log it

If the method returns normally in AUTO, the container may ack; business processing failed while the broker knows nothing about it.

**Fix:** rethrow properly classified errors or manage verified transactions/settlements.

### 20.5. Assuming every JSON error enters `@RabbitListener`

Conversion can fail before the method is invoked, meaning a `try/catch` inside the method never runs.

**Fix:** configure `ConditionalRejectingErrorHandler`, converters/type mappings, and a DLQ; monitor listener container logs.

### 20.6. Confusing publisher nack with consumer nack

Publisher confirm `nack` reports broker publish status, whereas consumer `basic.nack` is a delivery settlement action. The two sides have neither the same meaning nor the same scope.

**Fix:** name metrics/logs separately by publisher vs. consumer; correlate via correlation ID / event ID.

### 20.7. Retrying transient errors infinitely via `ImmediateRequeue`

A database outage can last for minutes. Immediate requeue simply hammers both the database and the broker.

**Fix:** exponential backoff, delayed retry queues, circuit breakers, and DLQ after threshold; preserve idempotency across redeliveries.

## 21. Self-check exercises

### Exercise 1 — Default true

`@RabbitListener` runs in `AcknowledgeMode.AUTO`, throws `IllegalStateException`, `defaultRequeueRejected=true`, with no custom error handler or retry. What usually happens?

**Suggested answer:** the container asks the broker to requeue the message. It can redeliver immediately; this flag alone imposes no retry limit or backoff.

### Exercise 2 — False with no DLX

Queue `orders.work.q` declares no DLX. The AUTO container sets `defaultRequeueRejected=false` and the listener fails. Does the message land in some default DLQ?

**Answer:** no. Without a DLX and valid route, a message rejected without requeue can be discarded; Spring never creates a DLQ automatically.

### Exercise 3 — Exception override

Container default=true, listener throws `AmqpRejectAndDontRequeueException`. Is it forced to requeue per configuration?

**Answer:** no. This exception requests not requeuing, overriding the default.

### Exercise 4 — `ImmediateRequeue`

Container default=false, listener throws `ImmediateRequeueAmqpException`. What happens and what should you watch out for?

**Answer:** the message is requested to requeue despite default=false. If the error persists, it can loop infinitely; add bounded retries and throttling.

### Exercise 5 — Fatal conversion

A producer sends syntactically invalid JSON causing the converter to throw `MessageConversionException` before the business listener runs. Why doesn't `defaultRequeueRejected=true` necessarily trigger infinite redelivery?

**Answer:** the default `ConditionalRejectingErrorHandler` can recognize conversion failures as fatal and convert them into reject without requeue to avoid a poison-message loop.

### Exercise 6 — Swallowing exceptions

In AUTO, a listener catches an exception, logs it, and returns. Can you expect the message to redeliver automatically?

**Answer:** no. The container sees the handler return normally and may ack. Propagate the error to the appropriate layer if work did not finish.

### Exercise 7 — MANUAL

A listener calls `basicAck(tag,false)` and then throws an exception. Can you call `basicNack(tag,false,true)` to put the message back?

**Answer:** no. The delivery is already settled; a second settlement is invalid and can close the channel.

### Exercise 8 — Retry and recoverer

An app wants to retry up to a fixed number of attempts with backoff, then dead-letter failing messages. Is setting `defaultRequeueRejected=true` sufficient?

**Suggestion:** no. Use bounded Spring Retry, a non-requeuing reject recoverer, and a valid DLX; test attempt counts, DLQ landing, and duplicate handling.

### Exercise 9 — Empty DLQ despite listener errors

A listener fails and a `RepublishMessageRecoverer` forwards failed messages to another exchange. Why doesn't the source queue's `x-dead-letter-exchange` DLQ grow?

**Suggested answer:** the recoverer publishes the message to the alternate route and finishes normally, causing the source delivery to be acked instead of broker-rejected/dead-lettered. Inspect the error exchange and publish confirms.

## 22. Production readiness checklist

- [ ] Verify whether the listener container uses `AcknowledgeMode.AUTO`, `MANUAL`, or `NONE`.
- [ ] Confirm the **effective `defaultRequeueRejected`** on the exact listener container/factory, rather than assuming from an unused property.
- [ ] Understand that default=true means **potentially looping requeue**, not bounded retry with backoff.
- [ ] Before enabling default=false, verify the DLX/DLQ path and handling policy for rejected messages.
- [ ] Classify errors into **permanent**, **transient**, and **unknown outcome**, with matching exceptions/error handlers.
- [ ] Use `AmqpRejectAndDontRequeueException` only when intentionally refusing requeue.
- [ ] Avoid overusing `ImmediateRequeueAmqpException` for potentially prolonged outages.
- [ ] Check `ConditionalRejectingErrorHandler` and version-specific fatal conversion/validation behavior.
- [ ] When using Spring Retry, define clear max attempts, backoff, recoverer, and attempt counting.
- [ ] When using manual ack, settle **once on the exact channel** and never leave messages unacked indefinitely.
- [ ] Ensure transactions and async listeners never ack before critical processing completes.
- [ ] Use stable event IDs and idempotent consumers to handle redeliveries and duplicates.
- [ ] Monitor ready/unacked counts, redelivery rate, consumer errors, exhausted retries, and DLQ depth.
- [ ] Test against real RabbitMQ for normal exceptions, fatal conversions, special exceptions, missing DLX, and broker reconnects.
- [ ] Cross-check Spring Boot/Spring AMQP/RabbitMQ versions, queue types, and dead-letter mechanics before production rollout.

## 23. Official references

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): business exceptions, `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException`, retry/recoverers.
- [Spring AMQP 3.2 — Resilience](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): 3.x reference for comparison.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler` and fatal exception strategies.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, `errorHandler`, and ack modes.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): message consumption rollbacks and requeue interactions.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): simple/direct listener properties by version.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): settlement semantics, ack/nack/reject, and publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering conditions, queue/policy setup, and caveats.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): impact of unacked deliveries on QoS and throughput.

**Key takeaway:** For an AUTO listener, `defaultRequeueRejected=true` normally makes business exceptions **return messages to the queue**; setting `false` normally triggers **reject without requeue**, reaching a DLQ only when the queue has a valid dead-letter route. Two special exceptions can override that choice, and `ConditionalRejectingErrorHandler` can stop redelivery for fatal errors before the listener even runs. For reliable asynchronous processing, combine bounded retries, verified DLX/DLQ routing, proper acknowledgement modes, and idempotent consumers—never rely on a single flag alone.
