# Different Limits Between SMLC and DMLC

In Spring AMQP, both `SimpleMessageListenerContainer` (**SMLC**) and `DirectMessageListenerContainer` (**DMLC**) receive messages from RabbitMQ and pass them to `@RabbitListener`. However, their **batch processing capabilities are not identical**. Some properties create true batches for the listener, some only reduce ACK transmissions, and others merely unpack batches previously packed by the producer. Choosing the wrong container or misinterpreting a setting can keep the listener from receiving a `List` as expected, batch ACKs unintentionally, or inflate redelivery volume after a failure.

This lesson belongs to the **Batch Processing** chapter of the **SPRING_AMQP** module. We will contrast the limits of SMLC and DMLC when integrating RabbitMQ via queues, exchanges, bindings, `RabbitTemplate`, and `@RabbitListener`; then build sample configurations and verify ACKs, transactions, retries, and dead-lettering for reliable asynchronous processing.

## 1. First, Distinguish Three Types of "Batch"

| Mechanism | Who groups? | What does RabbitMQ deliver? | Does the listener necessarily receive a `List`? |
|---|---|---|---|
| **Producer-created batch** | Publisher, e.g., `BatchingRabbitTemplate` | One *physical AMQP message* containing multiple logical elements, with batch metadata | No. It can be split to invoke per element or passed once to the listener as a `List` |
| **Consumer-created batch** | Listener container aggregates **separate** messages received from the broker | Multiple separate physical deliveries, each with its own tag | Yes, if `consumerBatchEnabled` is enabled and the listener supports batches |
| **ACK batching** | Listener container defers/batches acknowledgments | Still receives each physical delivery | **No**. The listener may still be invoked one message at a time |

Key point to remember: **batching ACKs ≠ batching payloads for joint processing**. Configuring "20 messages per ACK" does not mean the `@RabbitListener` method receives a `List` of 20 messages. Conversely, when a publisher packs 20 elements into **one** AMQP message, the broker has only **one delivery tag** for that entire bundle.

Suppose a publisher sends three messages `A`, `B`, `C` consecutively. With consumer batching, SMLC can call:

~~~text
RabbitMQ: A[tag=1]  B[tag=2]  C[tag=3]
SMLC:     aggregates [A, B, C] --> listener(List<Message>)
~~~

If the publisher sends one envelope containing three elements:

~~~text
RabbitMQ: [A|B|C][tag=1]  (one physical message)
SMLC/DMLC: de-batch --> A, B, C (or listener(List<Message>))
~~~

The two forms differ in delivery tag count, ACK scope, and retry impact.

## 2. SMLC and DMLC Architecture

### SMLC: Independent consumer threads, with a message aggregation step

SMLC takes deliveries from the RabbitMQ client thread, places them into an internal queue, and processes them on consumer-dedicated threads. This intermediate layer supports waiting for and aggregating multiple deliveries into a consumer-side batch. The container can initialize an initial consumer count, scale consumers up/down based on activity, and perform acknowledgments/transactions according to `batchSize`.

### DMLC: Invokes the listener on the RabbitMQ client thread

DMLC invokes the listener directly on threads managed by the RabbitMQ client. This avoids a thread handoff, handles changing the listened queue set more efficiently, and configures consumer count **per queue**. In return, DMLC **does not provide SMLC's `consumerBatchEnabled` and `batchSize`**. It provides `messagesPerAck` to reduce acknowledgments and can still unpack producer-created batches.

~~~mermaid
flowchart TB
    subgraph S["SMLC"]
      S1["RabbitMQ client delivery"] --> S2["Internal queue"]
      S2 --> S3["Consumer thread"]
      S3 --> S4{"consumerBatchEnabled?"}
      S4 -->|"Yes"| S5["Aggregate up to batchSize physical messages"]
      S4 -->|"No"| S6["Dispatch one message at a time"]
      S5 --> S7["@RabbitListener receives List"]
      S6 --> S8["@RabbitListener receives single message"]
    end
    subgraph D["DMLC"]
      D1["RabbitMQ client delivery"] --> D2["Invoke listener directly"]
      D2 --> D3["@RabbitListener receives single message"]
      D3 --> D4["messagesPerAck: batches ACK, not payloads"]
    end
~~~

The diagram illustrates **separate messages from the broker**. For **producer-created batches**, both containers support de-batching; that path does not belong to the `consumerBatchEnabled` branch.

## 3. Limits Table: Which Feature Belongs to Which Container?

