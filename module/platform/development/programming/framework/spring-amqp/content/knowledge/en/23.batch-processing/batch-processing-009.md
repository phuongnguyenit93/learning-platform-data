# Retry, Recoverer, and Failed Messages in a Batch

## 1. Problem: One Failing Element Can Affect the Whole Batch

In Spring AMQP, batch processing helps group multiple messages to reduce calls to databases or external services. For example, an invoicing system receives ledger update requests:

```text
Received batch: [INV-101, INV-102, INV-103, INV-104, INV-105]

INV-101 -> processed successfully
INV-102 -> processed successfully
INV-103 -> data error: negative amount
INV-104 -> not yet processed
INV-105 -> not yet processed
```

If the listener throws an exception on `INV-103`, the application must decide:

1. Retry **the entire batch**, only `INV-103`, or only the unfinished elements?
2. Will the two elements that already succeeded execute again?
3. Once retries are exhausted, what data will the **recoverer** receive and how will it handle the failing element?
4. Should error details go to a dead-letter queue (DLQ), an error exchange, or a results table?
5. When is it safe to ACK/NACK messages without losing work or duplicating processing?

**There is no single right answer for every batch.** The retry and recovery mechanism depends first on whether the batch was created on the **producer** or on the **consumer**. That determines how Spring AMQP sees the messages inside RabbitMQ.

This lesson belongs to the **Batch Processing** topic of the **SPRING_AMQP** module: combining `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgments, retries, dead-lettering, and system observability for reliable asynchronous processing.

## 2. Two Batch Types to Distinguish Before Configuring Retry

### 2.1. Consumer-created batch: multiple independent RabbitMQ messages

The producer sends each message separately: `INV-101`, `INV-102`, `INV-103`. The listener container receives the deliveries and aggregates them into a `List<Message>` for the `@RabbitListener` method.

Example:

```text
RabbitMQ queue
    ├── delivery A: INV-101
    ├── delivery B: INV-102
    └── delivery C: INV-103
                      │
                      ▼
@RabbitListener(List<Message>) receives [A, B, C]
```

The three elements correspond to **three broker deliveries**, with independent delivery tags and ACK states at the RabbitMQ layer. However, when writing a callback accepting `List<Message>`, the framework does not automatically know that the business operation at index 2 was the sole failing element.

### 2.2. Producer-created batch: one RabbitMQ message containing multiple elements

The producer uses Spring AMQP batching to pack multiple payloads into **one physical record sent through RabbitMQ**, typically using the `springBatchFormat` header. The consumer can de-batch the record into multiple Java elements for processing.

```text
RabbitMQ queue
    └── one physical delivery, containing [INV-101, INV-102, INV-103]
                                   │
                                   ▼
@RabbitListener(List<Message>) receives [A, B, C]
```

In this case, the broker sees **one delivery**, so broker-level rejection or dead-lettering affects **the entire physical batch**. You cannot ask the broker to NACK only element `INV-103` inside a payload already packed into one physical message.

### 2.3. Comparison Table

| Criterion | Consumer-created batch | Producer-created batch |
|---|---|---|
| At the broker | Multiple independent messages/deliveries | One physical message containing multiple elements |
| How it is formed | `consumerBatchEnabled=true` on `SimpleMessageListenerContainer` | Producer uses batching mechanism; consumer receives and de-batches |
| Elements passed to listener | Bounded by `batchSize` and collection wait time, with exceptions when mixed with producer batches | Number of elements inside the producer's batch message |
| Broker ACK/NACK | Separate delivery tags exist, yet the batch callback does not isolate business errors by default | Broker acknowledges or rejects the physical message |
| Default retry/recoverer | **Not recommended** to attach a retry interceptor to a batch listener expecting automatic per-element isolation | Can retry/recover the whole physical batch; recoverer must support batches |
| Risk on partial batch failure | Items already written to DB may re-execute | Other elements in the same message may be reprocessed |

**Spring AMQP rule:** official documentation does not recommend configuring retries for **consumer-created batches** because after retries are exhausted, the framework lacks sufficient information to automatically recover the exact offending message. For **producer-created batches**, the whole physical message can be recovered; a batch listener's recoverer must implement the `MessageBatchRecoverer` interface.

Also, `batchSize` used to control message aggregation on the container does not mean the producer created a physical batch message. Confusing the two concepts easily leads to misconfigured retries.

## 3. What Happens When One Element Throws an Exception?

Suppose the listener iterates sequentially:

```java
for (Message message : messages) {
    invoiceService.apply(message); // throws error on the third element
}
```

If `INV-101` and `INV-102` committed to the DB individually before `INV-103` failed, retrying the callback or redelivering the whole batch can cause the first two elements to run a second time.

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant L as Batch listener
    participant D as Database
    Q->>L: Delivery [101,102,103,104]
    L->>D: Commit 101
    L->>D: Commit 102
    L->>D: Apply 103
    D--xL: ValidationException
    L-->>Q: Listener fails
    Note over Q,L: Requeue/reject per ACK mode and error policy
    Q->>L: May redeliver items from the failed batch
    L->>D: 101 and 102 may execute again
```

**Retries do not roll back already-committed side effects.** To achieve atomicity across the whole batch, changes must share a real transaction with guaranteed rollback, or the application must provide compensation. RabbitMQ acknowledgments and DB transactions do not automatically create an atomic distributed transaction.

Each error-handling option carries trade-offs:

| Choice | What it achieves | Risks to control |
|---|---|---|
| Throw exception to retry batch | Preserves "all-or-nothing" handling at the callback layer | Re-runs elements that already produced side effects; batch stalls on one poison message |
| Continue other elements then ACK batch | Prevents one bad element from blocking all others | Must durably persist failures/pending retries before ACKing; merely logging and skipping loses data |
| Split into a per-message listener | Retry/recoverer and DLQ align with individual delivery boundaries | Changes how throughput is optimized; can still batch at the downstream DB layer |
| Treat the entire batch as one business unit | Can retry/reject the whole producer batch | Cannot ask broker to NACK just one element inside a physical message |

## 4. Illustrating Consumer-Created Batches and Error-Handling Limits

### 4.1. Configuring a list-receiving listener

The example uses Spring Boot with `spring-boot-starter-amqp`, a valid RabbitMQ connection, and an existing `invoice.batch.in` queue. `SimpleRabbitListenerContainerFactory` below aggregates up to 10 deliveries before invoking the listener (batches may be smaller on timeout).

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerBatchConfig {

    @Bean("consumerBatchFactory")
    SimpleRabbitListenerContainerFactory consumerBatchFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchSize(10);
        factory.setReceiveTimeout(1_000L);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Only choose requeue=false when the queue has a DLX and matching error policy.
        // This example keeps the container's default behavior to observe the risk.
        return factory;
    }
}
```

In Spring's `AcknowledgeMode.AUTO`, the container ACKs after the listener succeeds or handles exceptions per its error policy. This is not `AcknowledgeMode.NONE` (RabbitMQ auto-ack). With a batch callback, actual ACK/NACK operations may span multiple deliveries depending on container and configuration.

Since Spring AMQP 3.x, enabling `consumerBatchEnabled` on the factory also enables `batchListener`; the example sets both so the intent is clear and readable. `consumerBatchEnabled` requires a compatible de-batching mode; the factory enforces this constraint.

### 4.2. A listener that easily causes duplicate-processing bugs

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceBatchListener {

    private final InvoiceService invoiceService;

    public InvoiceBatchListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(
        queues = "invoice.batch.in",
        containerFactory = "consumerBatchFactory"
    )
    public void onBatch(List<Message> batch) {
        for (Message message : batch) {
            String invoiceId = new String(
                message.getBody(), StandardCharsets.UTF_8
            );
            invoiceService.apply(invoiceId);
        }
    }
}
```

`InvoiceService` is a business service you must implement yourself; if transactions are used, define commit scope clearly. If `apply` commits for the first two elements and the third throws an exception, the callback stops right there. Which messages get redelivered, rejected, or dead-lettered depends on ACK mode, container, and error policy.

**Do not** attach a `RetryInterceptorBuilder.stateless()` to this consumer batch factory expecting the framework to know `INV-103` is the failing element and route only that element to the DLQ. Spring AMQP documentation warns that such precise automatic recovery is not possible out of the box.

In particular, where duplicate prevention is required, merely logging the failing index and throwing an exception **is not enough** for the broker to separate per-element states. If you need per-record retries, reorganize the processing boundary.