| Capability / property | SMLC | DMLC | Design consequence |
|---|---|---|---|
| Aggregate separate broker deliveries into a `List` | **Yes**, `consumerBatchEnabled` | **No** | Need to process 10–50 separate messages in one callback: choose SMLC |
| `batchSize` | **Yes** | **No** | In SMLC, affects consumer batch size, ACK frequency, and transactions depending on mode |
| `receiveTimeout`, `batchReceiveTimeout` when batching | **Yes** | **No** | SMLC can return a partial batch when messages are insufficient |
| `messagesPerAck`, `ackTimeout` | Not used in DMLC's way | **Yes** | DMLC reduces ACK count while still invoking the listener per delivery |
| De-batching producer-created batches | **Yes** | **Yes** | DMLC can still support a batch listener for producer-created batches |
| `batchListener = true` with `List` input | **Yes** | **Yes** for producer-created batches | Specifies adapter style; does not by itself enable aggregating separate messages |
| AMQP transactions (`channelTransacted`) | **Yes** | **Yes** | However, DMLC's `messagesPerAck` **cannot be used with a transacted channel** |
| Batch multiple messages into one AMQP commit via `batchSize` | **Yes** | **No** | With DMLC, each message is ACKed/committed in its own transaction |
| `concurrentConsumers` / `maxConcurrentConsumers` and autoscaling | **Yes** | **No** | DMLC uses `consumersPerQueue`, adjustable programmatically |
| `consumersPerQueue` | No | **Yes** | DMLC sets consumer count per queue |
| Add/remove queues at runtime | Yes, often requires restarting affected consumers | Yes, with less disruption to consumers of other queues | DMLC is convenient when the queue list changes dynamically |
| Listener method returning a reply when receiving a `List` batch | **Not supported in batch listeners** | **Not supported in batch listeners** | With multiple inputs, there is no clear way to pair a single reply with each request |

**Do not conclude "DMLC does not support batching" in an absolute sense.** What is accurate is that DMLC **does not aggregate multiple separate physical deliveries into a consumer-side batch**. It still understands producer-packed batches and still offers ACK optimization.

## 4. SMLC: Configuring Consumer-Side Batching

Suppose business logic must batch-write invoices: the publisher sends individual events to `billing.work.x` with routing key `billing.created`, bound to `billing.work.q`. The consumer wants to call a DAO in batches to reduce database overhead.

Java configuration example (compatible with Spring AMQP **3.1.2+** for the `batchReceiveTimeout` property):

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BatchListenerConfiguration {

    @Bean("consumerBatchFactory")
    SimpleRabbitListenerContainerFactory consumerBatchFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        // Enable receiving a List of separate messages from the broker.
        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchSize(20);

        // Return a partial batch under low traffic.
        factory.setReceiveTimeout(200L);
        factory.setBatchReceiveTimeout(1_000L);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(40);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
~~~

Listener receiving data as a list:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingBatchListener {
    private final BillingService billingService;

    public BillingBatchListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
            queues = "billing.work.q",
            containerFactory = "consumerBatchFactory")
    public void handle(List<Message> batch) {
        List<String> events = batch.stream()
                .map(m -> new String(m.getBody(), StandardCharsets.UTF_8))
                .toList();

        billingService.saveAll(events); // Throws if the whole batch fails.
    }
}
~~~

`BillingService.saveAll` is a hypothetical business method that must be implemented in the application. Converting the body to `String` is for illustration only; production code should validate schemas and use an appropriate `MessageConverter`. `List<org.springframework.amqp.core.Message>` grants access to headers and delivery tags; if declaring `List<Invoice>` with an appropriate converter, the method receives converted payloads.

**Meaning of each setting:**

1. `batchListener(true)`: selects the listener adapter that receives a list. In Spring AMQP **3.0+**, `consumerBatchEnabled(true)` on the factory also auto-enables batch listener mode; declaring both explicitly keeps the example clear.
2. `consumerBatchEnabled(true)`: tells SMLC to **aggregate separate messages**. When enabled, `deBatchingEnabled` must be `true`, and the factory enforces this.
3. `batchSize(20)`: target limit of **20 physical messages received from RabbitMQ**, not necessarily 20 logical elements after de-batching producer batches.
4. `receiveTimeout`: one of the triggers to deliver a partial batch when traffic is insufficient. `batchReceiveTimeout` (from Spring AMQP 3.1.2) caps total batch collection time; unavailable in older versions.
5. `prefetchCount(40)`: RabbitMQ can hold up to that many unacked messages **per consumer**; account for active consumer count when sizing memory.
6. `AUTO`: the container ACKs automatically when the listener finishes normally; if the listener throws an exception, error/requeue handling follows policy. Do not manually call `basicAck` inside this method.