## 5. Recommended Approach When Each Message Has Its Own Fate: Per-Delivery Retry

If invoices are independent, a simpler and safer design is **handling each RabbitMQ message in its own callback**. You can still batch DB writes in the persistence layer when needed, while keeping errors and recovery on the message-receiving path cleanly bounded.

### 5.1. Exchange, Queue, Dead-Letter Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceTopology {
    static final String IN = "invoice.batch.in";
    static final String DLX = "invoice.batch.dlx";
    static final String ERROR_QUEUE = "invoice.batch.error";
    static final String ERROR_KEY = "invoice.failed";

    @Bean("invoiceInbound")
    Queue invoiceInbound() {
        return QueueBuilder.durable(IN)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(ERROR_KEY)
                .build();
    }

    @Bean("invoiceDeadLetterExchange")
    DirectExchange invoiceDeadLetterExchange() {
        return new DirectExchange(DLX);
    }

    @Bean("invoiceErrorQueue")
    Queue invoiceErrorQueue() {
        return QueueBuilder.durable(ERROR_QUEUE).build();
    }

    @Bean
    Binding invoiceErrorBinding(
        @Qualifier("invoiceErrorQueue") Queue errorQueue,
        @Qualifier("invoiceDeadLetterExchange") DirectExchange dlx) {
        return BindingBuilder.bind(errorQueue)
                .to(dlx)
                .with(ERROR_KEY);
    }
}
```

This example creates the inbound queue and the error queue. Messages can be sent to the inbound queue via the default exchange using routing key `invoice.batch.in`:

```java
rabbitTemplate.convertAndSend("", "invoice.batch.in", "INV-103");
```

When a message is **rejected without requeue**, RabbitMQ dead-letters it to the declared exchange and routing key. Without an appropriate DLX/binding target, you cannot guarantee failed messages remain in a DLQ.

### 5.2. Configuring Bounded Retries and Recoverer

The following example targets Spring AMQP 3.x. It uses **stateless retry**: the container retries calling the listener up to three times within the same processing cycle; if it still fails, the recoverer throws an exception requesting rejection without requeue.

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceSingleMessageRetryConfig {

    @Bean("singleMessageRetryFactory")
    SimpleRabbitListenerContainerFactory singleMessageRetryFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(250, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
        );

        return factory;
    }
}
```

To run this example, the project needs compatible Spring AMQP and Spring Retry libraries; retry configuration API names can change across version lines, so check the version you use.

Configuration meaning:

- `maxAttempts(3)`: at most three listener invocations, **including the initial attempt**; not three retries plus the initial call.
- `backOffOptions(250, 2.0, 2_000)`: exponentially increasing wait intervals in milliseconds, capped at a maximum.
- `RejectAndDontRequeueRecoverer`: once attempts are exhausted, throws `AmqpRejectAndDontRequeueException` so the container rejects the message without requeue; with a suitable DLX, the broker routes it to the DLQ.
- Do not enable `consumerBatchEnabled=true` on this factory; the goal is independent retry/recovery decisions per delivery.

**Note:** the sample retries exceptions unconditionally for simplicity. In production, classify errors: permanent data defects should reach error handling early, while transient infrastructure errors deserve retries. Also cap total duration, monitor backoff, and avoid blocking consumer threads for too long.

### 5.3. Listener Processing Each Message

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceSingleMessageListener {
    private final InvoiceService invoiceService;

    public InvoiceSingleMessageListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(
        queues = InvoiceTopology.IN,
        containerFactory = "singleMessageRetryFactory"
    )
    public void handle(Message message) {
        String invoiceId = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        invoiceService.applyIdempotently(invoiceId);
    }
}
```

`applyIdempotently` is a sample business method: implement the DB write with a **unique ID** and duplicate-prevention constraint. For an invalid invoice, that delivery alone goes through retries and eventually enters the DLQ; other invoices do not automatically share its fate.

**The two listeners in section 4 and section 5 are alternatives on the same queue.** During practice, enable only one at a time so RabbitMQ does not split deliveries between two consumers with different handling logic.

## 6. Recoverer: What Happens After Retries Are Exhausted?

In Spring AMQP, the retry interceptor re-invokes the listener per policy. Once max attempts are exhausted, **MessageRecoverer** decides how to finalize the failing message.

| Recovery approach | Meaning | Relationship with ACK/DLQ |
|---|---|---|
| Retry interceptor's default recoverer | Logs a warning and treats the message as recovered | If the recoverer returns normally, the message may be ACKed; it does not automatically traverse the broker's DLX |
| `RejectAndDontRequeueRecoverer` | Throws a non-requeue exception | Broker rejects; if the queue has a DLX, it can dead-letter |
| `RepublishMessageRecoverer` | Publishes the failed message to a chosen exchange/routing key with exception metadata | Once recovery publish is treated as successful, the original is ACKed; this is an **application republish**, not a broker DLX |
| `RepublishMessageRecovererWithConfirms` | Republish variant that tracks broker confirms | Reduces risk of assuming recovery succeeded when publish fails, yet still requires checking ACK, returns, and routing |
| `MessageBatchRecoverer` | Interface for batch listeners | Receives `List<Message>` and cause; recovers the entire batch per application logic |

### 6.1. Default recoverer can make failures "vanish" from the queue

Suppose the retry interceptor tries three times and then calls a recoverer that **logs and returns normally**. The container may ACK the message as recovered, leaving no durable error record for reprocessing. Therefore, **never use a log-only recoverer** if your business contract requires every failed message to be saved to a DLQ or error store.

To have the broker dead-letter the original message, the recoverer must emit an appropriate rejection signal (e.g., `RejectAndDontRequeueRecoverer`) and the queue must have a DLX.

### 6.2. RepublishMessageRecoverer is another branch

Illustrative example for a **single-message listener**:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;

// Used to replace the recoverer in the advice chain; do not use simultaneously
// with RejectAndDontRequeueRecoverer on the same interceptor.
var republishRecoverer = new RepublishMessageRecoverer(
        rabbitTemplate,
        "invoice.error.exchange",
        "invoice.error"
);

var advice = RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .recoverer(republishRecoverer)
        .build();
```

The exchange/routing key above must be declared and verified beforehand; the snippet only illustrates swapping the configuration, not creating topology. This recoverer can add headers such as `x-exception-message`, `x-exception-stacktrace`, `x-original-exchange`, and `x-original-routingKey` for diagnostics.

Distinguish clearly:

- **Broker DLX:** the broker routes the original message away upon rejection, expiration, or other dead-letter conditions.
- **Application republish:** the application actively sends another message to an error exchange; if recovery succeeds, the original delivery may be ACKed.

If losing error records during publish glitches is unacceptable, configure publisher confirms/returns and handle publish failures. `RepublishMessageRecovererWithConfirms` supports waiting for confirmations, though **confirms do not replace verifying bindings/routing, original ACKs, and idempotency**.

## 7. Retry and MessageBatchRecoverer with Producer-Created Batches

With a **producer-created batch**, the broker only sees one physical delivery; retrying the whole batch makes sense when its elements form a single unit of work, or when all operations are idempotent.

Spring AMQP requires a batch listener recoverer to implement `org.springframework.amqp.rabbit.retry.MessageBatchRecoverer`, with callback:

```java
void recover(List<Message> messages, Throwable cause);
```

The example below illustrates **another configuration**, tailored for producer-created batches. When attempts run out, it logs the batch size and rejects the physical record so RabbitMQ dead-letters **the entire** batch. This assumes the producer used a Spring AMQP-supported batching format and the inbound queue has a DLX.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.MessageBatchRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProducerBatchRetryConfig {
    private static final Logger log =
            LoggerFactory.getLogger(ProducerBatchRetryConfig.class);

    @Bean("producerBatchRetryFactory")
    SimpleRabbitListenerContainerFactory producerBatchRetryFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        // Do not enable consumerBatchEnabled: batch is producer-created.

        MessageBatchRecoverer recoverer = (messages, cause) -> {
            log.error("Producer batch failed, size={}",
                    messages.size(), cause);
            throw new AmqpRejectAndDontRequeueException(
                    "Producer batch cannot be processed", cause);
        };

        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(200, 2.0, 2_000)
                .recoverer(recoverer)
                .build()
        );
        return factory;
    }
}
```

Corresponding listener:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ProducerBatchInvoiceListener {
    private final InvoiceService invoiceService;

    public ProducerBatchInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(
        queues = "invoice.batch.in",
        containerFactory = "producerBatchRetryFactory"
    )
    public void handle(List<Message> batch) {
        for (int i = 0; i < batch.size(); i++) {
            String id = new String(
                batch.get(i).getBody(), StandardCharsets.UTF_8
            );
            invoiceService.applyIdempotently(id);
        }
    }
}
```