**Important:** SMLC may deliver **fewer** than 20 messages on timeout; if a physical message is a producer-created batch, the de-batched list may contain **more** than 20 logical elements. Therefore, service design should accept variable-sized batches.

## 5. DMLC: `messagesPerAck` Only Optimizes Acknowledgments

If the goal is to process each message independently while reducing ACK commands on the wire, use DMLC with `messagesPerAck`:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DirectListenerConfiguration {

    @Bean("directFactory")
    DirectRabbitListenerContainerFactory directFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConsumersPerQueue(2);
        factory.setPrefetchCount(40);
        factory.setMessagesPerAck(20);
        factory.setAckTimeout(1_000L);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
~~~

~~~java
@RabbitListener(queues = "billing.work.q", containerFactory = "directFactory")
public void handleOne(byte[] body) {
    billingService.saveOne(body);
}
~~~

In this example, the framework still calls `handleOne` **once per physical delivery**. After callbacks succeed, the container can batch acknowledgments for a group of messages. `ackTimeout` is only an *approximate* time threshold: under low traffic, ACKs may be sent on the next receive or when the monitor loop checks; exact 1,000 ms precision is not promised.

When the listener throws an exception, DMLC flushes appropriate pending acknowledgments and then rejects the failing message; thus `messagesPerAck` also affects the redelivery window if the connection drops before ACKs are sent. If `prefetchCount` is set smaller than `messagesPerAck`, the container raises prefetch so the ACK threshold does not stall.

Do not enable `channelTransacted(true)` simultaneously with `messagesPerAck(20)`: **the two settings are incompatible**. With a transacted channel, DMLC ACKs/commits each message in its own transaction. This is a key contrast with SMLC using `batchSize` to group multiple messages into one commit.

## 6. DMLC Can Still Receive Producer-Created Batches

A publisher can use `BatchingRabbitTemplate` with `SimpleBatchingStrategy` to pack multiple elements into **one** physical AMQP message. This default strategy writes `springBatchFormat=lengthHeader4` metadata so the consumer knows how to split payloads. Buffering on the publisher holds messages in memory before sending; timeouts, capacity bounds, and potential loss of unflushed messages on abrupt process termination must be considered.

Both SMLC and DMLC can de-batch that message format. In modern Spring AMQP versions (supported since **2.2.7** for `List<Message>` with batch-capable listeners), configure `batchListener(true)` on DMLC so the method receives the elements of one envelope:

~~~java
@Bean("producerBatchDirectFactory")
DirectRabbitListenerContainerFactory producerBatchDirectFactory(
        ConnectionFactory connectionFactory) {
    DirectRabbitListenerContainerFactory factory =
            new DirectRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setBatchListener(true);
    factory.setConsumersPerQueue(2);
    return factory;
}
~~~

~~~java
@RabbitListener(
        queues = "billing.producer-batch.q",
        containerFactory = "producerBatchDirectFactory")
public void onProducerBatch(List<org.springframework.amqp.core.Message> fragments) {
    billingService.saveAllFragments(fragments);
}
~~~

**Limitation:** the method receives a list because the **publisher already packed it**. If the publisher sends 100 separate messages, DMLC will not aggregate those 100 messages into a list using `batchSize` or `messagesPerAck`; you must switch to SMLC with `consumerBatchEnabled`, or explicitly aggregate at the application layer with a controlled mechanism.

When `batchListener(true)` is enabled without consumer batching, de-batching of producer messages moves to the listener adapter. This setup should not be combined with multi-method `@RabbitHandler` listeners, because batch-enabled factories do not support multi-method listeners.

## 7. ACK, Transactions, and Failure Scope Are Not the Same

What matters is not only how many messages are in `List`, but **the unit RabbitMQ considers delivered and ACKed**.

| Scenario | Primary impact |
|---|---|
| **SMLC consumer-created batch** of 10 physical deliveries, listener throws an exception | Multiple deliveries in the batch may be affected by ACK/rollback/requeue handling; never assume one succeeded element is always ACKed separately |
| **DMLC `messagesPerAck(10)`** with per-message callbacks | Listener still handles each delivery; ACKs may be deferred/batched. Connection drop before ACK can cause already-executed messages to be redelivered |
| **Producer-created batch** of 10 elements in one physical delivery | Broker knows only **one** delivery; rejecting or dead-lettering can affect **the whole envelope**, even if only one logical element failed |
| **SMLC `channelTransacted(true)` and `batchSize`** | Can group multiple deliveries into one AMQP transaction; rollback expands the redelivery scope |
| **DMLC `channelTransacted(true)`** | Supports transactions, but lacks `batchSize` to group multiple deliveries into the same AMQP transaction |

### 7.1. `batchSize` is not a database transaction

With SMLC, `batchSize` can govern ACK timing or **AMQP channel transaction** commits when those modes are enabled. It **does not automatically turn** database writes into a shared transaction with RabbitMQ. If the database commits yet the broker never receives the ACK, RabbitMQ can redeliver those messages after a consumer crash. A safe consumer must use idempotency keys, business-key duplicate checks, or an inbox table.

### 7.2. Retrying one failing element is not necessarily retrying just that element

Suppose a batch contains `A`, `B`, `C`; the service writes `A` successfully and then `B` fails. If the listener throws an exception so the system retries the entire batch, `A` may be written again. With a producer-created batch, all three elements live inside the same physical message, so the broker cannot ACK `A` separately. With a consumer-created batch, each element has its own tag, yet the container and acknowledgment policy still govern the unit committed/requeued.

Two common design patterns:

- **All-or-nothing:** business logic processes the entire batch within an appropriate database transaction; on failure, the batch is retried; duplicates must be prevented if a retry happens after commit.
- **Per-element outcome splitting:** record succeeded elements with idempotency; failed elements are republished to a controlled retry/DLX via `RabbitTemplate`, waiting for publisher confirms before acknowledging the input appropriately. Clearly design the relationship between original ACK and copy publish so messages are never lost.

Never call `basicAck` for each de-batched element from the same producer envelope: logical elements **do not have separate physical delivery tags**. With `MANUAL` mode and a consumer batch of separate physical deliveries, only ACK valid tags on the right channel; an ACK with `multiple=true` can confirm other deliveries you have not finished processing.

## 8. Concurrency, Latency, and Backpressure

SMLC lets you configure `concurrentConsumers`, `maxConcurrentConsumers`, and scale-up/scale-down thresholds. It hands off from RabbitMQ client threads to consumer threads, making it suitable when batch aggregation or activity-based consumer scaling is needed. DMLC uses `consumersPerQueue` and the RabbitMQ client thread pool; it lacks SMLC-style autoscaling, though consumer count per queue can be adjusted at runtime.

Example listening to 3 queues simultaneously:

~~~text
SMLC concurrentConsumers=2:
  2 consumer threads pulling messages from configured queues.

DMLC consumersPerQueue=2:
  3 queues × 2 consumers/queue = 6 consumers created at the broker.
~~~

Do not treat the two "2"s as equivalent resource or parallelism settings. Additionally, prefetch is applied per consumer; if prefetch is high and messages are large, both unacked count and memory usage can grow rapidly.

An initial estimation model:

~~~text
Number of physical deliveries potentially unacked
  ≈ total active consumers × prefetch per consumer

Minimum memory for buffered payloads
  ≈ deliveries in buffer × average payload size
~~~

This is only a capacity estimate, excluding object overhead, converted bodies, batch lists, active tasks, or application state. With SMLC consumer batching, measure **actual batch size**, **batch fill wait time**, and **batch processing time** together. Overly large batches raise first-message latency and enlarge retry groups on error.

## 9. Comparing Two Practical Configurations

Suppose a service sends 120 invoice events per second, the database has an efficient `saveAll` API, and each event is published **individually** with `RabbitTemplate`.

**Option A — SMLC consumer batching**

~~~text
Producer --> 120 physical deliveries/s --> SMLC
  consumerBatchEnabled=true; batchSize=20
  --> @RabbitListener(List<Message>)
  --> saveAll(20 events) or partial batch
~~~

This is the natural choice when the application genuinely wants to merge multiple broker messages into one database/API operation. Per-element latency depends on batch accumulation rate and wait timeout, and one element's failure can affect others unless outcomes are tracked individually.

**Option B — DMLC ACK batching**

~~~text
Producer --> 120 physical deliveries/s --> DMLC
  messagesPerAck=20
  --> @RabbitListener(byte[] body) per message
  --> saveOne(event)
  --> container batches ACKs
~~~

This option only reduces acknowledgment overhead; the database still receives around 120 `saveOne` calls per second. If 120 events/sec spans the whole application across many consumers, each consumer receives fewer; in practice, ACKs may fire on timeout before hitting 20.

**Option C — Producer-created batch + DMLC**

~~~text
BatchingRabbitTemplate --> envelopes containing N elements
  --> DMLC batchListener=true
  --> @RabbitListener(List<Message>) per envelope
~~~

Option C lets you use DMLC, but requires the producer to own packing and flushing. It does not replace SMLC's ability to aggregate separate deliveries, and an error inside an envelope affects the ACK unit at the physical message level.

## 10. Choosing a Container by Requirement

| Practical requirement | Starting choice | What else to check |
|---|---|---|
| Producers send separate messages, consumer wants `List` for `saveAll` | **SMLC + consumerBatchEnabled** | BatchSize, timeout, converter, per-record error policy |
| Reduce ACK traffic while listener still processes one message at a time | **DMLC + messagesPerAck** | Delayed ACK, prefetch, duplicates after disconnect |
| Producer already creates batches and listener wants `List` | **SMLC or DMLC + batchListener** | `springBatchFormat` format, whole-envelope rejection scope |
| Need multiple deliveries in the same AMQP transaction via `batchSize` | **SMLC** | Rollback, duplicates, lack of atomicity with DB |
| Frequently add/remove queues at runtime, no consumer batching needed | **DMLC** | consumersPerQueue, thread pool, prefetch |
| Need consumer autoscaling with min/max bounds | **SMLC** | Triggers, scale-up/scale-down intervals |
| Need a reply for each request in `List` | Redesign request/reply | Batch listeners do not support automatic replies |

A common configuration mistake is switching Spring Boot's listener type from `simple` to `direct` while keeping the expectation that `batchSize` will pass a `List`. Changing container type **does not automatically port** consumer batching logic to DMLC. Attach an explicit `containerFactory` to listeners with special batching requirements.

## 11. Verifying with Small Experiments

To validate your container choice in your own environment, use a test queue with a dead-letter exchange and separate bindings. Have the publisher send separate messages first, then test producer-created batches.

| Experiment | Expected on SMLC | Expected on DMLC |
|---|---|---|
| Send 30 separate messages, configure batchSize=10 | With `consumerBatchEnabled` enabled, receives multiple `List` callbacks per batch size/timeout | No consumer-side batching; receives delivery by delivery |
| Send only 3 messages then stop | Can receive a partial batch when wait timeout expires | No concept of partial consumer batch |
| Send a producer envelope containing multiple elements | Can de-batch into a listener `List` | Can also de-batch a producer envelope into a `List` |
| Use `messagesPerAck=10` | Not applicable to SMLC | Listener still runs one message at a time; ACKs batch by count/timeout |
| Enable `channelTransacted=true` with messagesPerAck | Not part of SMLC config | Invalid configuration |
| Stop consumer after processing but before ACK | Can redeliver messages in the unacked/uncommitted scope | Can redeliver messages awaiting ACK |
| Fail one element in a producer batch | Must consider the entire physical envelope | Must consider the entire physical envelope |
| Add a queue at runtime | Affected consumers may need restart | Consumers of other queues are less affected |

Watch RabbitMQ Management and application logs: consumer count, unacked, redelivered, ACK rate, dead-letter queue depth, received `List` sizes, total service invocations, and ACK latency. **Do not equate "fewer listener calls" with "fewer ACKs sent"**; these two metrics reflect two different optimizations.

## 12. Limits to Remember

1. **SMLC has `consumerBatchEnabled`; DMLC does not.** This is the decisive difference when multiple publishers send separate messages and the consumer wants a `List`.
2. **SMLC `batchSize` is overloaded:** physical consumer batch size when consumer batching is enabled, ACK threshold in `AUTO` mode, and commit scope on an AMQP transactional channel.
3. **DMLC `messagesPerAck` only batches acknowledgments**, with an approximate `ackTimeout`; it does not combine separate messages into one callback and cannot be used with a transacted channel.
4. **Both can de-batch producer-created messages**; the broker still ACKs/rejects by physical envelope, so one failing logical element can drag others along.
5. **Larger batches raise throughput efficiency but expand duplicate scope, latency, and memory.** Design idempotency, bounded retries, dead-letter queues, and operational observability from the start.

### Official Documentation for Version Cross-Checking

- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): architecture and features SMLC has that DMLC lacks.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): property tables, ACK, transactions, prefetch, timeouts, and per-container support.
- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): `List` listeners, `consumerBatchEnabled`, producer batching, and batch listener limitations.
- [Spring AMQP — Batched Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html): de-batching mechanics and differences between separate messages and producer-created batches.

Design conclusion: choose **SMLC when the container must aggregate separate messages into a batch for business processing**, and choose **DMLC when processing individual deliveries on a direct thread model or optimizing ACKs**. If producer-created batches are already in use, both can consume them as a `List`. After choosing, verify acknowledgment, transaction, retry, and redelivery boundaries—those boundaries determine the system's reliability.