**Meaning of the limitation:** the example above does not put only the failing index into the DLQ. The whole physical message is rejected; the producer batch must be stored or reprocessed as a unit. If you want to recover only the third element, you must design an extra unpacking, state-tracking, and per-message republishing mechanism with the required delivery guarantees.

A solid way to record the failure location is throwing an **application-defined business exception** carrying `index`, `recordId`, and `batchId`. The recoverer inspects that metadata in the exception chain to log or build an error report. The `index` field serves **diagnostics and recovery logic**; it does not give RabbitMQ the ability to NACK a single element inside a physical delivery.

Do not confuse **Spring Kafka**'s `BatchListenerFailedException`/`DefaultErrorHandler` to extrapolate Spring AMQP behavior: the two platforms have different receive and acknowledgment models.

## 8. Designing "Failed Messages in a Batch"

A log like `Batch failed` is rarely enough: when a batch has 500 elements, operators need to know which element broke, how many attempts ran, and how to reprocess it.

Distinguish three kinds of data:

1. **Original failing message:** payload and headers received from RabbitMQ; retained for safe recovery or replay.
2. **Error report:** standardized business error description containing `batchId`, `recordId`, `index`, `errorCode`, timestamp, and retryability.
3. **Per-element status:** succeeded/pending retry/permanent failure; must be durably persisted if the consumer plans to ACK the batch despite failing elements.

### Example JSON Error Report

```json
{
  "schemaVersion": 1,
  "batchId": "batch-20261126-001",
  "recordId": "INV-103",
  "index": 2,
  "sourceQueue": "invoice.batch.in",
  "errorCode": "INVALID_AMOUNT",
  "errorType": "VALIDATION",
  "retriable": false,
  "attempt": 3,
  "message": "Invoice amount must be non-negative",
  "occurredAt": "2026-11-26T03:00:00Z",
  "traceId": "trace-019d"
}
```

This is an **application-defined example schema**, not JSON generated by Spring AMQP. `index` here is the 0-based index in the callback list. `attempt` must come from the retry policy or a reliable source; **RabbitMQ's `redelivered` flag is not a retry counter**.

Error records can also include: whether the error is fixable, message ID, original exchange, routing key, consumer instance, and processing duration. Limit personal data, tokens, full stack traces, and sensitive payloads inside error events; technical details can be stored securely in observability systems.

### Distinguishing Error Headers

| Source | Data to know | Notes |
|---|---|---|
| RabbitMQ dead-letter | `x-death` and metadata on dead-letter reason/route | Present only when the broker performs dead-lettering; absent if the application republishes |
| `RepublishMessageRecoverer` | `x-exception-message`, `x-exception-stacktrace`, `x-original-exchange`, `x-original-routingKey` | Trace metadata added by Spring AMQP on republish; subject to header size limits |
| Application | `batchId`, `recordId`, `index`, business error code, attempt count, status | Must be defined and kept consistent across send/recording |

Avoid relying on `deliveryTag` as a global ID: delivery tags only have meaning on the receiving channel and change whenever a delivery is redelivered.

### If You Want to "Skip Failing Elements and Keep Running"

You can wrap each element in `try/catch` and collect failures:

```java
List<Failure> failures = new ArrayList<>();

for (int i = 0; i < batch.size(); i++) {
    try {
        process(batch.get(i));
    } catch (PermanentBusinessException ex) {
        failures.add(Failure.from(batch.get(i), i, ex));
    }
}

// WARNING: returning normally here lets the container ACK the entire batch.
// Safe only when every Failure has been durably persisted with an independent
// recovery path before the callback finishes successfully.
```

This snippet **only illustrates control logic**; types `Failure`, `PermanentBusinessException`, and `process` are application-defined. Merely collecting errors in memory and returning normally causes failed messages to be ACKed without reaching the DLQ. To keep processing without losing work, persist failures/pending retries to durable storage; account for crashes between persisting errors and ACKing, plus duplicate writes. A transactional outbox, idempotent inbox, or per-message processing will make the design much cleaner.

## 9. Choosing Retry Strategy by Error Type

| Error category | Examples | Strategy |
|---|---|---|
| Permanent data error | Missing required field, invalid JSON schema, invalid value | Do not retry indefinitely; route to DLQ/error store with a fix-and-replay mechanism |
| Transient infrastructure error | DB timeout, network blip, HTTP 503 | Bounded retries with backoff; move to recovery flow after threshold |
| Rate-limit / throttling error | HTTP 429, exhausted connection pool | Throttle load, backoff/jitter, tune concurrency/prefetch |
| Retryable contention error | Optimistic locking, lock timeout | Short controlled retries, idempotency |
| Uncertain side-effect error | Payment API times out after potentially charging | Check status by business ID before retrying |
| Code/config bug | Wrong converter, missing bean, missing binding | Stop/alert, fix configuration; blind retries just repeat the failure |

**Three levels to distinguish:**

- **Listener retry:** re-invokes the handler method within the same receive cycle via `RetryOperationsInterceptor`/Spring Retry.
- **Broker redelivery:** broker re-emits the message on reject with requeue or consumer disconnect prior to ACK.
- **Delayed retry:** message routes through a delay/TTL/DLX topology or a dedicated scheduler.

Attempt counts across levels can multiply/compound. Setting `maxAttempts=3` on the listener **does not** prevent the broker from redelivering repeatedly if requeued afterward. The design must have a hard upper bound so poison messages cannot consume resources endlessly.

## 10. ACK, NACK, and Batch Lifecycle

Misconceptions to avoid:

- `AcknowledgeMode.AUTO` in Spring AMQP means **the container manages consumer ACKs** based on listener outcomes, not RabbitMQ auto-ack (which corresponds to `NONE`).
- `basicAck(tag, true)` in RabbitMQ confirms **multiple deliveries on the same channel** up to the specified tag. Do not use it loosely when elements/batches complete at different times.
- With **producer-created batches**, all elements live inside one broker delivery; rejecting part of a physical batch is not available at the broker.
- With **consumer-created batches**, deliveries have separate tags, yet the framework's batch callback and retry/recoverer do not turn a failing index into per-record rollback/ACK.
- NACK with `requeue=false` only leads to a DLQ when the queue has dead-letter configuration and the message can be routed; otherwise, the message can be dropped.
- ACKing after DB commit does not completely eliminate duplicate processing: the consumer can crash **between DB commit and broker ACK**.

### Redelivery and Idempotency Timeline

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Database
    Q->>C: Deliver INV-101
    C->>DB: Apply INV-101 and commit
    DB-->>C: Success
    C--xQ: Consumer crashes before ACK
    Q->>C: Redeliver INV-101 (new consumer)
    C->>DB: Check idempotency key
    DB-->>C: Already processed
    C->>Q: Safe ACK
```

A stable `recordId`, database unique constraints, and idempotent operations are foundational. Never use a batch `index` as a business identifier because ordering can shift when batches are re-formed.

## 11. System Observability and Troubleshooting

When a batch contains failing elements, logs should capture **batch ID, element count, failing element, error code, batch type, attempt count, recoverer outcome, exchange/routing key, and consumer instance**. With consumer-created batches, remember one callback can correspond to multiple deliveries; counting failed batches does not accurately reflect how many messages failed.

| Symptom | Possible causes | What to inspect |
|---|---|---|
| Whole batch re-runs due to one failing invoice | Batch-scoped retry/requeue | Producer batch or consumer batch? Were side effects already committed? |
| One bad element vanishes instead of entering DLQ | Listener swallowed exception, recoverer only logged, or missing DLX | Error-handling code, recoverer, queue arguments/policies |
| After enabling retries, invoices are double-written | Per-element commits occurred before batch failed | Idempotency keys, DB transactions, delivery counts |
| Same batch keeps returning with the same error | Default requeue or unbounded broker-level retry | `defaultRequeueRejected`, `x-death`, retry policy |
| DLQ receives a binary blob instead of the bad element | Producer-created batch is one physical message | `springBatchFormat` header, how the producer packs batches |
| Recoverer receives unexpected data type | Single-message `MessageRecoverer` attached to a batch listener | `MessageBatchRecoverer` and retry scope |
| Error messages lack business reason | Only raw payload saved, no error report | `batchId/recordId/errorCode` schema, correlation |
| Hard-to-reproduce errors appear after scaling consumers | Prefetch, concurrency, batch grouping alter ordering | Consumer count, batch size, receive and commit ordering |

Metrics to track: `messages_ready`, `messages_unacknowledged`, throughput, batch processing latency, succeeded/failed element counts, retry rate, recoverer invocation count, DLQ depth, DLQ dwell time, and successful replay counts.

Configure alerts when error queues grow steadily or when a single `recordId` hits repeated identical errors. Never automatically feed messages from a DLQ back into the inbound queue endlessly without fixing the root cause or bounding replays.

## 12. Hands-On Exercises

### Exercise 1 — Observing whole-batch retries

Use `consumerBatchFactory` to receive five messages `INV-101` through `INV-105`. Simulate `INV-103` throwing a data error. Record how many times `apply` runs per `recordId`. Observe how requeuing/reprocessing affects already-succeeded messages, and explain why idempotency is required.

### Exercise 2 — Switching to single-message retry

Disable the consumer batch listener and enable `singleMessageRetryFactory` from section 5. Re-send the invoices with `INV-103` always failing. Verify each listener invocation handles one delivery and the final failure moves to `invoice.batch.error` when the DLX is active.

### Exercise 3 — Default recoverer vs. reject recoverer

In a test environment, replace `RejectAndDontRequeueRecoverer` with a recoverer that only logs and returns normally. Observe the message after retries exhaust. Contrast that with a recoverer throwing a non-requeue exception. Explain why logging alone cannot replace durable error persistence.

### Exercise 4 — Producer-created batch

Use producer batching to create one physical message holding three invoices, configure `producerBatchRetryFactory`, and fail the second element. Observe retries operating on the entire physical message unit. Inspect the DLQ content and explain why there is no per-element NACK operation.

### Exercise 5 — Structured error report

Define an error record with `batchId`, `recordId`, `index`, `errorCode`, `retriable`, `attempt`, and `occurredAt`. Persist an error record durably; verify no sensitive information is logged and delivery tags are not used as business IDs.

### Exercise 6 — Crash after commit

Simulate `INV-101` committing to the DB while the consumer disconnects before ACKing. Have RabbitMQ redeliver the message, then use a unique constraint/idempotency key to guarantee the DB does not double-write. Compare results before and after enabling deduplication.

## 13. Self-Check Questions

1. Why do two callbacks both accept `List<Message>`, yet one batch type involves multiple RabbitMQ deliveries while the other has only one?
2. Why does Spring AMQP discourage attaching a retry interceptor to a **consumer-created batch**?
3. Does a recoverer that only logs and returns guarantee the failing message enters the DLQ?
4. How do `RejectAndDontRequeueRecoverer` and `RepublishMessageRecoverer` differ in how the failing message is routed?
5. If the DB already committed `INV-101` before `INV-103` failed, what protection does a batch-wide retry require?
6. Can `index` inside a batch list replace `recordId` for deduplication?
7. A producer-created message contains 100 elements; when rejecting at the broker, can you dead-letter only the 57th element?
8. Which fields should be recorded so operators can locate the exact broken element and decide whether to retry it?

## Key Takeaways

- **Identify the batch type before choosing retries:** consumer-created batches have multiple deliveries; producer-created batches are typically one broker message holding multiple elements.
- Spring AMQP **does not recommend** configuring retries on consumer-created batches expecting the recoverer to pinpoint the failing element automatically. Batch listeners using retries need `MessageBatchRecoverer` and a strategy aligned with the batch unit.
- When each message needs independent retry/DLQ handling, prefer a **per-delivery listener**, combining bounded retries, a reject-and-don't-requeue recoverer, and a DLX.
- Error reports should include **batchId, recordId, index, errorCode, error type, attempt count, and timestamp**; logging does not replace durable error storage.
- Never treat retries, ACKs, or DLQs as an exactly-once guarantee. Apply idempotency, transactions, publisher confirms when republishing, and comprehensive observability for reliable Spring AMQP systems.

## References

- [Spring AMQP — Retry with Batch Listeners and MessageRecoverer](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html)
- [Spring AMQP — Batched Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html)
- [Spring AMQP — Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
